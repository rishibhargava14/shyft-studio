"""Day-to-day ops: owner chat, pending changes + previews, leads inbox, booking slots, nudges, insights, webhooks."""

from __future__ import annotations

import logging
from typing import Any

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db, session_scope
from app.deps import agent_ctx, owned_business
from app.models import Asset, BookingSlot, Business, ChannelMessage, Lead, Nudge, PendingChange, Publication
from app.ops import chat
from app.ops import insights as ins
from app.ops import leads as leadsvc
from app.ops import nudges as nudgesvc
from app.ops.apply import apply_ops
from app.ops.channel import business_for_phone, message_out
from app.profile.service import load_profile
from app.providers.channels import TwilioWhatsAppAdapter, WhatsAppCloudAdapter
from app.security import rate_limiter
from app.services import assets as asset_svc
from app.services.jobs import enqueue
from app.sitegen.live import resolve_live

log = logging.getLogger("dukaan.ops")
router = APIRouter(tags=["ops"])


# ---------------- owner chat ----------------


class ChatIn(BaseModel):
    text: str | None = Field(default=None, max_length=2000)
    asset_id: str | None = None


def _pending_out(p: PendingChange | None) -> dict[str, Any] | None:
    if p is None:
        return None
    return {"id": p.id, "summary": p.summary, "ops": p.ops, "status": p.status, "preview_url": chat.preview_url(p.id),
            "created_at": p.created_at.isoformat()}


@router.get("/businesses/{business_id}/chat")
def get_chat(limit: int = Query(default=100, le=300), biz: Business = Depends(owned_business), db: Session = Depends(get_db)):
    rows = list(db.scalars(select(ChannelMessage).where(ChannelMessage.business_id == biz.id)
                           .order_by(ChannelMessage.created_at.desc()).limit(limit)))[::-1]
    pending = db.scalar(select(PendingChange).where(PendingChange.business_id == biz.id, PendingChange.status == "pending")
                        .order_by(PendingChange.created_at.desc()))
    return {"messages": [message_out(m) for m in rows], "pending": _pending_out(pending)}


@router.post("/businesses/{business_id}/chat")
async def post_chat(body: ChatIn, biz: Business = Depends(owned_business), db: Session = Depends(get_db)):
    if not (body.text and body.text.strip()) and not body.asset_id:
        raise HTTPException(400, "Type a message or attach a photo / voice note.")
    if body.asset_id:
        a = db.get(Asset, body.asset_id)
        if a is None or a.business_id != biz.id:
            raise HTTPException(400, "Attachment not found")
    ctx = agent_ctx(biz)
    db.close()
    msgs = await chat.handle_inbound(biz.id, ctx, text=(body.text or "").strip() or None, media_asset_id=body.asset_id)
    return {"messages": [message_out(m) for m in msgs]}


@router.get("/public/previews/{pending_id}")
async def public_preview(pending_id: str, t: str, db: Session = Depends(get_db)):
    """The link in the chat reply: the site as it will look after YES (signed, expires in 7 days)."""
    if not chat.read_preview_token(pending_id, t):
        raise HTTPException(404, "This preview link has expired.")
    p = db.get(PendingChange, pending_id)
    if p is None:
        raise HTTPException(404, "Not found")
    biz = db.get(Business, p.business_id)
    ctx = agent_ctx(biz)
    ops, status, bid = p.ops, p.status, biz.id
    profile = load_profile(db, biz)
    db.close()
    if not biz.current_spec_version:
        raise HTTPException(404, "No website yet")
    from app.ops.apply import preview_ops

    spec = await preview_ops(bid, ctx, ops)
    apply_ops(profile, ops)
    spec["api_url"] = ""  # forms are inert in a preview
    return {"spec": resolve_live(spec, profile), "status": status, "summary": p.summary}


# ---------------- leads (public + inbox) ----------------


@router.post("/public/sites/{slug}/leads")
async def public_lead(slug: str, body: leadsvc.LeadIn, request: Request, db: Session = Depends(get_db)):
    client = request.client.host if request.client else "?"
    if not rate_limiter.allow("lead", f"{client}:{slug}", 5, 600):
        raise HTTPException(429, "Too many messages. Please try again in a few minutes.")
    try:
        return await leadsvc.create_lead(db, slug, body)
    except leadsvc.LeadError as exc:
        raise HTTPException(400, str(exc))


@router.get("/public/sites/{slug}/slots")
def public_slots(slug: str, db: Session = Depends(get_db)):
    pub = db.scalar(select(Publication).where(Publication.slug == slug.lower()))
    if pub is None or pub.published_version is None:
        raise HTTPException(404, "Not found")
    return leadsvc.open_slots(db, pub.business_id)


@router.get("/businesses/{business_id}/leads")
def list_leads(status: str | None = None, biz: Business = Depends(owned_business), db: Session = Depends(get_db)):
    q = select(Lead).where(Lead.business_id == biz.id, Lead.status != "spam").order_by(Lead.created_at.desc())
    if status:
        q = q.where(Lead.status == status)
    rows = db.scalars(q.limit(300)).all()
    slots = {s.id: s for s in db.scalars(select(BookingSlot).where(BookingSlot.id.in_([r.slot_id for r in rows if r.slot_id])))}
    return [leadsvc.lead_out(r, slots.get(r.slot_id or "")) for r in rows]


class LeadPatch(BaseModel):
    status: str


@router.patch("/businesses/{business_id}/leads/{lead_id}")
def patch_lead(lead_id: str, body: LeadPatch, biz: Business = Depends(owned_business), db: Session = Depends(get_db)):
    lead = db.get(Lead, lead_id)
    if lead is None or lead.business_id != biz.id:
        raise HTTPException(404, "Not found")
    try:
        leadsvc.set_status(db, lead, body.status)
    except leadsvc.LeadError as exc:
        raise HTTPException(400, str(exc))
    db.commit()
    slot = db.get(BookingSlot, lead.slot_id) if lead.slot_id else None
    return leadsvc.lead_out(lead, slot)


@router.get("/businesses/{business_id}/slots")
def list_slots(biz: Business = Depends(owned_business), db: Session = Depends(get_db)):
    return leadsvc.all_slots(db, biz.id)


@router.post("/businesses/{business_id}/slots")
def add_slots(body: leadsvc.SlotsIn, biz: Business = Depends(owned_business), db: Session = Depends(get_db)):
    try:
        n = leadsvc.create_slots(db, biz.id, body)
    except leadsvc.LeadError as exc:
        raise HTTPException(400, str(exc))
    db.commit()
    return {"created": n, "slots": leadsvc.all_slots(db, biz.id)}


@router.delete("/businesses/{business_id}/slots/{slot_id}")
def delete_slot(slot_id: str, biz: Business = Depends(owned_business), db: Session = Depends(get_db)):
    s = db.get(BookingSlot, slot_id)
    if s is None or s.business_id != biz.id:
        raise HTTPException(404, "Not found")
    if s.booked:
        raise HTTPException(400, "Someone booked this time — decline the booking first.")
    db.delete(s)
    db.commit()
    return {"ok": True}


# ---------------- nudges + insights ----------------


@router.get("/businesses/{business_id}/nudges")
def list_nudges(biz: Business = Depends(owned_business), db: Session = Depends(get_db)):
    rows = db.scalars(select(Nudge).where(Nudge.business_id == biz.id, Nudge.status == "open").order_by(Nudge.created_at.desc()))
    return [nudgesvc.nudge_out(n) for n in rows]


@router.post("/businesses/{business_id}/nudges/refresh")
async def refresh_nudges(biz: Business = Depends(owned_business), db: Session = Depends(get_db)):
    bid = biz.id
    db.close()
    nudgesvc.expire_exceptions(bid)
    return await nudgesvc.run_nudges(bid)


class NudgeAction(BaseModel):
    action: str
    value: Any = None


@router.post("/businesses/{business_id}/nudges/{nudge_id}")
async def nudge_action(nudge_id: str, body: NudgeAction, biz: Business = Depends(owned_business), db: Session = Depends(get_db)):
    ctx, bid = agent_ctx(biz), biz.id
    db.close()
    try:
        return await nudgesvc.act(bid, ctx, nudge_id, body.action, body.value)
    except nudgesvc.NudgeError as exc:
        raise HTTPException(400, str(exc))


@router.get("/businesses/{business_id}/insights")
def get_insights(days: int = Query(default=28, ge=7, le=90), biz: Business = Depends(owned_business)):
    return ins.insights(biz.id, days)


@router.post("/businesses/{business_id}/digest")
async def send_digest(biz: Business = Depends(owned_business), db: Session = Depends(get_db)):
    bid = biz.id
    db.close()
    return await ins.make_digest(bid)


# ---------------- channel webhooks (real WhatsApp) ----------------


def _store_media(business_id: str, raw: bytes, mime: str) -> str | None:
    with session_scope() as db:
        if mime.startswith("image/"):
            a = asset_svc.store_image(db, business_id, raw, "chat.jpg")
        elif mime.startswith("audio/"):
            a = asset_svc.store_audio(db, business_id, raw, "voice.ogg", mime)
        else:
            return None
        return a.id


def _queue(business_id: str, text: str | None, asset_id: str | None, provider: str, pmid: str | None) -> None:
    with session_scope() as db:
        enqueue(db, "chat_inbound", business_id, {"text": text, "asset_id": asset_id, "provider": provider, "pmid": pmid})


@router.post("/webhooks/twilio")
async def twilio_webhook(request: Request):
    s = get_settings()
    form = {k: str(v) for k, v in (await request.form()).items()}
    if s.twilio_auth_token and not TwilioWhatsAppAdapter.verify_signature(
            s.twilio_auth_token, str(request.url), form, request.headers.get("X-Twilio-Signature", "")):
        raise HTTPException(403, "Bad signature")
    msg = TwilioWhatsAppAdapter.parse(form)
    bid = business_for_phone(msg.from_phone)
    if bid:
        asset_id = None
        if msg.media_url:  # pragma: no cover - network
            async with httpx.AsyncClient(timeout=30, auth=(s.twilio_account_sid, s.twilio_auth_token), follow_redirects=True) as c:
                r = await c.get(msg.media_url)
                asset_id = _store_media(bid, r.content, msg.media_mime or r.headers.get("content-type", ""))
        _queue(bid, msg.text, asset_id, "twilio", msg.provider_message_id)
    return Response('<?xml version="1.0" encoding="UTF-8"?><Response></Response>', media_type="application/xml")


@router.get("/webhooks/whatsapp")
def whatsapp_verify(request: Request):
    q = request.query_params
    if q.get("hub.mode") == "subscribe" and q.get("hub.verify_token") == get_settings().whatsapp_verify_token != "":
        return PlainTextResponse(q.get("hub.challenge", ""))
    raise HTTPException(403, "Verification failed")


@router.post("/webhooks/whatsapp")
async def whatsapp_webhook(request: Request):
    s = get_settings()
    raw = await request.body()
    if s.whatsapp_app_secret and not WhatsAppCloudAdapter.verify_signature(
            s.whatsapp_app_secret, raw, request.headers.get("X-Hub-Signature-256", "")):
        raise HTTPException(403, "Bad signature")
    import json

    for msg in WhatsAppCloudAdapter.parse(json.loads(raw or b"{}")):
        bid = business_for_phone(msg.from_phone)
        if not bid:
            continue
        asset_id = None
        if msg.extra.get("media_id") and s.whatsapp_token:  # pragma: no cover - network
            from app.credentials import resolve

            adapter = WhatsAppCloudAdapter(resolve(None, None, "channel"))
            data, mime = await adapter.download_media(msg.extra["media_id"])
            asset_id = _store_media(bid, data, mime)
        _queue(bid, msg.text, asset_id, "whatsapp_cloud", msg.provider_message_id)
    return {"ok": True}

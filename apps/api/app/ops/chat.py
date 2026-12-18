"""Owner chat (§11.1): "just message us your updates".

inbound → (voice → transcript) → lead commands (DONE 12 / YES 13 / NO 13) → YES/NO for the pending change →
UpdateInterpreter → clarifying question, or a PendingChange with a human summary + preview link.
Nothing reaches the live site until the owner replies YES.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import Any

from itsdangerous import BadSignature, URLSafeTimedSerializer
from sqlalchemy import select

from app.agents.runtime import AgentContext
from app.config import get_settings
from app.credentials import resolve
from app.db import session_scope
from app.models import Asset, Business, ChannelMessage, Lead, PendingChange
from app.ops.apply import apply_and_publish, apply_ops
from app.ops.channel import record_in, send_to_owner
from app.ops.interpreter import interpret, lang_of, summary
from app.ops.interpreter import resolve as resolve_ops
from app.ops.leads import find_lead, set_status
from app.profile.service import load_profile, save_profile
from app.providers.storage import get_storage
from app.providers.transcription import transcription_provider

YES = {"yes", "y", "yes please", "haan", "han", "haa", "ha", "ok", "okay", "confirm", "publish", "theek hai", "done",
       "हाँ", "हां", "जी", "हाँ जी", "ठीक है"}
NO = {"no", "nahi", "nahin", "na", "cancel", "mat karo", "नहीं", "ना", "रद्द"}
LEAD_CMD = re.compile(r"^(done|yes|no|haan|nahi|हाँ|नहीं)\s*#?\s*(\d{1,5})$", re.I)
PREVIEW_DAYS = 7

T = {
    "en": {
        "confirm": "{summary}\n\nPreview: {url}\nReply YES to publish or tell me what to change.",
        "applied_live": "Done ✅ It's live on your website: {url}",
        "applied_saved": "Done ✅ Saved. Publish your website to put it online.",
        "rejected": "OK, I won't change anything.",
        "nothing": "There's nothing waiting for a YES right now. Send me an update any time.",
        "help": ("I can update your website from a message. Try:\n• “closed Monday for Diwali”\n• “price of rusk now 140”\n"
                 "• a photo + “new item mango cheesecake 250”\n• “we now do home delivery”"),
        "lead_done": "Marked #{code} as done 👍",
        "booking_yes": "Booking #{code} confirmed. Please let {name} know: {phone}",
        "booking_no": "Booking #{code} declined — the slot is free again.",
        "no_lead": "I couldn't find enquiry #{code}.",
        "failed": "Sorry, I couldn't apply that: {error}",
    },
    "hi": {
        "confirm": "{summary}\n\nप्रीव्यू: {url}\nऑनलाइन करने के लिए हाँ (YES) लिखें, या बताएँ क्या बदलना है।",
        "applied_live": "हो गया ✅ आपकी वेबसाइट पर लाइव है: {url}",
        "applied_saved": "हो गया ✅ सेव हो गया। ऑनलाइन करने के लिए वेबसाइट पब्लिश करें।",
        "rejected": "ठीक है, कुछ नहीं बदलूँगा।",
        "nothing": "अभी कोई बदलाव आपकी हाँ का इंतज़ार नहीं कर रहा। कभी भी अपडेट भेजें।",
        "help": ("मैं मैसेज से आपकी वेबसाइट अपडेट कर सकता हूँ। जैसे:\n• “सोमवार को दिवाली की छुट्टी”\n• “रस्क का दाम अब 140”\n"
                 "• फ़ोटो + “नया आइटम मैंगो चीज़केक 250”\n• “अब होम डिलीवरी भी”"),
        "lead_done": "#{code} पूरा हुआ 👍",
        "booking_yes": "बुकिंग #{code} पक्की। {name} को बता दें: {phone}",
        "booking_no": "बुकिंग #{code} रद्द — वह समय फिर से खाली है।",
        "no_lead": "#{code} नहीं मिला।",
        "failed": "माफ़ कीजिए, यह नहीं हो पाया: {error}",
    },
}


def _signer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(get_settings().app_secret, salt="dukaan-preview")


def preview_url(pending_id: str) -> str:
    return f"{get_settings().app_url.rstrip('/')}/preview/{pending_id}?t={_signer().dumps(pending_id)}"


def read_preview_token(pending_id: str, token: str) -> bool:
    try:
        return _signer().loads(token, max_age=PREVIEW_DAYS * 86400) == pending_id
    except BadSignature:
        return False


def _norm(text: str | None) -> str:
    return re.sub(r"[\s!.।]+$", "", (text or "").strip().lower())


def _pending(business_id: str) -> PendingChange | None:
    with session_scope() as db:
        p = db.scalar(select(PendingChange).where(PendingChange.business_id == business_id, PendingChange.status == "pending")
                      .order_by(PendingChange.created_at.desc()))
        if p is not None:
            db.expunge(p)
        return p


def _resolve_pending(pending_id: str, status: str) -> None:
    with session_scope() as db:
        p = db.get(PendingChange, pending_id)
        p.status, p.resolved_at = status, datetime.now(UTC)


async def _transcribe(business_id: str, asset_id: str, owner_id: str) -> str | None:
    with session_scope() as db:
        a = db.get(Asset, asset_id)
        if a is None or a.kind != "audio":
            return None
        biz = db.get(Business, business_id)
        raw, name, ctype, bname, cat = get_storage().get(a.storage_key), a.original_name, a.content_type, biz.name, biz.category
        stt = transcription_provider(resolve(db, owner_id, "stt"))
    tr = await stt.transcribe(raw, name or "voice.webm", ctype, business_name=bname, category=cat, question_id="chat_update")
    return tr.text


async def _lead_command(business_id: str, verb: str, code: int, lang: str) -> str:
    with session_scope() as db:
        lead: Lead | None = find_lead(db, business_id, code)
        if lead is None:
            return T[lang]["no_lead"].format(code=code)
        v = verb.lower()
        if lead.kind == "booking" and v in ("yes", "haan", "हाँ"):
            set_status(db, lead, "confirmed")
            return T[lang]["booking_yes"].format(code=code, name=lead.name, phone=lead.phone)
        if lead.kind == "booking" and v in ("no", "nahi", "नहीं"):
            set_status(db, lead, "declined")
            return T[lang]["booking_no"].format(code=code)
        set_status(db, lead, "done")
        return T[lang]["lead_done"].format(code=code)


async def handle_inbound(business_id: str, ctx: AgentContext, *, text: str | None, media_asset_id: str | None = None,
                         provider: str = "mock", provider_message_id: str | None = None) -> list[ChannelMessage]:
    """Process one owner message; returns the messages written (inbound first, then replies)."""
    msgs = [record_in(business_id, text, media_asset_id, provider, provider_message_id)]
    photo_id = None
    if media_asset_id:
        with session_scope() as db:
            a = db.get(Asset, media_asset_id)
            kind = a.kind if a and a.business_id == business_id else None
        if kind == "audio":
            heard = await _transcribe(business_id, media_asset_id, ctx.owner_id or "")
            text = " ".join(x for x in [text, heard] if x)
            with session_scope() as db:
                db.get(ChannelMessage, msgs[0].id).meta = {"transcript": heard}
        elif kind == "image":
            photo_id = media_asset_id
    lang = lang_of(text)
    t = T[lang]
    said = _norm(text)

    async def reply(body: str, meta: dict[str, Any] | None = None) -> list[ChannelMessage]:
        msgs.append(await send_to_owner(business_id, body, meta))
        return msgs

    if m := LEAD_CMD.match(said):
        return await reply(await _lead_command(business_id, m.group(1), int(m.group(2)), lang))

    pending = _pending(business_id)
    if said in YES and not photo_id:
        if pending is None:
            return await reply(t["nothing"])
        return await reply(*(await confirm(business_id, ctx, pending, lang)))
    if said in NO and not photo_id and pending is not None:
        _resolve_pending(pending.id, "rejected")
        return await reply(t["rejected"], {"pending_id": pending.id, "status": "rejected"})
    if not text:
        return await reply(t["help"])

    with session_scope() as db:
        biz = db.get(Business, business_id)
        profile = load_profile(db, biz)
    proposal = await interpret(profile, text, photo_id is not None, ctx)
    if proposal.intent == "not_an_update":
        return await reply(t["help"])
    if proposal.intent == "unclear":
        return await reply(proposal.clarifying_question or t["help"], {"options": proposal.clarifying_options[:4]})
    ops, clarify = resolve_ops(proposal, profile, photo_id, lang)
    if clarify:
        return await reply(clarify["question"], {"options": clarify["options"]})
    if not ops:
        return await reply(t["help"])

    text_summary = summary(ops, lang)
    with session_scope() as db:
        for old in db.scalars(select(PendingChange).where(PendingChange.business_id == business_id,
                                                          PendingChange.status == "pending")):
            old.status, old.resolved_at = "superseded", datetime.now(UTC)
        p = PendingChange(business_id=business_id, message_id=msgs[0].id, ops=ops, summary=text_summary)
        db.add(p)
        db.flush()
        pid = p.id
    url = preview_url(pid)
    return await reply(t["confirm"].format(summary=text_summary, url=url),
                       {"pending_id": pid, "preview_url": url, "status": "pending", "options": ["YES"]})


async def confirm(business_id: str, ctx: AgentContext, pending: PendingChange, lang: str = "en") -> tuple[str, dict[str, Any]]:
    """Apply a pending change (owner said YES): profile → rebuilt, fact-checked site → live."""
    t = T[lang]
    with session_scope() as db:
        has_site = bool(db.get(Business, business_id).current_spec_version)
    try:
        if has_site:
            out = await apply_and_publish(business_id, ctx, pending.ops, f"chat · {pending.summary[:60]}")
            slug = out.get("slug")
        else:
            with session_scope() as db:
                biz = db.get(Business, business_id)
                profile = load_profile(db, biz)
                apply_ops(profile, pending.ops)
                save_profile(db, biz, profile, "owner chat")
            slug = None
    except Exception as exc:
        return t["failed"].format(error=str(exc)[:120]), {"pending_id": pending.id, "status": "failed"}
    _resolve_pending(pending.id, "applied")
    if slug:
        from app.models import Publication
        from app.services.publishing import public_url

        with session_scope() as db:
            url = public_url(db.scalar(select(Publication).where(Publication.slug == slug)))
        return t["applied_live"].format(url=url), {"pending_id": pending.id, "status": "applied", "url": url}
    return t["applied_saved"], {"pending_id": pending.id, "status": "applied"}

"""Owner messaging: every message to/from the owner is a ChannelMessage; real channels also deliver it."""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import select

from app.credentials import resolve
from app.db import session_scope
from app.models import Business, ChannelMessage, Owner
from app.providers.channels import channel_adapter

log = logging.getLogger("dukaan.channel")


def message_out(m: ChannelMessage) -> dict[str, Any]:
    from app.models import Asset
    from app.services.assets import asset_url

    media = None
    if m.media_asset_id:
        with session_scope() as db:
            a = db.get(Asset, m.media_asset_id)
            media = {"url": asset_url(a), "kind": a.kind} if a else None
    return {"id": m.id, "direction": m.direction, "text": m.text, "media": media, "meta": m.meta or {},
            "created_at": m.created_at.isoformat()}


def record_in(business_id: str, text: str | None, media_asset_id: str | None, provider: str = "mock",
              provider_message_id: str | None = None, meta: dict[str, Any] | None = None) -> ChannelMessage:
    with session_scope() as db:
        m = ChannelMessage(business_id=business_id, direction="in", provider=provider, text=text,
                           media_asset_id=media_asset_id, provider_message_id=provider_message_id, meta=meta or {})
        db.add(m)
        db.flush()
        db.expunge(m)
        return m


async def send_to_owner(business_id: str, text: str, meta: dict[str, Any] | None = None) -> ChannelMessage:
    """Store the message (the in-app chat shows it) and deliver it on the owner's real channel if configured."""
    with session_scope() as db:
        biz = db.get(Business, business_id)
        owner = db.get(Owner, biz.owner_id)
        cred = resolve(db, owner.id, "channel")
        m = ChannelMessage(business_id=business_id, direction="out", provider=cred.provider, text=text, meta=meta or {})
        db.add(m)
        db.flush()
        mid, phone = m.id, owner.phone
    adapter = channel_adapter(cred)
    if adapter.name != "mock":
        try:
            pid = await adapter.send(phone, text)
            with session_scope() as db:
                db.get(ChannelMessage, mid).provider_message_id = pid
        except Exception as exc:  # pragma: no cover - network
            log.warning("channel send failed: %s", exc)
    with session_scope() as db:
        m = db.get(ChannelMessage, mid)
        db.expunge(m)
        return m


def business_for_phone(phone: str) -> str | None:
    """Inbound on a real channel: the owner's phone → their (first) business."""
    from app.security import normalize_phone

    with session_scope() as db:
        owner = db.scalar(select(Owner).where(Owner.phone == normalize_phone(phone)))
        if owner is None:
            return None
        biz = db.scalar(select(Business).where(Business.owner_id == owner.id).order_by(Business.created_at))
        return biz.id if biz else None

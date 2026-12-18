"""Leads inbox + simple booking (§11.2): public submissions → Lead → forwarded to the owner instantly."""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import BookingSlot, Business, Lead, Owner, Publication
from app.ops.channel import send_to_owner
from app.providers.email import send_email
from app.sitegen.format import now_ist, pretty_phone, time_text
from app.sitegen.live import _day

SPAM_WORDS = re.compile(r"\b(casino|crypto|bitcoin|forex|viagra|loan offer|seo services|backlinks?|porn|betting)\b", re.I)
URL_RE = re.compile(r"https?://|www\.", re.I)
STATUSES = ("new", "contacted", "done", "confirmed", "declined", "spam")


class LeadIn(BaseModel):
    kind: str = Field(default="contact", pattern="^(contact|callback|booking|order)$")
    name: str = Field(min_length=1, max_length=120)
    phone: str = Field(min_length=6, max_length=32)
    message: str | None = Field(default=None, max_length=1000)
    service: str | None = Field(default=None, max_length=200)
    slot_id: str | None = Field(default=None, max_length=32)
    website: str | None = Field(default="", max_length=200)  # honeypot: humans never see this field


class LeadError(ValueError):
    pass


def is_spam(body: LeadIn) -> bool:
    text = f"{body.name} {body.message or ''}"
    return bool(SPAM_WORDS.search(text)) or len(URL_RE.findall(text)) > 1 or len(re.sub(r"\D", "", body.phone)) < 10


def slot_label(slot: BookingSlot, lang: str) -> str:
    local = now_ist(_aware(slot.starts_at))
    return f"{_day(local.date(), lang)} · {time_text(local.strftime('%H:%M'))}"


def lead_out(lead: Lead, slot: BookingSlot | None = None, lang: str = "en") -> dict[str, Any]:
    return {"id": lead.id, "code": lead.short_code, "kind": lead.kind, "name": lead.name, "phone": lead.phone,
            "message": lead.message, "service": lead.service, "status": lead.status,
            "slot": {"id": slot.id, "label": slot_label(slot, lang)} if slot else None,
            "created_at": lead.created_at.isoformat()}


def owner_text(lead: Lead, slot: BookingSlot | None) -> str:
    who = f"{lead.name}, {pretty_phone(lead.phone or '')}"
    if lead.kind == "booking":
        when = f"{lead.service or ''} · {slot_label(slot, 'en')}" if slot else (lead.service or "")
        return (f"📅 Booking request #{lead.short_code}: {when}\nFrom {who}"
                + (f"\n“{lead.message}”" if lead.message else "")
                + f"\nReply YES {lead.short_code} to confirm or NO {lead.short_code} to decline.")
    if lead.kind == "order":
        return (f"🛍️ New order #{lead.short_code} from {who}\n{lead.message or ''}"
                + f"\nReply DONE {lead.short_code} once you've confirmed it.")
    title = "📞 Callback request" if lead.kind == "callback" else "📩 New enquiry"
    return (f"{title} #{lead.short_code} from {who}" + (f"\n“{lead.message}”" if lead.message else "")
            + f"\nReply DONE {lead.short_code} once you've replied.")


async def create_lead(db: Session, slug: str, body: LeadIn) -> dict[str, Any]:
    pub = db.scalar(select(Publication).where(Publication.slug == slug.lower()))
    if pub is None or pub.published_version is None:
        raise LeadError("This website isn't live.")
    if body.website:  # honeypot filled: pretend success, store nothing
        return {"ok": True}
    slot = None
    if body.kind == "booking":
        slot = db.get(BookingSlot, body.slot_id) if body.slot_id else None
        if slot is None or slot.business_id != pub.business_id or slot.booked >= slot.capacity \
                or _aware(slot.starts_at) <= datetime.now(UTC):
            raise LeadError("That time was just taken. Please pick another.")
        slot.booked += 1  # held until the owner declines
    spam = is_spam(body)
    code = 0 if spam else (db.scalar(select(func.max(Lead.short_code)).where(Lead.business_id == pub.business_id)) or 0) + 1
    lead = Lead(business_id=pub.business_id, kind=body.kind, name=body.name.strip(), phone=body.phone.strip(),
                message=(body.message or "").strip() or None, service=body.service or (slot.service if slot else None),
                slot_id=slot.id if slot else None, short_code=code, status="spam" if spam else "new")
    db.add(lead)
    db.commit()
    if lead.status != "spam":
        await forward(db, lead, slot)
    return {"ok": True}


async def forward(db: Session, lead: Lead, slot: BookingSlot | None) -> None:
    text = owner_text(lead, slot)
    await send_to_owner(lead.business_id, text, {"lead_id": lead.id, "lead_code": lead.short_code, "kind": "lead"})
    biz = db.get(Business, lead.business_id)
    owner = db.get(Owner, biz.owner_id)
    await send_email(owner.email, f"{biz.name}: new {lead.kind} from {lead.name}", text)


def _aware(d: datetime) -> datetime:
    return d if d.tzinfo else d.replace(tzinfo=UTC)


def find_lead(db: Session, business_id: str, code: int) -> Lead | None:
    return db.scalar(select(Lead).where(Lead.business_id == business_id, Lead.short_code == code, Lead.status != "spam"))


def set_status(db: Session, lead: Lead, status: str) -> Lead:
    if status not in STATUSES:
        raise LeadError("Unknown status")
    if lead.kind == "booking" and lead.slot_id and status == "declined" and lead.status != "declined":
        slot = db.get(BookingSlot, lead.slot_id)
        if slot and slot.booked > 0:
            slot.booked -= 1  # free the slot again
    lead.status = status
    return lead


# ---------------- slots ----------------

DAY_KEYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


class SlotsIn(BaseModel):
    service: str = Field(min_length=1, max_length=200)
    days: list[str] = Field(min_length=1)
    times: list[str] = Field(min_length=1, max_length=24)
    weeks: int = Field(default=2, ge=1, le=8)
    capacity: int = Field(default=1, ge=1, le=50)


def create_slots(db: Session, business_id: str, body: SlotsIn) -> int:
    from zoneinfo import ZoneInfo

    tz = ZoneInfo("Asia/Kolkata")
    today = now_ist().date()
    existing = {(s.service, _aware(s.starts_at)) for s in db.scalars(select(BookingSlot).where(BookingSlot.business_id == business_id))}
    n = 0
    for i in range(body.weeks * 7):
        d = today + timedelta(days=i)
        if DAY_KEYS[d.weekday()] not in body.days:
            continue
        for t in body.times:
            if not re.fullmatch(r"\d{2}:\d{2}", t):
                raise LeadError("Times look like 10:30")
            h, m = map(int, t.split(":"))
            starts = datetime(d.year, d.month, d.day, h, m, tzinfo=tz).astimezone(UTC)
            if starts <= datetime.now(UTC) or (body.service, starts) in existing:
                continue
            db.add(BookingSlot(business_id=business_id, service=body.service, starts_at=starts, capacity=body.capacity))
            n += 1
    return n


def open_slots(db: Session, business_id: str, lang: str = "en", days: int = 14) -> list[dict[str, Any]]:
    now = datetime.now(UTC)
    rows = db.scalars(select(BookingSlot).where(BookingSlot.business_id == business_id)
                      .order_by(BookingSlot.starts_at)).all()
    return [{"id": s.id, "service": s.service, "label": f"{s.service} · {slot_label(s, lang)}",
             "starts_at": _aware(s.starts_at).isoformat(), "left": s.capacity - s.booked}
            for s in rows if now < _aware(s.starts_at) <= now + timedelta(days=days) and s.booked < s.capacity]


def all_slots(db: Session, business_id: str) -> list[dict[str, Any]]:
    now = datetime.now(UTC)
    rows = db.scalars(select(BookingSlot).where(BookingSlot.business_id == business_id).order_by(BookingSlot.starts_at)).all()
    return [{"id": s.id, "service": s.service, "label": slot_label(s, "en"), "capacity": s.capacity, "booked": s.booked}
            for s in rows if _aware(s.starts_at) > now]


def booking_services(spec: dict[str, Any]) -> list[str]:
    """Service names offered for booking in a published spec (empty when booking is off)."""
    out: list[str] = []
    for page in spec.get("pages", []):
        for sec in page.get("sections", []):
            if sec.get("type") == "services_with_booking" and (sec.get("props") or {}).get("booking"):
                out += [i["name"] for i in sec["props"].get("items", []) if i.get("name")]
    return out[:6]


def top_up_slots(db: Session, business_id: str, spec: dict[str, Any], weeks: int = 2) -> int:
    """Keep the next two weeks bookable so a booking widget is never empty.

    Used by the daily job and the demo seed. Real owners can still set their own slots in Visits;
    this only runs for sites whose booking has no open slot left, so it never overrides their choices.
    """
    services = booking_services(spec)
    if not services or open_slots(db, business_id, days=weeks * 7):
        return 0
    n = 0
    for svc in services:
        n += create_slots(db, business_id, SlotsIn(service=svc, days=["mon", "tue", "wed", "thu", "fri", "sat"],
                                                   times=["10:00", "12:00", "15:00", "17:30"], weeks=weeks, capacity=2))
    return n

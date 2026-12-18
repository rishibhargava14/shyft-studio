"""Insights + weekly digest (§11.4): visits, CTA taps by type, leads, top section, one suggestion."""

from __future__ import annotations

from collections import Counter
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import select

from app.config import get_settings
from app.db import session_scope
from app.models import AnalyticsEvent, Business, Digest, Lead, Owner, SiteSpecVersion
from app.ops.channel import send_to_owner
from app.providers.email import send_email
from app.sitegen.format import now_ist

IST = ZoneInfo("Asia/Kolkata")
CTA_TYPES = ("call", "whatsapp", "directions", "booking", "form")
SECTION_NAMES = {"hero": "the top of your page", "menu_list": "your menu", "offerings_grid": "what you offer",
                 "price_table": "your prices", "services_with_booking": "your services", "reviews": "your reviews",
                 "hours_location_map": "your address & hours", "about_story": "your story", "gallery": "your photos",
                 "faq": "your questions", "contact_cta": "your contact section", "owner_quote": "your words",
                 "service_area": "the areas you cover"}


def _start(d: date) -> datetime:
    return datetime.combine(d, time.min, tzinfo=IST).astimezone(UTC)


def _aware(d: datetime) -> datetime:
    return d if d.tzinfo else d.replace(tzinfo=UTC)


def window(business_id: str, start: date, end: date) -> dict[str, Any]:
    """Stats for [start, end] (IST days, inclusive)."""
    with session_scope() as db:
        events = [(e.type, e.target, _aware(e.created_at)) for e in db.scalars(select(AnalyticsEvent).where(
            AnalyticsEvent.business_id == business_id, AnalyticsEvent.created_at >= _start(start),
            AnalyticsEvent.created_at < _start(end + timedelta(days=1))))]
        leads = [(lead.kind, lead.status, _aware(lead.created_at)) for lead in db.scalars(select(Lead).where(
            Lead.business_id == business_id, Lead.status != "spam", Lead.created_at >= _start(start),
            Lead.created_at < _start(end + timedelta(days=1))))]
    days = [start + timedelta(days=i) for i in range((end - start).days + 1)]
    daily = {d: {"date": d.isoformat(), "visits": 0, "taps": 0, "leads": 0} for d in days}
    cta: Counter[str] = Counter()
    sections: Counter[str] = Counter()
    for kind, target, at in events:
        d = at.astimezone(IST).date()
        if kind == "page_view":
            daily[d]["visits"] += 1
        elif kind == "cta":
            daily[d]["taps"] += 1
            cta[target or "other"] += 1
        elif kind == "section_view" and target and target not in ("whatsapp_float_button", "sticky_call_bar", "footer"):
            sections[target] += 1
    for _, _, at in leads:
        daily[at.astimezone(IST).date()]["leads"] += 1
    return {
        "start": start.isoformat(), "end": end.isoformat(),
        "visits": sum(x["visits"] for x in daily.values()), "taps": sum(cta.values()), "leads": len(leads),
        "cta": {k: cta.get(k, 0) for k in CTA_TYPES if cta.get(k)} | {k: v for k, v in cta.items() if k not in CTA_TYPES},
        "top_sections": [{"id": k, "views": v} for k, v in sections.most_common(5)],
        "daily": list(daily.values()),
        "waiting_leads": sum(1 for _, s, _ in leads if s == "new"),
    }


def suggestion(business_id: str, w: dict[str, Any]) -> str:
    with session_scope() as db:
        biz = db.get(Business, business_id)
        row = db.scalar(select(SiteSpecVersion).where(SiteSpecVersion.business_id == business_id,
                                                      SiteSpecVersion.version == biz.current_spec_version))
        stats = (row.spec.get("stats") if row else None) or {}
    if w["waiting_leads"]:
        return f"{w['waiting_leads']} enquir{'ies are' if w['waiting_leads'] > 1 else 'y is'} still waiting — a quick reply wins customers."
    if stats.get("stock_images"):
        return "Replace the sample photo at the top with your own — real photos get more taps."
    if w["visits"] >= 10 and w["taps"] == 0:
        return "People visit but don't tap a button — try moving your contact section higher."
    if stats.get("placeholders"):
        return "Add the missing prices — visitors decide faster when they can see them."
    if w["visits"] < 10:
        return "Share your website link on WhatsApp and Instagram — most visits come from shared links."
    return "Ask happy customers for a Google review — new reviews show up on your site."


def digest_text(name: str, d: dict[str, Any]) -> str:
    taps = ", ".join(f"{k} {v}" for k, v in d["cta"].items()) or "none yet"
    top = SECTION_NAMES.get(d["top_sections"][0]["id"], d["top_sections"][0]["id"]) if d["top_sections"] else None
    lines = [f"📊 {name} — your week ({d['start']} to {d['end']})", f"• {d['visits']} visits", f"• Button taps: {taps}",
             f"• {d['leads']} enquiries"]
    if top:
        lines.append(f"• Most viewed: {top}")
    lines.append(f"💡 {d['suggestion']}")
    return "\n".join(lines)


async def make_digest(business_id: str, today: date | None = None, deliver: bool = True) -> dict[str, Any]:
    """Digest for the last full Mon–Sun week (idempotent per week)."""
    t = today or now_ist().date()
    week_start = t - timedelta(days=t.weekday() + 7)
    end = week_start + timedelta(days=6)
    with session_scope() as db:
        existing = db.scalar(select(Digest).where(Digest.business_id == business_id, Digest.week_start == week_start.isoformat()))
        if existing is not None:
            return existing.data
        name = db.get(Business, business_id).name
    w = window(business_id, week_start, end)
    data = {k: w[k] for k in ("start", "end", "visits", "taps", "leads", "cta", "top_sections")}
    data["suggestion"] = suggestion(business_id, w)
    with session_scope() as db:
        db.add(Digest(business_id=business_id, week_start=week_start.isoformat(), data=data))
    if deliver:
        text = digest_text(name, data)
        await send_to_owner(business_id, text, {"kind": "digest"})
        with session_scope() as db:
            owner = db.get(Owner, db.get(Business, business_id).owner_id)
            email = owner.email
        await send_email(email, f"{name}: your week on Dukaan Sites", text + f"\n\n{get_settings().app_url}/b/{business_id}/insights")
    return data


def insights(business_id: str, days: int = 28) -> dict[str, Any]:
    end = now_ist().date()
    w = window(business_id, end - timedelta(days=days - 1), end)
    prev = window(business_id, end - timedelta(days=2 * days - 1), end - timedelta(days=days))
    with session_scope() as db:
        digests = [{"week_start": d.week_start, **d.data} for d in db.scalars(
            select(Digest).where(Digest.business_id == business_id).order_by(Digest.week_start.desc()).limit(4))]
    w["previous"] = {k: prev[k] for k in ("visits", "taps", "leads")}
    w["suggestion"] = suggestion(business_id, w)
    w["digests"] = digests
    return w

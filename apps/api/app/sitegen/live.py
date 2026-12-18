"""Facts that depend on the clock are resolved when a site is viewed, not when it was generated."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from app.schemas.profile import DAYS, BusinessProfile, HoursException
from app.sitegen.format import now_ist, ranges_text, today_status

BANNER_DAYS_AHEAD = 7
WEEK = {"en": ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"), "hi": ("सोम", "मंगल", "बुध", "गुरु", "शुक्र", "शनि", "रवि")}
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def _day(d: date, lang: str) -> str:
    return f"{WEEK[lang][d.weekday()]} {d.day} {MONTHS[d.month - 1]}"


def _when(ex: HoursException, lang: str) -> str:
    return _day(ex.start_date, lang) if ex.start_date == ex.end_date else f"{_day(ex.start_date, lang)} – {_day(ex.end_date, lang)}"


def banner_for(exceptions: list[HoursException] | None, lang: str, today: date) -> dict[str, str] | None:
    """Active exception → today's notice; else the next one starting within a week. Expired ones never show."""
    lang = lang if lang in WEEK else "en"
    hi = lang == "hi"
    active = [e for e in exceptions or [] if e.start_date <= today <= e.end_date]
    upcoming = sorted((e for e in exceptions or [] if today < e.start_date <= today + timedelta(days=BANNER_DAYS_AHEAD)),
                      key=lambda e: e.start_date)
    ex = (active or upcoming or [None])[0]
    if ex is None:
        return None
    why = f" ({ex.reason})" if ex.reason else ""
    if ex in active:
        if ex.closed or not ex.ranges:
            until = "" if ex.end_date == today else (f" {_day(ex.end_date, lang)} तक" if hi else f" until {_day(ex.end_date, lang)}")
            return {"text": f"आज बंद{until}{why}। जल्द मिलते हैं!" if hi else f"Closed today{until}{why}. See you soon!", "tone": "closed"}
        hours = ranges_text(ex.ranges, lang)
        return {"text": f"आज का समय: {hours}{why}" if hi else f"Today's hours: {hours}{why}", "tone": "info"}
    if ex.closed or not ex.ranges:
        return {"text": f"{_when(ex, lang)} को बंद रहेगा{why}" if hi else f"Closed {_when(ex, lang)}{why}", "tone": "info"}
    hours = ranges_text(ex.ranges, lang)
    return {"text": f"{_when(ex, lang)}: {hours}{why}" if hi else f"Special hours {_when(ex, lang)}: {hours}{why}", "tone": "info"}


def resolve_live(spec: dict[str, Any], profile: BusinessProfile, now: datetime | None = None) -> dict[str, Any]:
    n = now_ist(now)
    lang = spec.get("language", "en")
    exceptions = profile.hours.exceptions.value
    status = today_status(profile.hours.weekly.value, lang, n, exceptions)
    today = DAYS[n.weekday()]
    spec["banner"] = banner_for(exceptions, lang, n.date())
    for page in spec.get("pages", []):
        for s in page.get("sections", []):
            props = s.get("props", {})
            if s.get("type") == "hero":
                props["status_line"] = status
            elif s.get("type") == "hours_location_map":
                props["today_status"] = status
                for row in props.get("hours", []):
                    row["is_today"] = today in (row.get("days") or "").split(",")
    return spec

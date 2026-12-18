"""Deterministic formatting of profile facts: prices (Indian digit grouping), hours, phone links."""

from __future__ import annotations

import re
from datetime import date, datetime
from zoneinfo import ZoneInfo

from app.schemas.profile import DAYS, HoursException, Price, TimeRange, WeeklySchedule
from app.sitegen.labels import DAY_NAMES, L

IST = ZoneInfo("Asia/Kolkata")


def inr(amount: float) -> str:
    """650 -> ₹650; 1100 -> ₹1,100; 125000 -> ₹1,25,000 (Indian grouping)."""
    whole = int(round(amount))
    neg, s = whole < 0, str(abs(whole))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        s = ",".join(groups + [tail])
    return f"{'-' if neg else ''}₹{s}"


def price_text(price: Price | None) -> str | None:
    """None when there is no price fact (caller renders a placeholder)."""
    if price is None:
        return None
    unit = f" {price.unit}" if price.unit else ""
    if price.type == "exact" and price.amount is not None:
        return inr(price.amount) + unit
    if price.type == "range" and price.min is not None and price.max is not None:
        return f"{inr(price.min)}–{inr(price.max)}{unit}"
    if price.type == "range" and price.min is not None:
        return f"{inr(price.min)}+{unit}"
    return None


def time_text(hhmm: str) -> str:
    """'08:00' -> '8am', '22:30' -> '10:30pm', '12:00' -> '12pm', '00:00' -> '12am'."""
    h, m = (int(x) for x in hhmm.split(":")[:2])
    suffix = "am" if h < 12 or h == 24 else "pm"
    h12 = h % 12 or 12
    return f"{h12}{suffix}" if m == 0 else f"{h12}:{m:02d}{suffix}"


def ranges_text(ranges: list[TimeRange], lang: str) -> str:
    if not ranges:
        return L(lang, "closed")
    return ", ".join(f"{time_text(r.open)}–{time_text(r.close)}" for r in ranges)


def hours_rows(weekly: WeeklySchedule | None, lang: str) -> list[dict[str, str]]:
    """Group consecutive days with identical hours: [{'day': 'Mon–Fri', 'text': '8am–10pm', 'days': 'mon,tue,...'}]."""
    if weekly is None:
        return []
    names = DAY_NAMES.get(lang, DAY_NAMES["en"])
    rows: list[dict[str, str]] = []
    run: list[str] = []
    prev_text: str | None = None
    for d in DAYS:
        text = ranges_text(getattr(weekly, d), lang)
        if run and text == prev_text:
            run.append(d)
            continue
        if run:
            rows.append(_row(run, prev_text or "", names))
        run, prev_text = [d], text
    if run:
        rows.append(_row(run, prev_text or "", names))
    return rows


def _row(days: list[str], text: str, names: dict[str, str]) -> dict[str, str]:
    label = names[days[0]] if len(days) == 1 else f"{names[days[0]]}–{names[days[-1]]}"
    return {"day": label, "text": text, "days": ",".join(days)}


def has_hours(weekly: WeeklySchedule | None) -> bool:
    return weekly is not None and any(getattr(weekly, d) for d in DAYS)


def now_ist(now: datetime | None = None) -> datetime:
    return (now or datetime.now(IST)).astimezone(IST)


def active_exception(exceptions: list[HoursException] | None, today: date) -> HoursException | None:
    for ex in exceptions or []:
        if ex.start_date <= today <= ex.end_date:
            return ex
    return None


def today_status(weekly: WeeklySchedule | None, lang: str, now: datetime | None = None,
                 exceptions: list[HoursException] | None = None) -> str | None:
    if not has_hours(weekly):
        return None
    n = now_ist(now)
    ex = active_exception(exceptions, n.date())
    if ex is not None:
        return L(lang, "closed_today") if ex.closed or not ex.ranges else L(lang, "open_today", hours=ranges_text(ex.ranges, lang))
    ranges = getattr(weekly, DAYS[n.weekday()])
    return L(lang, "open_today", hours=ranges_text(ranges, lang)) if ranges else L(lang, "closed_today")


def digits(phone: str | None) -> str:
    return re.sub(r"\D", "", phone or "")


def tel_href(phone: str) -> str:
    d = digits(phone)
    return f"tel:+{d}" if len(d) > 10 else f"tel:+91{d[-10:]}"


def wa_href(number: str, text: str | None = None) -> str:
    d = digits(number)
    d = d if len(d) > 10 else "91" + d[-10:]
    from urllib.parse import quote

    return f"https://wa.me/{d}" + (f"?text={quote(text)}" if text else "")


def pretty_phone(phone: str) -> str:
    d = digits(phone)
    if len(d) >= 10:
        local = d[-10:]
        return f"{local[:5]} {local[5:]}"
    return phone


def maps_href(address: str | None, lat: float | None = None, lng: float | None = None, url: str | None = None) -> str:
    from urllib.parse import quote

    if url and url.startswith("http"):
        return url
    if lat is not None and lng is not None:
        return f"https://www.google.com/maps/search/?api=1&query={lat},{lng}"
    return f"https://www.google.com/maps/search/?api=1&query={quote(address or '')}"

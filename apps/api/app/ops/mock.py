"""MOCK_MODE UpdateInterpreter: deterministic parsing of the common update messages (en / hi / Hinglish)."""

from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Any

from app.agents.mock_handlers import mock_handler

DAY_WORDS = {
    0: ("monday", "mon", "somvar", "somwar", "सोमवार", "सोम"), 1: ("tuesday", "tue", "mangalvar", "मंगलवार"),
    2: ("wednesday", "wed", "budhvar", "बुधवार"), 3: ("thursday", "thu", "guruvar", "गुरुवार"),
    4: ("friday", "fri", "shukravar", "शुक्रवार"), 5: ("saturday", "sat", "shanivar", "शनिवार"),
    6: ("sunday", "sun", "ravivar", "itvaar", "रविवार"),
}
MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
CLOSED = re.compile(r"\b(closed|close|shut|band|chhutti|holiday|off)\b|बंद|छुट्टी", re.I)
GREETING = re.compile(r"^(hi|hello|hey|namaste|thanks|thank you|thx|shukriya|ok thanks|good morning)\b|^(नमस्ते|धन्यवाद|शुक्रिया)", re.I)
PRICE_RE = [
    re.compile(r"^(.+?)\s+(?:ka|ki)\s+(?:price|rate|daam|dam)\s+(?:ab\s+|now\s+)?(?:rs\.?|₹)?\s*(\d+)", re.I),
    re.compile(r"(?:price|rate|daam|dam)\s+(?:of\s+|ka\s+)?(.+?)\s+(?:is\s+)?(?:now\s+|ab\s+)?(?:rs\.?|₹)?\s*(\d+)", re.I),
    re.compile(r"(.+?)\s+(?:का\s+)?दाम\s+(?:अब\s+)?(?:₹)?\s*(\d+)"),
    re.compile(r"^(.+?)\s+(?:now|ab|अब)\s+(?:rs\.?|₹)?\s*(\d+)\s*(?:rs|/-|rupees)?$", re.I),
]
NEW_RE = re.compile(r"^(?:new item|new|naya item|naya|add|नया आइटम|नया)\s*:?\s*(.+?)\s*(?:-|–|at|for)?\s*(?:rs\.?|₹)?\s*(\d+)?\s*(?:rs|/-|rupees)?$", re.I)
REMOVE_RE = re.compile(r"(?:remove|no more|not selling|stop selling|hatao|hata do)\s+(.+)$|^(.+?)\s+(?:khatam|hata do|हटा दो)$", re.I)
OFFER_RE = re.compile(r"(?:we now (?:do|offer|have)|now we (?:do|offer|have)|we also (?:do|offer) now|ab hum|अब हम)\s+(.+?)"
                      r"(?:\s+(?:bhi|भी))?(?:\s+(?:karte hain|dete hain|करते हैं|देते हैं))?$", re.I)
CONTACT_RE = re.compile(r"(?:new|changed?|naya|update)\s+(phone|number|whatsapp|mobile)(?:\s+number)?\s*(?:is|:|hai)?\s*(\+?[\d][\d\s-]{8,}\d)", re.I)


def _cap(s: str) -> str:
    s = s.strip(" .,!-")
    return s[:1].upper() + s[1:]


def _dates(msg: str, today: date) -> tuple[date, date] | None:
    m = msg.lower()
    if re.search(r"\b(today|aaj)\b|आज", m):
        return today, today
    if re.search(r"\b(tomorrow|kal)\b|कल", m):
        return today + timedelta(days=1), today + timedelta(days=1)
    for wd, words in DAY_WORDS.items():
        if any(re.search(rf"(?<![\w\u0900-\u097f]){re.escape(w)}(?![\w\u0900-\u097f])", m) for w in words):
            d = today + timedelta(days=(wd - today.weekday()) % 7)
            return d, d
    dm = re.search(r"(\d{1,2})\s*(?:st|nd|rd|th)?\s*(" + "|".join(MONTHS) + r")[a-z]*", m) or \
        re.search(r"(" + "|".join(MONTHS) + r")[a-z]*\s*(\d{1,2})", m)
    if dm:
        a, b = dm.groups()
        day, mon = (int(a), b) if a.isdigit() else (int(b), a)
        try:
            d = date(today.year, MONTHS.index(mon[:3]) + 1, day)
        except ValueError:
            return None
        if d < today:
            d = date(today.year + 1, d.month, d.day)
        return d, d
    return None


def _reason(msg: str) -> str | None:
    m = re.search(r"\bfor\s+(.+)$", msg, re.I) or re.search(r"(\S+)\s+(?:ki|की|ke liye|के लिए)\s*(?:chhutti|छुट्टी)?", msg)
    if not m:
        return None
    r = re.sub(r"\b(holiday|chhutti|off)\b", "", m.group(1), flags=re.I).strip(" .!")
    return _cap(r) if r and not CLOSED.fullmatch(r) else None


@mock_handler("update_interpreter")
def update_interpreter(ctx: dict[str, Any], meta: dict[str, Any]) -> dict[str, Any]:
    msg = " ".join(str(ctx["message"]).split())
    low = msg.lower()
    today = date.fromisoformat(ctx["today"][:10])
    has_photo = bool(ctx.get("has_photo"))
    if GREETING.match(msg) and len(msg.split()) <= 4:
        return {"intent": "not_an_update", "ops": []}
    if m := CONTACT_RE.search(msg):
        field = "whatsapp" if m.group(1).lower() == "whatsapp" else "phone"
        return {"intent": "change", "ops": [{"op": "set_contact", "contact_field": field, "text": re.sub(r"[\s-]", "", m.group(2))}]}
    if m := OFFER_RE.search(msg):
        what = m.group(1).strip(" .!")
        return {"intent": "change", "ops": [
            {"op": "add_differentiator", "text": _cap(what)},
            {"op": "add_faq", "faq_question": f"Do you offer {what.lower()}?", "faq_answer": f"Yes, we now do {what.lower()}."},
        ]}
    if CLOSED.search(msg) and not NEW_RE.match(msg):
        span = _dates(msg, today)
        if span is None:
            days = [f"{d.split()[1]} ({d.split()[0]})" for d in ctx.get("next_days", [])[:4]]
            return {"intent": "unclear", "clarifying_question": "Which day will you be closed?", "clarifying_options": days}
        return {"intent": "change", "ops": [{"op": "add_hours_exception", "exception": {
            "start_date": span[0].isoformat(), "end_date": span[1].isoformat(), "closed": True, "reason": _reason(msg)}}]}
    if m := REMOVE_RE.search(msg):
        return {"intent": "change", "ops": [{"op": "remove_offering", "target_name": (m.group(1) or m.group(2)).strip(" .")}]}
    if (m := NEW_RE.match(msg)) and (has_photo or re.match(r"^(new|naya|add|नया)", low)):
        name, price = m.group(1), m.group(2)
        return {"intent": "change", "ops": [{"op": "add_offering", "attach_photo": has_photo,
                                             "offering": {"name": _cap(name).title() if name.islower() else _cap(name),
                                                          "price": float(price) if price else None}}]}
    for rx in PRICE_RE:
        if m := rx.search(msg):
            name = re.sub(r"^(?:the|price of|rate of)\s+", "", m.group(1).strip(), flags=re.I)
            return {"intent": "change", "ops": [{"op": "update_offering_price", "target_name": name,
                                                 "offering": {"name": name, "price": float(m.group(2))}}]}
    if re.search(r"price|rate|daam|दाम", low):
        names = [o["name"] if isinstance(o, dict) else str(o) for o in ctx.get("offerings", [])][:4]
        return {"intent": "unclear", "clarifying_question": "Which item's price changed, and what is the new price?",
                "clarifying_options": names}
    if re.search(r"\d|price|rate|daam|closed|new|add|remove", low):
        return {"intent": "unclear", "clarifying_question": "I want to get this exactly right. What should change — an item, "
                "a price, your timings or something else?", "clarifying_options": []}
    return {"intent": "not_an_update", "ops": []}

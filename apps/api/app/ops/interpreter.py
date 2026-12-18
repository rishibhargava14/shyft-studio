"""UpdateInterpreter (§11.1): chat message (+ photo / voice) → validated, resolved ops for a PendingChange.

The agent proposes; Python validates (prices and digits must appear in the message, dates must be real and
upcoming), resolves item names to offering ids (ambiguity becomes a clarifying question, never a guess) and
writes the human summary itself, so nothing in the reply is model-invented.
"""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from typing import Any

from app.agents.runtime import AgentContext, run_structured
from app.schemas.agent_io import ChangeOp, UpdateProposal
from app.schemas.profile import BusinessProfile
from app.sitegen.facts import norm_text
from app.sitegen.format import inr, now_ist, time_text

NUM_RE = re.compile(r"\d+(?:[.,]\d+)?")
DEVANAGARI = re.compile(r"[\u0900-\u097f]")
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


def lang_of(text: str | None) -> str:
    return "hi" if text and DEVANAGARI.search(text) else "en"


def numbers(text: str) -> set[float]:
    return {float(n.replace(",", "")) for n in NUM_RE.findall(text or "")}


def interpreter_context(profile: BusinessProfile, text: str, has_photo: bool, now: datetime) -> dict[str, Any]:
    today = now.date()
    return {
        "message": text,
        "has_photo": has_photo,
        "today": f"{today.isoformat()} ({WEEKDAYS[today.weekday()]})",
        "next_days": [f"{(today + timedelta(days=i)).isoformat()} {WEEKDAYS[(today + timedelta(days=i)).weekday()]}"
                      for i in range(0, 15)],
        "business": profile.identity.name.value,
        "offerings": [{"name": o.name, "price": o.price.amount or o.price.min} for o in profile.offerings.value or []],
        "differentiators": profile.story.differentiators.value or [],
    }


# ---------------- validation ----------------


def _date(s: str | None) -> date | None:
    try:
        return date.fromisoformat(str(s))
    except (TypeError, ValueError):
        return None


def _supported(text: str, message: str, share: float = 0.6) -> bool:
    words = [w for w in norm_text(text).split() if len(w) > 2]
    if not words:
        return False
    msg = norm_text(message)
    return sum(1 for w in words if w in msg) / len(words) >= share


def proposal_problems(p: UpdateProposal, message: str, has_photo: bool, today: date) -> list[str]:
    problems: list[str] = []
    if p.intent == "unclear" and not p.clarifying_question:
        problems.append("intent 'unclear' needs a clarifying_question")
    if p.intent == "change" and not p.ops:
        problems.append("intent 'change' needs at least one op")
    nums = numbers(message)
    for i, op in enumerate(p.ops if p.intent == "change" else []):
        where = f"ops[{i}] ({op.op})"
        if op.op == "add_offering":
            if not op.offering or not op.offering.name.strip():
                problems.append(f"{where}: offering.name is required")
            elif op.offering.price is not None and op.offering.price not in nums:
                problems.append(f"{where}: price {op.offering.price:g} is not written in the message")
            if op.attach_photo and not has_photo:
                problems.append(f"{where}: attach_photo is true but no photo was sent")
        elif op.op == "update_offering_price":
            if not op.target_name:
                problems.append(f"{where}: target_name is required")
            if not op.offering or op.offering.price is None:
                problems.append(f"{where}: offering.price (the new price) is required")
            elif op.offering.price not in nums:
                problems.append(f"{where}: price {op.offering.price:g} is not written in the message")
        elif op.op == "remove_offering" and not op.target_name:
            problems.append(f"{where}: target_name is required")
        elif op.op == "add_hours_exception":
            ex = op.exception
            start, end = (_date(ex.start_date), _date(ex.end_date)) if ex else (None, None)
            if not ex or not start or not end:
                problems.append(f"{where}: exception.start_date and end_date must be YYYY-MM-DD")
            elif end < start or start < today or start > today + timedelta(days=366):
                problems.append(f"{where}: dates must be upcoming (today is {today.isoformat()}) and end >= start")
            elif not ex.closed and not (ex.open and ex.close):
                problems.append(f"{where}: special hours need open and close (HH:MM)")
        elif op.op == "add_differentiator":
            if not op.text or len(op.text) > 80 or not _supported(op.text, message, 0.5):
                problems.append(f"{where}: text must be a short label taken from the message")
        elif op.op == "add_faq":
            if not (op.faq_question and op.faq_answer) or not _supported(op.faq_answer, message, 0.4):
                problems.append(f"{where}: faq_answer must only state what the message says")
        elif op.op == "set_contact":
            if not op.contact_field or not op.text:
                problems.append(f"{where}: contact_field and text are required")
            elif op.contact_field in ("phone", "whatsapp") and re.sub(r"\D", "", op.text)[-10:] not in re.sub(r"\D", "", message):
                problems.append(f"{where}: the number must be written in the message")
    return problems


def repair_proposal(p: UpdateProposal, message: str, has_photo: bool, today: date, lang: str) -> UpdateProposal:
    """Drop invalid ops; if nothing valid is left, ask instead of guessing."""
    keep: list[ChangeOp] = []
    for op in p.ops if p.intent == "change" else []:
        single = UpdateProposal(intent="change", ops=[op])
        if not proposal_problems(single, message, has_photo, today):
            keep.append(op)
    if keep:
        return UpdateProposal(intent="change", ops=keep)
    if p.intent == "not_an_update":
        return p
    return UpdateProposal(intent="unclear", clarifying_question=CLARIFY[lang])


CLARIFY = {
    "en": "I want to get this exactly right. What should change — an item, a price, your timings or something else?",
    "hi": "मैं इसे बिल्कुल सही करना चाहता हूँ। क्या बदलना है — कोई चीज़, दाम, समय या कुछ और?",
}


async def interpret(profile: BusinessProfile, text: str, has_photo: bool, ctx: AgentContext,
                    now: datetime | None = None) -> UpdateProposal:
    n = now_ist(now)
    lang = lang_of(text)
    context = interpreter_context(profile, text, has_photo, n)
    result = await run_structured(
        "update_interpreter", "update_interpreter", UpdateProposal, context, ctx,
        validate=lambda r: proposal_problems(r, text, has_photo, n.date()),
        repair=lambda r: repair_proposal(r, text, has_photo, n.date(), lang),
    )
    return repair_proposal(result, text, has_photo, n.date(), lang) if proposal_problems(result, text, has_photo, n.date()) else result


# ---------------- resolve names → ids ----------------


def _words(s: str) -> set[str]:
    return {w for w in norm_text(s).split() if len(w) > 1}


def match_offerings(profile: BusinessProfile, name: str) -> list[Any]:
    offers = profile.offerings.value or []
    target = norm_text(name)
    exact = [o for o in offers if norm_text(o.name) == target]
    if exact:
        return exact
    tw = _words(name)
    return [o for o in offers if tw and (tw <= _words(o.name) or _words(o.name) <= tw)]


def resolve(p: UpdateProposal, profile: BusinessProfile, photo_asset_id: str | None, lang: str) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    """→ (resolved ops, clarify) where clarify = {"question", "options"} when a name is ambiguous or unknown."""
    ops: list[dict[str, Any]] = []
    for op in p.ops:
        if op.op in ("update_offering_price", "remove_offering"):
            found = match_offerings(profile, op.target_name or "")
            if len(found) != 1:
                names = [o.name for o in (found or profile.offerings.value or [])][:4]
                q = (f"Which one did you mean by “{op.target_name}”?" if found else
                     f"I couldn't find “{op.target_name}” on your site. Which item did you mean?")
                if lang == "hi":
                    q = (f"“{op.target_name}” से आपका मतलब कौन सा है?" if found else
                         f"आपकी साइट पर “{op.target_name}” नहीं मिला। कौन सी चीज़?")
                return [], {"question": q, "options": names}
            o = found[0]
            if op.op == "remove_offering":
                ops.append({"op": "remove_offering", "offering_id": o.id, "name": o.name})
            else:
                ops.append({"op": "update_offering_price", "offering_id": o.id, "name": o.name,
                            "old": o.price.model_dump(mode="json"), "amount": op.offering.price if op.offering else None})
        elif op.op == "add_offering" and op.offering:
            d = op.offering
            ops.append({"op": "add_offering", "name": d.name.strip(), "amount": d.price, "amount_max": d.price_max,
                        "description": d.description, "category": d.category,
                        "photo_asset_id": photo_asset_id if op.attach_photo else None})
        elif op.op == "add_hours_exception" and op.exception:
            ex = op.exception
            ops.append({"op": "add_hours_exception", "start_date": ex.start_date, "end_date": ex.end_date,
                        "closed": ex.closed, "open": ex.open, "close": ex.close, "reason": ex.reason})
        elif op.op == "add_differentiator":
            ops.append({"op": "add_differentiator", "text": op.text})
        elif op.op == "add_faq":
            ops.append({"op": "add_faq", "question": op.faq_question, "answer": op.faq_answer})
        elif op.op == "set_contact":
            ops.append({"op": "set_contact", "field": op.contact_field, "value": op.text})
    return ops, None


# ---------------- human summary (written by code, not the model) ----------------

MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
HI_DAYS = ("सोम", "मंगल", "बुध", "गुरु", "शुक्र", "शनि", "रवि")


def day_text(d: date, lang: str) -> str:
    return f"{HI_DAYS[d.weekday()]}, {d.day} {MONTHS[d.month - 1]}" if lang == "hi" else f"{WEEKDAYS[d.weekday()][:3]}, {d.day} {MONTHS[d.month - 1]}"


def range_text(start: date, end: date, lang: str) -> str:
    return day_text(start, lang) if start == end else f"{day_text(start, lang)} – {day_text(end, lang)}"


def describe(op: dict[str, Any], lang: str) -> str:
    hi = lang == "hi"
    k = op["op"]
    if k == "add_offering":
        price = f" – {inr(op['amount'])}" if op.get("amount") else ""
        photo = (" आपकी फ़ोटो के साथ" if hi else " with your photo") if op.get("photo_asset_id") else ""
        return f"“{op['name']}{price}”{photo} मेन्यू में जोड़ूँगा" if hi else f"Add “{op['name']}{price}”{photo} to your site"
    if k == "update_offering_price":
        old = op.get("old") or {}
        was = old.get("amount") or old.get("min")
        frm = f" from {inr(was)}" if was and not hi else (f" {inr(was)} से" if was else "")
        return f"“{op['name']}” का दाम{frm} {inr(op['amount'])} करूँगा" if hi else f"Change “{op['name']}”{frm} to {inr(op['amount'])}"
    if k == "remove_offering":
        return f"“{op['name']}” साइट से हटाऊँगा" if hi else f"Remove “{op['name']}” from your site"
    if k == "add_hours_exception":
        when = range_text(date.fromisoformat(op["start_date"]), date.fromisoformat(op["end_date"]), lang)
        why = f" ({op['reason']})" if op.get("reason") else ""
        if op.get("closed", True):
            return (f"साइट पर “{when} बंद{why}” दिखाऊँगा — उसके बाद यह अपने आप हट जाएगा" if hi
                    else f"Show “Closed {when}{why}” on your site — it disappears by itself afterwards")
        hours = f"{time_text(op['open'])}–{time_text(op['close'])}"
        return (f"{when} का समय {hours}{why} दिखाऊँगा" if hi else f"Show special hours {hours} on {when}{why}")
    if k == "add_differentiator":
        return f"“{op['text']}” आपकी ख़ासियत में जोड़ूँगा" if hi else f"Add “{op['text']}” to what makes you special"
    if k == "add_faq":
        return f"सवाल जोड़ूँगा: “{op['question']}” — “{op['answer']}”" if hi else f"Add a question: “{op['question']}” — “{op['answer']}”"
    if k == "set_contact":
        return f"आपका {op['field']} बदलकर {op['value']} करूँगा" if hi else f"Change your {op['field']} to {op['value']}"
    return k


def summary(ops: list[dict[str, Any]], lang: str) -> str:
    lines = [describe(op, lang) for op in ops]
    return lines[0] + "." if len(lines) == 1 else "\n".join(f"• {x}" for x in lines)

"""MOCK_MODE handlers for the generation agents. Deterministic, facts-only, and good enough to demo.

They read the same <context> JSON a real model receives, so swapping in Gemini/Claude changes only wording.
"""

from __future__ import annotations

import re
from typing import Any

from app.providers.mock_llm import mock_handler

VIVID = re.compile(r"\b(still|every|never|always|home|fresh|family|recipe|nobody|only|first|listen|explain|"
                   r"ghar|roz|har|maa|papa|dil)\b", re.I)
CONTEXTLESS = re.compile(r"^(she|he|they|it|that|this|those|these|then|so|and|but|because|wo|woh|ye|yeh)\b", re.I)
# Hindi wording for the differentiator labels the mock extractor produces (a real model writes Hindi directly).
DIFF_HI = {
    "Made fresh every day": "रोज़ ताज़ा", "Family recipes": "घर की रेसिपी", "Eggless options": "बिना अंडे के विकल्प",
    "Home delivery": "होम डिलीवरी", "Strict hygiene": "पूरी साफ़-सफ़ाई", "We listen first": "पहले आपकी बात सुनते हैं",
    "Reach within an hour nearby": "पास में एक घंटे में पहुँचते हैं", "Price told before work": "काम से पहले दाम बताते हैं",
    "Night-time emergencies": "रात में भी इमरजेंसी", "Small batches": "छोटे बैच", "Weekly progress notes": "हर हफ़्ते प्रगति रिपोर्ट",
    "Everything explained first": "पहले सब समझाते हैं", "Never rushed": "कोई जल्दबाज़ी नहीं", "Kulhad chai": "कुल्हड़ चाय",
}
STORY = re.compile(r"\b(started|founded|opened|father|mother|papa|since|years|recipe|shuru|saal)\b", re.I)

GOAL_LINE = {
    "en": {"whatsapp_orders": "Send us your order on WhatsApp.", "calls": "Call us — we're happy to help.",
           "bookings": "Book your visit in a minute.", "walk_ins": "Drop by and say hello.",
           "enquiries_form": "Send us a message to know more."},
    "hi": {"whatsapp_orders": "WhatsApp पर अपना ऑर्डर भेजें।", "calls": "कॉल करें — हम मदद के लिए हैं।",
           "bookings": "एक मिनट में अपना समय बुक करें।", "walk_ins": "आइए, मिलते हैं।",
           "enquiries_form": "ज़्यादा जानने के लिए हमें संदेश भेजें।"},
}
CONTACT_TITLE = {
    "en": {"whatsapp_orders": "Ready to order?", "calls": "Give us a call", "bookings": "Book your visit",
           "walk_ins": "Come and see us", "enquiries_form": "Have a question?"},
    "hi": {"whatsapp_orders": "ऑर्डर करना है?", "calls": "हमें कॉल करें", "bookings": "अपना समय बुक करें",
           "walk_ins": "हमसे मिलने आइए", "enquiries_form": "कोई सवाल है?"},
}


def _quotes(ctx: dict[str, Any], reserved: set[str]) -> list[dict[str, str]]:
    return [q for q in ctx["facts"].get("story.owner_quotes", []) if q["id"] not in reserved]


def _cap(s: str) -> str:
    return s[:1].upper() + s[1:] if s else s


def _diffs(facts: dict[str, Any], lang: str) -> list[str]:
    diffs = facts.get("story.differentiators") or []
    return [DIFF_HI.get(d, d) for d in diffs] if lang == "hi" else list(diffs)


def _hero_quote(quotes: list[dict[str, str]]) -> dict[str, str] | None:
    # a headline must make sense on its own: skip quotes that start mid-story ("She still sends us…")
    fits = [q for q in quotes if 5 <= len(q["text"].split()) <= 14 and not CONTEXTLESS.match(q["text"].strip())]
    if not fits:
        return None
    return sorted(fits, key=lambda q: (-len(VIVID.findall(q["text"])), len(q["text"])))[0]


def _join(items: list[str], lang: str) -> str:
    items = [i.rstrip(".") for i in items if i]
    if len(items) <= 1:
        return "".join(items)
    sep = " और " if lang == "hi" else " and "
    return ", ".join(items[:-1]) + sep + items[-1]


def _hero(ctx: dict[str, Any], reserved: set[str]) -> dict[str, Any]:
    facts, lang = ctx["facts"], ctx["language"]
    biz = facts["business"]
    fields: list[dict[str, Any]] = []
    q = _hero_quote(_quotes(ctx, reserved))
    if q:
        fields.append({"key": "headline", "text": _cap(q["text"]), "provenance": [q["path"]], "uses_owner_quote": q["id"]})
    elif biz.get("identity.tagline"):
        fields.append({"key": "headline", "text": biz["identity.tagline"], "provenance": ["identity.tagline"]})
    else:
        fields.append({"key": "headline", "text": biz["identity.name"], "provenance": ["identity.name"]})
    diffs = _diffs(facts, lang)
    goal_line = GOAL_LINE[lang].get(biz.get("primary_goal") or "", "")
    if diffs:
        lead = " · ".join(diffs[:3]) + ("।" if lang == "hi" else ".")
        prov = ["story.differentiators"]
    else:
        names = [o["name"] for o in facts.get("offerings", []) if o.get("bestseller")][:2] or \
            [o["name"] for o in facts.get("offerings", [])][:2]
        lead = (f"{_join(names, lang)} — " + ("आज ही आज़माएँ।" if lang == "hi" else "try them today.")) if names else ""
        prov = ["offerings"] if names else []
    sub = " ".join(x for x in [lead, goal_line] if x)
    if sub:
        fields.append({"key": "subheadline", "text": sub[:220], "provenance": prov + (["primary_goal"] if goal_line else [])})
    return {"fields": fields, "faq": []}


def _about(ctx: dict[str, Any], reserved: set[str]) -> dict[str, Any]:
    facts, lang = ctx["facts"], ctx["language"]
    biz = facts["business"]
    origin = facts.get("story.origin")
    parts: list[str] = []
    prov: list[str] = []
    used: str | None = None
    if origin:
        parts.append(origin.strip())
        prov.append("story.origin")
    story_quotes = sorted(_quotes(ctx, reserved), key=lambda q: -len(STORY.findall(q["text"])))
    for q in story_quotes:
        if q["text"].lower().rstrip(".") not in " ".join(parts).lower():
            parts.append(_cap(q["text"]).rstrip(".") + ("।" if lang == "hi" else "."))
            prov.append(q["path"])
            used = q["id"]
            break
    if not parts:
        year, city = biz.get("identity.year_started"), biz.get("location.city")
        name = biz["identity.name"]
        if year:
            parts.append(f"{name} {city + ' में ' if city else ''}{year} से।" if lang == "hi"
                         else f"{name} has been part of {city or 'the neighbourhood'} since {year}.")
            prov += ["identity.year_started", "location.city"]
    said = " ".join(parts).lower()
    # only the differentiators the story has not already said in other words
    diffs = [d for d in _diffs(facts, lang) if not any(w in said for w in re.findall(r"\w{5,}", d.lower()))]
    if diffs:
        parts.append(("हमारी ख़ासियत: " if lang == "hi" else "What we care about: ") +
                     ", ".join(d[:1].lower() + d[1:] if lang == "en" else d for d in diffs[:3]) + ("।" if lang == "hi" else "."))
        prov.append("story.differentiators")
    body = " ".join(parts)[:800]
    if not body:
        return {"fields": [], "faq": []}
    field: dict[str, Any] = {"key": "body", "text": body, "provenance": prov}
    if used and next(q for q in _quotes(ctx, set()) if q["id"] == used)["text"].lower().rstrip(".") in body.lower():
        field["uses_owner_quote"] = used
    return {"fields": [field], "faq": []}


def _contact(ctx: dict[str, Any]) -> dict[str, Any]:
    facts, lang = ctx["facts"], ctx["language"]
    goal = facts["business"].get("primary_goal") or "calls"
    title = CONTACT_TITLE[lang].get(goal, CONTACT_TITLE[lang]["calls"])
    body = GOAL_LINE[lang].get(goal, "")
    return {"fields": [{"key": "title", "text": title, "provenance": ["primary_goal"]},
                       {"key": "body", "text": body, "provenance": ["primary_goal"]}], "faq": []}


def _faq(ctx: dict[str, Any]) -> dict[str, Any]:
    facts, lang = ctx["facts"], ctx["language"]
    biz = facts["business"]
    hi = lang == "hi"
    have = {f["q"].strip().lower() for f in facts.get("faq", [])}
    drafts: list[dict[str, Any]] = []

    def add(q: str, a: str, prov: list[str]) -> None:
        if q.lower() not in have and len(drafts) < ctx.get("faq_max", 4):
            drafts.append({"question": q, "answer": a, "provenance": prov})

    if facts.get("hours.weekly"):
        add("आप कब खुले रहते हैं?" if hi else "What are your timings?",
            ("हमारा समय: " if hi else "We're open ") + "; ".join(facts["hours.weekly"]) + ("।" if hi else "."), ["hours.weekly"])
    if biz.get("location.address"):
        extra = f" ({biz['location.landmark_notes']})" if biz.get("location.landmark_notes") else ""
        add("आप कहाँ हैं?" if hi else "Where are you located?", f"{biz['location.address']}{extra}.", ["location.address"])
    if biz.get("location.service_area"):
        add("आप किन इलाक़ों में आते हैं?" if hi else "Which areas do you cover?",
            ", ".join(biz["location.service_area"]) + ("।" if hi else "."), ["location.service_area"])
    goal = biz.get("primary_goal")
    if goal == "whatsapp_orders":
        add("ऑर्डर कैसे करें?" if hi else "How do I order?",
            "WhatsApp पर संदेश भेजें।" if hi else "Send us a message on WhatsApp.", ["primary_goal"])
    elif goal == "bookings":
        add("अपॉइंटमेंट कैसे बुक करें?" if hi else "How do I book?",
            "इस पेज पर 'समय बुक करें' दबाएँ या हमें कॉल करें।" if hi else "Tap 'Book a time' on this page or give us a call.",
            ["primary_goal"])
    diffs = [d.lower() for d in facts.get("story.differentiators") or []]
    if any("eggless" in d for d in diffs):
        add("क्या बिना अंडे के विकल्प हैं?" if hi else "Do you have eggless options?",
            "हाँ, बिना अंडे के विकल्प मिलते हैं।" if hi else "Yes, we have eggless options.", ["story.differentiators"])
    return {"fields": [], "faq": drafts}


TONE = {
    "warmer": {"en": "Come say hello — we'd love to see you.", "hi": "ज़रूर आइए — आपसे मिलकर ख़ुशी होगी।"},
    "formal": {"en": "We look forward to serving you.", "hi": "आपकी सेवा के लिए हम तत्पर हैं।"},
}
SENT = re.compile(r"(?<=[.!?।])\s+")


def _apply_style(section: str, out: dict[str, Any], ctx: dict[str, Any], reserved: set[str]) -> dict[str, Any]:
    style, lang = ctx.get("style"), ctx["language"]
    facts = ctx["facts"]
    biz = facts["business"]
    fields = {f["key"]: f for f in out["fields"]}
    if style == "shorter":
        for f in fields.values():
            f["text"] = SENT.split(f["text"].strip())[0]
        if section == "contact_cta":
            out["fields"] = [f for f in out["fields"] if f["key"] == "title"]
        out["faq"] = out.get("faq", [])[:2]
    elif style == "longer":
        addr = biz.get("location.address")
        extra = (f"हमारा पता: {addr}।" if lang == "hi" else f"Find us at {addr}.") if addr else None
        target = fields.get("body") or fields.get("subheadline")
        if extra and target:
            target["text"] = f"{target['text']} {extra}"
            target["provenance"] = sorted(set(target.get("provenance", []) + ["location.address"]))
    elif style in TONE:
        line = TONE[style][lang]
        target = fields.get("body") or fields.get("subheadline")
        if target:
            for g in (GOAL_LINE[lang].values()):
                target["text"] = target["text"].replace(g, "").strip()
            target["text"] = f"{target['text']} {line}".strip()
    elif style == "my_words":
        quotes = [q for q in _quotes(ctx, reserved) if not CONTEXTLESS.match(q["text"].strip())]
        if section == "hero" and quotes:
            q = next((q for q in sorted(quotes, key=lambda q: -len(q["text"])) if len(q["text"].split()) <= 20), None)
            if q:
                out["fields"] = [{"key": "headline", "text": _cap(q["text"]), "provenance": [q["path"]], "uses_owner_quote": q["id"]}]
                rest = [x for x in quotes if x["id"] != q["id"] and len(x["text"]) <= 200]
                if rest:
                    out["fields"].append({"key": "subheadline", "text": _cap(rest[0]["text"]), "provenance": [rest[0]["path"]],
                                          "uses_owner_quote": rest[0]["id"]})
        elif section == "about_story" and quotes:
            body = " ".join(_cap(q["text"]).rstrip(".") + ("।" if lang == "hi" else ".") for q in quotes[:3])
            origin = facts.get("story.origin")
            if origin and origin.lower().rstrip(".") not in body.lower():
                body = f"{origin.strip()} {body}"
            out["fields"] = [{"key": "body", "text": body[:800], "provenance": [q["path"] for q in quotes[:3]] + ["story.origin"],
                              "uses_owner_quote": quotes[0]["id"]}]
    # a field only claims a quote it still contains
    by_id = {q["id"]: q["text"] for q in _quotes(ctx, set())}
    for f in out["fields"]:
        qid = f.get("uses_owner_quote")
        if qid and by_id.get(qid, "").lower().rstrip(".") not in f["text"].lower():
            f["uses_owner_quote"] = None
    return out


@mock_handler("copywriter")
def copywriter(ctx: dict[str, Any], meta: dict[str, Any]) -> dict[str, Any]:
    reserved = set(ctx.get("reserved_quote_ids") or [])
    section = ctx["section"]
    if section == "hero":
        out = _hero(ctx, reserved)
    elif section == "about_story":
        out = _about(ctx, reserved)
    elif section == "contact_cta":
        out = _contact(ctx)
    elif section == "faq":
        out = _faq(ctx)
    else:
        out = {"fields": [], "faq": []}
    return _apply_style(section, out, ctx, reserved) if ctx.get("style") else out


@mock_handler("site_planner")
def site_planner(ctx: dict[str, Any], meta: dict[str, Any]) -> dict[str, Any]:
    # The default plan already follows the blueprint's order for this goal; a real model may reorder/reword.
    return ctx["default_plan"]


CLAIMS = re.compile(r"\b(best|famous|renowned|award[- ]?winning|no\.?\s?1|number one|finest|world[- ]class|"
                    r"cheapest|guaranteed?|most trusted|legendary|unbeatable|top[- ]rated|leading)\b", re.I)


@mock_handler("claim_checker")
def claim_checker(ctx: dict[str, Any], meta: dict[str, Any]) -> dict[str, Any]:
    facts_text = str(ctx.get("facts", {})).lower()
    flags = []
    for f in ctx.get("fields", []):
        for m in CLAIMS.finditer(f["text"]):
            if m.group(0).lower() not in facts_text:
                flags.append({"key": f["key"], "claim": m.group(0), "reason": "not supported by the business facts"})
    return {"flags": flags}


@mock_handler("seo_writer")
def seo_writer(ctx: dict[str, Any], meta: dict[str, Any]) -> dict[str, Any]:
    facts, lang = ctx["facts"], ctx["language"]
    biz = facts["business"]
    name, label, city = biz["identity.name"], ctx.get("kind") or biz["identity.category"], biz.get("location.city")
    title = ctx.get("suggested_title") or name
    bits = [biz.get("identity.tagline")] + (facts.get("story.differentiators") or [])[:2]
    offer = ", ".join(o["name"] for o in facts.get("offerings", [])[:3])
    desc = ". ".join(b.rstrip(".") for b in bits if b)
    if offer:
        desc = f"{desc}. {offer}" if desc else offer
    where = biz.get("location.address") or city
    if where:
        desc += f". {where}" if lang == "en" else f"। {where}"
    if len(desc) < 50:
        desc = f"{name}, {label}" + (f", {city}" if city else "") + ". " + desc
    return {"title": title[:70], "description": desc.strip(". ")[:168] + "."}

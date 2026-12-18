"""Deterministic MOCK_MODE behaviour for every ADK agent. Each handler receives the prompt's <context> JSON."""

from __future__ import annotations

import re
from typing import Any

from app.providers.mock_llm import mock_handler


@mock_handler("connection_test")
def connection_test(ctx: dict[str, Any], meta: dict[str, Any]) -> dict[str, Any]:
    name, city = ctx.get("name", "Your business"), ctx.get("city", "")
    return {"title": f"{name} in {city}".strip()[:60], "description": f"Visit {name} in {city}."[:150]}


@mock_handler("website_extractor")
def website_extractor(ctx: dict[str, Any], meta: dict[str, Any]) -> dict[str, Any]:
    text = ctx.get("text", "")
    offerings: list[str] = []
    m = re.search(r"(?:services|menu|we offer|our treatments)\s*[:\-]\s*([^.]{3,500})", text, re.I)
    if m:
        offerings = [x.strip() for x in re.split(r",|•|\||;", m.group(1)) if 2 < len(x.strip()) < 60][:20]
    origin = next((s.strip() + "." for s in re.split(r"(?<=[.!?])\s+", text)
                   if re.search(r"\b(started|founded|since|established)\b", s, re.I)), None)
    year = re.search(r"\b(19[5-9]\d|20[0-2]\d)\b", origin or "")
    return {
        "quotable_lines": [], "audience_reasons": [], "differentiators": [],
        "origin": origin.rstrip(".") + "." if origin else None,
        "year_started": int(year.group(1)) if year else None,
        "offerings_mentioned": offerings,
    }


# ---------------- interview ----------------

VIVID = re.compile(
    r"\b(\d+|every|never|always|still|nothing|nobody|only|home|family|fresh|midnight|night|crying|scared|"
    r"recipe|wedding|birthday|regulars?|ghar|roz|har|papa|mother|father|nani|hour)\b", re.I)
DIFF_RULES: list[tuple[str, str]] = [
    (r"\bfresh\b|nothing from yesterday|pehle se bana ke nahi", "Made fresh every day"),
    (r"recipe", "Family recipes"),
    (r"eggless", "Eggless options"),
    (r"deliver", "Home delivery"),
    (r"hygien|sterili[sz]ed", "Strict hygiene"),
    (r"listen", "We listen first"),
    (r"within one hour|reach within", "Reach within an hour nearby"),
    (r"price before|tell the price|no surprises", "Price told before work"),
    (r"at night|bursts", "Night-time emergencies"),
    (r"batches of only|small batch", "Small batches"),
    (r"progress note", "Weekly progress notes"),
    (r"explain", "Everything explained first"),
    (r"never rush|nobody is rushed|not rushed", "Never rushed"),
    (r"kulhad", "Kulhad chai"),
]
REASON_RE = re.compile(r"\b(come[s]? (?:back )?(?:for|because)|because|tell us|log kehte|pasand|loved|love)\b", re.I)
ORIGIN_RE = re.compile(r"\b(started|opened|founded|shuru|since)\b", re.I)


def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?।])\s+", " ".join(text.split()))
    return [p for p in parts if p]


def _clauses(sentence: str) -> list[str]:
    """Split long sentences at commas so quotes stay <= 20 words while remaining exact substrings."""
    if len(sentence.split()) <= 20:
        return [sentence]
    return [c.strip() for c in sentence.split(",") if c.strip()]


@mock_handler("extractor")
def extractor(ctx: dict[str, Any], meta: dict[str, Any]) -> dict[str, Any]:
    text = ctx.get("transcript", "")
    sents = _sentences(text)
    candidates = []
    for s in sents:
        for c in _clauses(s):
            words = len(c.split())
            if 4 <= words <= 20:
                score = len(VIVID.findall(c)) * 2 + (1 if 6 <= words <= 16 else 0)
                candidates.append((score, c))
    candidates.sort(key=lambda x: -x[0])
    quotes = [c for score, c in candidates if score > 0][:3] or [c for _, c in candidates[:1]]
    diffs = []
    for pattern, label in DIFF_RULES:
        if re.search(pattern, text, re.I) and label not in diffs:
            diffs.append(label)
    reasons = [s.rstrip(".") for s in sents if REASON_RE.search(s) and len(s.split()) <= 25][:2]
    origin = next((s for s in sents if ORIGIN_RE.search(s)), None)
    year = re.search(r"\b(19[5-9]\d|20[0-2]\d)\b", text)
    return {
        "quotable_lines": quotes,
        "differentiators": diffs[:4],
        "audience_reasons": reasons,
        "origin": origin,
        "year_started": int(year.group(1)) if year else None,
        "offerings_mentioned": [],
    }


CATEGORY_NOUN = {"bakery_cafe": "bakery", "salon_spa": "salon", "home_services": "repair service",
                 "clinic": "clinic", "tutor_coaching": "tuition classes", "other": "shop"}
CATEGORY_NOUN_HI = {"bakery_cafe": "बेकरी", "salon_spa": "सैलून", "home_services": "रिपेयर सर्विस",
                    "clinic": "क्लिनिक", "tutor_coaching": "ट्यूशन क्लासेस", "other": "दुकान"}


def _tagline(style: str, ctx: dict[str, Any]) -> str:
    hi = ctx.get("language") == "hi"
    city = ctx.get("city") or ""
    area = ctx.get("area") or city
    cat = ctx.get("category") or "other"
    noun = (CATEGORY_NOUN_HI if hi else CATEGORY_NOUN).get(cat, "shop")
    diffs = ctx.get("differentiators") or []
    if hi:
        return {
            "warm": f"{area} की अपनी {noun}" if area else f"आपकी अपनी {noun}",
            "crisp": " · ".join(diffs[:2]) if diffs else f"{city} में {noun}",
            "playful": f"{area} का पसंदीदा अड्डा" if area else "आपका पसंदीदा अड्डा",
            "premium": f"{city} में सोच-समझकर बनाई {noun}",
        }[style]
    year = ctx.get("year_started")
    return {
        "warm": f"Your neighbourhood {noun} in {area}" if area else f"Your neighbourhood {noun}",
        "crisp": ". ".join(diffs[:2]) + "." if diffs else f"{noun.capitalize()} in {city}.",
        "playful": f"{area}'s favourite little {noun}" if area else f"Your favourite little {noun}",
        "premium": f"A considered {noun} in {city}" + (f", since {year}" if year else ""),
    }[style]


@mock_handler("tagline_writer")
def tagline_writer(ctx: dict[str, Any], meta: dict[str, Any]) -> dict[str, Any]:
    a_style, b_style = ctx.get("styles", ["warm", "crisp"])
    a, b = _tagline(a_style, ctx), _tagline(b_style, ctx)
    if a.lower() == b.lower():
        b = _tagline("premium" if b_style != "premium" else "warm", ctx)
    return {"a": {"text": a, "style": a_style}, "b": {"text": b, "style": b_style}}


# generation agents (site planner, copywriter, claim checker, SEO) and the UpdateInterpreter
from app.ops import mock as _ops_mock  # noqa: E402,F401
from app.sitegen import mock as _sitegen_mock  # noqa: E402,F401

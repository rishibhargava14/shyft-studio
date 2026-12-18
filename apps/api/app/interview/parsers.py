"""Answer parsers (§5.4): map each answer onto profile fields. Each returns summary points for confirm cards."""

from __future__ import annotations

import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session

from app.agents.interview_agents import extract_story
from app.agents.runtime import AgentContext
from app.blueprints.loader import blueprint_for
from app.credentials import resolve
from app.discovery.enrichers import PhotoExtractionEnricher
from app.discovery.service import CATEGORY_LABELS, apply_proposals
from app.models import Asset, Business, InterviewSession
from app.profile import paths
from app.providers.storage import get_storage
from app.providers.transcription import transcription_provider
from app.schemas.interview import AnswerIn, QuestionDef
from app.schemas.profile import (
    BusinessProfile,
    FaqItem,
    Offering,
    PhotoRef,
    Quote,
    Reason,
    VoiceSliders,
    WeeklySchedule,
)


class AnswerError(ValueError):
    """The answer can't be used; the message is shown to the owner."""


@dataclass
class ParseCtx:
    db: Session
    business: Business
    session: InterviewSession
    state: dict[str, Any]
    agent: AgentContext
    lang: str
    turn_id: str


Point = dict[str, str]
Parser = Callable[[QuestionDef, AnswerIn, BusinessProfile, ParseCtx], Awaitable[list[Point]]]
PARSERS: dict[str, Parser] = {}


def parser(name: str):
    def deco(fn: Parser) -> Parser:
        PARSERS[name] = fn
        return fn

    return deco


def _ev(pc: ParseCtx) -> str:
    return f"turn:{pc.turn_id}"


def _label(q: QuestionDef, value: str, lang: str) -> str:
    opt = next((o for o in q.options if o.value == value), None)
    return opt.label.get(lang) if opt else value


def _clean_text(v: Any, limit: int = 300) -> str:
    text = re.sub(r"<[^>]+>", "", str(v or "")).strip()
    if not text:
        raise AnswerError("Please type an answer, or tap Skip.")
    return text[:limit]


async def transcribe_asset(pc: ParseCtx, asset_id: str, question_id: str) -> tuple[str, Asset]:
    asset = pc.db.get(Asset, asset_id)
    if asset is None or asset.business_id != pc.business.id or asset.kind != "audio":
        raise AnswerError("We couldn't find that voice note. Please record it again.")
    if not asset.transcript:
        raw = get_storage().get(asset.storage_key)
        stt = transcription_provider(resolve(pc.db, pc.business.owner_id, "stt"))
        tr = await stt.transcribe(raw, asset.original_name or "voice.webm", asset.content_type,
                                  business_name=pc.business.name, category=pc.business.category, question_id=question_id)
        asset.transcript = tr.text
        asset.extraction = {"language": tr.language}
    return asset.transcript or "", asset


async def _text_or_voice(q: QuestionDef, ans: AnswerIn, pc: ParseCtx) -> tuple[str, str, str]:
    """Returns (text, source, source_id)."""
    if ans.asset_id:
        text, asset = await transcribe_asset(pc, ans.asset_id, q.id)
        if not text.strip():
            raise AnswerError("We couldn't hear that clearly. Please try again or type it.")
        return text, "voice_note", asset.id
    return _clean_text(ans.value, 2000), "answer", pc.turn_id


@parser("set_value")
async def set_value(q, ans, profile, pc):
    allowed = {o.value for o in q.options}
    if ans.value not in allowed:
        raise AnswerError("Please pick one of the options.")
    paths.set_field(profile, q.targets[0], ans.value, "answer", 1.0, _ev(pc), True)
    if q.targets[0] == "identity.category":
        return [{"text": f"You run a {CATEGORY_LABELS.get(ans.value, ans.value).lower()}", "question_id": q.id}]
    return [{"text": f"Most customers reach you this way: {_label(q, ans.value, 'en')}", "question_id": q.id}]


def normalize_phone_display(raw: str) -> str:
    digits = re.sub(r"\D", "", raw)
    if len(digits) == 10:
        digits = "91" + digits
    if len(digits) < 10 or len(digits) > 13:
        raise AnswerError("That number doesn't look right. Please check it.")
    if digits.startswith("91") and len(digits) == 12:
        return f"+91 {digits[2:7]} {digits[7:]}"
    return "+" + digits


@parser("phone")
async def phone(q, ans, profile, pc):
    value = normalize_phone_display(str(ans.value or ""))
    paths.set_field(profile, "contact.phone", value, "answer", 1.0, _ev(pc), True)
    return [{"text": f"Customers can call {value}", "question_id": q.id}]


@parser("whatsapp_same")
async def whatsapp_same(q, ans, profile, pc):
    if ans.value == "same":
        paths.set_field(profile, "contact.whatsapp", profile.contact.phone.value, "answer", 1.0, _ev(pc), True)
        return [{"text": "Your WhatsApp is the same number", "question_id": q.id}]
    if ans.value == "none":
        paths.set_field(profile, "contact.whatsapp", None, "answer", 1.0, _ev(pc), True)
        return [{"text": "No WhatsApp button on your site", "question_id": q.id}]
    value = normalize_phone_display(str(ans.value))
    paths.set_field(profile, "contact.whatsapp", value, "answer", 1.0, _ev(pc), True)
    return [{"text": f"WhatsApp: {value}", "question_id": q.id}]


@parser("text")
async def text(q, ans, profile, pc):
    value, source, sid = await _text_or_voice(q, ans, pc)
    paths.set_field(profile, q.targets[0], value[:300], source, 1.0, f"{source}:{sid}", True)
    return [{"text": value[:80], "question_id": q.id}]


@parser("year")
async def year(q, ans, profile, pc):
    m = re.search(r"\b(1[89]\d\d|20\d\d)\b", str(ans.value or ""))
    if not m or not 1850 <= int(m.group(1)) <= datetime.now(UTC).year:
        raise AnswerError("Please enter a year like 2015.")
    paths.set_field(profile, "identity.year_started", int(m.group(1)), "answer", 1.0, _ev(pc), True)
    return [{"text": f"You started in {m.group(1)}", "question_id": q.id}]


@parser("list_strings")
async def list_strings(q, ans, profile, pc):
    if not isinstance(ans.value, list):
        raise AnswerError("Please add at least one item, or tap Skip.")
    items, seen = [], set()
    for v in ans.value:
        s = _clean_text(v, 80)
        if s.lower() not in seen:
            items.append(s)
            seen.add(s.lower())
    if not items:
        raise AnswerError("Please add at least one item, or tap Skip.")
    paths.set_field(profile, q.targets[0], items, "answer", 1.0, _ev(pc), True)
    return [{"text": ", ".join(items[:5]), "question_id": q.id}]


@parser("hours")
async def hours(q, ans, profile, pc):
    try:
        weekly = WeeklySchedule.model_validate(ans.value or {})
    except ValueError:
        raise AnswerError("Please set your opening hours.")
    for day in weekly.model_dump().values():
        for r in day:
            if not re.fullmatch(r"\d\d:\d\d", r["open"]) or not re.fullmatch(r"\d\d:\d\d", r["close"]):
                raise AnswerError("Please check the times.")
    paths.set_field(profile, "hours.weekly", weekly.model_dump(), "answer", 1.0, _ev(pc), True)
    open_days = sum(1 for d in weekly.model_dump().values() if d)
    return [{"text": f"Open {open_days} days a week", "question_id": q.id}]


@parser("offerings")
async def offerings(q, ans, profile, pc):
    if not isinstance(ans.value, list) or not ans.value:
        raise AnswerError("Add at least one item, or tap Skip.")
    existing = {o.id: o for o in (profile.offerings.value or [])}
    now = datetime.now(UTC).isoformat()
    items = []
    for raw in ans.value[:60]:
        if not isinstance(raw, dict) or not str(raw.get("name", "")).strip():
            continue
        base = existing.get(raw.get("id")) if raw.get("id") else None
        data = {**(base.model_dump(mode="json") if base else {}), **raw, "name": _clean_text(raw["name"], 120)}
        data.setdefault("source", "answer")
        o = Offering.model_validate(data)
        if o.price.type != "on_request":
            o.price_confirmed_at = datetime.fromisoformat(now)
        items.append(o.model_dump(mode="json"))
    if not items:
        raise AnswerError("Add at least one item, or tap Skip.")
    paths.set_field(profile, "offerings", items, "answer", 1.0, _ev(pc), True)
    priced = sum(1 for i in items if i["price"]["type"] != "on_request")
    return [{"text": f"{len(items)} items on your list, {priced} with prices", "question_id": q.id}]


@parser("bestsellers")
async def bestsellers(q, ans, profile, pc):
    ids = set(ans.value or [])
    items = [o.model_copy(update={"is_bestseller": o.id in ids}) for o in (profile.offerings.value or [])]
    f = profile.offerings
    paths.set_field(profile, "offerings", [i.model_dump(mode="json") for i in items], f.source, f.confidence, f.evidence,
                    f.confirmed_by_owner)
    pc.state["signals"]["bestsellers"] = sorted(ids)
    names = [o.name for o in items if o.is_bestseller]
    return [{"text": "Bestsellers: " + ", ".join(names[:3]), "question_id": q.id}] if names else []


@parser("voice_story")
async def voice_story(q, ans, profile, pc):
    transcript, source, source_id = await _text_or_voice(q, ans, pc)
    ext = await extract_story(transcript, q.copy_["title"].en, pc.business.name, pc.business.category, pc.agent)
    points: list[Point] = []
    if ext.quotable_lines:
        quotes = [Quote(text=t, source_kind="voice_note" if source == "voice_note" else "answer", source_id=source_id)
                  .model_dump() for t in ext.quotable_lines]
        paths.append_items(profile, "story.owner_quotes", quotes, source, 1.0, f"{source}:{source_id}")
        points.append({"text": f"In your words: “{ext.quotable_lines[0]}”", "question_id": q.id})
    if ext.differentiators:
        paths.append_items(profile, "story.differentiators", ext.differentiators, source, 0.9, f"{source}:{source_id}")
        points.append({"text": "Known for: " + ", ".join(ext.differentiators[:3]).lower(), "question_id": q.id})
    if ext.audience_reasons:
        reasons = [Reason(text=r, source=source, evidence=f"{source}:{source_id}").model_dump() for r in ext.audience_reasons]
        paths.append_items(profile, "audience.reasons", reasons, source, 0.9, f"{source}:{source_id}")
    if ext.origin and (q.id == "story_origin" or not profile.story.origin.value):
        paths.set_field(profile, "story.origin", ext.origin, source, 0.9, f"{source}:{source_id}")
    if ext.year_started and not profile.identity.year_started.confirmed_by_owner:
        paths.set_field(profile, "identity.year_started", ext.year_started, source, 0.9, f"{source}:{source_id}")
        points.append({"text": f"You started in {ext.year_started}", "question_id": q.id})
    pc.state.setdefault("transcripts", {})[q.id] = transcript[:3000]
    return points


def _blueprint_options(pc: ParseCtx, key: str) -> dict[str, dict[str, str]]:
    bp = blueprint_for(pc.business.category)
    return {o["value"]: o for o in getattr(bp, key)}


@parser("differentiators")
async def differentiators(q, ans, profile, pc):
    opts = _blueprint_options(pc, "differentiator_options")
    labels = [opts[v]["en"] for v in (ans.value or []) if v in opts]
    if not labels:
        raise AnswerError("Pick at least one, or tap Skip.")
    paths.append_items(profile, "story.differentiators", labels, "answer", 1.0, _ev(pc))
    return [{"text": "Known for: " + ", ".join(labels[:3]).lower(), "question_id": q.id}]


@parser("audience")
async def audience(q, ans, profile, pc):
    opts = _blueprint_options(pc, "audience_options")
    labels = [opts[v]["en"] for v in (ans.value or []) if v in opts]
    if not labels:
        raise AnswerError("Pick at least one, or tap Skip.")
    paths.set_field(profile, "audience.description", ", ".join(labels), "answer", 1.0, _ev(pc), True)
    return [{"text": "Your customers: " + ", ".join(labels).lower(), "question_id": q.id}]


STYLE_NUDGES = {
    "warm": {"warm_formal": 0.2},
    "crisp": {"traditional_modern": 0.75, "playful_serious": 0.6},
    "playful": {"playful_serious": 0.15, "warm_formal": 0.3},
    "premium": {"budget_premium": 0.85, "warm_formal": 0.7},
}


def nudge_sliders(profile: BusinessProfile, pc: ParseCtx, targets: dict[str, float], weight: float = 1.0) -> None:
    """Bayesian-ish running mean: each observation moves the slider by 1/(n+2) toward the target."""
    cur = (profile.voice.sliders.value or VoiceSliders()).model_dump()
    counts = pc.state.setdefault("slider_counts", {})
    for key, target in targets.items():
        n = counts.get(key, 0)
        lr = weight / (n + 2)
        cur[key] = round(cur[key] + lr * (target - cur[key]), 3)
        counts[key] = n + 1
    conf = min(1.0, 0.3 + 0.2 * sum(counts.values()))
    paths.set_field(profile, "voice.sliders", cur, "answer", conf, _ev(pc))


def _tot_choice(ans: AnswerIn) -> str:
    if ans.value not in ("a", "b", "neither", "both"):
        raise AnswerError("Pick one, or choose Neither / Both are fine.")
    return ans.value


@parser("tagline_tot")
async def tagline_tot(q, ans, profile, pc):
    pending = pc.state.get("current", {}).get("pending") or {}
    choice = _tot_choice(ans)
    a, b = pending.get("a"), pending.get("b")
    if not a or not b:
        raise AnswerError("Please pick again.")
    paths.append_items(profile, "identity.tagline_candidates", [a["text"], b["text"]], "inferred", 0.5)
    pc.state["signals"]["tagline"] = choice
    if choice in ("a", "b", "both"):
        pick = a if choice in ("a", "both") else b
        paths.set_field(profile, "identity.tagline", pick["text"], "answer", 1.0, f"{_ev(pc)}:picked", True)
        paths.set_field(profile, "voice.tagline_style", pick["style"], "answer", 1.0, _ev(pc), True)
        nudge_sliders(profile, pc, STYLE_NUDGES.get(pick["style"], {}), 0.5 if choice == "both" else 1.0)
        return [{"text": f"Your tagline: “{pick['text']}”", "question_id": q.id}]
    paths.set_field(profile, "voice.tagline_style", "neither", "answer", 0.6, _ev(pc))
    return []


@parser("theme_tot")
async def theme_tot(q, ans, profile, pc):
    pending = pc.state.get("current", {}).get("pending") or {}
    choice = _tot_choice(ans)
    fa, fb = pending.get("a", {}).get("family"), pending.get("b", {}).get("family")
    if not fa or not fb:
        raise AnswerError("Please pick again.")
    counts = pc.state.setdefault("theme_counts", {})
    for f in (fa, fb):
        counts.setdefault(f, {"shown": 0, "wins": 0})["shown"] += 1
    winners = {"a": [fa], "b": [fb], "both": [fa, fb], "neither": []}[choice]
    for f in winners:
        counts[f]["wins"] += 1 if choice != "both" else 0.5
    pref = {f: round((c["wins"] + 1) / (c["shown"] + 2), 3) for f, c in counts.items()}
    rounds = sum(1 for k in pc.state["signals"] if k.startswith("look_")) + 1
    paths.set_field(profile, "visual.theme_family_pref", pref, "answer", min(1.0, 0.5 * rounds), _ev(pc))
    key = "look_1" if "look_1" not in pc.state["signals"] else "look_2"
    pc.state["signals"][key] = winners[0] if winners else "neither"
    from app.design.themes import FAMILY_DEFS

    if winners:
        return [{"text": f"You like the {FAMILY_DEFS[winners[0]].label.lower()} look", "question_id": q.id}]
    return []


@parser("slider")
async def slider(q, ans, profile, pc):
    try:
        v = float(ans.value)
    except (TypeError, ValueError):
        raise AnswerError("Move the slider, or tap Skip.")
    v = max(0.0, min(1.0, v))
    key = q.options[0].value
    cur = (profile.voice.sliders.value or VoiceSliders()).model_dump()
    cur[key] = round(v, 3)
    pc.state.setdefault("slider_counts", {})[key] = pc.state.get("slider_counts", {}).get(key, 0) + 2
    paths.set_field(profile, "voice.sliders", cur, "answer", 1.0, _ev(pc), True)
    pc.state["signals"][q.targets[0].split(":", 1)[1]] = v
    left, right = q.copy_["left"].en, q.copy_["right"].en
    word = left if v < 0.4 else right if v > 0.6 else f"between {left.lower()} and {right.lower()}"
    return [{"text": f"Your style: {word.lower()}", "question_id": q.id}]


@parser("photo")
async def photo(q, ans, profile, pc):
    asset = pc.db.get(Asset, ans.asset_id) if ans.asset_id else None
    if asset is None or asset.business_id != pc.business.id or asset.kind != "image":
        raise AnswerError("Please add a photo, or tap Skip.")
    tag = q.copy_["tag"].en
    raw = get_storage().get(asset.storage_key)
    _, proposals = await PhotoExtractionEnricher().run_on_asset(
        pc.db, pc.business, asset, raw, pc.agent, profile.identity.name.value, pc.business.category
    )
    apply_proposals(profile, [p for p in proposals if p.path != "visual.photos"])
    if tag not in asset.tags:
        asset.tags = sorted(set(asset.tags) | {tag})
    ref = PhotoRef(asset_id=asset.id, tags=sorted({tag} | {t for t in asset.tags if t in ("product", "storefront",
                                                                                          "interior", "team")}),
                   caption=(asset.extraction or {}).get("caption"))
    paths.append_items(profile, "visual.photos", [ref.model_dump()], "answer", 1.0, _ev(pc))
    pc.state["signals"][q.targets[0].split(":", 1)[1]] = asset.id
    return [{"text": f"Your {tag} photo is in", "question_id": q.id}]


@parser("languages")
async def languages(q, ans, profile, pc):
    if ans.value not in ("en", "hi"):
        raise AnswerError("Please pick a language.")
    paths.set_field(profile, "site_preferences.languages", [ans.value], "answer", 1.0, _ev(pc), True)
    return [{"text": "Website in " + ("English" if ans.value == "en" else "Hindi"), "question_id": q.id}]


@parser("delivery")
async def delivery(q, ans, profile, pc):
    if ans.value not in ("yes", "no"):
        raise AnswerError("Please pick one.")
    pc.state["signals"]["delivery"] = ans.value
    if ans.value == "yes":
        paths.append_items(profile, "story.differentiators", ["Home delivery"], "answer", 1.0, _ev(pc))
        faq = FaqItem(question="Do you deliver?", answer="Yes, we deliver.", source="answer")
    else:
        faq = FaqItem(question="Do you deliver?", answer="No, we don't deliver at the moment.", source="answer")
    paths.append_items(profile, "faq", [faq.model_dump()], "answer", 1.0, _ev(pc))
    return [{"text": "You deliver" if ans.value == "yes" else "No delivery", "question_id": q.id}]

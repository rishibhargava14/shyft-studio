"""Interview sessions: current question, answering, confirm cards, resume."""

from __future__ import annotations

import copy
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.agents.interview_agents import write_taglines
from app.agents.runtime import AgentContext
from app.blueprints.loader import blueprint_for
from app.design.engine import family_ranking, slider_traits
from app.design.palette import build_palette
from app.design.themes import FAMILY_DEFS, FONT_PAIRS
from app.interview import engine
from app.interview.parsers import PARSERS, AnswerError, ParseCtx
from app.models import Asset, Business, InterviewSession, InterviewTurn
from app.profile.service import load_profile, save_profile
from app.schemas.interview import AnswerIn, OptionOut, QuestionDef, QuestionOut
from app.schemas.profile import BusinessProfile, VoiceSliders
from app.services.assets import asset_url

CONFIRM_EVERY = 3
TOT_EXTRA = [("neither", {"en": "Neither", "hi": "दोनों नहीं"}), ("both", {"en": "Both are fine", "hi": "दोनों ठीक हैं"})]


def get_or_create_session(db: Session, business: Business, language: str | None = None) -> InterviewSession:
    s = db.scalar(select(InterviewSession).where(InterviewSession.business_id == business.id)
                  .order_by(InterviewSession.created_at.desc()).limit(1))
    if s is None:
        s = InterviewSession(business_id=business.id, language=language or "en",
                             state={"signals": {}, "forced_next": [], "points": []})
        db.add(s)
        db.flush()
    elif language and s.language != language:
        s.language = language
    return s


def history(db: Session, session: InterviewSession) -> list[engine.Turn]:
    rows = db.scalars(select(InterviewTurn).where(InterviewTurn.session_id == session.id)
                      .order_by(InterviewTurn.created_at, InterviewTurn.id)).all()
    return [engine.Turn(r.question_id, r.status) for r in rows]


def _state(session: InterviewSession) -> dict[str, Any]:
    st = copy.deepcopy(session.state or {})
    st.setdefault("signals", {})
    st.setdefault("forced_next", [])
    st.setdefault("points", [])
    return st


def _save_state(session: InterviewSession, st: dict[str, Any]) -> None:
    session.state = st
    flag_modified(session, "state")


# ---------------- this-or-that options ----------------


def _hero_photo(db: Session, profile: BusinessProfile) -> str | None:
    photos = profile.visual.photos.value or []
    ordered = sorted(photos, key=lambda p: 0 if "storefront" in p.tags else 1 if "product" in p.tags else 2)
    for p in ordered:
        a = db.get(Asset, p.asset_id)
        if a:
            return asset_url(a, 800)
    return None


def theme_preview(db: Session, profile: BusinessProfile, family: str, tagline: str | None) -> dict[str, Any]:
    fam = FAMILY_DEFS[family]
    palette, _ = build_palette(family, profile.visual.brand_colors.value)
    fonts = next(fp for fp in FONT_PAIRS if fp.key == fam.default_fonts)
    return {
        "family": family, "label": fam.label, "palette": palette, "radius": fam.radius,
        "fonts": {"heading": fonts.heading, "body": fonts.body, "google": fonts.google},
        "headline": profile.identity.name.value or "Your business",
        "sub": tagline or profile.identity.tagline.value or blueprint_for(str(profile.identity.category.value or "other"))
        .label["en"],
        "photo": _hero_photo(db, profile), "variant": fam.hero_variant,
    }


async def _build_pending(db: Session, q: QuestionDef, profile: BusinessProfile, st: dict[str, Any],
                         ctx: AgentContext, lang: str) -> dict[str, Any]:
    category = str(profile.identity.category.value or "other")
    if q.parser == "tagline_tot":
        traits = slider_traits(profile)
        styles = ("warm", "crisp") if traits[2] < 0.6 else ("crisp", "premium")
        site_lang = (profile.site_preferences.languages.value or [lang])[0]
        facts = {
            "name": profile.identity.name.value, "category": category, "city": profile.location.city.value,
            "area": _area(profile), "differentiators": (profile.story.differentiators.value or [])[:4],
            "owner_quotes": [x.text for x in (profile.story.owner_quotes.value or [])][:3],
            "year_started": profile.identity.year_started.value,
        }
        pair = await write_taglines(facts, styles, site_lang, ctx)
        return {"a": pair.a.model_dump(), "b": pair.b.model_dump()}
    # theme_tot: compare the two best-ranked families not yet compared together
    ranking = [f for _, f in family_ranking(profile, category)]
    seen = st.get("theme_counts", {})
    if not seen:
        a, b = ranking[0], next(f for f in ranking[1:] if FAMILY_DEFS[f].traits[2] != FAMILY_DEFS[ranking[0]].traits[2])
    else:
        a = ranking[0]
        b = next((f for f in ranking if f != a and f not in seen), ranking[1])
    tagline = profile.identity.tagline.value
    return {"a": theme_preview(db, profile, a, tagline), "b": theme_preview(db, profile, b, tagline)}


def _area(profile: BusinessProfile) -> str | None:
    addr = profile.location.address.value or ""
    parts = [p.strip() for p in addr.split(",") if p.strip() and not any(ch.isdigit() for ch in p)]
    return parts[-2] if len(parts) >= 2 else (profile.location.city.value or None)


# ---------------- question rendering ----------------


def _progress_text(n: int, lang: str) -> str:
    if lang == "hi":
        return "बस आख़िरी सवाल" if n <= 1 else f"लगभग {n} छोटे सवाल बाकी"
    return "Just one more question" if n <= 1 else f"About {n} quick questions left"


def _options(q: QuestionDef, profile: BusinessProfile, business: Business, lang: str, pending: dict | None) -> list[OptionOut]:
    if q.parser in ("differentiators", "audience"):
        key = "differentiator_options" if q.parser == "differentiators" else "audience_options"
        return [OptionOut(value=o["value"], label=o.get(lang) or o["en"])
                for o in getattr(blueprint_for(business.category), key)]
    if q.parser == "bestsellers":
        return [OptionOut(value=o.id, label=o.name) for o in (profile.offerings.value or [])[:20]]
    if q.format == "this_or_that" and pending:
        opts = [OptionOut(value=k, label=pending[k].get("text") or pending[k].get("label"), preview=pending[k])
                for k in ("a", "b")]
        return opts + [OptionOut(value=v, label=lbl[lang]) for v, lbl in TOT_EXTRA]
    if q.format == "slider":
        return []
    return [OptionOut(value=o.value, label=o.label.get(lang)) for o in q.options]


def _prefill(q: QuestionDef, profile: BusinessProfile) -> Any:
    from app.profile import paths

    t = q.targets[0]
    if t.startswith("session:"):
        return None
    if q.format == "slider":
        return None
    v = paths.get_field(profile, t).model_dump(mode="json")["value"]
    return v


def _confirm_question(session: InterviewSession, st: dict[str, Any], hist, remaining: int) -> QuestionOut:
    lang = session.language
    pts = st["points"][-4:]
    return QuestionOut(
        session_id=session.id, question_id="confirm", format="confirm_card",
        title="So far, we've got this. Right?" if lang == "en" else "अब तक हमने यह समझा। सही है?",
        options=[OptionOut(value="yes", label="Yes, that's right" if lang == "en" else "हाँ, सही है")],
        summary_points=[p["text"] for p in pts], progress_text=_progress_text(remaining, lang),
        questions_asked=engine.questions_asked(hist), remaining_estimate=remaining, can_skip=False, language=lang,
    )


async def current_question(db: Session, business: Business, session: InterviewSession, ctx: AgentContext) -> QuestionOut:
    profile = load_profile(db, business)
    st = _state(session)
    hist = history(db, session)
    state = engine.InterviewState.from_dict(st)
    lang = session.language
    remaining = engine.remaining_estimate(profile, hist, state)

    cur = st.get("current")
    if cur and cur.get("question_id") == "confirm":
        return _confirm_question(session, st, hist, max(1, remaining))
    q = engine.question_bank().get(cur["question_id"]) if cur else None
    if q is None:
        if len(st.get("points_since_confirm", [])) >= CONFIRM_EVERY and remaining > 0:
            st["current"] = {"question_id": "confirm"}
            st["points_since_confirm"] = []
            _save_state(session, st)
            return _confirm_question(session, st, hist, remaining)
        q = engine.select_next_question(profile, hist, state)
        if q is None:
            session.status = "done"
            st["current"] = None
            _save_state(session, st)
            return QuestionOut(
                session_id=session.id, question_id="done", format="confirm_card",
                title="That's everything we need!" if lang == "en" else "बस, हमें इतना ही चाहिए था!",
                summary_points=[p["text"] for p in st["points"][-6:]], progress_text="",
                questions_asked=engine.questions_asked(hist), remaining_estimate=0, can_skip=False,
                language=lang, done=True,
            )
        pending = await _build_pending(db, q, profile, st, ctx, lang) if q.format == "this_or_that" else None
        st["current"] = {"question_id": q.id, "pending": pending}
        _save_state(session, st)
    pending = st["current"].get("pending")
    title = q.copy_["title"].get(lang).replace("{phone}", str(profile.contact.phone.value or ""))
    help_ = q.copy_["help"].get(lang) if "help" in q.copy_ else None
    slider = None
    if q.format == "slider":
        sl = (profile.voice.sliders.value or VoiceSliders()).model_dump()
        slider = {"left": q.copy_["left"].get(lang), "right": q.copy_["right"].get(lang),
                  "value": str(sl.get(q.options[0].value, 0.5))}
    extra = {k: v.get(lang) for k, v in q.copy_.items() if k in ("input", "item", "tag")}
    return QuestionOut(
        session_id=session.id, question_id=q.id, format=q.format, title=title, help=help_,
        options=_options(q, profile, business, lang, pending), slider=slider | extra if slider else (extra or None),
        prefill=_prefill(q, profile), progress_text=_progress_text(max(1, remaining), lang),
        questions_asked=engine.questions_asked(hist), remaining_estimate=max(1, remaining), language=lang,
    )


async def answer(db: Session, business: Business, session: InterviewSession, body: AnswerIn,
                 ctx: AgentContext) -> QuestionOut:
    st = _state(session)
    cur = st.get("current") or {}
    if cur.get("question_id") != body.question_id:
        raise AnswerError("That question was already answered. Here's the next one.")
    profile = load_profile(db, business)

    if body.question_id == "confirm":
        val = body.value
        if isinstance(val, dict) and "fix" in val:
            pts = st["points"][-4:]
            idx = int(val["fix"])
            if 0 <= idx < len(pts) and pts[idx].get("question_id"):
                st["forced_next"] = [pts[idx]["question_id"]] + st["forced_next"]
        st["current"] = None
        _save_state(session, st)
        db.add(InterviewTurn(session_id=session.id, question_id="confirm", format="confirm_card",
                             answer={"value": val}, status="answered"))
        db.flush()
        return await current_question(db, business, session, ctx)

    q = engine.question_bank()[body.question_id]
    turn = InterviewTurn(session_id=session.id, question_id=q.id, format=q.format,
                         answer={"value": body.value, "asset_id": body.asset_id}, status=body.status)
    db.add(turn)
    db.flush()
    if body.status == "answered":
        pc = ParseCtx(db=db, business=business, session=session, state=st, agent=ctx, lang=session.language,
                      turn_id=turn.id)
        points = await PARSERS[q.parser](q, body, profile, pc)
        st["points"] = (st["points"] + points)[-20:]
        st["points_since_confirm"] = st.get("points_since_confirm", []) + [q.id]
        save_profile(db, business, profile, f"interview: {q.id}")
    if q.id in st["forced_next"]:
        st["forced_next"] = [x for x in st["forced_next"] if x != q.id]
    st["current"] = None
    _save_state(session, st)
    db.flush()
    return await current_question(db, business, session, ctx)


def set_language(session: InterviewSession, lang: str) -> None:
    session.language = lang
    st = _state(session)
    cur = st.get("current")
    if cur and cur.get("question_id") not in (None, "confirm"):
        q = engine.question_bank().get(cur["question_id"])
        if q and q.format == "this_or_that" and q.parser == "tagline_tot":
            st["current"] = None  # regenerate taglines in the new language
    _save_state(session, st)

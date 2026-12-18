"""Adaptive next-question selection (§5.3).

score(q) = importance × (1 − min_confidence(targets)) − SKIP_PENALTY × (#skipped questions similar to q)
Stop when every required field (category blueprint) has confidence ≥ 0.8 (or the owner skipped it) AND we have at
least one owner quote and one this-or-that taste signal — or after MAX_QUESTIONS questions.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from app.blueprints.loader import blueprint_for
from app.profile import paths
from app.schemas.interview import Condition, QuestionDef
from app.schemas.profile import BusinessProfile

MAX_QUESTIONS = 14
REQUIRED_CONF = 0.8
SKIP_PENALTY = 1.5
MIN_SCORE = 0.5


@lru_cache
def question_bank() -> dict[str, QuestionDef]:
    data = yaml.safe_load((Path(__file__).parent / "questions.yaml").read_text(encoding="utf-8"))
    return {q["id"]: QuestionDef.model_validate(q) for q in data}


@dataclass
class Turn:
    question_id: str
    status: str  # answered | skipped | unsure


@dataclass
class InterviewState:
    signals: dict[str, Any] = field(default_factory=dict)  # session:<key> -> value
    forced_next: list[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, d: dict[str, Any] | None) -> InterviewState:
        d = d or {}
        return cls(signals=dict(d.get("signals", {})), forced_next=list(d.get("forced_next", [])))


def category_of(profile: BusinessProfile) -> str:
    return str(profile.identity.category.value or "other")


def _value(profile: BusinessProfile, state: InterviewState, path: str) -> Any:
    if path.startswith("session:"):
        return state.signals.get(path.split(":", 1)[1])
    return paths.get_value(profile, path)


def _is_empty(v: Any) -> bool:
    if v is None or v == "" or v == [] or v == {}:
        return True
    if hasattr(v, "model_dump"):
        d = v.model_dump()
        if isinstance(d, dict) and all(x in (None, [], "", {}) for x in d.values()):
            return True
    return False


def condition_holds(c: Condition, profile: BusinessProfile, state: InterviewState) -> bool:
    v = _value(profile, state, c.path)
    if c.missing_tag is not None:
        photos = v or []
        return not any(c.missing_tag in (p.tags if hasattr(p, "tags") else p.get("tags", [])) for p in photos)
    if c.empty is not None and _is_empty(v) != c.empty:
        return False
    if c.equals is not None and str(v) != str(c.equals):
        return False
    if c.not_equals is not None and str(v) == str(c.not_equals):
        return False
    if c.in_ is not None and str(v) not in [str(x) for x in c.in_]:
        return False
    return True


def applies(q: QuestionDef, profile: BusinessProfile, state: InterviewState) -> bool:
    cat = category_of(profile)
    if "*" not in q.applies_to and cat not in q.applies_to:
        return False
    return all(condition_holds(c, profile, state) for c in q.depends_on)


def target_confidence(profile: BusinessProfile, state: InterviewState, targets: list[str]) -> float:
    confs = []
    for t in targets:
        if t.startswith("session:"):
            confs.append(1.0 if t.split(":", 1)[1] in state.signals else 0.0)
        else:
            confs.append(paths.min_confidence(profile, [t]))
    return min(confs) if confs else 1.0


def score(q: QuestionDef, profile: BusinessProfile, history: list[Turn], state: InterviewState) -> float:
    base = q.importance * (1 - target_confidence(profile, state, q.targets))
    skipped = [t.question_id for t in history if t.status in ("skipped", "unsure")]
    bank = question_bank()
    penalty = 0.0
    for sid in skipped:
        sq = bank.get(sid)
        if sq is None:
            continue
        if sid in q.similar_to or q.id in sq.similar_to or set(sq.targets) & set(q.targets):
            penalty += SKIP_PENALTY
    return base - penalty


def questions_asked(history: list[Turn]) -> int:
    return sum(1 for t in history if t.question_id != "confirm")


# Fields that become required once we know how customers reach the business.
GOAL_REQUIRED = {
    "whatsapp_orders": ["contact.whatsapp"],
    "calls": ["contact.phone"],
    "walk_ins": ["location.address", "hours.weekly"],
    "bookings": ["offerings", "hours.weekly"],
    "enquiries_form": [],
}
ALWAYS_REQUIRED = ["site_preferences.languages"]


def required_fields(profile: BusinessProfile) -> list[str]:
    bp = blueprint_for(category_of(profile))
    goal = str(profile.primary_goal.value or "")
    out = list(bp.required_fields)
    for f in GOAL_REQUIRED.get(goal, []) + ALWAYS_REQUIRED:
        if f not in out and not (f == "location.address" and bp.category == "home_services"):
            out.append(f)
    return out


def required_satisfied(profile: BusinessProfile, history: list[Turn]) -> tuple[bool, list[str]]:
    bank = question_bank()
    # anything the owner already answered, skipped or was unsure about counts as resolved: skipped required fields
    # become placeholders, and an explicit "no WhatsApp" is an answer, not a gap
    skipped_targets = {t for h in history if h.question_id in bank for t in bank[h.question_id].targets}
    missing = [p for p in required_fields(profile)
               if p not in skipped_targets and paths.min_confidence(profile, [p]) < REQUIRED_CONF]
    return not missing, missing


def has_quote(profile: BusinessProfile, history: list[Turn]) -> bool:
    if profile.story.owner_quotes.value:
        return True
    bank = question_bank()
    # the owner declined every story question: we stop asking rather than nag
    story_qs = [q.id for q in bank.values() if q.kind == "story"]
    return all(any(t.question_id == sid and t.status != "answered" for t in history) for sid in story_qs)


def has_taste(state: InterviewState, history: list[Turn]) -> bool:
    if any(k.startswith("look_") or k == "tagline" for k in state.signals):
        return True
    taste_qs = [q.id for q in question_bank().values() if q.format == "this_or_that"]
    return all(any(t.question_id == tid for t in history) for tid in taste_qs)


def candidates(profile: BusinessProfile, history: list[Turn], state: InterviewState) -> list[tuple[float, QuestionDef]]:
    asked = {t.question_id for t in history}
    out = []
    for q in question_bank().values():
        if q.id in asked or not applies(q, profile, state):
            continue
        s = score(q, profile, history, state)
        if s >= MIN_SCORE:
            out.append((s, q))
    out.sort(key=lambda x: (-x[0], list(question_bank()).index(x[1].id)))
    return out


def is_done(profile: BusinessProfile, history: list[Turn], state: InterviewState | None = None) -> bool:
    state = state or InterviewState()
    if questions_asked(history) >= MAX_QUESTIONS:
        return True
    req_ok, _ = required_satisfied(profile, history)
    if req_ok and has_quote(profile, history) and has_taste(state, history):
        return True
    return not candidates(profile, history, state) and not state.forced_next


def select_next_question(
    profile: BusinessProfile, history: list[Turn], state: InterviewState | None = None
) -> QuestionDef | None:
    state = state or InterviewState()
    bank = question_bank()
    if state.forced_next:
        qid = state.forced_next[0]
        if qid in bank and questions_asked(history) < MAX_QUESTIONS:
            return bank[qid]
    if is_done(profile, history, state):
        return None
    cands = candidates(profile, history, state)
    if not cands:
        return None
    req_ok, missing = required_satisfied(profile, history)
    if not req_ok:
        # prefer questions that fill missing required fields, but let a high-value story/taste question in
        for s, q in cands:
            if set(q.targets) & set(missing):
                best_story = next((x for x in cands if x[1].kind in ("story", "taste")), None)
                if best_story and best_story[0] > s + 1.5:
                    return best_story[1]
                return q
    if not has_quote(profile, history):
        story = next((q for _, q in cands if q.kind == "story"), None)
        if story:
            return story
    if not has_taste(state, history):
        taste = next((q for _, q in cands if q.format == "this_or_that"), None)
        if taste:
            return taste
    return cands[0][1]


def remaining_estimate(profile: BusinessProfile, history: list[Turn], state: InterviewState) -> int:
    """What the stop rule still needs: one question per missing required field, plus a story and a taste signal."""
    if is_done(profile, history, state):
        return 0
    budget = MAX_QUESTIONS - questions_asked(history)
    _, missing = required_satisfied(profile, history)
    cands = [q for _, q in candidates(profile, history, state)]
    needed: set[str] = set()
    for path in missing:
        q = next((q for q in cands if path in q.targets), None)
        if q:
            needed.add(q.id)
    n = len(needed) + (0 if has_quote(profile, history) else 1) + (0 if has_taste(state, history) else 1)
    return max(1, min(budget, n + len(state.forced_next)))

"""Interview-time ADK agents: Extractor (voice/story -> facts + verbatim quotes) and TaglineWriter."""

from __future__ import annotations

import re

from app.agents.runtime import AgentContext, run_structured
from app.schemas.agent_io import TaglinePair, VoiceExtraction

MAX_QUOTE_WORDS = 20


def _norm_ws(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def quote_problems(transcript: str, quotes: list[str]) -> list[str]:
    """A quote is valid only if it is an exact substring of the transcript (whitespace-normalised) and <= 20 words."""
    t = _norm_ws(transcript)
    problems = []
    for q in quotes:
        qn = _norm_ws(q)
        if not qn:
            problems.append("empty quote")
        elif qn not in t:
            problems.append(f"quote is not an exact substring of the transcript: {q!r}")
        elif len(qn.split()) > MAX_QUOTE_WORDS:
            problems.append(f"quote longer than {MAX_QUOTE_WORDS} words: {q!r}")
    return problems


def valid_quotes(transcript: str, quotes: list[str]) -> list[str]:
    t = _norm_ws(transcript)
    out = []
    for q in quotes:
        qn = _norm_ws(q).strip(" ,;")
        if qn and qn in t and len(qn.split()) <= MAX_QUOTE_WORDS and qn not in out:
            out.append(qn)
    return out


async def extract_story(transcript: str, question: str, business_name: str | None, category: str | None,
                        ctx: AgentContext) -> VoiceExtraction:
    def validate(r: VoiceExtraction) -> list[str]:
        return quote_problems(transcript, r.quotable_lines)

    def repair(r: VoiceExtraction) -> VoiceExtraction:
        return r.model_copy(update={"quotable_lines": valid_quotes(transcript, r.quotable_lines)})

    result = await run_structured(
        "extractor", "extractor", VoiceExtraction,
        {"transcript": transcript, "question": question, "business_name": business_name, "category": category},
        ctx, validate=validate, repair=repair,
    )
    # Defence in depth: only verbatim quotes ever reach the profile.
    return repair(result)


async def write_taglines(facts: dict, styles: tuple[str, str], language: str, ctx: AgentContext) -> TaglinePair:
    return await run_structured(
        "tagline_writer", "tagline_writer", TaglinePair,
        {**facts, "styles": list(styles), "language": language}, ctx,
        validate=lambda r: [] if r.a.text.strip().lower() != r.b.text.strip().lower() else ["options must differ"],
    )

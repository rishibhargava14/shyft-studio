"""Copywriter (§6.2 #2): per-section copy from profile facts only, preferring the owner's own words.

Every reused owner quote must appear verbatim; every field carries provenance (profile paths). Facts such as
prices, hours and addresses are not written here at all; they are copied by the props builder.
"""

from __future__ import annotations

import re
from typing import Any

from app.agents.runtime import AgentContext, run_structured
from app.profile.paths import path_exists
from app.schemas.agent_io import CopyField, SectionCopy
from app.sitegen.facts import FactSheet, norm_text
from app.sitegen.props import CopyBlock

COPY_SPEC: dict[str, dict[str, Any]] = {
    "hero": {"keys": {"headline": 90, "subheadline": 220}, "required": ["headline"],
             "brief": "Headline + one supporting line for the top of the page. If an owner quote of 14 words or fewer "
                      "captures the business, use it verbatim as the headline and set uses_owner_quote."},
    "about_story": {"keys": {"title": 50, "body": 800}, "required": ["body"],
                    "brief": "2-4 short sentences in first person plural ('we'). Build on story.origin and owner quotes "
                             "(verbatim, with uses_owner_quote). No facts beyond the context."},
    "contact_cta": {"keys": {"title": 60, "body": 180}, "required": ["title"],
                    "brief": "A short, friendly closing invitation that matches the primary goal. No promises about "
                             "response times, discounts or availability."},
    "faq": {"keys": {}, "required": [], "faq": 4,
            "brief": "Up to 4 questions customers commonly ask, answered ONLY from the facts (hours, address, how to "
                     "order, areas, options listed in differentiators). Skip any question the facts cannot answer."},
}
STYLES: dict[str, str] = {
    "shorter": "Make it noticeably shorter (about half), keeping the most specific facts and any owner quote.",
    "longer": "Make it a little longer: add one sentence, using only facts from the context.",
    "warmer": "Make the tone warmer and friendlier, like the owner talking to a regular customer.",
    "formal": "Make the tone more formal and polished, still short and plain.",
    "my_words": "Use more of the owner's exact words: reuse owner quotes verbatim wherever they fit.",
}
HTML_RE = re.compile(r"<[^>]+>|\*\*|__|`")


def needs_copy(section_type: str) -> bool:
    return section_type in COPY_SPEC


def _quotes(fs: FactSheet) -> dict[str, str]:
    return {q.id: q.text for q in fs.quotes}


def copy_problems(section: str, r: SectionCopy, fs: FactSheet, reserved: set[str]) -> list[str]:
    spec = COPY_SPEC[section]
    quotes = _quotes(fs)
    problems: list[str] = []
    keys = {f.key for f in r.fields}
    for k in spec["required"]:
        if k not in keys:
            problems.append(f"missing field {k!r}")
    for f in r.fields:
        if f.key not in spec["keys"]:
            problems.append(f"unexpected field {f.key!r}; allowed: {list(spec['keys'])}")
            continue
        if len(f.text) > spec["keys"][f.key]:
            problems.append(f"{f.key} longer than {spec['keys'][f.key]} characters")
        if HTML_RE.search(f.text):
            problems.append(f"{f.key} must be plain text (no HTML or markdown)")
        if f.uses_owner_quote:
            q = quotes.get(f.uses_owner_quote)
            if q is None:
                problems.append(f"uses_owner_quote {f.uses_owner_quote!r} is not a known quote id")
            elif f.uses_owner_quote in reserved:
                problems.append(f"quote {f.uses_owner_quote!r} is used elsewhere on the page; pick another")
            elif norm_text(q).rstrip(".!?") not in norm_text(f.text):
                problems.append(f"{f.key} claims to reuse quote {f.uses_owner_quote!r} but does not contain it verbatim")
        bad = [p for p in f.provenance if not path_exists(fs.profile, p)]
        if bad:
            problems.append(f"{f.key} provenance has unknown paths {bad}")
    if len(r.faq) > spec.get("faq", 0):
        problems.append(f"at most {spec.get('faq', 0)} faq items")
    return problems


def repair_copy(section: str, r: SectionCopy, fs: FactSheet, reserved: set[str]) -> SectionCopy:
    spec = COPY_SPEC[section]
    quotes = _quotes(fs)
    fields: list[CopyField] = []
    for f in r.fields:
        if f.key not in spec["keys"] or any(x.key == f.key for x in fields):
            continue
        text = HTML_RE.sub("", f.text).strip()
        limit = spec["keys"][f.key]
        if len(text) > limit:
            cut = text[:limit]
            text = cut[: max(cut.rfind(". "), cut.rfind("। ")) + 1] or cut.rsplit(" ", 1)[0]
        qid = f.uses_owner_quote
        if qid and (qid not in quotes or qid in reserved or norm_text(quotes[qid]).rstrip(".!?") not in norm_text(text)):
            qid = None
        fields.append(CopyField(key=f.key, text=text, provenance=[p for p in f.provenance if path_exists(fs.profile, p)],
                                uses_owner_quote=qid))
    return SectionCopy(fields=fields, faq=r.faq[: spec.get("faq", 0)])


def to_block(r: SectionCopy, fs: FactSheet) -> CopyBlock:
    b = CopyBlock()
    for f in r.fields:
        b.fields[f.key] = f.text
        prov = list(f.provenance)
        if f.uses_owner_quote:
            b.quote_ids[f.key] = f.uses_owner_quote
            prov.append(f"story.owner_quotes#{f.uses_owner_quote}")
        b.provenance[f.key] = sorted(set(prov))
    b.faq = [{"q": d.question, "a": d.answer, "provenance": [p for p in d.provenance if path_exists(fs.profile, p)]}
             for d in r.faq if d.question.strip() and d.answer.strip()]
    return b


async def write_section(section: str, fs: FactSheet, ctx: AgentContext, *, reserved: set[str] | None = None,
                        avoid: list[dict[str, str]] | None = None, previous: dict[str, str] | None = None,
                        style: str | None = None) -> CopyBlock:
    reserved = reserved or set()
    spec = COPY_SPEC[section]
    context = {
        "section": section,
        "brief": spec["brief"],
        "fields": spec["keys"],
        "faq_max": spec.get("faq", 0),
        "language": fs.lang,
        "facts": fs.context(),
        "reserved_quote_ids": sorted(reserved),
        "avoid": avoid or [],
        "previous": previous or {},
        "style": style,
        "style_brief": STYLES.get(style or ""),
    }
    result = await run_structured(
        "copywriter", "copywriter", SectionCopy, context, ctx,
        validate=lambda r: copy_problems(section, r, fs, reserved),
        repair=lambda r: repair_copy(section, r, fs, reserved),
    )
    return to_block(repair_copy(section, result, fs, reserved), fs)

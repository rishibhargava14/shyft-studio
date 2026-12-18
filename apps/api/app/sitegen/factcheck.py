"""FactChecker (§6.2 #3).

1. Deterministic: every number in generated copy must exist in the profile; superlatives/awards need owner
   support; every review shown must exist in proof.reviews; prices, hours, ratings, quotes and contact links in
   fact sections must equal the profile exactly.
2. LLM pass (ClaimReview): flags softer unsupported claims ("famous across the city").
Flagged copy is rewritten once by the Copywriter; whatever still fails is removed (see pipeline).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from app.agents.runtime import AgentContext, run_structured
from app.schemas.agent_io import ClaimFlag, ClaimReview
from app.schemas.sitespec import Section
from app.sitegen.facts import FactSheet, norm_text, numbers_in
from app.sitegen.format import digits, hours_rows, price_text

# Phrases that state rank, awards, guarantees or popularity. Allowed only if the owner said it themselves.
CLAIM_PATTERNS: list[tuple[str, str]] = [
    (r"\bbest\b", "best"), (r"\bno\.?\s?1\b|\bnumber one\b|#\s?1\b", "number one"),
    (r"\baward[- ]?winning\b|\bawards?\b", "award"), (r"\btop[- ]rated\b|\btop[- ]rank", "top-rated"),
    (r"\bleading\b", "leading"), (r"\bfamous\b|\brenowned\b|\blegendary\b|\biconic\b", "famous"),
    (r"\bfinest\b|\bworld[- ]class\b|\bunbeatable\b|\bunmatched\b", "superlative"),
    (r"\bcheapest\b|\blowest price", "cheapest"), (r"\bguarantee[d]?\b|\b100\s?%", "guarantee"),
    (r"\bcertified\b|\baccredited\b|\blicensed\b", "certified"), (r"\bmost trusted\b|\btrusted by\b", "trusted by"),
    (r"\bthousands of\b|\blakhs of\b|\bmillions of\b", "volume claim"),
    (r"\bfree delivery\b|\bdiscount\b|\b\d+\s?% off\b", "offer"),
    (r"\b24\s?[x/]\s?7\b|\bround the clock\b", "24x7"),
    (r"सबसे अच्छ|नंबर\s?1|नंबर वन|मशहूर|बेस्ट|गारंटी|पुरस्कार", "superlative (hi)"),
]
GENERATED: dict[str, tuple[str, ...]] = {
    "hero": ("headline", "subheadline"),
    "about_story": ("title", "body"),
    "contact_cta": ("title", "body"),
}


@dataclass
class Violation:
    section_id: str
    key: str
    text: str
    kind: str  # number | claim | review | price | hours | rating | quote | contact
    detail: str

    def as_dict(self) -> dict[str, str]:
        return self.__dict__.copy()


def _plain(v: Any) -> str | None:
    return v if isinstance(v, str) else None


def text_problems(text: str, fs: FactSheet, allowed: set[str], support: str, verbatim: str) -> list[tuple[str, str]]:
    t = norm_text(text)
    if not t or t in verbatim:  # copied verbatim from the owner's own words or a real review
        return []
    out: list[tuple[str, str]] = []
    for n in sorted(numbers_in(text) - allowed):
        out.append(("number", n))
    for pattern, _label in CLAIM_PATTERNS:
        for m in re.finditer(pattern, t, re.I):
            # supported if the owner used the same wording (e.g. a certification they listed)
            if m.group(0).lower() not in support:
                out.append(("claim", m.group(0)))
    return out


def generated_fields(sections: list[Section]) -> dict[str, tuple[Section, str, str]]:
    """'section_id.key' -> (section, key, text) for every LLM-written string."""
    out: dict[str, tuple[Section, str, str]] = {}
    for s in sections:
        for k in GENERATED.get(s.type, ()):
            if (txt := _plain(s.props.get(k))) and s.generated:
                out[f"{s.id}.{k}"] = (s, k, txt)
        if s.type == "faq":
            for i, it in enumerate(s.props.get("items", [])):
                out[f"{s.id}.items.{i}.q"] = (s, f"items.{i}.q", it["q"])
                out[f"{s.id}.items.{i}.a"] = (s, f"items.{i}.a", it["a"])
    return out


def check_sections(sections: list[Section], fs: FactSheet) -> list[Violation]:
    allowed, support, verbatim = fs.allowed_numbers(), fs.support_corpus(), fs.verbatim_corpus()
    v: list[Violation] = []
    for _key, (s, k, txt) in generated_fields(sections).items():
        for kind, detail in text_problems(txt, fs, allowed, support, verbatim):
            v.append(Violation(s.id, k, txt, kind, detail))
    offerings = {o.id: o for o in fs.offerings}
    reviews = {r.id: r for r in fs.reviews}
    quotes = {q.id: q.text for q in fs.quotes}
    phones = {digits(fs.phone)[-10:], digits(fs.whatsapp)[-10:]} - {""}
    for s in sections:
        p = s.props
        if s.type in ("menu_list", "offerings_grid", "price_table", "services_with_booking"):
            items = [i for g in p.get("groups", []) for i in g["items"]] if s.type == "menu_list" else \
                p.get("items") or p.get("rows") or []
            for it in items:
                o = offerings.get(it.get("offering_id", ""))
                if o is None or o.name != it["name"]:
                    v.append(Violation(s.id, "items", it["name"], "price", "item is not in the profile's offerings"))
                elif isinstance(it["price_text"], str) and it["price_text"] != price_text(o.price):
                    v.append(Violation(s.id, "items", it["price_text"], "price", f"profile says {price_text(o.price)}"))
        if s.type == "reviews":
            for it in p.get("items", []):
                r = reviews.get(it["id"])
                if r is None or r.text != it["text"] or r.author != it["author"]:
                    v.append(Violation(s.id, "items", it["text"][:80], "review", "review not found in proof.reviews"))
        if s.type in ("reviews", "hero") and (rb := p.get("rating")):
            if rb["value"] != fs.profile.proof.rating.value or rb.get("count") != fs.profile.proof.review_count.value:
                v.append(Violation(s.id, "rating", str(rb["value"]), "rating", "rating differs from profile"))
        if s.type == "hours_location_map":
            expected = [(r["day"], r["text"]) for r in hours_rows(fs.profile.hours.weekly.value, fs.lang)]
            got = [(r["day"], r["text"]) for r in p.get("hours", [])]
            if got != expected:
                v.append(Violation(s.id, "hours", str(got)[:120], "hours", "hours differ from profile"))
        if s.type == "owner_quote" and p.get("quote"):
            if p.get("quote") != quotes.get(p.get("quote_id", "")):
                v.append(Violation(s.id, "quote", p["quote"][:80], "quote", "quote is not a verbatim owner quote"))
        for a in [p.get("cta"), p.get("secondary_cta"), *(p.get("actions") or [])]:
            if isinstance(a, dict) and a.get("type") in ("call", "whatsapp"):
                d = digits(a["href"].split("?")[0])[-10:]
                if d and d not in phones:
                    v.append(Violation(s.id, "actions", a["href"], "contact", "number is not the business's phone"))
    return v


def claim_review_problems(r: ClaimReview, fields: dict[str, str]) -> list[str]:
    return [f"flag key {f.key!r} is not one of {list(fields)}" for f in r.flags if f.key not in fields] + \
           [f"claim {f.claim!r} is not an exact substring of {f.key}" for f in r.flags
            if f.key in fields and norm_text(f.claim) not in norm_text(fields[f.key])]


async def claim_review(fields: dict[str, str], fs: FactSheet, ctx: AgentContext) -> list[ClaimFlag]:
    if not fields:
        return []
    context = {"language": fs.lang, "facts": fs.context(), "fields": [{"key": k, "text": t} for k, t in fields.items()]}

    def repair(r: ClaimReview) -> ClaimReview:
        return ClaimReview(flags=[f for f in r.flags if f.key in fields and norm_text(f.claim) in norm_text(fields[f.key])])

    result = await run_structured("claim_checker", "claim_checker", ClaimReview, context, ctx,
                                  validate=lambda r: claim_review_problems(r, fields), repair=repair)
    return repair(result).flags


def _claim_re(claim: str) -> re.Pattern[str]:
    c = re.escape(claim.strip())
    # numbers match whole numbers only ("3" must not match "1987"); words match case-insensitively
    return re.compile(rf"(?<![\d.,]){c}(?![\d.,]*\d)" if re.fullmatch(r"[\d.,]+", claim.strip()) else c, re.I)


def strip_claims(text: str, claims: list[str]) -> str:
    """Remove every sentence that contains a flagged claim or number."""
    pats = [_claim_re(c) for c in claims if c and c.strip()]
    sentences = re.split(r"(?<=[.!?।])\s+", text.strip())
    keep = [s for s in sentences if not any(p.search(s) for p in pats)]
    return " ".join(keep).strip()

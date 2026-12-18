"""FactSheet: one read-only view of the profile used by every generation step.

It produces (1) the compact, path-annotated facts the LLM agents may use, (2) the set of numbers that may appear
in copy, and (3) the text corpus that supports claims. The FactChecker relies on (2) and (3).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from app.blueprints.loader import Blueprint, blueprint_for
from app.schemas.profile import BusinessProfile, Offering, Quote, Review
from app.sitegen.format import digits, has_hours, hours_rows, now_ist, price_text, time_text

NUM_RE = re.compile(r"\d+(?:[.,]\d+)*")


def norm_num(token: str) -> str:
    """'1,100' -> '1100'; '4.60' -> '4.6'; '0101' -> '101'."""
    t = token.replace(",", "")
    try:
        f = float(t)
    except ValueError:
        return t
    return str(int(f)) if f.is_integer() else str(round(f, 2)).rstrip("0").rstrip(".")


def numbers_in(text: str | None) -> set[str]:
    return {norm_num(m) for m in NUM_RE.findall(text or "")}


def norm_text(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()


@dataclass
class FactSheet:
    profile: BusinessProfile
    lang: str = "en"
    now: datetime = field(default_factory=now_ist)

    # ---- basics ----
    @property
    def category(self) -> str:
        c = self.profile.identity.category.value
        return str(getattr(c, "value", c) or "other")

    @property
    def blueprint(self) -> Blueprint:
        return blueprint_for(self.category)

    @property
    def name(self) -> str:
        return self.profile.identity.name.value or "Our shop"

    @property
    def goal(self) -> str | None:
        g = self.profile.primary_goal.value
        return str(getattr(g, "value", g)) if g else None

    @property
    def offerings(self) -> list[Offering]:
        return list(self.profile.offerings.value or [])

    @property
    def quotes(self) -> list[Quote]:
        return list(self.profile.story.owner_quotes.value or [])

    @property
    def reviews(self) -> list[Review]:
        return list(self.profile.proof.reviews.value or [])

    @property
    def phone(self) -> str | None:
        return self.profile.contact.phone.value

    @property
    def whatsapp(self) -> str | None:
        return self.profile.contact.whatsapp.value

    @property
    def differentiators(self) -> list[str]:
        return list(self.profile.story.differentiators.value or [])

    @property
    def service_area(self) -> list[str]:
        return list(self.profile.location.service_area.value or [])

    @property
    def has_hours(self) -> bool:
        return has_hours(self.profile.hours.weekly.value)

    def years_in_business(self) -> int | None:
        y = self.profile.identity.year_started.value
        if y:
            return max(0, self.now.year - int(y))
        return self.profile.proof.years_in_business.value

    def city(self) -> str | None:
        return self.profile.location.city.value

    # ---- LLM context ----
    def context(self) -> dict[str, Any]:
        p = self.profile
        offerings = [
            {"path": f"offerings#{o.id}", "name": o.name, "price": price_text(o.price), "category": o.category,
             "bestseller": o.is_bestseller, "description": o.description}
            for o in self.offerings[:40]
        ]
        return {
            "language": self.lang,
            "business": {
                "identity.name": self.name,
                "identity.category": self.blueprint.label.get(self.lang) or self.blueprint.label["en"],
                "identity.subcategory": p.identity.subcategory.value,
                "identity.tagline": p.identity.tagline.value,
                "identity.year_started": p.identity.year_started.value,
                "identity.owner_name": p.identity.owner_name.value,
                "location.city": self.city(),
                "location.address": p.location.address.value,
                "location.landmark_notes": p.location.landmark_notes.value,
                "location.service_area": self.service_area or None,
                "primary_goal": self.goal,
                "audience.description": p.audience.description.value,
                "proof.rating": p.proof.rating.value,
                "proof.review_count": p.proof.review_count.value,
                "proof.certifications": p.proof.certifications.value or None,
                "years_in_business": self.years_in_business(),
            },
            "story.origin": p.story.origin.value,
            "story.differentiators": self.differentiators,
            "audience.reasons": [{"path": f"audience.reasons#{r.id}", "text": r.text} for r in (p.audience.reasons.value or [])],
            "story.owner_quotes": [{"id": q.id, "path": f"story.owner_quotes#{q.id}", "text": q.text} for q in self.quotes],
            "offerings": offerings,
            "hours.weekly": [f"{r['day']}: {r['text']}" for r in hours_rows(p.hours.weekly.value, self.lang)] or None,
            "faq": [{"q": f.question, "a": f.answer} for f in (p.faq.value or [])],
            "voice.sliders": (p.voice.sliders.value.model_dump() if p.voice.sliders.value else None),
            "voice.tagline_style": p.voice.tagline_style.value,
        }

    # ---- fact-checking support ----
    def support_corpus(self) -> str:
        """Owner-sourced text that can justify a claim (not customer reviews)."""
        p = self.profile
        parts = [self.name, p.identity.tagline.value, p.story.origin.value, p.audience.description.value,
                 p.location.address.value, p.location.landmark_notes.value, p.location.parking_notes.value]
        parts += self.differentiators + [q.text for q in self.quotes]
        parts += [r.text for r in (p.audience.reasons.value or [])]
        parts += list(p.proof.certifications.value or []) + list(p.proof.notable_customers.value or [])
        parts += [f"{o.name} {o.description or ''} {o.category or ''}" for o in self.offerings]
        parts += [f"{f.question} {f.answer}" for f in (p.faq.value or [])]
        parts += self.service_area
        return norm_text(" \n ".join(x for x in parts if x))

    def verbatim_corpus(self) -> str:
        """Everything a verbatim string may be copied from, including reviews."""
        return self.support_corpus() + " \n " + norm_text(" \n ".join(f"{r.author} {r.text}" for r in self.reviews))

    def allowed_numbers(self) -> set[str]:
        p = self.profile
        nums: set[str] = set()
        nums |= numbers_in(self.verbatim_corpus())
        for o in self.offerings:
            for v in (o.price.amount, o.price.min, o.price.max):
                if v is not None:
                    nums.add(norm_num(str(v)))
        for v in (p.identity.year_started.value, p.proof.rating.value, p.proof.review_count.value,
                  p.proof.years_in_business.value, self.years_in_business()):
            if v is not None:
                nums.add(norm_num(str(v)))
        weekly = p.hours.weekly.value
        if weekly is not None:
            for ranges in weekly.model_dump().values():
                for r in ranges:
                    for t in (r["open"], r["close"]):
                        nums |= numbers_in(t) | numbers_in(time_text(t))
        for ph in (self.phone, self.whatsapp):
            d = digits(ph)
            if d:
                # any contiguous run of the phone's digits (formatted as "90000 00101", "+91 ...")
                nums |= {norm_num(d[i:j]) for i in range(len(d)) for j in range(i + 1, len(d) + 1)}
        c = p.location.coords.value
        if c is not None:
            nums |= {norm_num(str(c.lat)), norm_num(str(c.lng))}
        for r in self.reviews:
            if r.rating is not None:
                nums.add(norm_num(str(r.rating)))
        nums |= {"5"}  # "out of 5" on star ratings
        return nums

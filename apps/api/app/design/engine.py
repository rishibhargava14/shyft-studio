"""DesignEngine (§6.2 #4): deterministic theme selection.

Family = voice sliders + this-or-that picks + category bias. Palette = brand/logo colours (AA-adjusted).
Fonts = the curated pair closest to the owner's voice. Hero variant follows the family.
"""

from __future__ import annotations

from typing import Any

from app.blueprints.loader import blueprint_for
from app.design.palette import build_palette, contrast_violations
from app.design.themes import FAMILIES, FAMILY_DEFS, FONT_PAIRS, FontPair, trait_distance
from app.schemas.profile import BusinessProfile, VoiceSliders
from app.schemas.sitespec import Fonts, Theme


def slider_traits(profile: BusinessProfile) -> tuple[float, float, float, float]:
    s = profile.voice.sliders.value or VoiceSliders()
    return (s.warm_formal, s.playful_serious, s.traditional_modern, s.budget_premium)


def family_ranking(profile: BusinessProfile, category: str) -> list[tuple[float, str]]:
    bias = blueprint_for(category).theme_bias
    prefs = profile.visual.theme_family_pref.value or {}
    traits = slider_traits(profile)
    out = []
    for f in FAMILIES:
        score = 1 - trait_distance(traits, FAMILY_DEFS[f].traits) / 2 + bias.get(f, 0) + 1.5 * (prefs.get(f, 0.5) - 0.5)
        out.append((round(score, 4), f))
    out.sort(key=lambda x: -x[0])
    return out


def pick_fonts(profile: BusinessProfile, family: str) -> FontPair:
    """Closest curated pair to the owner's voice; the family's own pair gets a small head start."""
    traits = slider_traits(profile)
    default = FAMILY_DEFS[family].default_fonts

    def score(fp: FontPair) -> float:
        return trait_distance(traits, fp.traits) - (0.25 if fp.key == default else 0)

    return min(FONT_PAIRS, key=score)


def brand_colors(profile: BusinessProfile, logo_colors: list[str] | None = None) -> list[str]:
    return list(profile.visual.brand_colors.value or []) or list(logo_colors or [])


def design_theme(profile: BusinessProfile, category: str, *, family: str | None = None,
                 logo_colors: list[str] | None = None) -> Theme:
    ranking = [f for _, f in family_ranking(profile, category)]
    family = family or ranking[0]
    fam = FAMILY_DEFS[family]
    palette, report = build_palette(family, brand_colors(profile, logo_colors))
    fonts = pick_fonts(profile, family)
    return Theme(
        family=family,  # type: ignore[arg-type]
        palette=palette,
        fonts=Fonts(heading=fonts.heading, body=fonts.body, google=fonts.google),
        radius=fam.radius,
        density=fam.density,  # type: ignore[arg-type]
        contrast_report=report,
        alternatives=[f for f in ranking if f != family],
    )


def hero_variant(family: str, has_photo: bool) -> str:
    v = FAMILY_DEFS[family].hero_variant
    # a full-bleed hero needs a photo behind the text; without one the split card reads better
    return "split-card" if (v == "full-bleed" and not has_photo) else v


def theme_report(theme: Theme) -> dict[str, Any]:
    return {"violations": contrast_violations(theme.palette), "adjusted": [r for r in theme.contrast_report if r["adjusted"]]}

"""Palette derivation with WCAG AA enforcement (§6.2 DesignEngine)."""

from __future__ import annotations

from typing import Any

from app.design.themes import (
    FAMILY_DEFS,
    best_text_on,
    contrast,
    ensure_contrast,
    luminance,
    mix,
    saturation,
)

AA_TEXT = 4.5
AA_LARGE = 3.0


def pick_brand(brand_colors: list[str] | None) -> str | None:
    """Choose the most usable brand colour: saturated enough to read as a brand, not near white/black."""
    best, best_score = None, -1.0
    for c in brand_colors or []:
        lum = luminance(c)
        if lum > 0.85 or lum < 0.01:
            continue
        s = saturation(c)
        score = s - abs(lum - 0.25)
        if score > best_score:
            best, best_score = c, score
    return best if best_score > 0.05 else None


def build_palette(family: str, brand_colors: list[str] | None = None) -> tuple[dict[str, str], list[dict[str, Any]]]:
    """Return (palette tokens, contrast report). Every text/background pair is AA-checked and adjusted if needed."""
    fam = FAMILY_DEFS[family]
    base = dict(fam.base)
    brand = pick_brand(brand_colors)
    if brand:
        base["primary"] = brand
        others = [c for c in (brand_colors or []) if c != brand and pick_brand([c])]
        if others:
            base["accent"] = others[0]
    pal: dict[str, str] = {
        "bg": base["bg"],
        "surface": base["surface"],
        "text": base["text"],
        "primary": base["primary"],
        "accent": base["accent"],
    }
    report: list[dict[str, Any]] = []

    def check(name: str, fg: str, bg: str, minimum: float) -> str:
        adjusted, changed = ensure_contrast(fg, bg, minimum)
        report.append({"pair": name, "before": round(contrast(fg, bg), 2), "after": round(contrast(adjusted, bg), 2),
                       "adjusted": changed, "minimum": minimum})
        return adjusted

    pal["text"] = check("text/bg", pal["text"], pal["bg"], AA_TEXT)
    pal["muted"] = check("muted/bg", mix(pal["text"], pal["bg"], 0.35), pal["bg"], AA_TEXT)
    # primary is used for buttons (white/dark label) and for links/headings on bg
    pal["on_primary"] = best_text_on(pal["primary"])
    # darken/lighten the button colour itself (keeping its hue) until its label passes AA
    pal["primary"] = check("primary/on_primary", pal["primary"], pal["on_primary"], AA_TEXT)
    pal["primary_text"] = check("primary_text/bg", pal["primary"], pal["bg"], AA_TEXT)
    pal["on_accent"] = best_text_on(pal["accent"])
    if contrast(pal["on_accent"], pal["accent"]) < AA_TEXT:
        pal["accent"], _ = ensure_contrast(pal["accent"], pal["on_accent"], AA_TEXT)
    pal["border"] = mix(pal["text"], pal["bg"], 0.85)
    pal["primary_soft"] = mix(pal["primary"], pal["bg"], 0.88)
    pal["text_on_soft"] = check("text/primary_soft", pal["text"], pal["primary_soft"], AA_TEXT)
    pal["dark"] = mix(pal["text"], "#000000", 0.2)
    pal["on_dark"] = best_text_on(pal["dark"])
    return pal, report


def contrast_violations(palette: dict[str, str]) -> list[str]:
    pairs = [("text", "bg"), ("muted", "bg"), ("on_primary", "primary"), ("primary_text", "bg"),
             ("on_accent", "accent"), ("text_on_soft", "primary_soft"), ("on_dark", "dark"), ("text", "surface")]
    return [f"{a}/{b}={contrast(palette[a], palette[b]):.2f}" for a, b in pairs
            if a in palette and b in palette and contrast(palette[a], palette[b]) < AA_TEXT]

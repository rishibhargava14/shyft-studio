"""Theme families, font pairings and WCAG contrast helpers (shared by the interview previews and DesignEngine)."""

from __future__ import annotations

from dataclasses import dataclass

FAMILIES = ("warm-artisan", "clean-modern", "bold-local", "calm-premium")


@dataclass(frozen=True)
class FontPair:
    key: str
    heading: str
    body: str
    google: str  # css2 family query
    traits: tuple[float, float, float, float]  # warm_formal, playful_serious, traditional_modern, budget_premium


# Curated pairs keyed by voice. All support Latin; body stacks fall back to Noto Sans Devanagari for Hindi.
FONT_PAIRS: list[FontPair] = [
    FontPair("fraunces-nunito", "'Fraunces', Georgia, serif", "'Nunito Sans', system-ui, sans-serif",
             "family=Fraunces:wght@600;700&family=Nunito+Sans:wght@400;600", (0.25, 0.4, 0.3, 0.5)),
    FontPair("playfair-source", "'Playfair Display', Georgia, serif", "'Source Sans 3', system-ui, sans-serif",
             "family=Playfair+Display:wght@600;700&family=Source+Sans+3:wght@400;600", (0.7, 0.7, 0.35, 0.85)),
    FontPair("inter-tight", "'Inter Tight', system-ui, sans-serif", "'Inter', system-ui, sans-serif",
             "family=Inter+Tight:wght@600;700&family=Inter:wght@400;600", (0.65, 0.6, 0.9, 0.55)),
    FontPair("poppins-hind", "'Poppins', system-ui, sans-serif", "'Hind', system-ui, sans-serif",
             "family=Poppins:wght@600;700&family=Hind:wght@400;600", (0.35, 0.25, 0.7, 0.3)),
    FontPair("dmserif-dmsans", "'DM Serif Display', Georgia, serif", "'DM Sans', system-ui, sans-serif",
             "family=DM+Serif+Display&family=DM+Sans:wght@400;600", (0.55, 0.65, 0.55, 0.75)),
    FontPair("baloo-mukta", "'Baloo 2', system-ui, sans-serif", "'Mukta', system-ui, sans-serif",
             "family=Baloo+2:wght@600;700&family=Mukta:wght@400;600", (0.15, 0.15, 0.45, 0.25)),
]
DEVANAGARI = "'Noto Sans Devanagari'"


@dataclass(frozen=True)
class FamilyDef:
    key: str
    label: str
    radius: str
    density: str
    default_fonts: str
    base: dict[str, str]  # default palette when the business has no brand colours
    traits: tuple[float, float, float, float]
    hero_variant: str


FAMILY_DEFS: dict[str, FamilyDef] = {
    "warm-artisan": FamilyDef(
        "warm-artisan", "Warm & homely", "18px", "comfortable", "fraunces-nunito",
        {"bg": "#fbf6ef", "surface": "#ffffff", "text": "#2b1d14", "primary": "#b4532a", "accent": "#e7b75f"},
        (0.2, 0.4, 0.25, 0.45), "photo-left",
    ),
    "clean-modern": FamilyDef(
        "clean-modern", "Clean & modern", "10px", "airy", "inter-tight",
        {"bg": "#ffffff", "surface": "#f5f7fa", "text": "#0f172a", "primary": "#2563eb", "accent": "#14b8a6"},
        (0.65, 0.6, 0.9, 0.55), "split-card",
    ),
    "bold-local": FamilyDef(
        "bold-local", "Bold & bright", "14px", "cozy", "poppins-hind",
        {"bg": "#fffdf5", "surface": "#ffffff", "text": "#1a1a1a", "primary": "#d6261f", "accent": "#ffc800"},
        (0.3, 0.2, 0.6, 0.25), "full-bleed",
    ),
    "calm-premium": FamilyDef(
        "calm-premium", "Calm & premium", "4px", "airy", "playfair-source",
        {"bg": "#f7f5f2", "surface": "#ffffff", "text": "#1f2421", "primary": "#355e4c", "accent": "#c8a96a"},
        (0.75, 0.75, 0.5, 0.9), "split-card",
    ),
}


# ---------------- colour maths ----------------


def hex_to_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def rgb_to_hex(rgb: tuple[float, float, float]) -> str:
    return "#{:02x}{:02x}{:02x}".format(*(max(0, min(255, round(c))) for c in rgb))


def _lin(c: float) -> float:
    c = c / 255
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def luminance(h: str) -> float:
    r, g, b = hex_to_rgb(h)
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def contrast(a: str, b: str) -> float:
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def mix(a: str, b: str, t: float) -> str:
    ra, rb = hex_to_rgb(a), hex_to_rgb(b)
    return rgb_to_hex(tuple(x + (y - x) * t for x, y in zip(ra, rb, strict=True)))


def ensure_contrast(fg: str, bg: str, minimum: float = 4.5) -> tuple[str, bool]:
    """Darken or lighten `fg` toward black/white until it meets `minimum` against `bg`. Returns (colour, adjusted)."""
    if contrast(fg, bg) >= minimum:
        return fg, False
    target = "#000000" if luminance(bg) > 0.4 else "#ffffff"
    for i in range(1, 21):
        cand = mix(fg, target, i / 20)
        if contrast(cand, bg) >= minimum:
            return cand, True
    return target, True


def best_text_on(bg: str) -> str:
    return "#ffffff" if contrast("#ffffff", bg) >= contrast("#111111", bg) else "#111111"


def saturation(h: str) -> float:
    r, g, b = (c / 255 for c in hex_to_rgb(h))
    mx, mn = max(r, g, b), min(r, g, b)
    if mx == mn:
        return 0.0
    light = (mx + mn) / 2
    return (mx - mn) / (1 - abs(2 * light - 1))


def trait_distance(a: tuple[float, ...], b: tuple[float, ...]) -> float:
    return sum((x - y) ** 2 for x, y in zip(a, b, strict=True)) ** 0.5

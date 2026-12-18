"""SiteSpec (§3.4): the pipeline's output and the renderer's input."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

SectionType = Literal[
    "hero",
    "about_story",
    "owner_quote",
    "offerings_grid",
    "menu_list",
    "price_table",
    "services_with_booking",
    "gallery",
    "reviews",
    "hours_location_map",
    "service_area",
    "faq",
    "contact_cta",
    "whatsapp_float_button",
    "sticky_call_bar",
    "footer",
]

SECTION_TYPES: tuple[str, ...] = SectionType.__args__  # type: ignore[attr-defined]

SECTION_VARIANTS: dict[str, list[str]] = {
    "hero": ["photo-left", "full-bleed", "split-card"],
    "about_story": ["side-photo", "centered"],
    "owner_quote": ["large", "card"],
    "offerings_grid": ["cards", "compact"],
    "menu_list": ["columns", "single"],
    "price_table": ["table", "cards"],
    "services_with_booking": ["list", "cards"],
    "gallery": ["grid", "strip"],
    "reviews": ["cards", "carousel"],
    "hours_location_map": ["split", "stacked"],
    "service_area": ["chips", "list"],
    "faq": ["accordion", "list"],
    "contact_cta": ["band", "card"],
    "whatsapp_float_button": ["default"],
    "sticky_call_bar": ["default"],
    "footer": ["simple"],
}

ThemeFamily = Literal["warm-artisan", "clean-modern", "bold-local", "calm-premium"]
THEME_FAMILIES: tuple[str, ...] = ThemeFamily.__args__  # type: ignore[attr-defined]


class Fonts(BaseModel):
    heading: str
    body: str
    google: str | None = None  # Google Fonts css2 family query


class Theme(BaseModel):
    family: ThemeFamily
    palette: dict[str, str]  # bg, surface, text, muted, primary, on_primary, accent, on_accent, border
    fonts: Fonts
    radius: str = "12px"
    density: Literal["cozy", "comfortable", "airy"] = "comfortable"
    contrast_report: list[dict[str, Any]] = Field(default_factory=list)
    alternatives: list[str] = Field(default_factory=list)  # next-best families for "Try a different look"


class Section(BaseModel):
    id: str
    type: SectionType
    variant: str
    props: dict[str, Any] = Field(default_factory=dict)
    provenance: dict[str, list[str]] = Field(default_factory=dict)
    hidden: bool = False
    generated: bool = False  # True when copy came from the Copywriter agent
    placeholders: list[str] = Field(default_factory=list)
    copy_block: dict[str, Any] | None = None  # fact-checked Copywriter output, kept so facts can be rebuilt around it
    overrides: dict[str, Any] = Field(default_factory=dict)  # owner choices that survive rebuilds (photo, crop)


class Page(BaseModel):
    slug: str
    title: str
    sections: list[Section]


class Seo(BaseModel):
    title: str
    description: str
    jsonld: dict[str, Any]
    og_image: str | None = None
    canonical: str | None = None


class Cta(BaseModel):
    type: Literal["call", "whatsapp", "booking", "directions", "form"]
    label: str
    href: str


class RationaleItem(BaseModel):
    section_id: str
    because: str
    profile_refs: list[str] = Field(default_factory=list)
    uses_owner_words: bool = False


class SiteStats(BaseModel):
    quote_reuse_rate: float = 0.0  # share of hero/about copy fields that contain a verbatim owner quote
    must_have_coverage: float = 0.0
    fabrications: int = 0  # deterministic FactChecker violations left in the final spec (must be 0)
    caught_claims: int = 0  # violations/flags found before rewriting
    rewritten_sections: list[str] = Field(default_factory=list)
    removed_claims: list[str] = Field(default_factory=list)
    contrast_violations: list[str] = Field(default_factory=list)
    placeholders: list[str] = Field(default_factory=list)
    stock_images: int = 0
    latency_ms: int = 0


class SiteSpec(BaseModel):
    business_id: str
    business_name: str
    category: str
    theme: Theme
    language: Literal["en", "hi"] = "en"
    pages: list[Page]
    seo: Seo
    primary_cta: Cta
    rationale: list[RationaleItem] = Field(default_factory=list)
    stats: SiteStats = Field(default_factory=SiteStats)
    profile_version: int = 0
    api_url: str = ""

    def all_sections(self) -> list[Section]:
        return [s for p in self.pages for s in p.sections]

    def section(self, section_id: str) -> Section | None:
        return next((s for s in self.all_sections() if s.id == section_id), None)

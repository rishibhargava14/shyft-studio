"""Structured outputs for every ADK agent. Kept flat and explicit so Gemini/OpenAI/Anthropic schema modes accept them."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

# ---- SitePlanner ----


class PlannedSection(BaseModel):
    type: str
    variant: str
    because: str = Field(description="One sentence, addressed to the owner, citing what they told us")
    profile_refs: list[str] = Field(default_factory=list)


class PlannedPage(BaseModel):
    slug: str
    title: str
    sections: list[PlannedSection]


class SitePlan(BaseModel):
    pages: list[PlannedPage]
    primary_cta: Literal["call", "whatsapp", "booking", "directions", "form"]


# ---- Copywriter ----


class CopyField(BaseModel):
    key: str = Field(description="headline | subheadline | body | intro | cta_label | title | quote_id")
    text: str
    provenance: list[str] = Field(default_factory=list, description="Profile field paths this text relies on")
    uses_owner_quote: str | None = Field(default=None, description="id of the owner quote reused verbatim, if any")


class FaqDraft(BaseModel):
    question: str
    answer: str
    provenance: list[str] = Field(default_factory=list)


class SectionCopy(BaseModel):
    fields: list[CopyField]
    faq: list[FaqDraft] = Field(default_factory=list)


# ---- FactChecker (LLM pass) ----


class ClaimFlag(BaseModel):
    key: str
    claim: str
    reason: str


class ClaimReview(BaseModel):
    flags: list[ClaimFlag] = Field(default_factory=list)


# ---- SEO ----


class SeoCopy(BaseModel):
    title: str = Field(max_length=70)
    description: str = Field(max_length=170)


# ---- Interview: voice/story extraction ----


class VoiceExtraction(BaseModel):
    quotable_lines: list[str] = Field(default_factory=list, description="Exact substrings of the transcript, <= 20 words")
    differentiators: list[str] = Field(default_factory=list)
    audience_reasons: list[str] = Field(default_factory=list)
    origin: str | None = None
    year_started: int | None = None
    offerings_mentioned: list[str] = Field(default_factory=list)


class TaglineOption(BaseModel):
    text: str
    style: Literal["warm", "crisp", "playful", "premium"]


class TaglinePair(BaseModel):
    a: TaglineOption
    b: TaglineOption


# ---- Vision ----


class ExtractedItem(BaseModel):
    name: str
    price: float | None = None
    price_max: float | None = None
    category: str | None = None


class PhotoExtraction(BaseModel):
    kind: Literal["menu", "rate_card", "visiting_card", "storefront", "product", "logo", "interior", "team", "other"]
    items: list[ExtractedItem] = Field(default_factory=list)
    business_name: str | None = None
    phone: str | None = None
    email: str | None = None
    address: str | None = None
    instagram: str | None = None
    caption: str | None = None
    tags: list[str] = Field(default_factory=list)


# ---- UpdateInterpreter ----


class OfferingDraft(BaseModel):
    name: str
    price: float | None = None
    price_max: float | None = None
    description: str | None = None
    category: str | None = None


class ExceptionDraft(BaseModel):
    start_date: str = Field(description="YYYY-MM-DD")
    end_date: str = Field(description="YYYY-MM-DD")
    closed: bool = True
    open: str | None = None
    close: str | None = None
    reason: str | None = None


class ChangeOp(BaseModel):
    op: Literal[
        "add_offering",
        "update_offering_price",
        "remove_offering",
        "add_hours_exception",
        "add_differentiator",
        "add_faq",
        "set_contact",
    ]
    offering: OfferingDraft | None = None
    target_name: str | None = Field(default=None, description="Existing offering name for update/remove")
    exception: ExceptionDraft | None = None
    text: str | None = None
    faq_question: str | None = None
    faq_answer: str | None = None
    contact_field: Literal["phone", "whatsapp", "email", "instagram"] | None = None
    attach_photo: bool = False


class UpdateProposal(BaseModel):
    intent: Literal["change", "unclear", "not_an_update"]
    ops: list[ChangeOp] = Field(default_factory=list)
    clarifying_question: str | None = None
    clarifying_options: list[str] = Field(default_factory=list)

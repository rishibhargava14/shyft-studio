"""Business Profile (§3.1, §3.2): the single source of truth. Every attribute is a ProfileField."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from enum import StrEnum
from typing import Any, Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")

Source = Literal["lookup", "photo_extraction", "answer", "voice_note", "inferred", "owner_edit", "chat_update"]


def utcnow() -> datetime:
    return datetime.now(UTC)


def short_id(prefix: str = "") -> str:
    return f"{prefix}{uuid.uuid4().hex[:6]}"


class ProfileField(BaseModel, Generic[T]):
    value: T | None = None
    confidence: float = Field(default=0.0, ge=0, le=1)
    source: Source = "inferred"
    evidence: str | None = None
    updated_at: datetime = Field(default_factory=utcnow)
    confirmed_by_owner: bool = False


PF = ProfileField


class Category(StrEnum):
    bakery_cafe = "bakery_cafe"
    salon_spa = "salon_spa"
    home_services = "home_services"
    clinic = "clinic"
    tutor_coaching = "tutor_coaching"
    other = "other"


class Goal(StrEnum):
    calls = "calls"
    whatsapp_orders = "whatsapp_orders"
    bookings = "bookings"
    walk_ins = "walk_ins"
    enquiries_form = "enquiries_form"


# ---------- value objects ----------


class Coords(BaseModel):
    lat: float
    lng: float


class TimeRange(BaseModel):
    open: str  # "08:00"
    close: str  # "21:30"


DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


class WeeklySchedule(BaseModel):
    mon: list[TimeRange] = Field(default_factory=list)
    tue: list[TimeRange] = Field(default_factory=list)
    wed: list[TimeRange] = Field(default_factory=list)
    thu: list[TimeRange] = Field(default_factory=list)
    fri: list[TimeRange] = Field(default_factory=list)
    sat: list[TimeRange] = Field(default_factory=list)
    sun: list[TimeRange] = Field(default_factory=list)


class HoursException(BaseModel):
    id: str = Field(default_factory=lambda: short_id("hx_"))
    start_date: date
    end_date: date
    closed: bool = True
    ranges: list[TimeRange] = Field(default_factory=list)
    reason: str | None = None
    auto_expire: bool = True


class Price(BaseModel):
    type: Literal["exact", "range", "on_request"] = "on_request"
    amount: float | None = None
    min: float | None = None
    max: float | None = None
    currency: str = "INR"
    unit: str | None = None  # "per kg", "per visit"


class Offering(BaseModel):
    id: str = Field(default_factory=lambda: short_id("o_"))
    name: str
    description: str | None = None
    price: Price = Field(default_factory=Price)
    category: str | None = None
    is_bestseller: bool = False
    photo_ids: list[str] = Field(default_factory=list)
    source: Source = "answer"
    price_confirmed_at: datetime | None = None


class Reason(BaseModel):
    id: str = Field(default_factory=lambda: short_id("r_"))
    text: str
    source: Source = "answer"
    evidence: str | None = None


class Quote(BaseModel):
    id: str = Field(default_factory=lambda: short_id("q_"))
    text: str
    source_kind: Literal["voice_note", "answer"] = "voice_note"
    source_id: str  # interview turn id / asset id


class VoiceSliders(BaseModel):
    """0.0 = left pole, 1.0 = right pole."""

    warm_formal: float = 0.5
    playful_serious: float = 0.5
    traditional_modern: float = 0.5
    budget_premium: float = 0.5


class PhotoRef(BaseModel):
    asset_id: str
    tags: list[str] = Field(default_factory=list)
    caption: str | None = None
    is_stock: bool = False


class Review(BaseModel):
    id: str = Field(default_factory=lambda: short_id("rv_"))
    author: str
    rating: float | None = None
    text: str
    date: str | None = None
    source: Literal["google", "owner"] = "google"


class FaqItem(BaseModel):
    id: str = Field(default_factory=lambda: short_id("f_"))
    question: str
    answer: str
    source: Source = "answer"


# ---------- sections ----------


class Identity(BaseModel):
    name: PF[str] = Field(default_factory=PF[str])
    category: PF[Category] = Field(default_factory=PF[Category])
    subcategory: PF[str] = Field(default_factory=PF[str])
    tagline_candidates: PF[list[str]] = Field(default_factory=PF[list[str]])
    tagline: PF[str] = Field(default_factory=PF[str])
    year_started: PF[int] = Field(default_factory=PF[int])
    owner_name: PF[str] = Field(default_factory=PF[str])
    languages_spoken: PF[list[str]] = Field(default_factory=PF[list[str]])


class Location(BaseModel):
    address: PF[str] = Field(default_factory=PF[str])
    city: PF[str] = Field(default_factory=PF[str])
    coords: PF[Coords] = Field(default_factory=PF[Coords])
    service_area: PF[list[str]] = Field(default_factory=PF[list[str]])
    landmark_notes: PF[str] = Field(default_factory=PF[str])
    parking_notes: PF[str] = Field(default_factory=PF[str])


class Contact(BaseModel):
    phone: PF[str] = Field(default_factory=PF[str])
    whatsapp: PF[str] = Field(default_factory=PF[str])
    email: PF[str] = Field(default_factory=PF[str])
    instagram: PF[str] = Field(default_factory=PF[str])
    google_maps_url: PF[str] = Field(default_factory=PF[str])
    website: PF[str] = Field(default_factory=PF[str])


class Hours(BaseModel):
    weekly: PF[WeeklySchedule] = Field(default_factory=PF[WeeklySchedule])
    exceptions: PF[list[HoursException]] = Field(default_factory=PF[list[HoursException]])


class Audience(BaseModel):
    description: PF[str] = Field(default_factory=PF[str])
    reasons: PF[list[Reason]] = Field(default_factory=PF[list[Reason]])


class Story(BaseModel):
    origin: PF[str] = Field(default_factory=PF[str])
    differentiators: PF[list[str]] = Field(default_factory=PF[list[str]])
    owner_quotes: PF[list[Quote]] = Field(default_factory=PF[list[Quote]])


class Voice(BaseModel):
    sliders: PF[VoiceSliders] = Field(default_factory=PF[VoiceSliders])
    tagline_style: PF[str] = Field(default_factory=PF[str])


class Visual(BaseModel):
    logo_asset_id: PF[str] = Field(default_factory=PF[str])
    brand_colors: PF[list[str]] = Field(default_factory=PF[list[str]])
    photos: PF[list[PhotoRef]] = Field(default_factory=PF[list[PhotoRef]])
    theme_family_pref: PF[dict[str, float]] = Field(default_factory=PF[dict[str, float]])


class Proof(BaseModel):
    reviews: PF[list[Review]] = Field(default_factory=PF[list[Review]])
    rating: PF[float] = Field(default_factory=PF[float])
    review_count: PF[int] = Field(default_factory=PF[int])
    certifications: PF[list[str]] = Field(default_factory=PF[list[str]])
    years_in_business: PF[int] = Field(default_factory=PF[int])
    notable_customers: PF[list[str]] = Field(default_factory=PF[list[str]])


class SitePreferences(BaseModel):
    languages: PF[list[str]] = Field(default_factory=PF[list[str]])
    pages_wanted: PF[list[str]] = Field(default_factory=PF[list[str]])
    hidden_sections: PF[list[str]] = Field(default_factory=PF[list[str]])


class BusinessProfile(BaseModel):
    model_config = ConfigDict(validate_assignment=False)

    identity: Identity = Field(default_factory=Identity)
    location: Location = Field(default_factory=Location)
    contact: Contact = Field(default_factory=Contact)
    hours: Hours = Field(default_factory=Hours)
    offerings: PF[list[Offering]] = Field(default_factory=PF[list[Offering]])
    primary_goal: PF[Goal] = Field(default_factory=PF[Goal])
    secondary_goal: PF[Goal] = Field(default_factory=PF[Goal])
    audience: Audience = Field(default_factory=Audience)
    story: Story = Field(default_factory=Story)
    voice: Voice = Field(default_factory=Voice)
    visual: Visual = Field(default_factory=Visual)
    proof: Proof = Field(default_factory=Proof)
    faq: PF[list[FaqItem]] = Field(default_factory=PF[list[FaqItem]])
    site_preferences: SitePreferences = Field(default_factory=SitePreferences)


class ProposedField(BaseModel):
    """What an enricher proposes. Applied to the profile with its source + confidence."""

    path: str
    value: Any
    source: Source
    confidence: float
    evidence: str | None = None
    label: str | None = None
    mode: Literal["set", "append"] = "set"

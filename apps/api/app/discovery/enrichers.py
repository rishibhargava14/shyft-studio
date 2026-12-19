"""Discovery enrichers (§4). Each returns ProposedFields; the caller applies them to the profile."""

from __future__ import annotations

import logging
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

import httpx
from bs4 import BeautifulSoup
from sqlalchemy.orm import Session

from app.agents.runtime import AgentContext, run_structured
from app.config import get_settings
from app.credentials import resolve
from app.fixtures import find_by_url, guess_category
from app.models import Asset, Business
from app.netguard import UnsafeURL, safe_get
from app.providers.places import PlaceResult, places_provider
from app.providers.vision import vision_provider
from app.schemas.agent_io import PhotoExtraction
from app.schemas.profile import (
    DAYS,
    Offering,
    PhotoRef,
    Price,
    ProposedField,
    Review,
    TimeRange,
    WeeklySchedule,
    utcnow,
)
from app.services import assets as asset_svc
from app.services import imagegen

log = logging.getLogger("dukaan.discovery")
LOOKUP_CONF = 0.7
PHOTO_CONF = 0.8


@dataclass
class DiscoveryInput:
    name: str | None = None
    city: str | None = None
    link: str | None = None
    instagram: str | None = None
    notes: list[str] = field(default_factory=list)  # human-readable things to tell the owner

    @property
    def maps_url(self) -> str | None:
        if self.link and re.search(r"(maps\.google|goo\.gl/maps|maps\.app\.goo\.gl|google\.[a-z.]+/maps)", self.link):
            return self.link
        return None

    @property
    def website_url(self) -> str | None:
        if self.link and not self.maps_url and "instagram.com" not in self.link:
            return self.link if self.link.startswith("http") else f"https://{self.link}"
        return None

    @property
    def instagram_handle(self) -> str | None:
        raw = self.instagram or (self.link if self.link and "instagram.com" in self.link else None)
        if not raw:
            return None
        m = re.search(r"instagram\.com/([A-Za-z0-9_.]+)", raw)
        handle = m.group(1) if m else raw.strip().lstrip("@")
        return "@" + handle if re.fullmatch(r"[A-Za-z0-9_.]{1,30}", handle) else None


class Enricher(ABC):
    name = "base"

    @abstractmethod
    async def run(self, db: Session, business: Business, inp: DiscoveryInput, ctx: AgentContext) -> list[ProposedField]:
        ...


def _weekly_from_places(hours: dict[str, list[list[str]]]) -> WeeklySchedule:
    return WeeklySchedule(**{d: [TimeRange(open=o, close=c) for o, c in hours.get(d, [])] for d in DAYS})


class GooglePlacesEnricher(Enricher):
    name = "google_places"

    async def run(self, db, business, inp, ctx):
        provider = places_provider(resolve(db, business.owner_id, "places"))
        place: PlaceResult | None = await provider.lookup(inp.name, inp.city, inp.maps_url)
        if place is None:
            return []
        ev = f"google_places:{place.place_id}"
        P = lambda path, value, conf=LOOKUP_CONF, mode="set": ProposedField(  # noqa: E731
            path=path, value=value, source="lookup", confidence=conf, evidence=ev, mode=mode
        )
        found = place.fixture_id is not None or not provider.__class__.__name__.startswith("Mock")
        out = [P("identity.name", place.name, 0.9 if found else 0.6)]
        category = place.category if place.category != "other" else guess_category(place.name)
        out.append(P("identity.category", category, 0.75 if found else 0.4))
        if not found:
            inp.notes.append("We couldn't find you on Google, so we'll ask a few more questions.")
            if inp.city:
                out.append(ProposedField(path="location.city", value=inp.city, source="answer", confidence=1.0,
                                         evidence="typed by owner"))
            return out
        if place.address:
            out.append(P("location.address", place.address))
        if place.city or inp.city:
            out.append(P("location.city", place.city or inp.city, 0.9))
        if place.coords:
            out.append(P("location.coords", place.coords, 0.9))
        if place.phone:
            out.append(P("contact.phone", place.phone))
        if place.google_maps_url:
            out.append(P("contact.google_maps_url", place.google_maps_url, 0.95))
        if place.website:
            out.append(P("contact.website", place.website))
        if place.hours:
            out.append(P("hours.weekly", _weekly_from_places(place.hours).model_dump()))
        if place.rating is not None:
            out.append(P("proof.rating", place.rating, 0.95))
        if place.review_count is not None:
            out.append(P("proof.review_count", place.review_count, 0.95))
        if place.reviews:
            reviews = [Review(source="google", **{k: r.get(k) for k in ("author", "rating", "text", "date")}).model_dump()
                       for r in place.reviews[:8]]
            out.append(P("proof.reviews", reviews, 0.95, "append"))
        photo_refs = []
        for i, ph in enumerate(place.photos[:6]):
            if ph.url:
                try:
                    data = (await safe_get(ph.url, timeout=20, max_bytes=10_000_000)).body
                except (UnsafeURL, httpx.HTTPError):
                    continue
            else:  # mock fixture: synthetic placeholder image standing in for the Google photo
                data = imagegen.scene(ph.tag, ph.caption or place.name, f"{place.place_id}-{i}")
            a = asset_svc.store_image(db, business.id, data, f"google_{i}.jpg", tags=[ph.tag],
                                      attribution=ph.attribution or "Photo from Google")
            photo_refs.append(PhotoRef(asset_id=a.id, tags=[ph.tag], caption=ph.caption).model_dump())
        if photo_refs:
            out.append(P("visual.photos", photo_refs, 0.6, "append"))
        return out


class WebsiteEnricher(Enricher):
    """Fetch an existing website and pull contact details, an about blurb and services."""

    name = "website"
    MAX_BYTES = 2_000_000

    async def _fetch(self, url: str) -> str | None:
        if get_settings().mock_mode:
            g = find_by_url(url)
            return (g or {}).get("website", {}).get("html")
        try:  # owner-supplied URL: SSRF-guarded (public IPs only, redirects re-checked, size capped)
            r = await safe_get(url, timeout=12, max_bytes=self.MAX_BYTES,
                               headers={"User-Agent": "DukaanSitesBot/1.0 (+site import)"})
            if r.status_code != 200 or "html" not in r.content_type:
                return None
            return r.text
        except (UnsafeURL, httpx.HTTPError):
            return None

    async def run(self, db, business, inp, ctx):
        url = inp.website_url
        if not url:
            return []
        html = await self._fetch(url)
        ev = f"website:{url}"
        out = [ProposedField(path="contact.website", value=url, source="answer", confidence=1.0, evidence="typed by owner")]
        if not html:
            inp.notes.append("We couldn't read your website, so we'll ask instead.")
            return out
        soup = BeautifulSoup(html, "html.parser")
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()
        tel = next((a["href"][4:] for a in soup.select('a[href^="tel:"]')), None)
        mail = next((a["href"][7:].split("?")[0] for a in soup.select('a[href^="mailto:"]')), None)
        insta = next((a["href"] for a in soup.select('a[href*="instagram.com/"]')), None)
        if tel:
            out.append(ProposedField(path="contact.phone", value=tel.strip(), source="lookup", confidence=0.7, evidence=ev))
        if mail:
            out.append(ProposedField(path="contact.email", value=mail.strip(), source="lookup", confidence=0.7, evidence=ev))
        if insta and (h := DiscoveryInput(instagram=insta).instagram_handle):
            out.append(ProposedField(path="contact.instagram", value=h, source="lookup", confidence=0.7, evidence=ev))
        text = " ".join(soup.get_text(" ").split())[:6000]
        from app.schemas.agent_io import VoiceExtraction  # reuse: differentiators / offerings / origin

        extracted = await run_structured(
            "website_extractor", "website_extractor", VoiceExtraction, {"url": url, "text": text}, ctx
        )
        if extracted.offerings_mentioned:
            items = [Offering(name=n, source="lookup").model_dump() for n in extracted.offerings_mentioned[:20]]
            out.append(ProposedField(path="offerings", value=items, source="lookup", confidence=0.5, evidence=ev, mode="append"))
        if extracted.origin:
            out.append(ProposedField(path="story.origin", value=extracted.origin, source="lookup", confidence=0.5, evidence=ev))
        if extracted.differentiators:
            out.append(ProposedField(path="story.differentiators", value=extracted.differentiators[:5], source="lookup",
                                     confidence=0.5, evidence=ev, mode="append"))
        return out


class InstagramEnricher(Enricher):
    """We never scrape Instagram (§4.4). We store the handle and ask for screenshots instead."""

    name = "instagram"

    async def run(self, db, business, inp, ctx):
        handle = inp.instagram_handle
        if not handle:
            return []
        inp.notes.append("Add screenshots of your Instagram posts and we'll read prices and photos from them.")
        return [ProposedField(path="contact.instagram", value=handle, source="answer", confidence=1.0,
                              evidence="typed by owner")]


class PhotoExtractionEnricher:
    """Vision on one uploaded image: classify, extract items/contacts, colours."""

    name = "photo_extraction"

    async def run_on_asset(self, db: Session, business: Business, asset: Asset, raw: bytes, ctx: AgentContext,
                           business_name: str | None, category: str | None) -> tuple[PhotoExtraction, list[ProposedField]]:
        ext = await vision_provider(ctx).extract(raw, asset.content_type, asset.original_name or "", business_name,
                                                 category, ctx)
        kind_label = {"menu": "menu photo", "rate_card": "rate card", "visiting_card": "visiting card",
                      "storefront": "shop photo", "logo": "logo", "product": "product photo"}.get(ext.kind, "photo")
        ev = f"photo:{asset.id}:{ext.kind}"
        P = lambda path, value, conf=PHOTO_CONF, mode="set": ProposedField(  # noqa: E731
            path=path, value=value, source="photo_extraction", confidence=conf, evidence=ev, mode=mode, label=kind_label
        )
        out: list[ProposedField] = []
        if ext.kind in ("menu", "rate_card") and ext.items:
            now = utcnow().isoformat()
            items = []
            for it in ext.items:
                if it.price is not None and it.price_max:
                    price = Price(type="range", min=it.price, max=it.price_max)
                elif it.price is not None:
                    price = Price(type="exact", amount=it.price)
                else:
                    price = Price(type="on_request")
                items.append(Offering(name=it.name, price=price, category=it.category, source="photo_extraction",
                                      price_confirmed_at=now if it.price is not None else None).model_dump(mode="json"))
            out.append(P("offerings", items, mode="append"))
        if ext.phone:
            out.append(P("contact.phone", ext.phone))
        if ext.email:
            out.append(P("contact.email", ext.email))
        if ext.address:
            out.append(P("location.address", ext.address, 0.75))
        if ext.instagram:
            out.append(P("contact.instagram", "@" + ext.instagram.lstrip("@")))
        if ext.business_name and not business_name:
            out.append(P("identity.name", ext.business_name, 0.6))
        photo_tags = [t for t in (ext.tags or [ext.kind]) if t in ("storefront", "product", "interior", "team")]
        if ext.kind == "logo":
            out.append(P("visual.logo_asset_id", asset.id, 0.9))
            colors = [c for c in asset.dominant_colors if not _near_white_or_black(c)][:3]
            if colors:
                out.append(P("visual.brand_colors", colors, 0.7))
        elif photo_tags:
            out.append(P("visual.photos", [PhotoRef(asset_id=asset.id, tags=photo_tags, caption=ext.caption).model_dump()],
                         0.9, "append"))
            if "storefront" in photo_tags:
                colors = [c for c in asset.dominant_colors if not _near_white_or_black(c)][:2]
                if colors:
                    out.append(P("visual.brand_colors", colors, 0.35))
        asset.tags = sorted(set((asset.tags or []) + photo_tags + ([ext.kind] if ext.kind else [])))
        asset.extraction = ext.model_dump()
        return ext, out


def _near_white_or_black(hex_color: str) -> bool:
    r, g, b = (int(hex_color[i: i + 2], 16) for i in (1, 3, 5))
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
    spread = max(r, g, b) - min(r, g, b)
    return lum > 235 or lum < 25 or spread < 18


ENRICHERS: list[Enricher] = [GooglePlacesEnricher(), WebsiteEnricher(), InstagramEnricher()]


def describe_source(source: str, evidence: str | None) -> str:
    ev = evidence or ""
    if ev.startswith("google_places"):
        return "from Google"
    if ev.startswith("website"):
        return "from your website"
    if ev.startswith("photo:"):
        kind = ev.split(":")[-1]
        return {"menu": "from your menu photo", "rate_card": "from your rate card", "visiting_card": "from your visiting card",
                "storefront": "from your shop photo", "logo": "from your logo"}.get(kind, "from your photo")
    return {"answer": "you told us", "voice_note": "from your voice note", "owner_edit": "you edited",
            "chat_update": "from your message", "inferred": "our guess", "lookup": "looked up",
            "photo_extraction": "from your photo"}.get(source, source)


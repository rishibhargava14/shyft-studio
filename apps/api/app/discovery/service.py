"""Discovery orchestration + the "Here's what we found" review payload and actions."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.runtime import AgentContext
from app.discovery.enrichers import ENRICHERS, DiscoveryInput, PhotoExtractionEnricher, describe_source
from app.models import Asset, Business
from app.profile import paths
from app.profile.service import load_profile, save_profile
from app.schemas.profile import BusinessProfile, ProposedField
from app.services.assets import asset_url

AREAS: list[tuple[str, str, list[str]]] = [
    ("basics", "Basics", ["identity.name", "identity.category"]),
    ("contact", "Contact", ["contact.phone", "contact.whatsapp", "contact.email", "contact.instagram", "contact.website"]),
    ("location", "Location", ["location.address", "location.city", "contact.google_maps_url"]),
    ("hours", "Hours", ["hours.weekly"]),
    ("offerings", "Menu, services & prices", ["offerings"]),
    ("photos", "Photos & colours", ["visual.photos", "visual.logo_asset_id", "visual.brand_colors"]),
    ("reviews", "Reviews", ["proof.rating", "proof.review_count", "proof.reviews"]),
    ("story", "Your story", ["story.origin", "story.differentiators"]),
]
LABELS = {
    "identity.name": "Business name", "identity.category": "Type of business", "contact.phone": "Phone",
    "contact.whatsapp": "WhatsApp", "contact.email": "Email", "contact.instagram": "Instagram",
    "contact.website": "Website", "location.address": "Address", "location.city": "City",
    "contact.google_maps_url": "Google Maps link", "hours.weekly": "Opening hours", "offerings": "Items & prices",
    "visual.photos": "Photos", "visual.logo_asset_id": "Logo", "visual.brand_colors": "Brand colours",
    "proof.rating": "Google rating", "proof.review_count": "Number of reviews", "proof.reviews": "Reviews",
    "story.origin": "How you started", "story.differentiators": "What makes you different",
}
CATEGORY_LABELS = {
    "bakery_cafe": "Bakery / Café", "salon_spa": "Salon / Spa", "home_services": "Home services",
    "clinic": "Clinic", "tutor_coaching": "Tutor / Coaching", "other": "Other",
}


def apply_proposals(profile: BusinessProfile, proposals: list[ProposedField]) -> int:
    n = 0
    for p in proposals:
        try:
            paths.apply_proposal(profile, p)
            n += 1
        except (paths.PathError, ValueError):
            continue
    return n


async def run_discovery(db: Session, business: Business, inp: DiscoveryInput, ctx: AgentContext) -> list[str]:
    profile = load_profile(db, business)
    if inp.name:
        paths.set_field(profile, "identity.name", inp.name.strip(), "answer", 0.9, "typed by owner")
    for enricher in ENRICHERS:
        proposals = await enricher.run(db, business, inp, ctx)
        apply_proposals(profile, proposals)
    save_profile(db, business, profile, "discovery")
    return inp.notes


async def extract_photo(db: Session, business: Business, asset: Asset, raw: bytes, ctx: AgentContext) -> dict[str, Any]:
    profile = load_profile(db, business)
    ext, proposals = await PhotoExtractionEnricher().run_on_asset(
        db, business, asset, raw, ctx, profile.identity.name.value, str(profile.identity.category.value or "") or None
    )
    apply_proposals(profile, proposals)
    save_profile(db, business, profile, f"photo extraction ({ext.kind})")
    return {"kind": ext.kind, "fields": [p.path for p in proposals], "items": len(ext.items)}


def _display(db: Session, path: str, value: Any) -> Any:
    if path == "identity.category":
        return CATEGORY_LABELS.get(str(value), str(value))
    if path == "visual.photos":
        ids = [p["asset_id"] for p in value]
        assets = {a.id: a for a in db.scalars(select(Asset).where(Asset.id.in_(ids)))}
        return [{"asset_id": p["asset_id"], "tags": p.get("tags", []), "caption": p.get("caption"),
                 "url": asset_url(assets[p["asset_id"]], 400) if p["asset_id"] in assets else None,
                 "attribution": assets[p["asset_id"]].attribution if p["asset_id"] in assets else None}
                for p in value]
    if path == "visual.logo_asset_id":
        a = db.get(Asset, value)
        return {"asset_id": value, "url": asset_url(a, 400) if a else None}
    return value


def review_payload(db: Session, business: Business) -> dict[str, Any]:
    profile = load_profile(db, business)
    groups = []
    for key, title, field_paths in AREAS:
        cards = []
        for path in field_paths:
            f = paths.get_field(profile, path)
            raw = f.model_dump(mode="json")["value"]
            if raw in (None, "", [], {}):
                continue
            if path == "hours.weekly" and not any(raw.values()):
                continue
            cards.append({
                "path": path, "label": LABELS.get(path, path), "value": raw, "display": _display(db, path, raw),
                "source": f.source, "badge": describe_source(f.source, f.evidence), "confidence": f.confidence,
                "confirmed": f.confirmed_by_owner, "item_list": isinstance(raw, list) and bool(raw) and isinstance(raw[0], dict)
                and "id" in raw[0],
            })
        if cards:
            groups.append({"key": key, "title": title, "cards": cards})
    unconfirmed = sum(1 for g in groups for c in g["cards"] if not c["confirmed"])
    return {"groups": groups, "unconfirmed": unconfirmed, "profile_version": business.current_profile_version}


class ReviewAction(BaseModel):
    path: str
    item_id: str | None = None
    value: Any | None = None


def apply_review_action(db: Session, business: Business, action: str, body: ReviewAction) -> None:
    profile = load_profile(db, business)
    f = paths.get_field(profile, body.path) if action != "confirm_all" else None
    if action == "confirm":
        if body.item_id:
            raise ValueError("confirm applies to a whole card")
        paths.set_field(profile, body.path, f.model_dump(mode="json")["value"], f.source, 1.0, f.evidence, True)
    elif action == "fix":
        if body.item_id:
            paths.update_item(profile, body.path, body.item_id, body.value or {}, "owner_edit")
        else:
            paths.set_field(profile, body.path, body.value, "owner_edit", 1.0, "fixed by owner", True)
    elif action == "remove":
        if body.item_id:
            paths.remove_item(profile, body.path, body.item_id, "owner_edit")
        else:
            paths.set_field(profile, body.path, None, "owner_edit", 0.0, "removed by owner", True)
    elif action == "confirm_all":
        for _, _, field_paths in AREAS:
            for p in field_paths:
                ff = paths.get_field(profile, p)
                if ff.value not in (None, "", []) and not ff.confirmed_by_owner:
                    paths.set_field(profile, p, ff.model_dump(mode="json")["value"], ff.source, 1.0, ff.evidence, True)
    else:
        raise ValueError(f"unknown action {action}")
    save_profile(db, business, profile, f"discovery review: {action} {body.path}")

"""Image selection (§6.3): owner photos → Google photos (attributed) → abstract stock textures (marked is_stock).

Never generates pictures of the owner's products, premises or people. Works on plain snapshots so no DB
transaction stays open while agents run.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.orm import Session

from app.models import Asset
from app.schemas.profile import BusinessProfile

ORIGIN_RANK = {"owner": 0, "google": 1, "stock": 2}

# Which photo makes the best first impression, per category.
HERO_TAGS: dict[str, list[str]] = {
    "bakery_cafe": ["product", "storefront", "interior", "team"],
    "salon_spa": ["interior", "team", "product", "storefront"],
    "home_services": ["team", "storefront", "product", "interior"],
    "clinic": ["interior", "storefront", "team"],
    "tutor_coaching": ["interior", "team", "storefront"],
    "other": ["storefront", "product", "interior", "team"],
}
NOT_DISPLAY = {"menu", "rate_card", "visiting_card", "logo"}


@dataclass
class Photo:
    asset_id: str
    src: str
    srcset: str
    width: int | None
    height: int | None
    tags: list[str]
    quality: float
    origin: str  # owner | google | stock
    attribution: str | None = None
    caption: str | None = None

    def img(self, alt: str) -> dict[str, Any]:
        return {
            "src": self.src, "srcset": self.srcset, "alt": alt, "width": self.width, "height": self.height,
            "is_stock": self.origin == "stock", "attribution": self.attribution if self.origin != "owner" else None,
            "asset_id": self.asset_id,
        }


def _origin(asset: Asset) -> str:
    if asset.is_stock:
        return "stock"
    if asset.attribution and "google" in asset.attribution.lower():
        return "google"
    return "owner"


def snapshot(asset: Asset, caption: str | None = None, tags: list[str] | None = None) -> Photo:
    from app.services.assets import asset_srcset, asset_url

    return Photo(
        asset_id=asset.id, src=asset_url(asset, 800), srcset=asset_srcset(asset), width=asset.width, height=asset.height,
        tags=list(dict.fromkeys((tags or []) + list(asset.tags or []))), quality=float(asset.quality_score or 0.5),
        origin=_origin(asset), attribution=asset.attribution, caption=caption,
    )


def load_photos(db: Session, profile: BusinessProfile) -> list[Photo]:
    """Display-worthy photos from the profile (menus, cards and logos are sources of facts, not pictures)."""
    out: list[Photo] = []
    seen: set[str] = set()
    for ref in profile.visual.photos.value or []:
        if ref.asset_id in seen:
            continue
        a = db.get(Asset, ref.asset_id)
        if a is None or a.kind != "image":
            continue
        tags = list(ref.tags or [])
        if set(tags + list(a.tags or [])) & NOT_DISPLAY and not set(tags) & {"storefront", "product", "interior", "team"}:
            continue
        seen.add(a.id)
        out.append(snapshot(a, ref.caption, tags))
    return out


@dataclass
class ImagePlan:
    hero: Photo | None = None
    about: Photo | None = None
    gallery: list[Photo] = field(default_factory=list)
    by_asset: dict[str, Photo] = field(default_factory=dict)
    stock_used: bool = False

    def credits(self, lang: str) -> list[str]:
        from app.sitegen.labels import L

        used = [p for p in [self.hero, self.about, *self.gallery] if p]
        out: list[str] = []
        for p in used:
            if p.origin == "google":
                c = L(lang, "google_photo")
            elif p.origin == "stock":
                c = p.attribution or "Stock photo"
            else:
                continue
            if c not in out:
                out.append(c)
        return out


def plan_images(photos: list[Photo], category: str) -> ImagePlan:
    tags_order = HERO_TAGS.get(category, HERO_TAGS["other"])

    def hero_score(p: Photo) -> float:
        tag_rank = min((tags_order.index(t) for t in p.tags if t in tags_order), default=len(tags_order))
        return ORIGIN_RANK[p.origin] * 1.0 + tag_rank * 0.35 - p.quality * 0.6

    ranked = sorted(photos, key=hero_score)
    plan = ImagePlan(by_asset={p.asset_id: p for p in photos})
    if ranked:
        plan.hero = ranked[0]
    rest = [p for p in ranked[1:]]
    about_pref = [p for p in rest if set(p.tags) & {"team", "interior", "storefront"}]
    plan.about = (about_pref or rest or [None])[0]
    plan.gallery = [p for p in ranked if p.origin != "stock"][:9]
    plan.stock_used = any(p.origin == "stock" for p in [plan.hero, plan.about] if p)
    return plan


async def stock_hero(db: Session, business_id: str, category: str, ctx) -> Photo | None:
    """Last resort when the owner and Google gave us no photos: an abstract texture, clearly marked as stock."""
    from app.credentials import resolve
    from app.providers.stock import stock_provider
    from app.services.assets import store_image

    cred = resolve(db, ctx.owner_id, "stock")
    try:
        results = await stock_provider(cred).search(f"{category.replace('_', ' ')} texture", 1)
    except Exception:  # pragma: no cover - network
        return None
    if not results or not results[0].data:
        return None
    asset = store_image(db, business_id, results[0].data, "stock.jpg", tags=["texture"], is_stock=True,
                        attribution=results[0].attribution)
    return snapshot(asset, None, ["texture"])

"""Publishing & handover: publish/unpublish, slugs, custom domains, launch kit, exports, public site reads."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.deps import owned_business
from app.models import AnalyticsEvent, Business, Publication, SiteSpecVersion
from app.profile.service import load_profile
from app.providers.dns import cname_target
from app.security import rate_limiter
from app.services import publishing as pubsvc
from app.services.publishing import PublishError
from app.sitegen.live import resolve_live

router = APIRouter(tags=["publishing"])


class PublishIn(BaseModel):
    slug: str | None = Field(default=None, max_length=40)


class DomainIn(BaseModel):
    domain: str | None = Field(default=None, max_length=253)


def _pub(db: Session, biz: Business) -> Publication | None:
    return db.scalar(select(Publication).where(Publication.business_id == biz.id))


def _spec_row(db: Session, business_id: str, version: int | None) -> SiteSpecVersion | None:
    if not version:
        return None
    return db.scalar(select(SiteSpecVersion).where(SiteSpecVersion.business_id == business_id,
                                                   SiteSpecVersion.version == version))


def publication_out(db: Session, biz: Business) -> dict[str, Any]:
    pub = _pub(db, biz)
    out: dict[str, Any] = {"published": False, "suggested_slug": pubsvc.suggest_slug(db, biz),
                           "current_version": biz.current_spec_version, "cname_target": cname_target()}
    if pub is None:
        return out
    url = pubsvc.public_url(pub)
    row = _spec_row(db, biz.id, pub.published_version or biz.current_spec_version)
    profile = load_profile(db, biz)
    out.update({
        "published": pub.published_version is not None, "slug": pub.slug, "url": url,
        "site_url": pubsvc.site_url(pub.slug), "published_version": pub.published_version,
        "published_at": pub.published_at.isoformat() if pub.published_at else None,
        "has_changes": pub.published_version is not None and pub.published_version != biz.current_spec_version,
        "custom_domain": pub.custom_domain, "domain_verified": pub.domain_verified,
        "domain_checked_at": pub.domain_checked_at.isoformat() if pub.domain_checked_at else None,
        "dns_records": pubsvc.dns_records(pub),
        "share": pubsvc.share_texts(row.spec, url, profile.location.city.value) if row else None,
        "og_image": pubsvc.og_url(pub), "qr_svg": f"{get_settings().api_url}/public/sites/{pub.slug}/qr.svg",
    })
    return out


def _guard(fn):
    try:
        return fn()
    except PublishError as exc:
        raise HTTPException(400, str(exc))


@router.get("/businesses/{business_id}/publication")
def get_publication(biz: Business = Depends(owned_business), db: Session = Depends(get_db)):
    return publication_out(db, biz)


@router.get("/businesses/{business_id}/slug-check")
def slug_check(slug: str, biz: Business = Depends(owned_business), db: Session = Depends(get_db)):
    s = slug.strip().lower()
    problem = pubsvc.slug_problem(db, s, biz.id)
    return {"slug": s, "ok": problem is None, "problem": problem, "url": pubsvc.site_url(s)}


@router.post("/businesses/{business_id}/publish")
def do_publish(body: PublishIn | None = None, biz: Business = Depends(owned_business), db: Session = Depends(get_db)):
    _guard(lambda: pubsvc.publish(db, biz, body.slug if body else None))
    db.commit()
    return publication_out(db, biz)


@router.post("/businesses/{business_id}/unpublish")
def do_unpublish(biz: Business = Depends(owned_business), db: Session = Depends(get_db)):
    pubsvc.unpublish(db, biz)
    db.commit()
    return publication_out(db, biz)


@router.put("/businesses/{business_id}/domain")
def put_domain(body: DomainIn, biz: Business = Depends(owned_business), db: Session = Depends(get_db)):
    _guard(lambda: pubsvc.set_domain(db, biz, body.domain))
    db.commit()
    return publication_out(db, biz)


@router.post("/businesses/{business_id}/domain/verify")
async def verify_domain(biz: Business = Depends(owned_business), db: Session = Depends(get_db)):
    pub = _pub(db, biz)
    if pub is None:
        raise HTTPException(400, "Publish your website first.")
    try:
        await pubsvc.verify_domain(db, pub)
    except PublishError as exc:
        raise HTTPException(400, str(exc))
    db.commit()
    return publication_out(db, biz)


@router.get("/businesses/{business_id}/export/data")
def export_data(biz: Business = Depends(owned_business), db: Session = Depends(get_db)):
    data = pubsvc.export_data(db, biz)
    name = pubsvc.slugify(biz.name or "my-business") or "my-business"
    return Response(json.dumps(data, ensure_ascii=False, indent=2), media_type="application/json",
                    headers={"Content-Disposition": f'attachment; filename="{name}-data.json"'})


# ---------------- public (no login): what the live site and the middleware read ----------------


def _published(db: Session, slug: str) -> tuple[Publication, SiteSpecVersion, Business]:
    pub = db.scalar(select(Publication).where(Publication.slug == slug.lower()))
    row = _spec_row(db, pub.business_id, pub.published_version) if pub else None
    if pub is None or row is None:
        raise HTTPException(404, "This website isn't published.")
    return pub, row, db.get(Business, pub.business_id)


@router.get("/public/sites/{slug}")
def public_site(slug: str, db: Session = Depends(get_db)):
    pub, row, biz = _published(db, slug)
    spec = dict(row.spec)
    url = pubsvc.public_url(pub)
    spec["api_url"] = get_settings().api_url
    spec["seo"] = {**spec["seo"], "canonical": url, "og_image": pubsvc.og_url(pub)}
    profile = load_profile(db, biz)
    return {"slug": pub.slug, "version": pub.published_version, "url": url, "spec": resolve_live(spec, profile),
            "share": pubsvc.share_texts(row.spec, url, profile.location.city.value),
            "hero_image": (row.spec.get("seo") or {}).get("og_image"), "tagline": profile.identity.tagline.value}


@router.get("/public/domains/{host}")
def public_domain(host: str, db: Session = Depends(get_db)):
    pub = db.scalar(select(Publication).where(Publication.custom_domain == host.lower().split(":")[0],
                                              Publication.domain_verified.is_(True)))
    if pub is None:
        raise HTTPException(404, "Unknown domain")
    return {"slug": pub.slug}


@router.get("/public/sites/{slug}/qr.svg")
def public_qr(slug: str, db: Session = Depends(get_db)):
    pub, _, _ = _published(db, slug)
    return Response(pubsvc.qr_svg(pubsvc.public_url(pub)), media_type="image/svg+xml",
                    headers={"Cache-Control": "public, max-age=300"})


EVENT_TYPES = {"page_view", "cta", "form_submit", "section_view"}


@router.post("/public/sites/{slug}/events", status_code=204)
async def public_event(slug: str, request: Request, db: Session = Depends(get_db)):
    """Analytics beacon from runtime.js: no cookies, no IPs stored, just (type, target, path, time)."""
    pub = db.scalar(select(Publication).where(Publication.slug == slug.lower()))
    client = request.client.host if request.client else "?"
    if pub is None or pub.published_version is None or not rate_limiter.allow("beacon", f"{client}:{slug}", 120, 60):
        return Response(status_code=204)
    try:  # sendBeacon posts text/plain
        data = json.loads((await request.body())[:2000] or b"{}")
    except ValueError:
        return Response(status_code=204)
    kind = str(data.get("type") or "")
    if kind in EVENT_TYPES:
        db.add(AnalyticsEvent(business_id=pub.business_id, type=kind, target=str(data.get("target") or "")[:64] or None,
                              path=str(data.get("path") or "")[:200] or None))
        db.commit()
    return Response(status_code=204)

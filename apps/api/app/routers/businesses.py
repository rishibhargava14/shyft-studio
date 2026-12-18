"""Businesses, profile, discovery, assets."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import agent_ctx, current_owner, owned_business
from app.discovery.enrichers import DiscoveryInput
from app.discovery.service import ReviewAction, apply_review_action, extract_photo, review_payload, run_discovery
from app.models import Asset, Business, Owner, Publication
from app.profile import paths
from app.profile.service import list_versions, load_profile, save_profile
from app.services import assets as asset_svc

router = APIRouter(prefix="/businesses", tags=["businesses"])


class CreateBusiness(BaseModel):
    name: str | None = Field(default=None, max_length=200)
    city: str | None = Field(default=None, max_length=100)
    link: str | None = Field(default=None, max_length=500)
    instagram: str | None = Field(default=None, max_length=100)

    @model_validator(mode="after")
    def need_something(self):
        if not (self.name or self.link):
            raise ValueError("Tell us your business name, or paste a link")
        return self


def business_out(db: Session, b: Business) -> dict[str, Any]:
    pub = db.scalar(select(Publication).where(Publication.business_id == b.id))
    return {
        "id": b.id, "name": b.name, "category": b.category, "profile_version": b.current_profile_version,
        "spec_version": b.current_spec_version,
        "publication": {"slug": pub.slug, "published_version": pub.published_version,
                        "custom_domain": pub.custom_domain, "domain_verified": pub.domain_verified} if pub else None,
    }


@router.get("")
def list_businesses(owner: Owner = Depends(current_owner), db: Session = Depends(get_db)):
    rows = db.scalars(select(Business).where(Business.owner_id == owner.id).order_by(Business.created_at)).all()
    return [business_out(db, b) for b in rows]


@router.post("")
async def create_business(body: CreateBusiness, owner: Owner = Depends(current_owner), db: Session = Depends(get_db)):
    biz = Business(owner_id=owner.id, name=(body.name or "My business").strip())
    db.add(biz)
    db.flush()
    inp = DiscoveryInput(name=body.name, city=body.city, link=body.link, instagram=body.instagram)
    notes = await run_discovery(db, biz, inp, agent_ctx(biz))
    db.commit()
    return {"business": business_out(db, biz), "notes": notes, "review": review_payload(db, biz)}


@router.get("/{business_id}")
def get_business(biz: Business = Depends(owned_business), db: Session = Depends(get_db)):
    return {**business_out(db, biz), "profile": load_profile(db, biz).model_dump(mode="json")}


@router.get("/{business_id}/profile")
def get_profile(biz: Business = Depends(owned_business), db: Session = Depends(get_db)):
    return {"version": biz.current_profile_version, "profile": load_profile(db, biz).model_dump(mode="json")}


@router.get("/{business_id}/profile/versions")
def profile_versions(biz: Business = Depends(owned_business), db: Session = Depends(get_db)):
    return [{"version": v.version, "reason": v.reason, "diff": v.diff, "created_at": v.created_at.isoformat()}
            for v in list_versions(db, biz.id)]


@router.get("/{business_id}/discovery")
def get_discovery(biz: Business = Depends(owned_business), db: Session = Depends(get_db)):
    return review_payload(db, biz)


@router.post("/{business_id}/discovery/{action}")
def discovery_action(action: str, body: ReviewAction, biz: Business = Depends(owned_business),
                     db: Session = Depends(get_db)):
    try:
        apply_review_action(db, biz, action, body)
    except (paths.PathError, ValueError) as exc:
        raise HTTPException(400, f"Couldn't update that: {exc}")
    db.commit()
    return review_payload(db, biz)


@router.post("/{business_id}/assets")
async def upload_asset(
    file: UploadFile = File(...),
    purpose: str = Form("discovery"),  # discovery | interview | editor | chat
    biz: Business = Depends(owned_business),
    db: Session = Depends(get_db),
):
    raw = await file.read()
    ctype = (file.content_type or "").lower()
    if ctype.startswith("audio/") or ctype == "video/webm":
        asset = asset_svc.store_audio(db, biz.id, raw, file.filename, ctype)
        db.commit()
        return {"asset": asset_svc.asset_out(asset)}
    asset = asset_svc.store_image(db, biz.id, raw, file.filename)
    extraction = None
    if purpose == "discovery":
        extraction = await extract_photo(db, biz, asset, raw, agent_ctx(biz))
    db.commit()
    return {"asset": asset_svc.asset_out(asset), "extraction": extraction,
            "review": review_payload(db, biz) if purpose == "discovery" else None}


@router.get("/{business_id}/assets")
def list_assets(biz: Business = Depends(owned_business), db: Session = Depends(get_db)):
    rows = db.scalars(select(Asset).where(Asset.business_id == biz.id, Asset.kind == "image")
                      .order_by(Asset.created_at.desc())).all()
    return [asset_svc.asset_out(a) for a in rows]


class FieldEdit(BaseModel):
    path: str
    value: Any | None = None
    item_id: str | None = None
    remove: bool = False


def apply_field_edit(db: Session, biz: Business, body: FieldEdit, source: str = "owner_edit") -> None:
    profile = load_profile(db, biz)
    if body.item_id and body.remove:
        paths.remove_item(profile, body.path, body.item_id, source)
    elif body.item_id:
        paths.update_item(profile, body.path, body.item_id, body.value or {}, source)
    else:
        paths.set_field(profile, body.path, body.value, source, 1.0, "edited by owner", True)
    save_profile(db, biz, profile, f"edit {body.path}")


@router.patch("/{business_id}/profile")
def edit_profile_field(body: FieldEdit, biz: Business = Depends(owned_business), db: Session = Depends(get_db)):
    try:
        apply_field_edit(db, biz, body)
    except (paths.PathError, ValueError) as exc:
        raise HTTPException(400, f"Couldn't save that: {exc}")
    db.commit()
    return {"version": biz.current_profile_version, "profile": load_profile(db, biz).model_dump(mode="json")}

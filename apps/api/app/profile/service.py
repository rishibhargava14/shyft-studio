"""Profile versioning: every change is a new immutable ProfileVersion row with a diff."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Business, ProfileVersion
from app.profile.paths import diff_profiles
from app.schemas.profile import BusinessProfile


def load_profile(db: Session, business: Business, version: int | None = None) -> BusinessProfile:
    v = version if version is not None else business.current_profile_version
    row = db.scalar(
        select(ProfileVersion).where(ProfileVersion.business_id == business.id, ProfileVersion.version == v)
    )
    if row is None:
        return BusinessProfile()
    return BusinessProfile.model_validate(row.profile)


def latest_version(db: Session, business_id: str) -> int:
    return db.scalar(select(func.max(ProfileVersion.version)).where(ProfileVersion.business_id == business_id)) or 0


def save_profile(db: Session, business: Business, profile: BusinessProfile, reason: str) -> ProfileVersion | None:
    """Persist a new version if anything changed. Returns the new row (or None when no diff)."""
    old = load_profile(db, business)
    diff = diff_profiles(old, profile)
    if not diff and business.current_profile_version:
        return None
    version = latest_version(db, business.id) + 1
    row = ProfileVersion(
        business_id=business.id,
        version=version,
        profile=profile.model_dump(mode="json"),
        diff=diff,
        reason=reason[:200],
    )
    db.add(row)
    business.current_profile_version = version
    if profile.identity.name.value:
        business.name = profile.identity.name.value
    if profile.identity.category.value:
        business.category = str(profile.identity.category.value)
    db.flush()
    return row


def list_versions(db: Session, business_id: str) -> list[ProfileVersion]:
    return list(
        db.scalars(
            select(ProfileVersion).where(ProfileVersion.business_id == business_id).order_by(ProfileVersion.version)
        )
    )

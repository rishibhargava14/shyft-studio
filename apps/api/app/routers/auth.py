"""Phone + OTP login. In MOCK_MODE the code is always 123456."""

from __future__ import annotations

import secrets
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.credentials import resolve
from app.db import get_db
from app.deps import current_owner
from app.models import Business, OtpCode, Owner
from app.providers.channels import channel_adapter
from app.security import hash_code, issue_token, normalize_phone, rate_limiter

router = APIRouter(prefix="/auth", tags=["auth"])
MOCK_OTP = "123456"


class OtpRequest(BaseModel):
    phone: str = Field(min_length=8, max_length=20)


class OtpVerify(BaseModel):
    phone: str
    code: str = Field(min_length=4, max_length=8)


@router.post("/otp/request")
async def request_otp(body: OtpRequest, request: Request, db: Session = Depends(get_db)):
    phone = normalize_phone(body.phone)
    client = request.client.host if request.client else "?"
    if not rate_limiter.allow("otp", f"{client}:{phone}", 5, 600):
        raise HTTPException(429, "Too many attempts. Please wait a few minutes.")
    mock = get_settings().mock_mode
    code = MOCK_OTP if mock else f"{secrets.randbelow(10**6):06d}"
    db.add(OtpCode(phone=phone, code_hash=hash_code(phone, code), expires_at=datetime.now(UTC) + timedelta(minutes=10)))
    db.commit()
    if not mock:
        await channel_adapter(resolve(db, None, "channel")).send(phone, f"Your Dukaan Sites code is {code}")
    return {"sent": True, "mock_code": MOCK_OTP if mock else None}


@router.post("/otp/verify")
def verify_otp(body: OtpVerify, db: Session = Depends(get_db)):
    phone = normalize_phone(body.phone)
    rows = db.scalars(
        select(OtpCode).where(OtpCode.phone == phone, OtpCode.used.is_(False)).order_by(OtpCode.id.desc()).limit(1)
    ).all()
    row = rows[0] if rows else None
    now = datetime.now(UTC)
    if row is None or row.attempts >= 5:
        raise HTTPException(400, "Please request a new code")
    exp = row.expires_at if row.expires_at.tzinfo else row.expires_at.replace(tzinfo=UTC)
    if exp < now:
        raise HTTPException(400, "Code expired. Please request a new one")
    if row.code_hash != hash_code(phone, body.code.strip()):
        row.attempts += 1
        db.commit()
        raise HTTPException(400, "That code is not right")
    row.used = True
    owner = db.scalar(select(Owner).where(Owner.phone == phone))
    if owner is None:
        owner = Owner(phone=phone, is_admin=get_settings().mock_mode)
        db.add(owner)
    db.commit()
    return {"token": issue_token(owner.id), "owner": owner_out(owner, db)}


def owner_out(owner: Owner, db: Session) -> dict:
    businesses = db.scalars(select(Business).where(Business.owner_id == owner.id).order_by(Business.created_at)).all()
    return {
        "id": owner.id,
        "phone": owner.phone,
        "name": owner.name,
        "language": owner.language,
        "is_admin": owner.is_admin,
        "settings": owner.settings or {},
        "businesses": [{"id": b.id, "name": b.name, "category": b.category} for b in businesses],
    }


@router.get("/me")
def me(owner: Owner = Depends(current_owner), db: Session = Depends(get_db)):
    return owner_out(owner, db)

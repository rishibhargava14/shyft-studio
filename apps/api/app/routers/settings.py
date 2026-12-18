"""Owner settings: language, nudge mutes, email, and bring-your-own API keys/models for every provider kind."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app import credentials
from app.agents.runtime import AgentContext, run_structured
from app.db import get_db
from app.deps import current_owner
from app.models import Owner
from app.schemas.agent_io import SeoCopy

router = APIRouter(prefix="/settings", tags=["settings"])


class OwnerSettingsIn(BaseModel):
    name: str | None = None
    email: str | None = None
    language: str | None = Field(default=None, pattern="^(en|hi)$")
    muted_nudges: list[str] | None = None


@router.get("")
def get_settings_(owner: Owner = Depends(current_owner), db: Session = Depends(get_db)):
    return {
        "name": owner.name,
        "email": owner.email,
        "phone": owner.phone,
        "language": owner.language,
        "muted_nudges": (owner.settings or {}).get("muted_nudges", []),
        "providers": credentials.describe(db, owner.id),
    }


@router.patch("")
def update_settings(body: OwnerSettingsIn, owner: Owner = Depends(current_owner), db: Session = Depends(get_db)):
    if body.name is not None:
        owner.name = body.name.strip()[:120]
    if body.email is not None:
        owner.email = body.email.strip()[:200] or None
    if body.language:
        owner.language = body.language
    if body.muted_nudges is not None:
        owner.settings = {**(owner.settings or {}), "muted_nudges": body.muted_nudges}
    db.commit()
    return get_settings_(owner, db)


class CredentialIn(BaseModel):
    provider: str = Field(min_length=2, max_length=64)
    model: str | None = Field(default=None, max_length=200)
    api_key: str | None = Field(default=None, max_length=500)
    extra: dict[str, Any] = Field(default_factory=dict)


@router.put("/providers/{kind}")
def save_credential(kind: str, body: CredentialIn, owner: Owner = Depends(current_owner), db: Session = Depends(get_db)):
    if kind not in credentials.KINDS:
        raise HTTPException(404, "Unknown provider kind")
    extra = {k: str(v)[:300] for k, v in body.extra.items()}
    credentials.save(db, owner.id, kind, body.provider, body.model, body.api_key, extra)
    db.commit()
    return {"providers": credentials.describe(db, owner.id)}


@router.delete("/providers/{kind}")
def reset_credential(kind: str, owner: Owner = Depends(current_owner), db: Session = Depends(get_db)):
    credentials.delete(db, owner.id, kind)
    db.commit()
    return {"providers": credentials.describe(db, owner.id)}


@router.post("/providers/llm/test")
async def test_llm(owner: Owner = Depends(current_owner)):
    """Make one tiny structured call with the owner's chosen model to confirm the key works."""
    ctx = AgentContext(owner_id=owner.id)
    try:
        out = await run_structured(
            "connection_test", "connection_test", SeoCopy, {"name": "Test Bakery", "city": "Indore"}, ctx
        )
    except Exception as exc:  # surface provider errors to the owner in plain words
        return {"ok": False, "error": str(exc)[:300], "provider": ctx.provider().cred.provider}
    return {"ok": True, "provider": ctx.provider().cred.provider, "model": ctx.provider().model_name, "sample": out.title}

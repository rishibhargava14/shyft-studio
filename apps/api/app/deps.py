from __future__ import annotations

from fastapi import Depends, Header, HTTPException, Query
from sqlalchemy.orm import Session

from app.agents.runtime import AgentContext
from app.db import get_db
from app.logging_setup import request_id_var
from app.models import Business, Owner
from app.security import read_token


def current_owner(
    authorization: str | None = Header(default=None),
    token: str | None = Query(default=None, description="for EventSource / downloads, which cannot set headers"),
    db: Session = Depends(get_db),
) -> Owner:
    raw = (authorization or "").removeprefix("Bearer ").strip() or token
    owner_id = read_token(raw) if raw else None
    owner = db.get(Owner, owner_id) if owner_id else None
    if owner is None:
        raise HTTPException(401, "Please log in again")
    return owner


def owned_business(business_id: str, owner: Owner = Depends(current_owner), db: Session = Depends(get_db)) -> Business:
    biz = db.get(Business, business_id)
    if biz is None or biz.owner_id != owner.id:
        raise HTTPException(404, "Business not found")
    return biz


def admin_owner(owner: Owner = Depends(current_owner)) -> Owner:
    if not owner.is_admin:
        raise HTTPException(403, "Admins only")
    return owner


def agent_ctx(business: Business) -> AgentContext:
    return AgentContext(business_id=business.id, owner_id=business.owner_id, request_id=request_id_var.get())

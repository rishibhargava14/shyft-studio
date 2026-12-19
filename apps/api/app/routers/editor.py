"""Prompt-free editor endpoints: section actions, facts, undo/redo and version restore."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import agent_ctx, owned_business
from app.models import Business
from app.sitegen.editor import EditError, EditIn, apply_edit, history, redo, restore, section_options, undo

log = logging.getLogger(__name__)

router = APIRouter(prefix="/businesses/{business_id}/site", tags=["editor"])


@router.get("/sections/{section_id}")
def options(section_id: str, biz: Business = Depends(owned_business)):
    try:
        return section_options(biz.id, agent_ctx(biz), section_id)
    except EditError as exc:
        raise HTTPException(400, str(exc))


@router.post("/edit")
async def edit(body: EditIn, biz: Business = Depends(owned_business), db: Session = Depends(get_db)):
    ctx = agent_ctx(biz)
    db.close()  # LLM steps run without holding a transaction
    try:
        out = await apply_edit(biz.id, ctx, body)
    except EditError as exc:
        raise HTTPException(400, str(exc))
    except HTTPException:
        raise
    except Exception:  # noqa: BLE001 - model/provider failure (bad key, quota, timeout, invalid output)
        log.exception("edit failed in the AI step business=%s action=%s", biz.id, getattr(body, "action", None))
        raise HTTPException(503, "The writing assistant isn't available right now. Please try again in a minute.")
    fresh = db.get(Business, biz.id)
    return {**out, "history": history(fresh)}


def _pointer_change(db: Session, biz: Business, fn) -> dict:
    try:
        fn()
    except EditError as exc:
        raise HTTPException(400, str(exc))
    db.commit()
    return {"version": biz.current_spec_version, "profile_version": biz.current_profile_version, "history": history(biz)}


@router.post("/undo")
def do_undo(biz: Business = Depends(owned_business), db: Session = Depends(get_db)):
    return _pointer_change(db, biz, lambda: undo(db, biz))


@router.post("/redo")
def do_redo(biz: Business = Depends(owned_business), db: Session = Depends(get_db)):
    return _pointer_change(db, biz, lambda: redo(db, biz))


@router.post("/versions/{version}/restore")
def do_restore(version: int, biz: Business = Depends(owned_business), db: Session = Depends(get_db)):
    return _pointer_change(db, biz, lambda: restore(db, biz, version))

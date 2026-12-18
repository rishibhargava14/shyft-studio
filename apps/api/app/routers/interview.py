"""Interview endpoints (§5)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import agent_ctx, owned_business
from app.interview import service
from app.interview.parsers import AnswerError
from app.models import Business, InterviewSession
from app.profile.service import load_profile
from app.schemas.interview import AnswerIn
from app.security import issue_token

router = APIRouter(tags=["interview"])


class StartIn(BaseModel):
    language: str | None = Field(default=None, pattern="^(en|hi)$")


@router.post("/businesses/{business_id}/interview")
async def start(body: StartIn | None = None, biz: Business = Depends(owned_business), db: Session = Depends(get_db)):
    session = service.get_or_create_session(db, biz, body.language if body else None)
    q = await service.current_question(db, biz, session, agent_ctx(biz))
    db.commit()
    return {"question": q, "resume_token": session.resume_token}


@router.post("/businesses/{business_id}/interview/answer")
async def answer(body: AnswerIn, biz: Business = Depends(owned_business), db: Session = Depends(get_db)):
    session = service.get_or_create_session(db, biz)
    try:
        q = await service.answer(db, biz, session, body, agent_ctx(biz))
    except AnswerError as exc:
        db.rollback()
        raise HTTPException(422, str(exc))
    db.commit()
    return {"question": q}


@router.post("/businesses/{business_id}/interview/language")
async def language(body: StartIn, biz: Business = Depends(owned_business), db: Session = Depends(get_db)):
    session = service.get_or_create_session(db, biz)
    service.set_language(session, body.language or "en")
    q = await service.current_question(db, biz, session, agent_ctx(biz))
    db.commit()
    return {"question": q}


@router.post("/businesses/{business_id}/interview/restart")
async def restart(biz: Business = Depends(owned_business), db: Session = Depends(get_db)):
    """Start a fresh interview (keeps the profile; only the question history resets)."""
    session = InterviewSession(business_id=biz.id, state={"signals": {}, "forced_next": [], "points": []})
    db.add(session)
    db.flush()
    q = await service.current_question(db, biz, session, agent_ctx(biz))
    db.commit()
    return {"question": q, "resume_token": session.resume_token}


@router.get("/businesses/{business_id}/interview/summary")
def summary(biz: Business = Depends(owned_business), db: Session = Depends(get_db)):
    profile = load_profile(db, biz)
    return {
        "quotes": [q.text for q in (profile.story.owner_quotes.value or [])],
        "tagline": profile.identity.tagline.value,
        "differentiators": profile.story.differentiators.value or [],
        "theme_pref": profile.visual.theme_family_pref.value or {},
        "sliders": profile.voice.sliders.value.model_dump() if profile.voice.sliders.value else None,
    }


class ResumeIn(BaseModel):
    session_id: str
    token: str


@router.post("/interview/resume")
def resume(body: ResumeIn, db: Session = Depends(get_db)):
    """Resume link: exchange the session's resume token for a login token."""
    s = db.get(InterviewSession, body.session_id)
    if s is None or s.resume_token != body.token:
        raise HTTPException(404, "This link has expired. Please log in with your phone.")
    biz = db.get(Business, s.business_id)
    return {"token": issue_token(biz.owner_id), "business_id": biz.id}

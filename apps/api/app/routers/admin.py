"""Internal pages (§13 observability): every LLM call with prompt id, inputs hash, output, latency and tokens."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import admin_owner
from app.models import Business, LlmCall

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(admin_owner)])


def _row(c: LlmCall, full: bool = False) -> dict[str, Any]:
    out = c.output or ""
    return {
        "id": c.id, "agent": c.agent, "prompt_id": c.prompt_id, "inputs_hash": c.inputs_hash, "provider": c.provider,
        "model": c.model, "latency_ms": c.latency_ms, "tokens_in": c.tokens_in, "tokens_out": c.tokens_out,
        "attempt": c.attempt, "business_id": c.business_id, "job_id": c.job_id, "request_id": c.request_id,
        "error": c.error, "created_at": c.created_at.isoformat(),
        "output": out if full else (out[:240] + ("…" if len(out) > 240 else "")),
    }


@router.get("/llm-calls")
def llm_calls(
    agent: str | None = None,
    business_id: str | None = None,
    errors: bool = False,
    before_id: int | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    q = select(LlmCall).order_by(LlmCall.id.desc())
    if agent:
        q = q.where(LlmCall.agent == agent)
    if business_id:
        q = q.where(LlmCall.business_id == business_id)
    if errors:
        q = q.where(LlmCall.error.is_not(None))
    if before_id:
        q = q.where(LlmCall.id < before_id)
    rows = db.scalars(q.limit(limit)).all()
    stats = db.execute(
        select(LlmCall.agent, func.count(), func.avg(LlmCall.latency_ms), func.sum(case((LlmCall.error.is_not(None), 1), else_=0)),
               func.sum(LlmCall.tokens_in), func.sum(LlmCall.tokens_out), func.sum(case((LlmCall.attempt > 1, 1), else_=0)))
        .group_by(LlmCall.agent).order_by(func.count().desc())
    ).all()
    names = dict(db.execute(select(Business.id, Business.name)).all())
    return {
        "calls": [{**_row(c), "business": names.get(c.business_id or "")} for c in rows],
        "next_before_id": rows[-1].id if len(rows) == limit else None,
        "agents": [{"agent": a, "calls": n, "avg_latency_ms": round(lat or 0), "errors": int(e or 0),
                    "tokens_in": int(ti or 0), "tokens_out": int(to or 0), "retries": int(r or 0)}
                   for a, n, lat, e, ti, to, r in stats],
    }


@router.get("/llm-calls/{call_id}")
def llm_call(call_id: int, db: Session = Depends(get_db)):
    c = db.get(LlmCall, call_id)
    if c is None:
        raise HTTPException(404, "Not found")
    return _row(c, full=True)

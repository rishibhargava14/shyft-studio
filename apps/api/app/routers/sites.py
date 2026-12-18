"""Site generation, progress (SSE) and SiteSpec versions."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db, session_scope
from app.deps import current_owner, owned_business
from app.models import Business, Job, JobEvent, Owner, SiteSpecVersion
from app.profile.service import load_profile
from app.services.jobs import enqueue
from app.sitegen.live import resolve_live

router = APIRouter(tags=["sites"])


class GenerateIn(BaseModel):
    family: str | None = None


def _job_out(job: Job, events: list[JobEvent]) -> dict[str, Any]:
    return {
        "id": job.id, "kind": job.kind, "status": job.status, "result": job.result, "error": job.error,
        "events": [{"id": e.id, "kind": e.kind, "message": e.message, "data": e.data} for e in events],
    }


@router.post("/businesses/{business_id}/generate")
def generate(body: GenerateIn | None = None, biz: Business = Depends(owned_business), db: Session = Depends(get_db)):
    running = db.scalar(select(Job).where(Job.business_id == biz.id, Job.kind == "generate_site",
                                          Job.status.in_(("queued", "running"))))
    if running:
        return {"job_id": running.id, "status": running.status}
    job = enqueue(db, "generate_site", biz.id, {"family": body.family if body else None,
                                                "reason": "new look" if body and body.family else "generated"})
    db.commit()
    return {"job_id": job.id, "status": job.status}


def _owned_job(db: Session, job_id: str, owner: Owner) -> Job:
    job = db.get(Job, job_id)
    biz = db.get(Business, job.business_id) if job and job.business_id else None
    if job is None or biz is None or biz.owner_id != owner.id:
        raise HTTPException(404, "Job not found")
    return job


@router.get("/jobs/{job_id}")
def job_status(job_id: str, owner: Owner = Depends(current_owner), db: Session = Depends(get_db)):
    job = _owned_job(db, job_id, owner)
    events = list(db.scalars(select(JobEvent).where(JobEvent.job_id == job.id).order_by(JobEvent.id)))
    return _job_out(job, events)


@router.get("/jobs/{job_id}/events")
async def job_events(job_id: str, owner: Owner = Depends(current_owner), db: Session = Depends(get_db)):
    """Server-sent events: one `progress` per pipeline step, then `done` or `error`."""
    _owned_job(db, job_id, owner)
    db.close()  # do not hold a connection while streaming

    async def stream() -> AsyncIterator[str]:
        last, idle = 0, 0
        yield "retry: 2000\n\n"
        while idle < 1200:  # ~10 minutes max
            with session_scope() as s:
                rows = list(s.scalars(select(JobEvent).where(JobEvent.job_id == job_id, JobEvent.id > last)
                                      .order_by(JobEvent.id)))
                status = s.get(Job, job_id).status
                payloads = [(e.id, e.kind, {"message": e.message, **(e.data or {})}) for e in rows]
            for eid, kind, data in payloads:
                last = eid
                yield f"id: {eid}\nevent: {kind}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"
                if kind in ("done", "error"):
                    return
            if status in ("done", "failed") and not payloads:
                return
            idle += 1
            if idle % 30 == 0:
                yield ": keep-alive\n\n"
            await asyncio.sleep(0.5)

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


def spec_for(db: Session, biz: Business, version: int | None = None) -> dict[str, Any]:
    v = version or biz.current_spec_version
    row = db.scalar(select(SiteSpecVersion).where(SiteSpecVersion.business_id == biz.id, SiteSpecVersion.version == v)) \
        if v else None
    if row is None:
        raise HTTPException(404, "No website yet")
    spec = dict(row.spec)
    spec["api_url"] = get_settings().api_url
    return resolve_live(spec, load_profile(db, biz))


@router.get("/businesses/{business_id}/site")
def get_site(version: int | None = None, biz: Business = Depends(owned_business), db: Session = Depends(get_db)):
    from app.sitegen.editor import history

    return {"version": version or biz.current_spec_version, "spec": spec_for(db, biz, version), "history": history(biz),
            "profile_version": biz.current_profile_version}


@router.get("/businesses/{business_id}/site/versions")
def site_versions(biz: Business = Depends(owned_business), db: Session = Depends(get_db)):
    rows = db.scalars(select(SiteSpecVersion).where(SiteSpecVersion.business_id == biz.id)
                      .order_by(SiteSpecVersion.version.desc()))
    return [{"version": r.version, "reason": r.reason, "profile_version": r.profile_version,
             "created_at": r.created_at.isoformat(), "current": r.version == biz.current_spec_version} for r in rows]

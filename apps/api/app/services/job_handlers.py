"""Registers every job handler and periodic task. Imported by the worker."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from app.agents.runtime import AgentContext
from app.db import session_scope
from app.models import Business, Job
from app.services.jobs import JobReporter, job_handler, periodic

log = logging.getLogger("dukaan.jobs")


@job_handler("generate_site")
async def generate_site_job(job: Job, rep: JobReporter) -> dict[str, Any]:
    from app.sitegen.pipeline import generate_site

    with session_scope() as db:
        owner_id = db.get(Business, job.business_id).owner_id
    ctx = AgentContext(business_id=job.business_id, owner_id=owner_id, job_id=job.id)
    version, spec = await generate_site(
        job.business_id, ctx, progress=lambda step, msg: rep.progress(msg, step=step),
        family=job.payload.get("family"), reason=job.payload.get("reason", "generated"),
    )
    return {"spec_version": version, "stats": spec.stats.model_dump()}


@job_handler("chat_inbound")
async def chat_inbound_job(job: Job, rep: JobReporter) -> dict[str, Any]:
    """A message from the owner's real WhatsApp (queued by the webhook so it can answer the provider fast)."""
    from app.ops.chat import handle_inbound

    with session_scope() as db:
        owner_id = db.get(Business, job.business_id).owner_id
    p = job.payload
    msgs = await handle_inbound(job.business_id, AgentContext(business_id=job.business_id, owner_id=owner_id, job_id=job.id),
                                text=p.get("text"), media_asset_id=p.get("asset_id"), provider=p.get("provider", "mock"),
                                provider_message_id=p.get("pmid"))
    return {"messages": len(msgs)}


def _ist_daily_at(hour: int, weekday: int | None = None):
    """due(now, last_run): once per IST day (or week) after `hour`."""
    from app.sitegen.format import now_ist

    def due(now: datetime, last: datetime | None) -> bool:
        n = now_ist(now)
        if n.hour < hour or (weekday is not None and n.weekday() != weekday):
            return False
        return last is None or now_ist(last).date() < n.date()

    return due


def _published_businesses() -> list[str]:
    from sqlalchemy import select

    from app.models import Publication

    with session_scope() as db:
        return [p.business_id for p in db.scalars(select(Publication).where(Publication.published_version.is_not(None)))]


@periodic("daily_ops", _ist_daily_at(9))
async def daily_ops() -> None:
    """Every morning: expire finished closures, then run the nudge rules (rate-limited per business)."""
    from app.ops.nudges import expire_exceptions, run_nudges

    for bid in _published_businesses():
        try:
            expire_exceptions(bid)
            await run_nudges(bid)
        except Exception:  # one business must not stop the others
            log.exception("daily ops failed for %s", bid)


@periodic("weekly_digest", _ist_daily_at(9, weekday=0))
async def weekly_digest() -> None:
    from app.ops.insights import make_digest

    for bid in _published_businesses():
        try:
            await make_digest(bid)
        except Exception:
            log.exception("digest failed for %s", bid)


@periodic("slot_topup", _ist_daily_at(0))
async def slot_topup() -> None:
    """Every day: make sure published booking sites still have upcoming slots."""
    from sqlalchemy import select

    from app.models import SiteSpecVersion
    from app.ops.leads import top_up_slots

    for bid in _published_businesses():
        try:
            with session_scope() as db:
                biz = db.get(Business, bid)
                row = db.scalar(select(SiteSpecVersion).where(SiteSpecVersion.business_id == bid,
                                                              SiteSpecVersion.version == biz.current_spec_version))
                if row:
                    top_up_slots(db, bid, row.spec)
        except Exception:
            log.exception("slot top-up failed for %s", bid)

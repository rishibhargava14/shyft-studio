"""DB-backed job queue + worker + periodic scheduler (DECISIONS.md #4, #5)."""

from __future__ import annotations

import asyncio
import importlib
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select, update

from app.config import get_settings
from app.db import session_scope
from app.logging_setup import job_id_var
from app.models import KV, Job, JobEvent

log = logging.getLogger("dukaan.jobs")

JobFn = Callable[["Job", "JobReporter"], Awaitable[dict[str, Any] | None]]
HANDLERS: dict[str, JobFn] = {}


@dataclass
class Periodic:
    name: str
    due: Callable[[datetime, datetime | None], bool]  # (now, last_run) -> should run
    fn: Callable[[], Awaitable[None]]


PERIODIC: list[Periodic] = []
HANDLER_MODULES = ("app.services.job_handlers",)


def job_handler(kind: str) -> Callable[[JobFn], JobFn]:
    def deco(fn: JobFn) -> JobFn:
        HANDLERS[kind] = fn
        return fn

    return deco


def periodic(name: str, due: Callable[[datetime, datetime | None], bool]):
    def deco(fn: Callable[[], Awaitable[None]]):
        PERIODIC.append(Periodic(name, due, fn))
        return fn

    return deco


def _load_handlers() -> None:
    for mod in HANDLER_MODULES:
        importlib.import_module(mod)


class JobReporter:
    def __init__(self, job_id: str):
        self.job_id = job_id

    def progress(self, message: str, **data: Any) -> None:
        with session_scope() as db:
            db.add(JobEvent(job_id=self.job_id, kind="progress", message=message[:300], data=data))


def enqueue(db, kind: str, business_id: str | None = None, payload: dict[str, Any] | None = None) -> Job:
    job = Job(kind=kind, business_id=business_id, payload=payload or {})
    db.add(job)
    db.flush()
    return job


def _claim_next() -> str | None:
    with session_scope() as db:
        job_id = db.scalar(select(Job.id).where(Job.status == "queued").order_by(Job.created_at).limit(1))
        if job_id is None:
            return None
        claimed = db.execute(
            update(Job)
            .where(Job.id == job_id, Job.status == "queued")
            .values(status="running", started_at=datetime.now(UTC))
        ).rowcount
        return job_id if claimed else None


async def run_job(job_id: str) -> None:
    _load_handlers()
    token = job_id_var.set(job_id)
    with session_scope() as db:
        job = db.get(Job, job_id)
        if job.status == "queued":
            job.status = "running"
            job.started_at = datetime.now(UTC)
        db.expunge(job)
    reporter = JobReporter(job_id)
    try:
        handler = HANDLERS.get(job.kind)
        if handler is None:
            raise RuntimeError(f"no handler for job kind {job.kind}")
        result = await handler(job, reporter)
        with session_scope() as db:
            j = db.get(Job, job_id)
            j.status, j.result, j.finished_at = "done", result or {}, datetime.now(UTC)
            db.add(JobEvent(job_id=job_id, kind="done", message="Done", data=result or {}))
        log.info("job %s (%s) done", job_id, job.kind)
    except Exception as exc:
        log.exception("job %s (%s) failed", job_id, job.kind)
        with session_scope() as db:
            j = db.get(Job, job_id)
            j.status, j.error, j.finished_at = "failed", str(exc)[:2000], datetime.now(UTC)
            db.add(JobEvent(job_id=job_id, kind="error", message="Something went wrong. Please try again.",
                            data={"error": str(exc)[:300]}))
    finally:
        job_id_var.reset(token)


async def run_pending(limit: int = 100) -> int:
    """Drain the queue (used by tests, evals and the seed script)."""
    n = 0
    while n < limit and (job_id := _claim_next()):
        await run_job(job_id)
        n += 1
    return n


def _last_run(name: str) -> datetime | None:
    with session_scope() as db:
        row = db.get(KV, f"periodic:{name}")
        if row and row.value.get("at"):
            return datetime.fromisoformat(row.value["at"])
    return None


def _mark_run(name: str, at: datetime) -> None:
    with session_scope() as db:
        row = db.get(KV, f"periodic:{name}")
        if row is None:
            db.add(KV(key=f"periodic:{name}", value={"at": at.isoformat()}))
        else:
            row.value = {"at": at.isoformat()}


async def run_periodic(now: datetime | None = None, force: bool = False) -> list[str]:
    _load_handlers()
    now = now or datetime.now(UTC)
    ran = []
    for p in PERIODIC:
        last = _last_run(p.name)
        if force or p.due(now, last):
            try:
                await p.fn()
                ran.append(p.name)
            except Exception:
                log.exception("periodic task %s failed", p.name)
            _mark_run(p.name, now)
    return ran


async def worker_loop(stop_when_idle: bool = False, poll_s: float = 0.5, periodic_every_s: float = 60) -> None:
    _load_handlers()
    last_periodic = 0.0
    loop = asyncio.get_running_loop()
    while True:
        try:
            job_id = _claim_next()
            if job_id:
                await run_job(job_id)
                continue
            if get_settings().run_scheduler and loop.time() - last_periodic > periodic_every_s:
                last_periodic = loop.time()
                await run_periodic()
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("worker loop error")
        if stop_when_idle:
            return
        await asyncio.sleep(poll_s)

"""FastAPI entrypoint."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from sqlalchemy import text

from app.config import get_settings
from app.db import engine
from app.logging_setup import request_id_var, setup_logging
from app.providers.storage import get_storage
from app.routers import ROUTERS

log = logging.getLogger("dukaan.api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    setup_logging(settings.log_level)
    worker_task = None
    if settings.run_worker:
        from app.services.jobs import worker_loop

        worker_task = asyncio.create_task(worker_loop(stop_when_idle=False))
    log.info("api started mock_mode=%s db=%s", settings.mock_mode, settings.database_url.split("://")[0])
    yield
    if worker_task:
        worker_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await worker_task


app = FastAPI(title="Dukaan Sites API", version="0.1.0", lifespan=lifespan)
@app.middleware("http")
async def request_ids(request: Request, call_next):
    rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
    token = request_id_var.set(rid)
    try:
        response = await call_next(request)
    except Exception:
        log.exception("unhandled error on %s %s", request.method, request.url.path)
        response = JSONResponse({"detail": "Something went wrong on our side. Please try again."}, status_code=500)
    finally:
        request_id_var.reset(token)
    response.headers["x-request-id"] = rid
    return response


# Added LAST on purpose: Starlette makes the last-added middleware the outermost one. CORS must wrap request_ids,
# otherwise the JSON 500 above has no Access-Control-Allow-Origin header and the browser reports a 500 as a
# network failure ("Can't reach the server"), hiding the real error.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # published sites on custom domains post forms + beacons here; auth is bearer, not cookies
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["x-request-id"],
)


@app.get("/health")
def health():
    with engine.connect() as conn:
        conn.execute(text("select 1"))
    s = get_settings()
    return {"status": "ok", "mock_mode": s.mock_mode, "real_ai": s.real_ai, "llm_provider": "mock" if s.ai_is_mock else s.llm_provider}


MEDIA_TYPES = {".webp": "image/webp", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
               ".pdf": "application/pdf", ".webm": "audio/webm", ".ogg": "audio/ogg", ".mp3": "audio/mpeg",
               ".m4a": "audio/mp4", ".wav": "audio/wav"}


@app.get("/media/{key:path}")
def media(key: str):
    storage = get_storage()
    if ".." in key or not storage.exists(key):
        raise HTTPException(404, "Not found")
    ext = "." + key.rsplit(".", 1)[-1].lower()
    if key.startswith("private/"):
        raise HTTPException(404, "Not found")
    return Response(
        storage.get(key), media_type=MEDIA_TYPES.get(ext, "application/octet-stream"),
        headers={"Cache-Control": "public, max-age=31536000, immutable"},
    )


for r in ROUTERS:
    app.include_router(r)

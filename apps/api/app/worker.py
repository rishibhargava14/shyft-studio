"""Standalone worker: `python -m app.worker` (the API also runs one in-process when RUN_WORKER=true)."""

from __future__ import annotations

import asyncio

from app.config import get_settings
from app.logging_setup import setup_logging
from app.services.jobs import worker_loop

if __name__ == "__main__":
    setup_logging(get_settings().log_level)
    asyncio.run(worker_loop())

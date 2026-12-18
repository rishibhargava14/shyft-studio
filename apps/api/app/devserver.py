"""Run the API for E2E tests / demos: `python -m app.devserver --port 8001 --fresh [--seed]`.

--fresh deletes the SQLite database and storage first (only when they live under a temp or e2e directory).
"""

from __future__ import annotations

import argparse
import os
import shutil
from pathlib import Path

import uvicorn


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--fresh", action="store_true")
    ap.add_argument("--seed", action="store_true")
    args = ap.parse_args()
    if args.fresh:
        url = os.environ.get("DATABASE_URL", "")
        storage = os.environ.get("STORAGE_DIR", "")
        for p in (url.split("sqlite:///", 1)[-1] if url.startswith("sqlite") else "", storage):
            if p and "e2e" in p.replace("\\", "/"):
                path = Path(p)
                if path.is_dir():
                    shutil.rmtree(path, ignore_errors=True)
                elif path.exists():
                    path.unlink()
                for suffix in ("-wal", "-shm"):
                    Path(str(path) + suffix).unlink(missing_ok=True)
    from app.migrate import upgrade

    upgrade()
    if args.seed:
        from app.seed import main as seed

        seed()
    uvicorn.run("app.main:app", host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()

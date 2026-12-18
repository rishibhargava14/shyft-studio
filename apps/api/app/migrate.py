"""Run Alembic migrations programmatically: `python -m app.migrate` (also used by tests/evals/seed)."""

from __future__ import annotations

from alembic import command
from alembic.config import Config

from app.config import API_ROOT, get_settings


def upgrade(url: str | None = None) -> None:
    cfg = Config(str(API_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(API_ROOT / "alembic"))
    cfg.attributes["url"] = url or get_settings().database_url
    command.upgrade(cfg, "head")


if __name__ == "__main__":
    upgrade()
    print("migrations applied")

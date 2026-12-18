"""Seed the demo: every golden business onboarded through the real API, generated and published.

`python -m app.seed` (or `pnpm seed`). Idempotent: owners that already have their business are skipped.
Log in as any demo owner with their phone (e.g. 9000000101 = Sharma's Bakery) and OTP 123456 (MOCK_MODE).
"""

from __future__ import annotations

import asyncio
import logging
import sys

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.config import get_settings
from app.db import session_scope
from app.fixtures import golden
from app.models import Business, Owner
from app.security import issue_token, normalize_phone
from app.services.jobs import run_pending

log = logging.getLogger("dukaan.seed")
DEMO_ADMIN = "+919000000101"  # Sharma's Bakery owner also sees /admin/llm


def _owner_token(phone: str) -> tuple[str, bool]:
    phone = normalize_phone(phone)
    with session_scope() as db:
        owner = db.scalar(select(Owner).where(Owner.phone == phone))
        if owner is None:
            owner = Owner(phone=phone, is_admin=phone == DEMO_ADMIN)
            db.add(owner)
            db.flush()
        has_biz = db.scalar(select(Business).where(Business.owner_id == owner.id)) is not None
        return issue_token(owner.id), has_biz


def _seed_slots(biz_id: str) -> None:
    """Give booking demos real upcoming slots, so the salon/clinic booking widget works out of the box."""
    from app.models import SiteSpecVersion
    from app.ops.leads import top_up_slots

    with session_scope() as db:
        biz = db.get(Business, biz_id)
        row = db.scalar(select(SiteSpecVersion).where(SiteSpecVersion.business_id == biz_id,
                                                      SiteSpecVersion.version == biz.current_spec_version))
        if row:
            top_up_slots(db, biz_id, row.spec)


def main() -> list[dict[str, str]]:
    from evals.driver import run_golden

    from app.main import app
    from app.ops.nudges import run_nudges

    if not get_settings().mock_mode:
        print("note: MOCK_MODE is off — seeding will call your real providers", file=sys.stderr)
    client = TestClient(app)  # no lifespan: the seed runs jobs itself
    out: list[dict[str, str]] = []
    for gid, g in sorted(golden().items()):
        token, done = _owner_token(g["owner_phone"])
        h = {"Authorization": f"Bearer {token}"}
        if done:
            with session_scope() as db:
                bid = db.scalar(select(Business.id).join(Owner, Owner.id == Business.owner_id).where(Owner.phone == normalize_phone(g["owner_phone"])))
            if bid:
                _seed_slots(bid)
            continue
        biz_id = run_golden(client, g, h)["business_id"]
        client.post(f"/businesses/{biz_id}/generate", headers=h, json={}).raise_for_status()
        asyncio.run(run_pending())
        pub = client.post(f"/businesses/{biz_id}/publish", headers=h, json={})
        pub.raise_for_status()
        _seed_slots(biz_id)
        asyncio.run(run_nudges(biz_id))  # what the 9am job would do, so the demo has suggestions right away
        out.append({"business": g["query"].get("name") or gid, "phone": g["owner_phone"], "url": pub.json()["url"]})
    for row in out:
        print(f"seeded {row['business']:<22} {row['url']:<45} login {row['phone']} / 123456")
    return out


if __name__ == "__main__":
    from app.migrate import upgrade

    upgrade()
    main()

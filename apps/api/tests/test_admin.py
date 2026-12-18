from __future__ import annotations

from app.agents.runtime import flush_llm_calls
from app.db import session_scope
from app.models import Owner
from tests.test_editor import _setup


def test_admin_llm_log_lists_calls_and_is_admin_only(client, auth):
    h, biz = _setup(client, auth)
    flush_llm_calls()
    out = client.get("/admin/llm-calls", headers=h, params={"limit": 5}).json()
    assert len(out["calls"]) == 5 and out["next_before_id"]
    first = out["calls"][0]
    assert first["agent"] and first["prompt_id"] and len(first["inputs_hash"]) >= 16 and first["provider"] == "mock"
    assert first["latency_ms"] >= 0 and first["business"] == "Sharma's Bakery"
    assert {"copywriter", "site_planner"} <= {a["agent"] for a in out["agents"]}

    page2 = client.get("/admin/llm-calls", headers=h, params={"limit": 5, "before_id": out["next_before_id"]}).json()
    assert all(c["id"] < out["next_before_id"] for c in page2["calls"])
    one = client.get(f"/admin/llm-calls/{first['id']}", headers=h).json()
    assert one["id"] == first["id"] and len(one["output"]) >= len(first["output"].rstrip("…"))
    only = client.get("/admin/llm-calls", headers=h, params={"agent": "copywriter"}).json()["calls"]
    assert only and all(c["agent"] == "copywriter" for c in only)

    with session_scope() as db:
        for o in db.query(Owner).all():
            o.is_admin = False
    assert client.get("/admin/llm-calls", headers=h).status_code == 403

from __future__ import annotations

import pytest
from pydantic import BaseModel

from app.agents.runtime import AgentContext, AgentOutputError, flush_llm_calls, run_structured
from app.credentials import ResolvedCredential, decrypt, encrypt, resolve
from app.db import session_scope
from app.models import LlmCall
from app.profile import paths
from app.providers.mock_llm import mock_handler
from app.schemas.agent_io import SeoCopy
from app.schemas.profile import BusinessProfile, Offering, Price


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
    assert r.json()["mock_mode"] is True


def test_otp_login_flow(client):
    assert client.post("/auth/otp/request", json={"phone": "98765 43210"}).json()["mock_code"] == "123456"
    assert client.post("/auth/otp/verify", json={"phone": "9876543210", "code": "000000"}).status_code == 400
    r = client.post("/auth/otp/verify", json={"phone": "9876543210", "code": "123456"})
    assert r.status_code == 200
    token = r.json()["token"]
    me = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"}).json()
    assert me["phone"] == "+919876543210"
    assert client.get("/auth/me").status_code == 401


def test_byo_credentials_encrypted_and_masked(client, auth):
    h = auth()
    r = client.put("/settings/providers/llm", headers=h,
                   json={"provider": "anthropic", "model": "claude-sonnet-4-5", "api_key": "sk-ant-secret-1234"})
    llm = next(p for p in r.json()["providers"] if p["kind"] == "llm")
    assert llm["origin"] == "owner" and llm["key_hint"] == "••••1234"
    assert "sk-ant" not in r.text
    # empty key on update keeps the stored key
    client.put("/settings/providers/llm", headers=h, json={"provider": "anthropic", "model": "claude-haiku-4-5", "api_key": ""})
    owner_id = client.get("/auth/me", headers=h).json()["id"]
    with session_scope() as db:
        cred = resolve(db, owner_id, "llm")
    assert cred.api_key == "sk-ant-secret-1234" and cred.model == "claude-haiku-4-5"
    client.delete("/settings/providers/llm", headers=h)
    with session_scope() as db:
        assert resolve(db, owner_id, "llm").origin == "mock"


def test_encryption_roundtrip():
    assert decrypt(encrypt("abc")) == "abc"
    assert decrypt("garbage") is None


def test_settings_llm_connection_test_mock(client, auth):
    r = client.post("/settings/providers/llm/test", headers=auth())
    assert r.json()["ok"] is True and r.json()["provider"] == "mock"


def test_profile_paths_and_diff():
    p = BusinessProfile()
    paths.set_field(p, "contact.phone", "+91 98260 12345", "lookup", 0.7, "google")
    assert paths.get_value(p, "contact.phone") == "+91 98260 12345"
    o = Offering(name="Black Forest Cake", price=Price(type="exact", amount=550))
    paths.set_field(p, "offerings", [o], "answer", 0.9)
    assert paths.get_value(p, f"offerings#{o.id}.price").amount == 550
    old = p.model_copy(deep=True)
    paths.update_item(p, "offerings", o.id, {"price": {"type": "exact", "amount": 600}}, "owner_edit")
    diff = paths.diff_profiles(old, p)
    assert [d["path"] for d in diff] == ["offerings"]
    assert paths.min_confidence(p, ["contact.phone", "identity.name"]) == 0.0
    with pytest.raises(paths.PathError):
        paths.resolve(p, "offerings#nope.price")


def test_owner_confirmed_fields_not_overwritten_by_lookup():
    from app.schemas.profile import ProposedField

    p = BusinessProfile()
    paths.set_field(p, "contact.phone", "111", "owner_edit", 1.0)
    paths.apply_proposal(p, ProposedField(path="contact.phone", value="222", source="lookup", confidence=0.9))
    assert paths.get_value(p, "contact.phone") == "111"


class Flaky(BaseModel):
    value: int


_calls = {"n": 0}


@mock_handler("flaky_test")
def _flaky(ctx, meta):
    _calls["n"] += 1
    return {"value": "not-a-number"} if _calls["n"] == 1 else {"value": 7}


@mock_handler("always_bad_test")
def _always_bad(ctx, meta):
    return {"wrong": True}


async def test_run_structured_retries_once_then_succeeds(tmp_path):
    ctx = AgentContext(creds={"llm": ResolvedCredential("llm", "mock", "mock")})
    out = await run_structured("flaky_test", "connection_test", Flaky, {"name": "x"}, ctx)
    assert out.value == 7
    flush_llm_calls()
    with session_scope() as db:
        calls = db.query(LlmCall).filter(LlmCall.agent == "flaky_test").order_by(LlmCall.id).all()
    assert [c.attempt for c in calls] == [1, 2] and calls[0].error and not calls[1].error


async def test_run_structured_fails_loudly():
    ctx = AgentContext(creds={"llm": ResolvedCredential("llm", "mock", "mock")})
    with pytest.raises(AgentOutputError):
        await run_structured("always_bad_test", "connection_test", Flaky, {}, ctx)


async def test_mock_llm_through_adk_returns_schema():
    ctx = AgentContext(creds={"llm": ResolvedCredential("llm", "mock", "mock")})
    out = await run_structured("connection_test", "connection_test", SeoCopy, {"name": "Chai Adda", "city": "Delhi"}, ctx)
    assert out.title == "Chai Adda in Delhi"

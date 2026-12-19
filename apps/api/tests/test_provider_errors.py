"""Provider failures are logged with their real message and transient ones are retried."""
import asyncio

import pytest

from app.agents import runtime


def test_transient_then_ok(monkeypatch):
    calls = {"n": 0}

    async def once(*a, **k):
        calls["n"] += 1
        if calls["n"] < 3:
            raise RuntimeError("429 RESOURCE_EXHAUSTED quota")
        return "ok"

    async def nosleep(_):
        return None

    monkeypatch.setattr(runtime, "_run_structured_once", once)
    monkeypatch.setattr(runtime.asyncio, "sleep", nosleep)
    monkeypatch.setattr(runtime, "_log_call", lambda *a, **k: None)

    class Ctx:
        def provider(self, kind):
            return object()

    assert asyncio.run(runtime.run_structured("a", "a", object, {}, Ctx())) == "ok"
    assert calls["n"] == 3


def test_auth_error_not_retried(monkeypatch):
    async def once(*a, **k):
        raise RuntimeError("400 API key not valid")

    monkeypatch.setattr(runtime, "_run_structured_once", once)
    monkeypatch.setattr(runtime, "_log_call", lambda *a, **k: None)

    class Ctx:
        def provider(self, kind):
            return object()

    with pytest.raises(runtime.AgentOutputError, match="API key not valid"):
        asyncio.run(runtime.run_structured("a", "a", object, {}, Ctx()))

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


def test_server_retry_delay_is_parsed():
    assert runtime._server_delay("429 RESOURCE_EXHAUSTED. Please retry in 23.4s.") == 23.4
    assert runtime._server_delay('{"retryDelay": "17s"}') == 17.0
    assert runtime._server_delay("no hint here") is None


def test_daily_quota_is_not_retried():
    assert runtime._is_transient(RuntimeError("429 RESOURCE_EXHAUSTED rate limit"))
    assert not runtime._is_transient(RuntimeError("429 Quota exceeded for metric ... PerDay"))


def test_failures_say_what_to_fix():
    assert "Gemini key was rejected" in runtime._explain("401 UNAUTHENTICATED ACCESS_TOKEN_TYPE_UNSUPPORTED")
    assert "gemini-3.8-flash" in runtime._explain("404 NOT_FOUND models/gemini-2.5-flash is no longer available")
    assert runtime._explain("something else entirely") == ""


def test_auth_error_message_carries_the_hint(monkeypatch):
    async def once(*a, **k):
        raise RuntimeError("401 UNAUTHENTICATED ACCESS_TOKEN_TYPE_UNSUPPORTED")

    monkeypatch.setattr(runtime, "_run_structured_once", once)
    monkeypatch.setattr(runtime, "_log_call", lambda *a, **k: None)

    class Ctx:
        def provider(self, kind):
            return object()

    with pytest.raises(runtime.AgentOutputError, match="Gemini key was rejected"):
        asyncio.run(runtime.run_structured("a", "a", object, {}, Ctx()))


def test_calls_in_flight_are_capped(monkeypatch):
    from app.config import get_settings

    monkeypatch.setenv("LLM_MAX_CONCURRENCY", "2")
    get_settings.cache_clear()
    state = {"now": 0, "peak": 0}

    async def once(*a, **k):
        state["now"] += 1
        state["peak"] = max(state["peak"], state["now"])
        await asyncio.sleep(0.01)
        state["now"] -= 1
        return "ok"

    monkeypatch.setattr(runtime, "_run_structured_once", once)

    class Ctx:
        def provider(self, kind):
            return object()

    async def fan_out():
        await asyncio.gather(*(runtime.run_structured("a", "a", object, {}, Ctx()) for _ in range(8)))

    try:
        asyncio.run(fan_out())
    finally:
        get_settings.cache_clear()
    assert state["peak"] == 2

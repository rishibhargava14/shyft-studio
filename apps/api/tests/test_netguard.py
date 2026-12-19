"""SSRF guard for outbound fetches + the shared (Redis) rate limiter."""

from __future__ import annotations

import httpx
import pytest

from app.netguard import UnsafeURL, safe_get, validate_url
from app.security import RateLimiter, RedisRateLimiter


def fake_resolver(mapping: dict[str, list[str]]):
    async def resolve(host: str, port: int) -> list[str]:
        return mapping.get(host, [])

    return resolve


PUBLIC = fake_resolver({"example.com": ["93.184.216.34"], "evil.test": ["10.0.0.5"], "mixed.test": ["93.184.216.34", "127.0.0.1"]})


@pytest.mark.parametrize("url", [
    "http://127.0.0.1/", "http://localhost/", "http://2130706433/", "http://[::1]/", "http://[::ffff:127.0.0.1]/",
    "http://169.254.169.254/latest/meta-data/", "http://10.0.0.1/", "http://192.168.1.1/", "http://172.16.0.1/",
    "http://100.64.0.1/", "http://foo.internal/", "http://printer.local/", "file:///etc/passwd", "ftp://example.com/",
    "http://user:pass@example.com/", "http://example.com:8080/", "http://example.com:22/",
])
async def test_blocked_urls(url):
    with pytest.raises(UnsafeURL):
        await validate_url(url, PUBLIC)


async def test_hostname_resolving_to_private_ip_is_blocked():
    with pytest.raises(UnsafeURL):
        await validate_url("https://evil.test/", PUBLIC)


async def test_any_private_answer_blocks_even_if_others_are_public():
    with pytest.raises(UnsafeURL):
        await validate_url("https://mixed.test/", PUBLIC)


async def test_unresolvable_host_is_blocked():
    with pytest.raises(UnsafeURL):
        await validate_url("https://nope.test/", PUBLIC)


async def test_public_url_allowed():
    assert await validate_url("https://example.com/menu", PUBLIC) == "https://example.com/menu"


async def test_safe_get_returns_body_and_caps_size():
    transport = httpx.MockTransport(lambda req: httpx.Response(200, text="x" * 5000, headers={"content-type": "text/html"}))
    r = await safe_get("https://example.com/", max_bytes=1000, transport=transport, resolver=PUBLIC)
    assert r.status == 200 and len(r.body) == 1000 and r.truncated and "html" in r.content_type


async def test_redirect_to_private_address_is_blocked():
    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.host == "example.com":
            return httpx.Response(302, headers={"location": "http://169.254.169.254/latest/meta-data/"})
        raise AssertionError("the metadata address must never be requested")

    with pytest.raises(UnsafeURL):
        await safe_get("https://example.com/", transport=httpx.MockTransport(handler), resolver=PUBLIC)


async def test_redirect_to_public_address_is_followed():
    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/old":
            return httpx.Response(301, headers={"location": "/new"})
        return httpx.Response(200, text="ok", headers={"content-type": "text/html"})

    r = await safe_get("https://example.com/old", transport=httpx.MockTransport(handler), resolver=PUBLIC)
    assert r.text == "ok" and r.url.endswith("/new")


async def test_redirect_loop_is_stopped():
    transport = httpx.MockTransport(lambda req: httpx.Response(302, headers={"location": "https://example.com/again"}))
    with pytest.raises(UnsafeURL):
        await safe_get("https://example.com/", transport=transport, resolver=PUBLIC)


class FakeRedis:
    """The three calls RedisRateLimiter uses. Expiry is not simulated: tests only need counting."""

    def __init__(self):
        self.d: dict[str, int] = {}
        self.expires: dict[str, int] = {}

    def incr(self, k):
        self.d[k] = self.d.get(k, 0) + 1
        return self.d[k]

    def expire(self, k, s):
        self.expires[k] = s


def test_redis_limiter_counts_across_instances():
    shared = FakeRedis()
    a, b = RedisRateLimiter(shared), RedisRateLimiter(shared)  # two API replicas, one store
    assert [a.allow("otp", "1.2.3.4:+91900", 3, 600) for _ in range(2)] == [True, True]
    assert b.allow("otp", "1.2.3.4:+91900", 3, 600) is True       # 3rd hit, via the other replica
    assert a.allow("otp", "1.2.3.4:+91900", 3, 600) is False      # 4th is refused everywhere
    assert shared.expires["rl:otp:1.2.3.4:+91900"] == 600


def test_redis_limiter_fails_open_when_backend_is_down():
    class Down:
        def incr(self, k):
            raise ConnectionError("redis down")

    assert RedisRateLimiter(Down()).allow("otp", "x", 1, 60) is True


def test_in_memory_limiter_still_works():
    rl = RateLimiter()
    assert rl.allow("b", "c", 2, 60) and rl.allow("b", "c", 2, 60) and not rl.allow("b", "c", 2, 60)


def test_real_ai_flag_routes_models_to_env_but_keeps_everything_else_mock(monkeypatch):
    from app.config import get_settings
    from app.credentials import _env_credential

    s = get_settings()
    for k, v in {"mock_mode": True, "real_ai": False, "llm_provider": "gemini", "gemini_api_key": "k-test"}.items():
        monkeypatch.setattr(s, k, v)
    assert _env_credential("llm").provider == "mock"            # default: everything mocked
    monkeypatch.setattr(s, "real_ai", True)
    cred = _env_credential("llm")
    assert (cred.provider, cred.origin, cred.api_key) == ("gemini", "env", "k-test")
    assert _env_credential("places").provider == "mock"         # Places, channel stay mocked
    assert _env_credential("channel").provider == "mock"

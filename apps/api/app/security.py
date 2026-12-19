"""Auth tokens (signed, stateless), OTP hashing, simple in-memory rate limiting."""

from __future__ import annotations

import hashlib
import hmac
import logging
import time
from collections import defaultdict, deque

from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from app.config import get_settings

log = logging.getLogger("dukaan.security")

TOKEN_MAX_AGE = 60 * 60 * 24 * 30


def _serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(get_settings().app_secret, salt="dukaan-auth")


def issue_token(owner_id: str) -> str:
    return _serializer().dumps({"sub": owner_id})


def read_token(token: str) -> str | None:
    try:
        data = _serializer().loads(token, max_age=TOKEN_MAX_AGE)
        return data.get("sub")
    except (BadSignature, SignatureExpired):
        return None


def hash_code(phone: str, code: str) -> str:
    return hmac.new(get_settings().app_secret.encode(), f"{phone}:{code}".encode(), hashlib.sha256).hexdigest()


def normalize_phone(phone: str) -> str:
    digits = "".join(ch for ch in phone if ch.isdigit())
    if len(digits) == 10:
        digits = "91" + digits
    return "+" + digits


class RateLimiter:
    """Sliding-window limiter keyed by (bucket, client). Good enough for a single API process."""

    def __init__(self) -> None:
        self.hits: dict[tuple[str, str], deque[float]] = defaultdict(deque)

    def allow(self, bucket: str, client: str, limit: int, window_s: int) -> bool:
        now = time.monotonic()
        q = self.hits[(bucket, client)]
        while q and now - q[0] > window_s:
            q.popleft()
        if len(q) >= limit:
            return False
        q.append(now)
        return True

    def reset(self) -> None:
        self.hits.clear()


class RedisRateLimiter:
    """Fixed-window limiter shared by every API replica (INCR + EXPIRE). Same interface as RateLimiter.

    Fixed windows allow up to 2x the limit across a window boundary; that is fine for abuse control. If Redis is
    unreachable we fail OPEN (allow) and log, because a cache outage must not lock every owner out of login.
    """

    def __init__(self, client) -> None:  # a redis.Redis-compatible client
        self.r = client

    def allow(self, bucket: str, client: str, limit: int, window_s: int) -> bool:
        key = f"rl:{bucket}:{client}"
        try:
            n = self.r.incr(key)
            if n == 1:
                self.r.expire(key, window_s)
            return int(n) <= limit
        except Exception:  # noqa: BLE001
            log.exception("rate limiter backend unavailable; allowing request")
            return True

    def reset(self) -> None:
        for k in self.r.scan_iter("rl:*"):
            self.r.delete(k)


def build_rate_limiter():
    url = get_settings().redis_url
    if not url:
        return RateLimiter()
    import redis  # optional dependency: pip install "dukaan-api[redis]"

    return RedisRateLimiter(redis.Redis.from_url(url, socket_timeout=1, socket_connect_timeout=1))


rate_limiter = build_rate_limiter()

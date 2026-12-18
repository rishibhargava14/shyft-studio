"""Auth tokens (signed, stateless), OTP hashing, simple in-memory rate limiting."""

from __future__ import annotations

import hashlib
import hmac
import time
from collections import defaultdict, deque

from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from app.config import get_settings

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


rate_limiter = RateLimiter()

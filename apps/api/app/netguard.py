"""Outbound-fetch guard against SSRF.

Any URL that an owner (or a third-party listing) can influence must go through `safe_get`. It:
- allows only http/https on ports 80/443, with no user:password in the URL;
- resolves the hostname and refuses it unless EVERY resolved address is a public (global) IP, which blocks
  loopback, private ranges, link-local (cloud metadata at 169.254.169.254), carrier-grade NAT, multicast, etc.;
- follows redirects by hand (max 4 hops) and re-validates every hop, so a public URL cannot bounce into a private one;
- streams the body and stops at `max_bytes`, and enforces a short timeout.

Known limit: the address is validated at resolve time and httpx resolves again when it connects, so a DNS-rebinding
attacker has a tiny window. Production should also run fetches from an egress-restricted worker or an egress proxy.
"""

from __future__ import annotations

import asyncio
import ipaddress
import socket
from dataclasses import dataclass
from urllib.parse import urljoin, urlsplit

import httpx

ALLOWED_PORTS = {80, 443}
MAX_REDIRECTS = 4
BLOCKED_SUFFIXES = (".localhost", ".local", ".internal", ".lan", ".home.arpa")


class UnsafeURL(ValueError):
    """The URL points somewhere we refuse to fetch from."""


@dataclass
class Fetched:
    url: str
    status: int
    content_type: str
    body: bytes
    truncated: bool = False

    @property
    def text(self) -> str:
        return self.body.decode("utf-8", errors="replace")


def _check_ip(raw: str) -> None:
    ip = ipaddress.ip_address(raw.split("%", 1)[0])
    if ip.version == 6 and ip.ipv4_mapped is not None:  # ::ffff:127.0.0.1
        ip = ip.ipv4_mapped
    if not ip.is_global:
        raise UnsafeURL(f"address {ip} is not a public address")


async def _resolve(host: str, port: int) -> list[str]:
    loop = asyncio.get_running_loop()
    try:
        infos = await loop.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise UnsafeURL(f"cannot resolve {host}") from exc
    return sorted({i[4][0] for i in infos})


async def validate_url(url: str, resolver=_resolve) -> str:
    """Return the URL if it is safe to fetch, else raise UnsafeURL."""
    parts = urlsplit(url.strip())
    if parts.scheme not in ("http", "https"):
        raise UnsafeURL("only http and https URLs are allowed")
    if parts.username or parts.password:
        raise UnsafeURL("credentials in the URL are not allowed")
    host = (parts.hostname or "").rstrip(".").lower()
    if not host:
        raise UnsafeURL("missing host")
    try:
        port = parts.port or (443 if parts.scheme == "https" else 80)
    except ValueError as exc:
        raise UnsafeURL("invalid port") from exc
    if port not in ALLOWED_PORTS:
        raise UnsafeURL(f"port {port} is not allowed")
    if host == "localhost" or host.endswith(BLOCKED_SUFFIXES):
        raise UnsafeURL("internal host names are not allowed")
    try:  # a literal IP such as http://2130706433/ or http://[::1]/ is checked directly
        _check_ip(host)
        return url
    except ValueError as exc:
        if isinstance(exc, UnsafeURL):
            raise
    addrs = await resolver(host, port)
    if not addrs:
        raise UnsafeURL(f"cannot resolve {host}")
    for a in addrs:
        _check_ip(a)
    return url


async def safe_get(
    url: str,
    *,
    timeout: float = 12,
    max_bytes: int = 2_000_000,
    headers: dict[str, str] | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
    resolver=_resolve,
) -> Fetched:
    """GET a URL with SSRF protection. Raises UnsafeURL for blocked targets, httpx.HTTPError for network errors."""
    current = url
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=False, headers=headers, transport=transport) as client:
        for _ in range(MAX_REDIRECTS + 1):
            await validate_url(current, resolver)
            async with client.stream("GET", current) as r:
                if r.is_redirect and (loc := r.headers.get("location")):
                    current = urljoin(current, loc)
                    continue
                body = bytearray()
                truncated = False
                async for chunk in r.aiter_bytes():
                    body.extend(chunk)
                    if len(body) > max_bytes:
                        del body[max_bytes:]
                        truncated = True
                        break
                return Fetched(current, r.status_code, r.headers.get("content-type", ""), bytes(body), truncated)
    raise UnsafeURL("too many redirects")

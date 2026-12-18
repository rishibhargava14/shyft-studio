"""DnsProvider: checks that a custom domain points at us. Real lookups use DNS-over-HTTPS (no extra dependency)."""

from __future__ import annotations

from abc import ABC, abstractmethod

import httpx

from app.config import get_settings


class DnsProvider(ABC):
    @abstractmethod
    async def cname(self, host: str) -> list[str]:
        """CNAME targets for `host` (lowercase, no trailing dot); [] when none."""


class DohDns(DnsProvider):
    URL = "https://cloudflare-dns.com/dns-query"

    async def cname(self, host: str) -> list[str]:
        async with httpx.AsyncClient(timeout=8) as client:
            r = await client.get(self.URL, params={"name": host, "type": "CNAME"}, headers={"accept": "application/dns-json"})
            r.raise_for_status()
            return [a["data"].rstrip(".").lower() for a in r.json().get("Answer", []) if a.get("type") == 5]


class MockDns(DnsProvider):
    """MOCK_MODE: every domain is treated as correctly set up, except hosts containing 'notset' (to demo failure)."""

    async def cname(self, host: str) -> list[str]:
        return [] if "notset" in host else [cname_target()]


def cname_target() -> str:
    return f"sites.{get_settings().base_domain}"


def dns_provider() -> DnsProvider:
    return MockDns() if get_settings().mock_mode else DohDns()

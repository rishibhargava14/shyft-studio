"""Stock photos (last resort after owner and Google photos). Always marked is_stock with attribution."""

from __future__ import annotations

from abc import ABC, abstractmethod

import httpx
from pydantic import BaseModel

from app.credentials import ResolvedCredential
from app.services import imagegen


class StockPhoto(BaseModel):
    data: bytes | None = None
    url: str | None = None
    attribution: str
    tag: str = "texture"


class StockProvider(ABC):
    @abstractmethod
    async def search(self, query: str, n: int = 1) -> list[StockPhoto]: ...


class MockStockProvider(StockProvider):
    """Abstract textures only (allowed by §6.3), so nothing pretends to be the owner's premises or products."""

    async def search(self, query, n=1):
        return [
            StockPhoto(data=imagegen.scene("texture", "", f"{query}-{i}"), attribution="Abstract texture (stock)")
            for i in range(n)
        ]


class UnsplashProvider(StockProvider):  # pragma: no cover - network
    def __init__(self, cred: ResolvedCredential):
        self.key = cred.api_key or ""

    async def search(self, query, n=1):
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.get(
                "https://api.unsplash.com/search/photos",
                params={"query": query, "per_page": n, "orientation": "landscape", "content_filter": "high"},
                headers={"Authorization": f"Client-ID {self.key}"},
            )
            r.raise_for_status()
            results = r.json().get("results", [])
            out = []
            for res in results[:n]:
                img = await client.get(res["urls"]["regular"])
                out.append(StockPhoto(
                    data=img.content,
                    attribution=f"Photo by {res['user']['name']} on Unsplash",
                ))
                # Unsplash API guidelines: trigger the download endpoint when a photo is used.
                await client.get(res["links"]["download_location"], headers={"Authorization": f"Client-ID {self.key}"})
        return out


def stock_provider(cred: ResolvedCredential) -> StockProvider:
    return MockStockProvider() if cred.is_mock else UnsplashProvider(cred)

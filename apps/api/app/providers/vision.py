"""VisionProvider: classify an uploaded photo and extract structured data from it."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

from app.fixtures import find_by_name
from app.schemas.agent_io import PhotoExtraction

KEYWORDS = [
    ("menu", "menu"), ("rate", "rate_card"), ("price", "rate_card"), ("card", "visiting_card"),
    ("visiting", "visiting_card"), ("store", "storefront"), ("shop", "storefront"), ("front", "storefront"),
    ("logo", "logo"), ("interior", "interior"), ("inside", "interior"), ("team", "team"), ("staff", "team"),
    ("product", "product"), ("cake", "product"), ("item", "product"), ("dish", "product"), ("screenshot", "other"),
]


class VisionProvider(ABC):
    @abstractmethod
    async def extract(self, data: bytes, mime: str, filename: str, business_name: str | None, category: str | None,
                      ctx) -> PhotoExtraction: ...


class MockVisionProvider(VisionProvider):
    """Uses golden fixtures keyed by file name; otherwise classifies from the file name only (no invented data)."""

    async def extract(self, data, mime, filename, business_name, category, ctx):
        stem = Path(filename or "").stem.lower()
        g = find_by_name(business_name)
        if g:
            for key, ext in (g.get("photos") or {}).items():
                if Path(key).stem.lower() == stem or Path(key).stem.lower() in stem:
                    return PhotoExtraction.model_validate(ext)
        kind = next((k for word, k in KEYWORDS if word in stem), "product")
        tags = [kind] if kind in ("storefront", "product", "interior", "team", "logo") else []
        return PhotoExtraction(kind=kind, tags=tags)


class AdkVisionProvider(VisionProvider):
    """Any multimodal model through an ADK agent (Gemini natively; OpenAI/Anthropic via LiteLLM)."""

    async def extract(self, data, mime, filename, business_name, category, ctx):
        from app.agents.runtime import run_structured

        return await run_structured(
            "vision_extractor", "vision_extractor", PhotoExtraction,
            {"filename": filename, "business_name": business_name, "category": category},
            ctx, provider_kind="vision", images=[(data, mime)],
        )


def vision_provider(ctx) -> VisionProvider:
    return MockVisionProvider() if ctx.provider("vision").cred.is_mock else AdkVisionProvider()

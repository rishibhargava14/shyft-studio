"""Bring-your-own API keys and model choices.

Resolution order for each provider kind: owner's saved credential -> environment variables -> mock.
Keys are encrypted at rest with a Fernet key derived from APP_SECRET and never returned in full.
"""

from __future__ import annotations

import base64
import hashlib
from dataclasses import dataclass, field
from typing import Any, Literal

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import ProviderCredential

Kind = Literal["llm", "vision", "stt", "places", "stock", "channel"]
KINDS: tuple[str, ...] = ("llm", "vision", "stt", "places", "stock", "channel")

# Catalogue shown in Settings. "Any LiteLLM provider" is accepted too: provider is free text.
PROVIDER_CATALOGUE: dict[str, list[dict[str, Any]]] = {
    "llm": [
        {"provider": "gemini", "label": "Google Gemini", "models": ["gemini-3.8-flash", "gemini-2.5-flash", "gemini-2.5-pro"]},
        {"provider": "anthropic", "label": "Anthropic Claude", "models": ["claude-sonnet-4-5", "claude-haiku-4-5", "claude-opus-4-1"]},
        {"provider": "openai", "label": "OpenAI", "models": ["gpt-4o-mini", "gpt-4o", "gpt-4.1-mini"]},
        {"provider": "groq", "label": "Groq", "models": ["llama-3.3-70b-versatile"]},
        {"provider": "openrouter", "label": "OpenRouter", "models": ["google/gemini-2.5-flash", "anthropic/claude-sonnet-4.5"]},
        {"provider": "mistral", "label": "Mistral", "models": ["mistral-large-latest", "mistral-small-latest"]},
        {"provider": "ollama", "label": "Ollama (local)", "models": ["llama3.1", "qwen2.5"], "needs_key": False},
        {"provider": "mock", "label": "Mock (no key, deterministic)", "models": ["mock"], "needs_key": False},
    ],
    "vision": [
        {"provider": "gemini", "label": "Google Gemini", "models": ["gemini-3.8-flash", "gemini-2.5-flash", "gemini-2.5-pro"]},
        {"provider": "openai", "label": "OpenAI", "models": ["gpt-4o-mini", "gpt-4o"]},
        {"provider": "anthropic", "label": "Anthropic Claude", "models": ["claude-sonnet-4-5"]},
        {"provider": "mock", "label": "Mock", "models": ["mock"], "needs_key": False},
    ],
    "stt": [
        {"provider": "whisper_api", "label": "OpenAI Whisper API", "models": ["whisper-1", "gpt-4o-mini-transcribe"]},
        {"provider": "faster_whisper", "label": "faster-whisper (local)", "models": ["small", "medium"], "needs_key": False},
        {"provider": "mock", "label": "Mock", "models": ["mock"], "needs_key": False},
    ],
    "places": [
        {"provider": "google_places", "label": "Google Places API", "models": []},
        {"provider": "mock", "label": "Mock", "models": [], "needs_key": False},
    ],
    "stock": [
        {"provider": "unsplash", "label": "Unsplash", "models": []},
        {"provider": "mock", "label": "Mock", "models": [], "needs_key": False},
    ],
    "channel": [
        {"provider": "twilio", "label": "Twilio WhatsApp", "models": [], "extra": ["account_sid", "whatsapp_from"]},
        {"provider": "whatsapp_cloud", "label": "WhatsApp Cloud API", "models": [], "extra": ["phone_number_id"]},
        {"provider": "mock", "label": "In-app chat (demo)", "models": [], "needs_key": False},
    ],
}


@dataclass
class ResolvedCredential:
    kind: str
    provider: str
    model: str | None = None
    api_key: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)
    origin: Literal["owner", "env", "mock"] = "mock"

    @property
    def is_mock(self) -> bool:
        return self.provider == "mock"


def _fernet() -> Fernet:
    digest = hashlib.sha256(("dukaan-keys:" + get_settings().app_secret).encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt(secret: str) -> str:
    return _fernet().encrypt(secret.encode()).decode()


def decrypt(token: str) -> str | None:
    try:
        return _fernet().decrypt(token.encode()).decode()
    except (InvalidToken, ValueError):
        return None


def mask(secret: str | None) -> str | None:
    if not secret:
        return None
    return "••••" + secret[-4:]


def _env_credential(kind: str) -> ResolvedCredential:
    s = get_settings()
    if kind == "llm":
        prov = s.llm_provider.lower()
        if s.ai_is_mock or prov == "mock":
            return ResolvedCredential("llm", "mock", "mock", origin="mock")
        key = {"gemini": s.gemini_api_key, "anthropic": s.anthropic_api_key, "openai": s.openai_api_key}.get(prov)
        model = s.llm_model
        if prov == "anthropic" and model.startswith("gemini"):
            model = "claude-sonnet-4-5"
        return ResolvedCredential("llm", prov, model, key, origin="env")
    if kind == "vision":
        prov = s.vision_provider.lower()
        if s.ai_is_mock or prov == "mock":
            return ResolvedCredential("vision", "mock", "mock", origin="mock")
        key = {"gemini": s.gemini_api_key, "anthropic": s.anthropic_api_key, "openai": s.openai_api_key}.get(prov)
        return ResolvedCredential("vision", prov, s.vision_model, key, origin="env")
    if kind == "stt":
        prov = s.stt_provider.lower()
        if s.ai_is_mock or prov == "mock":
            return ResolvedCredential("stt", "mock", "mock", origin="mock")
        return ResolvedCredential("stt", prov, "whisper-1" if prov == "whisper_api" else "small", s.openai_api_key, origin="env")
    if kind == "places":
        if s.mock_mode or not s.google_places_api_key:
            return ResolvedCredential("places", "mock", origin="mock")
        return ResolvedCredential("places", "google_places", api_key=s.google_places_api_key, origin="env")
    if kind == "stock":
        if s.mock_mode or not s.unsplash_access_key:
            return ResolvedCredential("stock", "mock", origin="mock")
        return ResolvedCredential("stock", "unsplash", api_key=s.unsplash_access_key, origin="env")
    if kind == "channel":
        prov = s.channel_provider.lower()
        if s.mock_mode or prov == "mock":
            return ResolvedCredential("channel", "mock", origin="mock")
        if prov == "twilio":
            return ResolvedCredential(
                "channel", "twilio", api_key=s.twilio_auth_token,
                extra={"account_sid": s.twilio_account_sid, "whatsapp_from": s.twilio_whatsapp_from}, origin="env",
            )
        return ResolvedCredential(
            "channel", "whatsapp_cloud", api_key=s.whatsapp_token,
            extra={"phone_number_id": s.whatsapp_phone_number_id}, origin="env",
        )
    raise ValueError(kind)


def resolve(db: Session | None, owner_id: str | None, kind: str) -> ResolvedCredential:
    if db is not None and owner_id:
        row = db.scalar(
            select(ProviderCredential).where(ProviderCredential.owner_id == owner_id, ProviderCredential.kind == kind)
        )
        if row is not None:
            key = decrypt(row.api_key_enc) if row.api_key_enc else None
            return ResolvedCredential(kind, row.provider, row.model, key, dict(row.extra or {}), origin="owner")
    return _env_credential(kind)


def save(
    db: Session, owner_id: str, kind: str, provider: str, model: str | None, api_key: str | None, extra: dict | None
) -> ProviderCredential:
    if kind not in KINDS:
        raise ValueError(f"unknown kind {kind}")
    row = db.scalar(
        select(ProviderCredential).where(ProviderCredential.owner_id == owner_id, ProviderCredential.kind == kind)
    )
    if row is None:
        row = ProviderCredential(owner_id=owner_id, kind=kind, provider=provider)
        db.add(row)
    row.provider = provider.strip()
    row.model = (model or "").strip() or None
    if api_key:  # empty string keeps the stored key
        row.api_key_enc = encrypt(api_key.strip())
    row.extra = extra or {}
    db.flush()
    return row


def delete(db: Session, owner_id: str, kind: str) -> None:
    row = db.scalar(
        select(ProviderCredential).where(ProviderCredential.owner_id == owner_id, ProviderCredential.kind == kind)
    )
    if row:
        db.delete(row)
        db.flush()


def describe(db: Session, owner_id: str) -> list[dict[str, Any]]:
    out = []
    for kind in KINDS:
        r = resolve(db, owner_id, kind)
        out.append(
            {
                "kind": kind,
                "provider": r.provider,
                "model": r.model,
                "origin": r.origin,
                "key_hint": mask(r.api_key) if r.origin == "owner" else ("from server env" if r.api_key else None),
                "extra": {k: v for k, v in r.extra.items() if "token" not in k and "secret" not in k},
                "catalogue": PROVIDER_CATALOGUE[kind],
            }
        )
    return out

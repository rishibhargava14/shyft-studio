"""Environment settings (§16). Every secret comes from env; owners may override model keys in Settings."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

API_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = API_ROOT.parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(REPO_ROOT / ".env"), str(API_ROOT / ".env")), extra="ignore", case_sensitive=False
    )

    mock_mode: bool = True
    # With MOCK_MODE=true, REAL_AI=true still sends writing, photo-reading and voice calls to the real models set in
    # LLM_PROVIDER / VISION_PROVIDER / STT_PROVIDER. Login (code 123456), Places, WhatsApp and DNS stay mocked, so
    # you can demo and evaluate a real model without Twilio or Google Places.
    real_ai: bool = False
    app_secret: str = "dev-secret-change-me"
    app_url: str = "http://localhost:3000"
    api_url: str = "http://localhost:8000"
    base_domain: str = "dukaan.localhost"
    run_worker: bool = True
    run_scheduler: bool = True  # daily nudges + weekly digest (periodic jobs in the worker)
    log_level: str = "INFO"
    redis_url: str = ""  # shared rate limiting across API replicas; empty = in-memory (single process only)

    database_url: str = f"sqlite:///{(API_ROOT / 'data' / 'dukaan.db').as_posix()}"
    storage_backend: str = "local"
    storage_dir: str = str(API_ROOT / "storage")
    s3_endpoint: str = "http://localhost:9000"
    s3_bucket: str = "dukaan"
    s3_access_key: str = "minioadmin"
    s3_secret_key: str = "minioadmin"

    llm_provider: str = "mock"
    llm_max_concurrency: int = 3  # model calls in flight at once (free Gemini keys allow ~10 requests/minute)
    llm_model: str = "gemini-3.8-flash"
    gemini_api_key: str = ""
    anthropic_api_key: str = ""
    vision_provider: str = "mock"
    vision_model: str = "gemini-3.8-flash"
    stt_provider: str = "mock"
    openai_api_key: str = ""
    google_places_api_key: str = ""
    unsplash_access_key: str = ""

    channel_provider: str = "mock"
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_whatsapp_from: str = ""
    whatsapp_token: str = ""
    whatsapp_phone_number_id: str = ""
    whatsapp_verify_token: str = ""
    whatsapp_app_secret: str = ""

    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "Dukaan Sites <hello@dukaan.localhost>"

    max_upload_mb: int = 10
    max_audio_seconds: int = 90

    @field_validator(
        "gemini_api_key", "anthropic_api_key", "openai_api_key", "google_places_api_key", "unsplash_access_key",
        "redis_url", "database_url", "app_url", "api_url", mode="before",
    )
    @classmethod
    def _clean_secret(cls, v):
        # Dashboards and .env imports often keep stray quotes / newlines / spaces around a pasted value.
        # A key with a trailing newline makes every model call fail with an auth error.
        if isinstance(v, str):
            return "".join(v.split()).strip("\"'")
        return v

    @field_validator("database_url")
    @classmethod
    def _normalize_db_url(cls, v: str) -> str:
        # Hosts like Render/Neon hand out postgres:// or postgresql:// URLs; SQLAlchemy needs the psycopg driver name.
        for prefix in ("postgres://", "postgresql://"):
            if v.startswith(prefix):
                return "postgresql+psycopg://" + v[len(prefix):]
        return v

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


    @property
    def ai_is_mock(self) -> bool:
        return self.mock_mode and not self.real_ai


@lru_cache
def get_settings() -> Settings:
    return Settings()

"""TranscriptionProvider: voice notes (en / hi / Hinglish) to text."""

from __future__ import annotations

import io
from abc import ABC, abstractmethod

import httpx
from pydantic import BaseModel

from app.credentials import ResolvedCredential
from app.fixtures import defaults, find_by_name


class Transcript(BaseModel):
    text: str
    language: str | None = None


class TranscriptionProvider(ABC):
    @abstractmethod
    async def transcribe(self, data: bytes, filename: str, mime: str, *, business_name: str | None,
                         category: str | None, question_id: str | None) -> Transcript: ...


class MockTranscriptionProvider(TranscriptionProvider):
    """Returns the golden business's scripted transcript (per question if provided), else a category default."""

    async def transcribe(self, data, filename, mime, *, business_name, category, question_id):
        g = find_by_name(business_name)
        if g:
            by_q = g.get("voice_transcripts") or {}
            if question_id and question_id in by_q:
                return Transcript(text=by_q[question_id].strip(), language=g.get("voice_language", "en"))
            if g.get("voice_transcript"):
                return Transcript(text=g["voice_transcript"].strip(), language=g.get("voice_language", "en"))
        text = defaults()["transcripts"].get(category or "other", defaults()["transcripts"]["other"])
        return Transcript(text=" ".join(text.split()), language="en")


class WhisperAPIProvider(TranscriptionProvider):  # pragma: no cover - network
    def __init__(self, cred: ResolvedCredential):
        self.key = cred.api_key or ""
        self.model = cred.model or "whisper-1"

    async def transcribe(self, data, filename, mime, *, business_name, category, question_id):
        async with httpx.AsyncClient(timeout=60) as client:
            r = await client.post(
                "https://api.openai.com/v1/audio/transcriptions",
                headers={"Authorization": f"Bearer {self.key}"},
                files={"file": (filename or "voice.webm", data, mime or "audio/webm")},
                data={"model": self.model, "response_format": "verbose_json"},
            )
            r.raise_for_status()
            body = r.json()
        return Transcript(text=body.get("text", "").strip(), language=body.get("language"))


class FasterWhisperProvider(TranscriptionProvider):  # pragma: no cover - optional heavy dependency
    _model = None

    def __init__(self, cred: ResolvedCredential):
        self.size = cred.model or "small"

    async def transcribe(self, data, filename, mime, *, business_name, category, question_id):
        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:
            raise RuntimeError("faster-whisper is not installed: pip install 'dukaan-api[local-stt]'") from exc
        if FasterWhisperProvider._model is None:
            FasterWhisperProvider._model = WhisperModel(self.size, compute_type="int8")
        segments, info = FasterWhisperProvider._model.transcribe(io.BytesIO(data))
        return Transcript(text=" ".join(s.text.strip() for s in segments), language=info.language)


def transcription_provider(cred: ResolvedCredential) -> TranscriptionProvider:
    if cred.is_mock:
        return MockTranscriptionProvider()
    if cred.provider == "faster_whisper":
        return FasterWhisperProvider(cred)
    return WhisperAPIProvider(cred)

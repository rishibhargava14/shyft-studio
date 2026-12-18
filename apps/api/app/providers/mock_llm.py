"""Deterministic ADK model for MOCK_MODE.

It reads the same `<context>{json}</context>` block real models receive and dispatches to a rule-based
handler per agent (see app/agents/mock_handlers.py). Output is JSON matching the agent's output_schema.
"""

from __future__ import annotations

import json
import re
from collections.abc import AsyncGenerator, Callable
from typing import Any

from google.adk.models import BaseLlm, LlmRequest, LlmResponse
from google.genai import types

Handler = Callable[[dict[str, Any], dict[str, Any]], dict[str, Any]]
HANDLERS: dict[str, Handler] = {}

CONTEXT_RE = re.compile(r"<context>\s*(.*?)\s*</context>", re.S)
VAR_RE = re.compile(r"<(mode|retry_error)>\s*(.*?)\s*</\1>", re.S)


def mock_handler(agent_key: str) -> Callable[[Handler], Handler]:
    def deco(fn: Handler) -> Handler:
        HANDLERS[agent_key] = fn
        return fn

    return deco


def _request_text(req: LlmRequest) -> str:
    chunks: list[str] = []
    for c in req.contents or []:
        for p in c.parts or []:
            if p.text:
                chunks.append(p.text)
    return "\n".join(chunks)


def _images(req: LlmRequest) -> list[dict[str, Any]]:
    out = []
    for c in req.contents or []:
        for p in c.parts or []:
            if p.inline_data is not None:
                out.append({"mime": p.inline_data.mime_type, "size": len(p.inline_data.data or b"")})
    return out


class MockLlm(BaseLlm):
    agent_key: str = "unknown"

    @classmethod
    def supported_models(cls) -> list[str]:
        return [r"mock/.*"]

    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse, None]:
        from app.agents import mock_handlers  # noqa: F401  (registers handlers)

        text = _request_text(llm_request)
        m = CONTEXT_RE.search(text)
        context = json.loads(m.group(1)) if m else {}
        meta = {k: v for k, v in VAR_RE.findall(text)}
        meta["images"] = _images(llm_request)
        handler = HANDLERS.get(self.agent_key)
        if handler is None:
            raise RuntimeError(f"No mock handler registered for agent '{self.agent_key}'")
        result = handler(context, meta)
        payload = json.dumps(result, ensure_ascii=False)
        yield LlmResponse(
            content=types.Content(role="model", parts=[types.Part(text=payload)]),
            usage_metadata=types.GenerateContentResponseUsageMetadata(
                prompt_token_count=len(text) // 4, candidates_token_count=len(payload) // 4
            ),
        )

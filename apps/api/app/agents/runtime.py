"""Run one ADK LlmAgent with structured output, retry-once on invalid output, and log every call to llm_calls."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import queue
import re
import threading
import time
import weakref
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any, TypeVar

from google.adk.agents import LlmAgent
from google.adk.runners import InMemoryRunner
from google.genai import types
from jinja2 import Environment, FileSystemLoader, StrictUndefined
from pydantic import BaseModel, ValidationError

from app.config import API_ROOT, get_settings
from app.credentials import ResolvedCredential, resolve
from app.db import session_scope
from app.models import LlmCall
from app.providers.llm import LLMProvider, provider_for

log = logging.getLogger("dukaan.agents")
T = TypeVar("T", bound=BaseModel)
PROMPTS_DIR = API_ROOT / "prompts"
USER_MARKER = "<!-- user -->"


class AgentOutputError(RuntimeError):
    """Raised when an agent fails validation twice. Fails loudly by design (spec §2)."""


@dataclass
class AgentContext:
    business_id: str | None = None
    owner_id: str | None = None
    job_id: str | None = None
    request_id: str | None = None
    _providers: dict[str, LLMProvider] = field(default_factory=dict)
    creds: dict[str, ResolvedCredential] = field(default_factory=dict)

    def provider(self, kind: str = "llm") -> LLMProvider:
        if kind not in self._providers:
            cred = self.creds.get(kind)
            if cred is None:
                with session_scope() as db:
                    cred = resolve(db, self.owner_id, kind)
            if kind == "vision" and cred.provider in ("mock",):
                cred = ResolvedCredential("vision", "mock", "mock", origin=cred.origin)
            self._providers[kind] = provider_for(cred)
        return self._providers[kind]


@lru_cache
def _jinja() -> Environment:
    env = Environment(loader=FileSystemLoader(str(PROMPTS_DIR)), undefined=StrictUndefined, autoescape=False)
    env.filters["tojson_pretty"] = lambda v: json.dumps(v, ensure_ascii=False, indent=1, default=str)
    return env


def render_prompt(prompt_id: str, **variables: Any) -> tuple[str, str]:
    raw = _jinja().get_template(f"{prompt_id}.md").render(**variables)
    if USER_MARKER not in raw:
        raise ValueError(f"prompt {prompt_id} is missing the '{USER_MARKER}' separator")
    system, user = raw.split(USER_MARKER, 1)
    return system.strip(), user.strip()


def _hash_inputs(context: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(context, sort_keys=True, default=str).encode()).hexdigest()[:32]


class _LlmCallWriter:
    """Persists llm_calls from a daemon thread so logging never waits on the caller's open DB transaction
    (SQLite allows one writer at a time). `flush()` blocks until everything queued is written."""

    def __init__(self) -> None:
        self.q: queue.Queue[dict[str, Any]] = queue.Queue()
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()

    def _run(self) -> None:
        while True:
            row = self.q.get()
            try:
                for attempt in range(20):
                    try:
                        with session_scope() as db:
                            db.add(LlmCall(**row))
                        break
                    except Exception:
                        if attempt == 19:
                            log.exception("failed to record llm call")
                        time.sleep(0.25)
            finally:
                self.q.task_done()

    def put(self, row: dict[str, Any]) -> None:
        with self._lock:
            if self._thread is None or not self._thread.is_alive():
                self._thread = threading.Thread(target=self._run, name="llm-call-writer", daemon=True)
                self._thread.start()
        self.q.put(row)

    def flush(self) -> None:
        self.q.join()


llm_call_writer = _LlmCallWriter()


def flush_llm_calls() -> None:
    llm_call_writer.flush()


def _log_call(ctx: AgentContext, agent: str, prompt_id: str, provider: LLMProvider, inputs_hash: str, **kw: Any) -> None:
    llm_call_writer.put(dict(
        agent=agent, prompt_id=prompt_id, inputs_hash=inputs_hash, provider=provider.cred.provider,
        model=provider.model_name, business_id=ctx.business_id, job_id=ctx.job_id, request_id=ctx.request_id, **kw,
    ))


async def _run_structured_once(
    agent_name: str,
    prompt_id: str,
    output_model: type[T],
    context: dict[str, Any],
    ctx: AgentContext,
    *,
    provider_kind: str = "llm",
    variables: dict[str, Any] | None = None,
    images: list[tuple[bytes, str]] | None = None,
    validate: Callable[[T], list[str]] | None = None,
    repair: Callable[[T], T] | None = None,
) -> T:
    """Run an ADK LlmAgent whose output must match `output_model`.

    On schema or semantic validation failure, retry once with the error appended; then either `repair`
    the second result (if given) or raise AgentOutputError.
    """
    provider = ctx.provider(provider_kind)
    inputs_hash = _hash_inputs(context)
    context_json = json.dumps(context, ensure_ascii=False, default=str)
    retry_error: str | None = None
    for attempt in (1, 2):
        system, user = render_prompt(
            prompt_id, context=context, context_json=context_json, retry_error=retry_error, **(variables or {})
        )
        agent = LlmAgent(
            name=agent_name,
            model=provider.adk_model(agent_name),
            instruction=lambda _ctx, s=system: s,  # callable => ADK does not template-inject braces
            output_schema=output_model,
            output_key="result",
        )
        runner = InMemoryRunner(agent=agent, app_name="dukaan")
        session = await runner.session_service.create_session(app_name="dukaan", user_id=ctx.business_id or "anon")
        parts = [types.Part(text=user)]
        for data, mime in images or []:
            parts.append(types.Part.from_bytes(data=data, mime_type=mime))
        started = time.perf_counter()
        raw_text: str | None = None
        tokens_in = tokens_out = None
        try:
            async for ev in runner.run_async(
                user_id=ctx.business_id or "anon",
                session_id=session.id,
                new_message=types.Content(role="user", parts=parts),
            ):
                if ev.author == agent_name and ev.content and ev.content.parts:
                    raw_text = "".join(p.text or "" for p in ev.content.parts) or raw_text
                if ev.usage_metadata:
                    tokens_in = ev.usage_metadata.prompt_token_count
                    tokens_out = ev.usage_metadata.candidates_token_count
            final = await runner.session_service.get_session(
                app_name="dukaan", user_id=ctx.business_id or "anon", session_id=session.id
            )
            if final is None or "result" not in final.state:
                raise ValueError("agent produced no structured output")
            result = output_model.model_validate(final.state["result"])
            problems = validate(result) if validate else []
            latency = int((time.perf_counter() - started) * 1000)
            if problems and attempt == 1:
                raise ValueError("; ".join(problems))
            if problems and repair is not None:
                result = repair(result)
            elif problems:
                raise AgentOutputError(f"{agent_name}: {'; '.join(problems)}")
            _log_call(
                ctx, agent_name, prompt_id, provider, inputs_hash,
                output=raw_text, latency_ms=latency, tokens_in=tokens_in, tokens_out=tokens_out, attempt=attempt,
            )
            return result
        except AgentOutputError:
            raise
        except (ValidationError, ValueError, KeyError, json.JSONDecodeError) as exc:
            latency = int((time.perf_counter() - started) * 1000)
            retry_error = str(exc)[:1500]
            _log_call(
                ctx, agent_name, prompt_id, provider, inputs_hash,
                output=raw_text, error=retry_error, latency_ms=latency, attempt=attempt,
            )
            log.warning("agent %s attempt %s invalid output: %s", agent_name, attempt, retry_error[:200])
    raise AgentOutputError(f"{agent_name} returned invalid output twice: {retry_error}")


_TRANSIENT = ("429", "503", "500", "resource_exhausted", "unavailable", "overloaded", "deadline", "timeout", "timed out",
              "rate limit", "quota", "temporarily", "connection", "internal")
# A per-day quota stays exhausted for hours: retrying only makes the owner wait for nothing.
_DAILY_QUOTA = ("perday", "per day", "per_day", "daily")

_SEMAPHORES: "weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Semaphore]" = weakref.WeakKeyDictionary()


def _llm_slot() -> asyncio.Semaphore:
    """One semaphore per event loop. A site build fires ~10 writing calls with asyncio.gather; Gemini's free tier
    allows about 10 requests a minute, so unbounded fan-out turns into a wall of 429s. LLM_MAX_CONCURRENCY caps it."""
    loop = asyncio.get_running_loop()
    sem = _SEMAPHORES.get(loop)
    if sem is None:
        sem = _SEMAPHORES[loop] = asyncio.Semaphore(max(1, get_settings().llm_max_concurrency))
    return sem


def _is_transient(exc: Exception) -> bool:
    text = f"{type(exc).__name__} {exc}".lower()
    if any(t in text for t in _DAILY_QUOTA):
        return False
    return any(t in text for t in _TRANSIENT)


_RETRY_HINT = re.compile(r"retry(?:delay)?\W{1,6}(?:in\s+)?(\d+(?:\.\d+)?)\s*s", re.IGNORECASE)


def _server_delay(msg: str) -> float | None:
    """Gemini 429s say 'Please retry in 23.4s' / "retryDelay": "23s". Honour it instead of guessing."""
    m = _RETRY_HINT.search(msg)
    return float(m.group(1)) if m else None


def _explain(msg: str) -> str:
    """Plain-words prefix for the failures people actually hit, so the UI / admin page says what to fix."""
    low = msg.lower()
    if any(t in low for t in ("access_token_type_unsupported", "api_key_invalid", "api key not valid", "unauthenticated",
                              "api_key_service_blocked", "permission_denied", "missing key inputs")):
        return ("The Gemini key was rejected. Create a Gemini API key in Google AI Studio (not a Vertex/Cloud key), "
                "paste the whole key into GEMINI_API_KEY with no quotes or spaces, and redeploy. ")
    if "no longer available" in low or "not_found" in low or ("404" in low and "not found" in low):
        return ("The model is not available for this key. Set LLM_MODEL and VISION_MODEL to gemini-3.8-flash "
                "(older gemini-2.5-* models are limited to accounts that used them recently) and redeploy. ")
    if any(t in low for t in _DAILY_QUOTA) and ("quota" in low or "429" in low or "resource_exhausted" in low):
        return "The daily Gemini quota for this key is used up. Wait for the reset or use a key with billing enabled. "
    return ""


async def run_structured(
    agent_name: str,
    prompt_id: str,
    output_model: type[T],
    context: dict[str, Any],
    ctx: AgentContext,
    **kw: Any,
) -> T:
    """`_run_structured_once` plus provider-failure handling.

    Rate limits / overload (very common on Gemini's free tier, where a site build makes many calls at once) are
    retried with backoff that follows the server's own "retry in Ns" hint, and the number of calls in flight is
    capped (LLM_MAX_CONCURRENCY). Every other provider failure (bad key, wrong model, no access) is recorded in
    llm_calls and the log with its real message, so /admin/llm and the Render logs show WHY instead of a generic failure.
    """
    delays = (5, 15, 30, 60)
    for i in range(len(delays) + 1):
        try:
            async with _llm_slot():
                return await _run_structured_once(agent_name, prompt_id, output_model, context, ctx, **kw)
        except (AgentOutputError, asyncio.CancelledError):
            raise
        except Exception as exc:  # noqa: BLE001 - provider / network / auth failure
            msg = f"{type(exc).__name__}: {str(exc)[:600]}"
            try:
                provider = ctx.provider(kw.get("provider_kind", "llm"))
                _log_call(ctx, agent_name, prompt_id, provider, _hash_inputs(context), error=msg[:1500], attempt=i + 1)
            except Exception:  # noqa: BLE001
                pass
            if i < len(delays) and _is_transient(exc):
                wait = min(90.0, max(delays[i], (_server_delay(msg) or 0) + 1))
                log.warning("agent %s provider error (retry %s in %ss): %s", agent_name, i + 1, wait, msg[:300])
                await asyncio.sleep(wait)
                continue
            log.error("agent %s provider error: %s", agent_name, msg)
            raise AgentOutputError(f"{agent_name} could not reach the model. {_explain(msg)}{msg}") from exc
    raise AgentOutputError(f"{agent_name} failed")  # unreachable

"""LLMProvider: hands an ADK model object to agents. Mock / Gemini (native ADK) / Anthropic + anything else via LiteLLM."""

from __future__ import annotations

from abc import ABC, abstractmethod

from google.adk.models import BaseLlm

from app.credentials import ResolvedCredential


class LLMProvider(ABC):
    name: str = "base"

    def __init__(self, cred: ResolvedCredential):
        self.cred = cred

    @property
    def model_name(self) -> str:
        return self.cred.model or "default"

    @abstractmethod
    def adk_model(self, agent_key: str) -> BaseLlm | str: ...


class MockProvider(LLMProvider):
    name = "mock"

    def adk_model(self, agent_key: str) -> BaseLlm:
        from app.providers.mock_llm import MockLlm

        return MockLlm(model=f"mock/{agent_key}", agent_key=agent_key)


class GeminiProvider(LLMProvider):
    """Native ADK Gemini. A per-owner key gets its own google-genai client."""

    name = "gemini"

    def adk_model(self, agent_key: str) -> BaseLlm | str:
        from google.adk.models import Gemini

        model = (self.cred.model or "gemini-3.8-flash").removeprefix("gemini/")
        if self.cred.api_key:
            from google.genai import Client

            return Gemini(model=model, client=Client(api_key=self.cred.api_key))
        return Gemini(model=model)


class LiteLLMProvider(LLMProvider):
    """Any LiteLLM provider: anthropic, openai, groq, openrouter, mistral, ollama, azure, bedrock..."""

    name = "litellm"

    def adk_model(self, agent_key: str) -> BaseLlm:
        from google.adk.models.lite_llm import LiteLlm

        model = self.cred.model or ""
        prefix = f"{self.cred.provider}/"
        if not model.startswith(prefix):
            model = prefix + model
        kwargs = {}
        if self.cred.api_key:
            kwargs["api_key"] = self.cred.api_key
        if self.cred.extra.get("api_base"):
            kwargs["api_base"] = self.cred.extra["api_base"]
        return LiteLlm(model=model, **kwargs)


class AnthropicProvider(LiteLLMProvider):
    name = "anthropic"


def provider_for(cred: ResolvedCredential) -> LLMProvider:
    if cred.provider == "mock":
        return MockProvider(cred)
    if cred.provider == "gemini":
        return GeminiProvider(cred)
    if cred.provider == "anthropic":
        return AnthropicProvider(cred)
    return LiteLLMProvider(cred)

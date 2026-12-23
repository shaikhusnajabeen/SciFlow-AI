"""Centralized multi-provider LLM management service (Groq, OpenAI, Anthropic).

Features:
- Reads credentials strictly from environment variables / ``Settings``.
- Requires at most one configured provider (never all three).
- Supports configurable preferred provider, model override, timeout, and retries.
- Automatically falls back to another configured provider on API / rate-limit errors.
- Raises ``NoLLMProviderConfiguredError`` when no credentials exist so agents can
  activate explicit offline fallback mode safely.
- Never logs or leaks API keys.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import logging
import re
import time
from typing import Any, Callable, TypeVar

from pydantic import BaseModel, ValidationError

from app.core.settings import Settings, settings

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)

SUPPORTED_PROVIDERS: tuple[str, ...] = ("groq", "openai", "anthropic")

DEFAULT_MODELS: dict[str, str] = {
    "groq": "llama-3.3-70b-versatile",
    "openai": "gpt-4o-mini",
    "anthropic": "claude-3-5-sonnet-latest",
}


class NoLLMProviderConfiguredError(RuntimeError):
    """Raised when no LLM provider API key is configured in the environment."""


class LLMProviderError(RuntimeError):
    """Raised when all configured LLM providers fail to generate a valid response."""


@dataclass(frozen=True)
class LLMResponse:
    """Normalized response envelope returned by ``LLMService``."""

    content: str
    provider: str
    model: str
    latency_seconds: float


def _sanitize_error(message: str, secrets: list[str]) -> str:
    """Redact any configured secret values from error messages before logging."""
    cleaned = message
    for secret in secrets:
        if secret and len(secret) >= 6:
            cleaned = cleaned.replace(secret, "[REDACTED]")
    return cleaned


def extract_json_object(raw_text: str) -> dict[str, Any]:
    """Extract and parse a JSON object from an LLM text response."""
    text = raw_text.strip()
    if not text:
        raise ValueError("LLM returned an empty response.")

    # Strip optional markdown code fences.
    fence_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, flags=re.DOTALL | re.IGNORECASE)
    if fence_match:
        text = fence_match.group(1).strip()

    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end == -1 or end <= start:
            raise ValueError("No valid JSON object found in LLM response.")
        parsed = json.loads(text[start : end + 1])

    if not isinstance(parsed, dict):
        raise ValueError("Parsed LLM JSON payload must be an object.")
    return parsed


def _build_default_chat_model(
    provider: str,
    model: str,
    api_key: str,
    timeout: float,
    temperature: float,
) -> Any:
    """Lazily import and construct a LangChain chat model for the given provider."""
    if provider == "groq":
        from langchain_groq import ChatGroq

        return ChatGroq(
            api_key=api_key,
            model=model,
            timeout=timeout,
            temperature=temperature,
            max_retries=0,  # Retries and failover are handled explicitly by LLMService.
        )

    if provider == "openai":
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(
            api_key=api_key,
            model=model,
            timeout=timeout,
            temperature=temperature,
            max_retries=0,
        )

    if provider == "anthropic":
        from langchain_anthropic import ChatAnthropic

        return ChatAnthropic(
            api_key=api_key,
            model=model,
            timeout=timeout,
            temperature=temperature,
            max_retries=0,
        )

    raise ValueError(f"Unsupported LLM provider: {provider}")


class LLMService:
    """Unified interface for invoking Groq, OpenAI, or Anthropic chat models."""

    def __init__(
        self,
        app_settings: Settings | None = None,
        client_factory: Callable[[str, str, str, float, float], Any] | None = None,
    ) -> None:
        self._settings = app_settings or settings
        self._client_factory = client_factory or _build_default_chat_model

    def _get_api_key(self, provider: str) -> str | None:
        key_map = {
            "groq": self._settings.GROQ_API_KEY,
            "openai": self._settings.OPENAI_API_KEY,
            "anthropic": self._settings.ANTHROPIC_API_KEY,
        }
        value = key_map.get(provider)
        if value and value.strip():
            return value.strip()
        return None

    def get_configured_providers(self) -> list[str]:
        """Return configured providers ordered with preferred provider first."""
        configured = [p for p in SUPPORTED_PROVIDERS if self._get_api_key(p)]
        preferred = (self._settings.LLM_PROVIDER or "").strip().lower()
        if preferred in configured:
            configured.remove(preferred)
            configured.insert(0, preferred)
        return configured

    def is_configured(self) -> bool:
        """Return True if at least one supported LLM provider API key is present."""
        return len(self.get_configured_providers()) > 0

    def get_provider_status(self) -> dict[str, Any]:
        """Return non-secret configuration status suitable for API responses."""
        configured = self.get_configured_providers()
        preferred = (self._settings.LLM_PROVIDER or "").strip().lower() or None
        return {
            "configured": bool(configured),
            "preferred_provider": preferred,
            "active_provider_order": configured,
            "configured_model_override": (self._settings.LLM_MODEL or "").strip() or None,
            "timeout_seconds": self._settings.LLM_TIMEOUT_SECONDS,
            "max_retries": self._settings.LLM_MAX_RETRIES,
            "execution_mode": "llm" if configured else "offline",
        }

    def _resolve_model(self, provider: str) -> str:
        preferred = (self._settings.LLM_PROVIDER or "").strip().lower()
        override = (self._settings.LLM_MODEL or "").strip()
        # Apply global LLM_MODEL override only to the explicitly preferred provider
        # (or the primary provider when no preference is set) so cross-provider
        # failover still uses a valid model name for the fallback provider.
        if override and (preferred == provider or (not preferred and provider == self.get_configured_providers()[0])):
            return override
        return DEFAULT_MODELS[provider]

    def _invoke_with_retries(
        self,
        provider: str,
        system_prompt: str,
        user_prompt: str,
    ) -> LLMResponse:
        api_key = self._get_api_key(provider)
        if not api_key:
            raise NoLLMProviderConfiguredError(f"Provider '{provider}' is not configured.")

        model_name = self._resolve_model(provider)
        max_retries = max(0, int(self._settings.LLM_MAX_RETRIES))
        timeout = float(self._settings.LLM_TIMEOUT_SECONDS)
        temperature = float(self._settings.LLM_TEMPERATURE)
        secrets = [s for s in (self._settings.GROQ_API_KEY, self._settings.OPENAI_API_KEY, self._settings.ANTHROPIC_API_KEY) if s]

        from langchain_core.messages import HumanMessage, SystemMessage

        messages = [SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)]
        last_error: str = "Unknown error"

        for attempt in range(max_retries + 1):
            started = time.perf_counter()
            try:
                client = self._client_factory(provider, model_name, api_key, timeout, temperature)
                raw = client.invoke(messages)
                content = raw.content if hasattr(raw, "content") else str(raw)
                if isinstance(content, list):
                    # Anthropic / multimodal content blocks may return a list of dicts.
                    content = "\n".join(
                        block.get("text", "") if isinstance(block, dict) else str(block)
                        for block in content
                    )
                text = str(content).strip()
                if not text:
                    raise ValueError("Provider returned an empty completion.")
                latency = time.perf_counter() - started
                return LLMResponse(
                    content=text,
                    provider=provider,
                    model=model_name,
                    latency_seconds=round(latency, 4),
                )
            except Exception as exc:
                last_error = _sanitize_error(f"{type(exc).__name__}: {exc}", secrets)
                logger.warning(
                    "LLM call failed (provider=%s, model=%s, attempt=%s/%s): %s",
                    provider,
                    model_name,
                    attempt + 1,
                    max_retries + 1,
                    last_error,
                )
                if attempt < max_retries:
                    time.sleep(min(0.25 * (2**attempt), 2.0))

        raise LLMProviderError(f"Provider '{provider}' failed after {max_retries + 1} attempts: {last_error}")

    def generate_text(self, system_prompt: str, user_prompt: str) -> LLMResponse:
        """Invoke configured providers in priority order with automatic failover."""
        providers = self.get_configured_providers()
        if not providers:
            raise NoLLMProviderConfiguredError(
                "No LLM provider is configured. Set at least one of "
                "GROQ_API_KEY, OPENAI_API_KEY, or ANTHROPIC_API_KEY."
            )

        errors: list[str] = []
        for provider in providers:
            try:
                return self._invoke_with_retries(provider, system_prompt, user_prompt)
            except LLMProviderError as exc:
                errors.append(str(exc))

        raise LLMProviderError(
            "All configured LLM providers failed. " + " | ".join(errors)
        )

    def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        schema_cls: type[T],
    ) -> tuple[T, LLMResponse]:
        """Request JSON output from the LLM and validate it against a Pydantic model."""
        json_instruction = (
            "\n\nRespond ONLY with a valid JSON object matching this schema keys/types "
            f"(no markdown commentary):\n{json.dumps(schema_cls.model_json_schema(), indent=2)}"
        )
        response = self.generate_text(system_prompt, user_prompt + json_instruction)
        try:
            payload = extract_json_object(response.content)
            validated = schema_cls.model_validate(payload)
            return validated, response
        except (ValueError, ValidationError) as exc:
            raise LLMProviderError(
                f"Provider '{response.provider}' returned invalid structured output "
                f"for {schema_cls.__name__}: {exc}"
            ) from exc


def get_llm_service() -> LLMService:
    """Return a fresh LLMService backed by current application settings."""
    return LLMService()

"""LLM provider adapters behind one small interface.

Real providers must report token usage; if a response has no usage data we raise rather
than guess. Only the offline MockProvider estimates tokens, and says so.
"""

import logging
import math
import re
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Literal

import httpx

from app.core.config import Settings

logger = logging.getLogger(__name__)

UsageSource = Literal["provider", "estimated"]


@dataclass(frozen=True)
class LLMResponse:
    text: str
    input_tokens: int
    output_tokens: int
    usage_source: UsageSource
    provider: str
    model: str


class LLMError(Exception):
    code = "llm_error"


class LLMTimeoutError(LLMError):
    code = "llm_timeout"


class LLMConfigError(LLMError):
    code = "llm_not_configured"


class LLMResponseError(LLMError):
    code = "llm_bad_response"


def estimate_tokens(text: str) -> int:
    """Rough estimate (~4 characters per token for English). Only used by the mock."""
    return max(1, math.ceil(len(text) / 4))


class LLMProvider(ABC):
    name: str
    reports_usage: bool = True

    def __init__(self, model: str) -> None:
        self.model = model

    @abstractmethod
    def generate(self, system: str, user: str) -> LLMResponse: ...


class _HTTPProvider(LLMProvider):
    max_attempts = 2

    def __init__(
        self, model: str, api_key: str | None, timeout: float, max_tokens: int, temperature: float
    ) -> None:
        super().__init__(model)
        self._api_key = api_key
        self.timeout = timeout
        self.max_tokens = max_tokens
        self.temperature = temperature

    def _post(self, url: str, headers: dict[str, str], body: dict[str, Any]) -> dict[str, Any]:
        if not self._api_key:
            raise LLMConfigError(f"No API key configured for provider '{self.name}'")
        last_error: LLMError | None = None
        for attempt in range(1, self.max_attempts + 1):
            try:
                resp = httpx.post(url, headers=headers, json=body, timeout=self.timeout)
            except httpx.TimeoutException as exc:
                raise LLMTimeoutError(f"{self.name} timed out after {self.timeout}s") from exc
            except httpx.HTTPError as exc:
                raise LLMError(f"{self.name} request failed: {type(exc).__name__}") from exc
            if resp.status_code == 429 or resp.status_code >= 500:
                last_error = LLMError(f"{self.name} returned HTTP {resp.status_code}")
                logger.warning(
                    "llm_retryable_status",
                    extra={"provider": self.name, "status": resp.status_code, "attempt": attempt},
                )
                if attempt < self.max_attempts:
                    time.sleep(1.5 * attempt)
                continue
            if resp.status_code >= 400:
                # Body may echo request details; log status only.
                raise LLMError(f"{self.name} returned HTTP {resp.status_code}")
            try:
                data: dict[str, Any] = resp.json()
            except ValueError as exc:
                raise LLMResponseError(f"{self.name} returned invalid JSON") from exc
            return data
        assert last_error is not None
        raise last_error


class GeminiProvider(_HTTPProvider):
    name = "gemini"
    base_url = "https://generativelanguage.googleapis.com/v1beta"

    def generate(self, system: str, user: str) -> LLMResponse:
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": {
                "temperature": self.temperature,
                "maxOutputTokens": self.max_tokens,
            },
        }
        data = self._post(
            f"{self.base_url}/models/{self.model}:generateContent",
            # Key goes in a header, never in the URL, so it can't leak into access logs.
            {"x-goog-api-key": self._api_key or "", "Content-Type": "application/json"},
            body,
        )
        try:
            parts = data["candidates"][0]["content"]["parts"]
            text = "".join(p.get("text", "") for p in parts).strip()
            usage = data["usageMetadata"]
            input_tokens = int(usage["promptTokenCount"])
            # "Thinking" tokens are billed as output on Gemini 2.5 models.
            output_tokens = int(usage.get("candidatesTokenCount", 0)) + int(
                usage.get("thoughtsTokenCount", 0)
            )
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise LLMResponseError("Gemini response missing text or usage metadata") from exc
        if not text:
            raise LLMResponseError("Gemini returned an empty answer")
        return LLMResponse(text, input_tokens, output_tokens, "provider", self.name, self.model)


class OpenAICompatibleProvider(_HTTPProvider):
    """Works with OpenAI and OpenAI-compatible APIs (e.g. Groq) via OPENAI_BASE_URL."""

    name = "openai"

    def __init__(self, base_url: str, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.base_url = base_url.rstrip("/")

    def generate(self, system: str, user: str) -> LLMResponse:
        body = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": self.temperature,
            "max_completion_tokens": self.max_tokens,
        }
        data = self._post(
            f"{self.base_url}/chat/completions",
            {"Authorization": f"Bearer {self._api_key}", "Content-Type": "application/json"},
            body,
        )
        try:
            text = (data["choices"][0]["message"]["content"] or "").strip()
            input_tokens = int(data["usage"]["prompt_tokens"])
            output_tokens = int(data["usage"]["completion_tokens"])
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise LLMResponseError("Response missing text or usage data") from exc
        if not text:
            raise LLMResponseError("Provider returned an empty answer")
        return LLMResponse(text, input_tokens, output_tokens, "provider", self.name, self.model)


class MockProvider(LLMProvider):
    """Offline, deterministic stand-in for tests and demos without an API key.

    It echoes the first knowledge-base block it finds in the system prompt, so answers are
    obviously canned. Token counts are character-based estimates, flagged as such.
    """

    name = "mock"
    reports_usage = False
    _BLOCK = re.compile(r"^\[(kb-\d+)\] [^:]+: (.+)$", re.MULTILINE)

    def generate(self, system: str, user: str) -> LLMResponse:
        match = self._BLOCK.search(system)
        text = (
            f"(Mock answer from {match.group(1)}) {match.group(2)}"
            if match
            else "I'm not sure about that. Would you like me to connect you with our support team?"
        )
        return LLMResponse(
            text,
            estimate_tokens(system) + estimate_tokens(user),
            estimate_tokens(text),
            "estimated",
            self.name,
            self.model,
        )


def build_provider(settings: Settings) -> LLMProvider:
    model = settings.llm_model
    timeout = settings.llm_timeout_seconds
    max_tokens = settings.llm_max_output_tokens
    temperature = settings.llm_temperature
    if settings.llm_provider == "gemini":
        key = settings.gemini_api_key.get_secret_value() if settings.gemini_api_key else None
        return GeminiProvider(model, key, timeout, max_tokens, temperature)
    if settings.llm_provider == "openai":
        key = settings.openai_api_key.get_secret_value() if settings.openai_api_key else None
        return OpenAICompatibleProvider(
            settings.openai_base_url,
            model=model,
            api_key=key,
            timeout=timeout,
            max_tokens=max_tokens,
            temperature=temperature,
        )
    return MockProvider(model)

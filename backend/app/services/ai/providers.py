"""LLM provider adapters behind one small interface.

Real providers must report token usage; if a response has no usage data we raise rather
than guess. Only the offline MockProvider estimates tokens, and says so.

Every response and every error carries the number of HTTP attempts made, and errors say
whether the provider may have billed the failed request (`maybe_billed`). A timeout after
the request was sent, or a 200 response we could not parse, may have been billed, so its
usage is *unknown*, never zero.
"""

import logging
import math
import re
import threading
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Literal, Protocol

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
    attempts: int = 1

    @property
    def retries(self) -> int:
        return self.attempts - 1


class LLMError(Exception):
    code = "llm_error"

    def __init__(self, message: str, attempts: int = 0, maybe_billed: bool = False) -> None:
        super().__init__(message)
        self.attempts = attempts
        self.maybe_billed = maybe_billed


class LLMTimeoutError(LLMError):
    code = "llm_timeout"


class LLMConfigError(LLMError):
    code = "llm_not_configured"


class LLMResponseError(LLMError):
    code = "llm_bad_response"


class LLMBusyError(LLMError):
    code = "llm_busy"


def estimate_tokens(text: str) -> int:
    """Rough estimate (~4 characters per token for English). Only used by the mock."""
    return max(1, math.ceil(len(text) / 4))


class LLMProvider(ABC):
    name: str
    reports_usage: bool = True
    max_attempts = 1
    max_tokens = 400

    def __init__(self, model: str) -> None:
        self.model = model

    @abstractmethod
    def generate(self, system: str, user: str) -> LLMResponse: ...

    def close(self) -> None:  # noqa: B027 - optional hook
        """Release network resources, if any."""


class _Poster(Protocol):
    def post(
        self, url: str, *, headers: dict[str, str], json: dict[str, Any]
    ) -> httpx.Response: ...


class _HTTPProvider(LLMProvider):
    max_attempts = 2

    def __init__(
        self,
        model: str,
        api_key: str | None,
        timeout: float,
        max_tokens: int,
        temperature: float,
        max_concurrency: int = 4,
    ) -> None:
        super().__init__(model)
        self._api_key = api_key
        self.timeout = timeout
        self.max_tokens = max_tokens
        self.temperature = temperature
        # One pooled client per provider: connection reuse and bounded connect/read time.
        self.client: _Poster = httpx.Client(
            timeout=httpx.Timeout(timeout, connect=min(5.0, timeout)),
            limits=httpx.Limits(max_connections=max_concurrency, max_keepalive_connections=2),
        )
        self._slots = threading.BoundedSemaphore(max_concurrency)

    def close(self) -> None:
        if isinstance(self.client, httpx.Client):
            self.client.close()

    def _post(
        self, url: str, headers: dict[str, str], body: dict[str, Any]
    ) -> tuple[dict[str, Any], int]:
        if not self._api_key:
            raise LLMConfigError(f"No API key configured for provider '{self.name}'")
        if not self._slots.acquire(timeout=self.timeout):
            raise LLMBusyError(f"{self.name}: too many concurrent requests")
        try:
            return self._post_with_retry(url, headers, body)
        finally:
            self._slots.release()

    def _post_with_retry(
        self, url: str, headers: dict[str, str], body: dict[str, Any]
    ) -> tuple[dict[str, Any], int]:
        last_error: LLMError | None = None
        for attempt in range(1, self.max_attempts + 1):
            try:
                resp = self.client.post(url, headers=headers, json=body)
            except httpx.ConnectError as exc:
                # Never reached the provider: nothing billed.
                raise LLMError(f"{self.name} unreachable", attempts=attempt) from exc
            except httpx.TimeoutException as exc:
                # Not retried: the provider may already be generating (and billing) the answer.
                raise LLMTimeoutError(
                    f"{self.name} timed out after {self.timeout}s",
                    attempts=attempt,
                    maybe_billed=True,
                ) from exc
            except httpx.HTTPError as exc:
                raise LLMError(
                    f"{self.name} request failed: {type(exc).__name__}",
                    attempts=attempt,
                    maybe_billed=True,
                ) from exc
            if resp.status_code == 429 or resp.status_code >= 500:
                last_error = LLMError(
                    f"{self.name} returned HTTP {resp.status_code}", attempts=attempt
                )
                logger.warning(
                    "llm_retryable_status",
                    extra={"provider": self.name, "status": resp.status_code, "attempt": attempt},
                )
                if attempt < self.max_attempts:
                    time.sleep(1.5 * attempt)
                continue
            if resp.status_code >= 400:
                # Body may echo request details; log status only.
                raise LLMError(f"{self.name} returned HTTP {resp.status_code}", attempts=attempt)
            try:
                data: dict[str, Any] = resp.json()
            except ValueError as exc:
                raise LLMResponseError(
                    f"{self.name} returned invalid JSON", attempts=attempt, maybe_billed=True
                ) from exc
            return data, attempt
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
        data, attempts = self._post(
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
            candidates = int(usage["candidatesTokenCount"])
            thoughts = int(usage.get("thoughtsTokenCount", 0))
            if input_tokens <= 0 or candidates <= 0 or thoughts < 0:
                raise ValueError("Invalid token usage")
            output_tokens = candidates + thoughts
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise LLMResponseError(
                "Gemini response missing text or usage metadata",
                attempts=attempts,
                maybe_billed=True,
            ) from exc
        if not text:
            raise LLMResponseError(
                "Gemini returned an empty answer", attempts=attempts, maybe_billed=True
            )
        return LLMResponse(
            text, input_tokens, output_tokens, "provider", self.name, self.model, attempts
        )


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
        data, attempts = self._post(
            f"{self.base_url}/chat/completions",
            {"Authorization": f"Bearer {self._api_key}", "Content-Type": "application/json"},
            body,
        )
        try:
            text = (data["choices"][0]["message"]["content"] or "").strip()
            input_tokens = int(data["usage"]["prompt_tokens"])
            output_tokens = int(data["usage"]["completion_tokens"])
            if input_tokens <= 0 or output_tokens <= 0:
                raise ValueError("Invalid token usage")
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise LLMResponseError(
                "Response missing text or usage data", attempts=attempts, maybe_billed=True
            ) from exc
        if not text:
            raise LLMResponseError(
                "Provider returned an empty answer", attempts=attempts, maybe_billed=True
            )
        return LLMResponse(
            text, input_tokens, output_tokens, "provider", self.name, self.model, attempts
        )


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
    common = {
        "model": model,
        "timeout": settings.llm_timeout_seconds,
        "max_tokens": settings.llm_max_output_tokens,
        "temperature": settings.llm_temperature,
        "max_concurrency": settings.llm_max_concurrency,
    }
    if settings.llm_provider == "gemini":
        key = settings.gemini_api_key.get_secret_value() if settings.gemini_api_key else None
        return GeminiProvider(api_key=key, **common)  # type: ignore[arg-type]
    if settings.llm_provider == "openai":
        key = settings.openai_api_key.get_secret_value() if settings.openai_api_key else None
        return OpenAICompatibleProvider(settings.openai_base_url, api_key=key, **common)
    return MockProvider(model)

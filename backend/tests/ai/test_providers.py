import logging
from typing import Any

import httpx
import pytest

from app.services.ai.pricing import ModelPrice, cost_usd, load_pricing
from app.services.ai.providers import (
    GeminiProvider,
    LLMConfigError,
    LLMError,
    LLMResponseError,
    LLMTimeoutError,
    MockProvider,
    OpenAICompatibleProvider,
    build_provider,
)
from tests.conftest import make_settings

KEY = "test-secret-key-abc123"


def gemini(**kw: Any) -> GeminiProvider:
    args = {
        "model": "gemini-2.5-flash-lite",
        "api_key": KEY,
        "timeout": 5,
        "max_tokens": 100,
        "temperature": 0,
    }
    return GeminiProvider(**(args | kw))


def openai(**kw: Any) -> OpenAICompatibleProvider:
    args = {"base_url": "https://api.example/v1", "model": "gpt-4o-mini", "api_key": KEY,
            "timeout": 5, "max_tokens": 100, "temperature": 0}  # fmt: skip
    return OpenAICompatibleProvider(**(args | kw))


class FakePost:
    def __init__(self, *responses: httpx.Response | Exception) -> None:
        self.responses = list(responses)
        self.calls: list[dict[str, Any]] = []

    def __call__(self, url: str, **kwargs: Any) -> httpx.Response:
        self.calls.append({"url": url, **kwargs})
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


GEMINI_OK = {
    "candidates": [{"content": {"parts": [{"text": "Mix 1:8 and steep."}]}}],
    "usageMetadata": {"promptTokenCount": 321, "candidatesTokenCount": 12, "thoughtsTokenCount": 5},
}


def test_gemini_parses_text_and_provider_usage(monkeypatch: pytest.MonkeyPatch) -> None:
    post = FakePost(httpx.Response(200, json=GEMINI_OK))
    monkeypatch.setattr(httpx, "post", post)
    resp = gemini().generate("sys", "user")
    assert resp.text == "Mix 1:8 and steep."
    assert (resp.input_tokens, resp.output_tokens) == (321, 17)  # thinking tokens billed as output
    assert resp.usage_source == "provider"
    call = post.calls[0]
    assert KEY not in call["url"]  # key travels in a header, not the URL
    assert call["headers"]["x-goog-api-key"] == KEY
    assert call["json"]["systemInstruction"]["parts"][0]["text"] == "sys"


def test_openai_parses_text_and_usage(monkeypatch: pytest.MonkeyPatch) -> None:
    body = {
        "choices": [{"message": {"content": "Hi"}}],
        "usage": {"prompt_tokens": 50, "completion_tokens": 3},
    }
    post = FakePost(httpx.Response(200, json=body))
    monkeypatch.setattr(httpx, "post", post)
    resp = openai().generate("sys", "user")
    assert (resp.text, resp.input_tokens, resp.output_tokens) == ("Hi", 50, 3)
    assert post.calls[0]["url"] == "https://api.example/v1/chat/completions"
    assert post.calls[0]["headers"]["Authorization"] == f"Bearer {KEY}"


def test_missing_usage_is_an_error_not_a_guess(monkeypatch: pytest.MonkeyPatch) -> None:
    body = {"candidates": [{"content": {"parts": [{"text": "x"}]}}]}
    monkeypatch.setattr(httpx, "post", FakePost(httpx.Response(200, json=body)))
    with pytest.raises(LLMResponseError):
        gemini().generate("s", "u")


def test_timeout_raises_timeout_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(httpx, "post", FakePost(httpx.ReadTimeout("slow")))
    with pytest.raises(LLMTimeoutError):
        gemini().generate("s", "u")


def test_network_error_raises_llm_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(httpx, "post", FakePost(httpx.ConnectError("down")))
    with pytest.raises(LLMError):
        openai().generate("s", "u")


def test_retries_once_on_server_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.services.ai.providers.time.sleep", lambda _: None)
    post = FakePost(httpx.Response(503), httpx.Response(200, json=GEMINI_OK))
    monkeypatch.setattr(httpx, "post", post)
    assert gemini().generate("s", "u").text
    assert len(post.calls) == 2


def test_gives_up_after_repeated_rate_limits(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.services.ai.providers.time.sleep", lambda _: None)
    monkeypatch.setattr(httpx, "post", FakePost(httpx.Response(429), httpx.Response(429)))
    with pytest.raises(LLMError, match="429"):
        gemini().generate("s", "u")


def test_client_error_does_not_leak_body_or_key(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    resp = httpx.Response(400, json={"error": f"bad key {KEY}"})
    monkeypatch.setattr(httpx, "post", FakePost(resp))
    with caplog.at_level(logging.DEBUG), pytest.raises(LLMError) as exc_info:
        gemini().generate("s", "u")
    assert KEY not in str(exc_info.value)
    assert KEY not in caplog.text


def test_missing_api_key_raises_config_error(monkeypatch: pytest.MonkeyPatch) -> None:
    post = FakePost()
    monkeypatch.setattr(httpx, "post", post)
    with pytest.raises(LLMConfigError):
        gemini(api_key=None).generate("s", "u")
    assert post.calls == []


def test_build_provider_selects_by_setting() -> None:
    assert isinstance(build_provider(make_settings(llm_provider="mock")), MockProvider)
    g = build_provider(make_settings(llm_provider="gemini", gemini_api_key=KEY))
    assert isinstance(g, GeminiProvider)
    o = build_provider(
        make_settings(llm_provider="openai", llm_model="gpt-4o-mini", openai_api_key=KEY)
    )
    assert isinstance(o, OpenAICompatibleProvider) and o.model == "gpt-4o-mini"


def test_api_key_not_in_settings_repr_or_dump() -> None:
    s = make_settings(llm_provider="gemini", gemini_api_key=KEY)
    assert KEY not in repr(s)
    assert KEY not in s.model_dump_json()
    assert s.api_key_configured


def test_api_key_configured_false_when_blank() -> None:
    assert make_settings(llm_provider="gemini", gemini_api_key="  ").api_key_configured is False


def test_cost_formula() -> None:
    price = ModelPrice("m", input_per_million_usd=0.10, output_per_million_usd=0.40)
    assert cost_usd(price, 1_000_000, 0) == pytest.approx(0.10)
    assert cost_usd(price, 0, 1_000_000) == pytest.approx(0.40)
    assert cost_usd(price, 2500, 150) == pytest.approx((2500 * 0.10 + 150 * 0.40) / 1_000_000)


def test_pricing_file_loads() -> None:
    pricing = load_pricing(make_settings().pricing_file)
    assert pricing.usd_to_inr > 0
    assert pricing.get("gemini-2.5-flash-lite") is not None
    assert pricing.get("not-a-model") is None

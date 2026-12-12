import logging
from datetime import date
from types import SimpleNamespace
from typing import Any

import httpx
import pytest

from app.services.ai.pricing import ModelPrice, PricingTable, cost_usd, load_pricing
from app.services.ai.providers import (
    GeminiProvider,
    LLMBusyError,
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


def _wire(provider: Any, post: FakePost | None) -> Any:
    provider.close()
    provider.client = SimpleNamespace(post=post or FakePost())
    return provider


def gemini(post: FakePost | None = None, **kw: Any) -> GeminiProvider:
    args = {"model": "gemini-2.5-flash-lite", "api_key": KEY, "timeout": 5, "max_tokens": 100,
            "temperature": 0}  # fmt: skip
    return _wire(GeminiProvider(**(args | kw)), post)


def openai(post: FakePost | None = None, **kw: Any) -> OpenAICompatibleProvider:
    args = {"base_url": "https://api.example/v1", "model": "gpt-4o-mini", "api_key": KEY,
            "timeout": 5, "max_tokens": 100, "temperature": 0}  # fmt: skip
    return _wire(OpenAICompatibleProvider(**(args | kw)), post)


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.services.ai.providers.time.sleep", lambda _: None)


GEMINI_OK = {
    "candidates": [{"content": {"parts": [{"text": "Mix 1:8 and steep."}]}}],
    "usageMetadata": {"promptTokenCount": 321, "candidatesTokenCount": 12, "thoughtsTokenCount": 5},
}


def test_gemini_parses_text_and_provider_usage() -> None:
    post = FakePost(httpx.Response(200, json=GEMINI_OK))
    resp = gemini(post).generate("sys", "user")
    assert resp.text == "Mix 1:8 and steep."
    assert (resp.input_tokens, resp.output_tokens) == (321, 17)  # thinking tokens billed as output
    assert resp.usage_source == "provider"
    assert resp.attempts == 1 and resp.retries == 0
    call = post.calls[0]
    assert KEY not in call["url"]  # key travels in a header, not the URL
    assert call["headers"]["x-goog-api-key"] == KEY
    assert call["json"]["systemInstruction"]["parts"][0]["text"] == "sys"


def test_openai_parses_text_and_usage() -> None:
    body = {
        "choices": [{"message": {"content": "Hi"}}],
        "usage": {"prompt_tokens": 50, "completion_tokens": 3},
    }
    post = FakePost(httpx.Response(200, json=body))
    resp = openai(post).generate("sys", "user")
    assert (resp.text, resp.input_tokens, resp.output_tokens) == ("Hi", 50, 3)
    assert post.calls[0]["url"] == "https://api.example/v1/chat/completions"
    assert post.calls[0]["headers"]["Authorization"] == f"Bearer {KEY}"


def test_missing_usage_is_an_error_not_a_guess_and_may_be_billed() -> None:
    body = {"candidates": [{"content": {"parts": [{"text": "x"}]}}]}
    with pytest.raises(LLMResponseError) as exc_info:
        gemini(FakePost(httpx.Response(200, json=body))).generate("s", "u")
    assert exc_info.value.maybe_billed is True


def test_timeout_is_not_retried_and_may_be_billed() -> None:
    post = FakePost(httpx.ReadTimeout("slow"), httpx.Response(200, json=GEMINI_OK))
    with pytest.raises(LLMTimeoutError) as exc_info:
        gemini(post).generate("s", "u")
    assert len(post.calls) == 1
    assert exc_info.value.maybe_billed is True and exc_info.value.attempts == 1


def test_connection_error_is_not_billed() -> None:
    with pytest.raises(LLMError) as exc_info:
        openai(FakePost(httpx.ConnectError("down"))).generate("s", "u")
    assert exc_info.value.maybe_billed is False


def test_retries_once_on_server_error_and_counts_attempts() -> None:
    post = FakePost(httpx.Response(503), httpx.Response(200, json=GEMINI_OK))
    resp = gemini(post).generate("s", "u")
    assert len(post.calls) == 2
    assert resp.attempts == 2 and resp.retries == 1


def test_gives_up_after_repeated_rate_limits() -> None:
    with pytest.raises(LLMError, match="429") as exc_info:
        gemini(FakePost(httpx.Response(429), httpx.Response(429))).generate("s", "u")
    assert exc_info.value.attempts == 2


def test_client_error_does_not_leak_body_or_key(caplog: pytest.LogCaptureFixture) -> None:
    resp = httpx.Response(400, json={"error": f"bad key {KEY}"})
    with caplog.at_level(logging.DEBUG), pytest.raises(LLMError) as exc_info:
        gemini(FakePost(resp)).generate("s", "u")
    assert KEY not in str(exc_info.value)
    assert KEY not in caplog.text


def test_missing_api_key_raises_config_error_without_calling() -> None:
    post = FakePost()
    with pytest.raises(LLMConfigError):
        gemini(post, api_key=None).generate("s", "u")
    assert post.calls == []


def test_concurrency_bound_rejects_when_all_slots_are_busy() -> None:
    provider = gemini(FakePost(), timeout=0.01, max_concurrency=1)
    assert provider._slots.acquire(timeout=0)
    try:
        with pytest.raises(LLMBusyError):
            provider.generate("s", "u")
    finally:
        provider._slots.release()


def test_provider_reuses_one_pooled_client() -> None:
    provider = GeminiProvider("gemini-2.5-flash-lite", KEY, 5, 100, 0)
    try:
        assert isinstance(provider.client, httpx.Client)
        assert provider.client.timeout.connect == 5
    finally:
        provider.close()


def test_build_provider_selects_by_setting() -> None:
    assert isinstance(build_provider(make_settings(llm_provider="mock")), MockProvider)
    g = build_provider(make_settings(llm_provider="gemini", gemini_api_key=KEY))
    assert isinstance(g, GeminiProvider)
    o = build_provider(
        make_settings(llm_provider="openai", llm_model="gpt-4o-mini", openai_api_key=KEY)
    )
    assert isinstance(o, OpenAICompatibleProvider) and o.model == "gpt-4o-mini"
    g.close()
    o.close()


def test_api_key_not_in_settings_repr_or_dump() -> None:
    s = make_settings(llm_provider="gemini", gemini_api_key=KEY)
    assert KEY not in repr(s)
    assert KEY not in s.model_dump_json()
    assert s.api_key_configured


def test_api_key_configured_false_when_blank() -> None:
    assert make_settings(llm_provider="gemini", gemini_api_key="  ").api_key_configured is False


def test_cost_formula_keeps_full_precision() -> None:
    price = ModelPrice("m", input_per_million_usd=0.10, output_per_million_usd=0.40)
    assert cost_usd(price, 1_000_000, 0) == pytest.approx(0.10)
    assert cost_usd(price, 0, 1_000_000) == pytest.approx(0.40)
    assert cost_usd(price, 2500, 150) == (2500 * 0.10 + 150 * 0.40) / 1_000_000
    assert cost_usd(price, 7, 3) == pytest.approx(1.9e-6, rel=1e-12)  # not rounded to 0


def test_pricing_file_records_sources_and_dates() -> None:
    pricing = load_pricing(make_settings().pricing_file)
    assert pricing.usd_to_inr > 0 and pricing.fx_source and pricing.fx_as_of
    price = pricing.get("gemini-2.5-flash-lite")
    assert price is not None and price.source_url.startswith("https://")
    assert pricing.get("not-a-model") is None


def _table(verified: date | None, fx_as_of: date | None = date(2026, 12, 1)) -> PricingTable:
    price = ModelPrice("m", 0.1, 0.4, "https://example.test/pricing", verified)
    return PricingTable(90.0, "https://fx.example.test", fx_as_of, 30, {"m": price})


def test_pricing_problems_flag_unverified_stale_and_missing() -> None:
    today = date(2026, 12, 12)
    assert _table(date(2026, 12, 1)).problems("m", today) == []
    assert "never been verified" in _table(None).problems("m", today)[0]
    assert "more than 30 days" in _table(date(2026, 10, 1)).problems("m", today)[0]
    assert "no price" in _table(date(2026, 12, 1)).problems("other", today)[0]
    assert any("USD→INR" in p for p in _table(date(2026, 12, 1), None).problems("m", today))


@pytest.mark.parametrize(
    "usage",
    [
        {"promptTokenCount": 100},
        {"promptTokenCount": 100, "candidatesTokenCount": -1},
        {"promptTokenCount": 100, "candidatesTokenCount": 1, "thoughtsTokenCount": -1},
    ],
)
def test_partial_or_negative_usage_cannot_release_a_reservation(usage) -> None:
    body = {**GEMINI_OK, "usageMetadata": usage}
    with pytest.raises(LLMResponseError) as caught:
        gemini(FakePost(httpx.Response(200, json=body))).generate("s", "u")
    assert caught.value.maybe_billed

import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import baseline
from app.core.config import REPO_ROOT
from app.main import create_app
from app.services.ai.evaluation import (
    build_comparison,
    load_questions,
    run_evaluation,
    summarize,
)
from app.services.ai.knowledge_base import load_knowledge_base
from app.services.ai.pricing import load_pricing
from app.services.ai.providers import LLMTimeoutError
from tests.ai.fakes import RecordingProvider
from tests.conftest import make_settings


def test_baseline_sends_entire_knowledge_base() -> None:
    fake = RecordingProvider()
    result = baseline.answer("How do I make cold brew?", fake)
    system, user = fake.calls[0]
    for entry in load_knowledge_base(REPO_ROOT / "kb"):
        assert entry.text in system
    assert user == "How do I make cold brew?"
    assert result["input_tokens"] == 1000 and result["output_tokens"] == 100
    assert result["usage_source"] == "provider"


def test_baseline_call_llm_contract() -> None:
    text, tok_in, tok_out = baseline.call_llm("sys", "user", RecordingProvider())
    assert (text, tok_in, tok_out) == ("Fake answer.", 1000, 100)


def test_eval_question_set_has_exactly_15() -> None:
    questions = load_questions(REPO_ROOT / "eval" / "questions.txt")
    assert len(questions) == 15
    expected = (REPO_ROOT / "eval" / "expected.md").read_text(encoding="utf-8")
    rows = re.findall(r"^\| (\d+) \|", expected, re.MULTILINE)
    assert rows == [str(i) for i in range(1, 16)]


@pytest.fixture
def eval_settings(tmp_path: Path):
    return make_settings(results_dir=tmp_path)


def test_run_evaluation_writes_all_files(eval_settings) -> None:
    comparison = run_evaluation(eval_settings, provider=RecordingProvider())
    for name in ("results_baseline.json", "results_optimized.json", "comparison.json"):
        assert (eval_settings.results_dir / name).exists()
    b, o = comparison["baseline"], comparison["optimized"]
    assert b["questions"] == o["questions"] == 15
    assert b["llm_calls"] == 15
    # Order-status and off-topic questions skip the LLM in the optimised version.
    assert o["llm_calls"] < 15
    assert comparison["is_live_benchmark"] is True  # fake provider reports usage
    assert b["good_answers"] is None  # never guessed


def test_evaluation_with_mock_is_flagged_not_live(eval_settings) -> None:
    comparison = run_evaluation(eval_settings)
    assert comparison["is_live_benchmark"] is False
    assert any("NOT A LIVE BENCHMARK" in n for n in comparison["notes"])
    assert comparison["optimized"]["usage_sources"] == ["estimated", "none"]
    for version in ("baseline", "optimized"):
        s = comparison[version]
        assert s["avg_input_tokens"] > 0
        assert s["avg_output_tokens"] is None
        assert s["avg_latency_s"] is None
        assert s["cost_per_1000_usd"] is None
        assert s["cost_per_1000_inr"] is None
    assert comparison["change_pct"]["cost_per_1000"] is None
    assert comparison["change_pct"]["avg_output_tokens"] is None


def test_baseline_errors_recorded_not_raised(eval_settings) -> None:
    provider = RecordingProvider(error=LLMTimeoutError("slow"))
    comparison = run_evaluation(
        eval_settings, provider=provider, versions=("baseline", "optimized")
    )
    assert comparison["baseline"]["errors"] == 15
    rows = json.loads((eval_settings.results_dir / "results_baseline.json").read_text())["results"]
    assert rows[0]["error"] == "llm_timeout"


def test_summary_math() -> None:
    rows = [
        {"input_tokens": 100, "output_tokens": 10, "latency_s": 1.0, "cost_usd": 0.001, "cost_inr": 0.088, "llm_called": True, "usage_source": "provider"},
        {"input_tokens": 0, "output_tokens": 0, "latency_s": 0.0, "cost_usd": 0.0, "cost_inr": 0.0, "llm_called": False, "usage_source": "none"},
    ]  # fmt: skip
    s = summarize(rows, {"1": "good", "2": "bad"})
    assert s["avg_input_tokens"] == 50
    assert s["avg_output_tokens"] == 5
    assert s["avg_latency_s"] == 0.5
    assert s["cost_per_1000_usd"] == pytest.approx(0.5)
    assert s["llm_calls"] == 1
    assert s["good_answers"] == 1


def test_partial_grades_reported_as_pending() -> None:
    rows = [
        {"input_tokens": 1, "output_tokens": 1, "latency_s": 1, "cost_usd": 0, "cost_inr": 0}
    ] * 2
    assert summarize(rows, {"1": "good"})["good_answers"] is None


def test_grades_for_other_run_are_ignored(eval_settings) -> None:
    run_evaluation(eval_settings, provider=RecordingProvider())
    grades = {"run_id": "old", "baseline": {str(i): "good" for i in range(1, 16)}}
    (eval_settings.results_dir / "manual_grades.json").write_text(json.dumps(grades))
    comparison = build_comparison(
        eval_settings.results_dir, load_pricing(eval_settings.pricing_file)
    )
    assert comparison["baseline"]["good_answers"] is None
    assert any("different run_id" in n for n in comparison["notes"])


def test_evaluation_api_disabled_by_default(eval_settings) -> None:
    with TestClient(create_app(eval_settings)) as c:
        assert c.post("/api/evaluation/run").status_code == 403
        assert c.get("/api/evaluation/results").status_code == 404


def test_evaluation_api_forbidden_in_production(tmp_path: Path) -> None:
    settings = make_settings(results_dir=tmp_path, app_env="production", enable_eval_api=True)
    with TestClient(create_app(settings)) as c:
        assert c.post("/api/evaluation/run").status_code == 403


def test_evaluation_api_runs_in_development(tmp_path: Path) -> None:
    settings = make_settings(results_dir=tmp_path, app_env="development", enable_eval_api=True)
    with TestClient(create_app(settings)) as c:
        run = c.post("/api/evaluation/run")
        assert run.status_code == 200
        assert c.get("/api/evaluation/results").json()["run_id"] == run.json()["run_id"]

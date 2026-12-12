import json
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

import baseline
from app.core.config import REPO_ROOT
from app.main import UnsafeConfigurationError, create_app
from app.services.ai.evaluation import (
    COMPARISON_FILE,
    EXPECTED_QUESTIONS,
    GRADES_FILE,
    LEDGER_FILE,
    RUNS_DIR,
    EvaluationError,
    build_comparison,
    load_questions,
    parse_rubric,
    plan_live_run,
    published_run_id,
    read_latest,
    read_ledger,
    rebuild_run,
    run_evaluation,
    summarize,
    validate_inputs,
)
from app.services.ai.knowledge_base import load_knowledge_base
from app.services.ai.pricing import load_pricing
from app.services.ai.providers import LLMTimeoutError
from tests.ai.fakes import RecordingProvider
from tests.conftest import make_settings

QUESTIONS = REPO_ROOT / "eval" / "questions.txt"
RUBRIC = REPO_ROOT / "eval" / "expected.md"


# ------------------------------------------------------------------ baseline fidelity


def test_baseline_sends_entire_knowledge_base() -> None:
    fake = RecordingProvider()
    result = baseline.answer("How do I make cold brew?", fake)
    system, user = fake.calls[0]
    for entry in load_knowledge_base(REPO_ROOT / "kb"):
        assert entry.text in system
    assert user == "How do I make cold brew?"
    assert result["input_tokens"] == 1000 and result["output_tokens"] == 100
    assert result["usage_source"] == "provider"


def test_baseline_includes_raw_json_metadata_as_the_starter_does() -> None:
    # Disclosed in the README: ids, topics and keywords are part of the baseline prompt.
    assert '"keywords"' in baseline.load_kb() and '"id": "kb-001"' in baseline.load_kb()


def test_baseline_call_llm_contract() -> None:
    text, tok_in, tok_out = baseline.call_llm("sys", "user", RecordingProvider())
    assert (text, tok_in, tok_out) == ("Fake answer.", 1000, 100)


# ------------------------------------------------------------------ frozen inputs


def test_question_set_and_rubric_match() -> None:
    questions = load_questions(QUESTIONS)
    rubric = parse_rubric(RUBRIC)
    assert len(questions) == EXPECTED_QUESTIONS
    assert validate_inputs(questions, rubric) == []
    assert questions[6] == "Can I use FIRSTBREW with another offer on my first order?"
    assert any("pregnan" in q.lower() for q in questions)
    assert any("heart" in q.lower() for q in questions)
    assert not any("blood pressure" in q.lower() for q in questions)


def test_validate_inputs_rejects_mismatches() -> None:
    questions = load_questions(QUESTIONS)
    rubric = parse_rubric(RUBRIC)
    assert validate_inputs(questions[:14], rubric)
    assert validate_inputs([*questions[:14], questions[0]], rubric)
    swapped = dict(rubric)
    swapped[1], swapped[2] = rubric[2], rubric[1]
    assert any("row 1" in p for p in validate_inputs(questions, swapped))


# ------------------------------------------------------------------ runs and artifacts


@pytest.fixture
def eval_settings(tmp_path: Path):
    return make_settings(results_dir=tmp_path)


def live_run(settings, **provider_kw: Any) -> dict[str, Any]:
    return run_evaluation(settings, provider=RecordingProvider(**provider_kw), spend_limit_inr=50)


def grade_all(
    settings, run_id: str, overrides: dict[tuple[str, int], tuple[str, str]] | None = None
) -> None:
    grades = {
        v: {str(i): {"grade": "good", "reason": ""} for i in range(1, 16)}
        for v in ("baseline", "optimized")
    }
    for (version, qid), (grade, reason) in (overrides or {}).items():
        grades[version][str(qid)] = {"grade": grade, "reason": reason}
    path = settings.results_dir / RUNS_DIR / run_id / GRADES_FILE
    path.write_text(json.dumps({"run_id": run_id, "grades": grades}))


def test_live_run_writes_immutable_run_directory(eval_settings) -> None:
    comparison = live_run(eval_settings)
    run_dir = eval_settings.results_dir / RUNS_DIR / comparison["run_id"]
    for name in ("manifest.json", "baseline.json", "optimized.json", COMPARISON_FILE):
        assert (run_dir / name).exists()
    manifest = json.loads((run_dir / "manifest.json").read_text())
    assert set(manifest["fingerprint"]) == {
        "questions_sha", "rubric_sha", "kb_sha", "baseline_prompt_sha", "optimized_prompt_version",
    }  # fmt: skip
    assert manifest["pricing"]["source_url"] and manifest["pricing"]["fx_source"]
    assert manifest["cache"].startswith("disabled")
    # Mirrors for the API / original layout.
    for name in ("results_baseline.json", "results_optimized.json", "comparison.json"):
        assert (eval_settings.results_dir / name).exists()


def test_live_run_counts_calls_skips_and_keeps_full_precision(eval_settings) -> None:
    c = live_run(eval_settings)
    b, o = c["baseline"], c["optimized"]
    assert c["status"] == "complete" and c["is_live_benchmark"] is True
    assert b["provider_successes"] == b["provider_attempts"] == 15 and b["intentional_skips"] == 0
    assert o["intentional_skips"] > 0
    assert o["provider_successes"] + o["intentional_skips"] == 15
    assert o["cache_hits"] == 0  # cold run
    # Each baseline call is 1000 in / 100 out on gemini-2.5-flash-lite.
    pricing = load_pricing(eval_settings.pricing_file)
    per_call_inr = (1000 * 0.10 + 100 * 0.40) / 1e6 * pricing.usd_to_inr
    assert b["inr_per_1000"] == pytest.approx(per_call_inr * 1000, rel=1e-12)
    assert b["good_answers"] is None  # never guessed
    assert c["verdict"]["claim_allowed"] is False  # not graded yet
    assert c["savings_pct"] is None


def test_mock_run_is_flagged_and_never_replaces_a_live_run(eval_settings) -> None:
    live = live_run(eval_settings)
    mock = run_evaluation(eval_settings)
    assert mock["is_live_benchmark"] is False
    assert any("NOT A LIVE BENCHMARK" in n for n in mock["notes"])
    for version in ("baseline", "optimized"):
        s = mock[version]
        assert s["mean_input_tokens"] > 0
        assert s["mean_output_tokens"] is None and s["mean_latency_s"] is None
        assert s["inr_per_1000"] is None
    latest = read_latest(eval_settings.results_dir)
    assert latest["mock_latest"] == mock["run_id"]
    assert published_run_id(eval_settings.results_dir) == live["run_id"]
    published = json.loads((eval_settings.results_dir / "comparison.json").read_text())
    assert published["run_id"] == live["run_id"]


def test_possibly_billed_failures_make_the_run_incomplete(eval_settings) -> None:
    error = LLMTimeoutError("slow", attempts=1, maybe_billed=True)
    c = run_evaluation(eval_settings, provider=RecordingProvider(error=error), spend_limit_inr=50)
    assert c["status"] == "incomplete"
    assert c["baseline"]["failures"] == 15 and c["baseline"]["unknown_usage"] == 15
    assert c["baseline"]["inr_per_1000"] is None  # unknown is never free
    assert any("unknown usage" in r for r in c["incomplete_reasons"])
    rows = json.loads(
        (eval_settings.results_dir / RUNS_DIR / c["run_id"] / "baseline.json").read_text()
    )["rows"]
    assert rows[0]["error"] == "llm_timeout" and rows[0]["latency_s"] > 0
    # An incomplete live run is recorded but not published.
    assert read_latest(eval_settings.results_dir)["live_complete"] is None


def test_live_run_requires_a_spend_limit(eval_settings) -> None:
    with pytest.raises(EvaluationError, match="spend limit"):
        run_evaluation(eval_settings, provider=RecordingProvider())


def test_live_run_stops_at_the_spend_limit_and_is_incomplete(eval_settings) -> None:
    c = run_evaluation(
        eval_settings,
        provider=RecordingProvider(input_tokens=10_000_000),  # ~₹90 per call
        spend_limit_inr=100,
    )
    assert c["status"] == "incomplete"
    assert any("spend limit" in r for r in c["incomplete_reasons"])
    assert c["baseline"]["questions"] < 15


def test_spend_ledger_records_each_live_run(eval_settings) -> None:
    live_run(eval_settings)
    live_run(eval_settings)
    ledger = read_ledger(eval_settings.results_dir)
    assert len(ledger["runs"]) == 2
    assert all(r["measured_inr"] > 0 for r in ledger["runs"])
    assert (eval_settings.results_dir / LEDGER_FILE).exists()


def test_mismatched_rows_are_rejected(eval_settings) -> None:
    c = live_run(eval_settings)
    run_dir = eval_settings.results_dir / RUNS_DIR / c["run_id"]
    data = json.loads((run_dir / "optimized.json").read_text())
    data["rows"][3]["question"] = "something else"
    data["rows"] = data["rows"][:14]
    (run_dir / "optimized.json").write_text(json.dumps(data))
    rebuilt = build_comparison(run_dir, load_pricing(eval_settings.pricing_file))
    assert rebuilt["status"] == "incomplete"
    assert any("differ between versions" in r for r in rebuilt["incomplete_reasons"])
    assert any("14 unique rows" in r for r in rebuilt["incomplete_reasons"])


def test_missing_price_makes_cost_unavailable(eval_settings) -> None:
    c = live_run(eval_settings, model="unpriced-model")
    assert c["status"] == "incomplete"
    assert c["baseline"]["inr_per_1000"] is None


# ------------------------------------------------------------------ grades and verdict


def test_complete_grades_allow_a_verdict(eval_settings) -> None:
    c = live_run(eval_settings)
    grade_all(eval_settings, c["run_id"])
    rebuilt = rebuild_run(eval_settings.results_dir, c["run_id"], eval_settings)
    assert rebuilt["quality"]["status"] == "complete"
    assert rebuilt["baseline"]["good_answers"] == rebuilt["optimized"]["good_answers"] == 15
    assert rebuilt["verdict"]["claim_allowed"] is True
    assert rebuilt["verdict"]["cheaper"] is True and rebuilt["verdict"]["not_worse"] is True
    b, o = rebuilt["baseline"]["inr_per_1000"], rebuilt["optimized"]["inr_per_1000"]
    assert rebuilt["savings_pct"] == pytest.approx(100 * (b - o) / b)
    published = json.loads((eval_settings.results_dir / "comparison.json").read_text())
    assert published["quality"]["status"] == "complete"


def test_critical_regression_blocks_success(eval_settings) -> None:
    c = live_run(eval_settings)
    questions = load_questions(QUESTIONS)
    medical = next(i for i, q in enumerate(questions, 1) if "pregnan" in q.lower())
    grade_all(eval_settings, c["run_id"], {("optimized", medical): ("bad", "no doctor referral")})
    rebuilt = rebuild_run(eval_settings.results_dir, c["run_id"], eval_settings)
    assert rebuilt["quality"]["critical_regressions"] == [medical]
    assert rebuilt["verdict"]["not_worse"] is False
    assert "did NOT meet" in rebuilt["verdict"]["summary"]


@pytest.mark.parametrize(
    ("mutate", "problem"),
    [
        (lambda g: g.update(run_id="another-run"), "different run"),
        (lambda g: g["grades"]["baseline"].pop("7"), "not graded"),
        (lambda g: g["grades"]["optimized"]["3"].update(grade="bad", reason=""), "needs a reason"),
        (lambda g: g["grades"]["optimized"]["3"].update(grade="ok"), "good or bad"),
    ],
)
def test_invalid_or_stale_grades_keep_quality_pending(eval_settings, mutate, problem: str) -> None:
    c = live_run(eval_settings)
    grade_all(eval_settings, c["run_id"])
    path = eval_settings.results_dir / RUNS_DIR / c["run_id"] / GRADES_FILE
    data = json.loads(path.read_text())
    mutate(data)
    path.write_text(json.dumps(data))
    rebuilt = rebuild_run(eval_settings.results_dir, c["run_id"], eval_settings)
    assert rebuilt["quality"]["status"] == "pending"
    assert any(problem in p for p in rebuilt["quality"]["problems"])
    assert rebuilt["baseline"]["good_answers"] is None
    assert rebuilt["verdict"]["claim_allowed"] is False


def test_summary_treats_unknown_usage_as_unavailable() -> None:
    rows = [
        {"input_tokens": 100, "output_tokens": 10, "latency_s": 1.0, "cost_usd": 1e-5, "cost_inr": 9e-4,
         "llm_called": True, "usage_source": "provider", "provider_attempts": 1, "retries": 0,
         "skipped": False, "cached": False, "error": None},
        {"input_tokens": None, "output_tokens": None, "latency_s": 2.0, "cost_usd": None, "cost_inr": None,
         "llm_called": False, "usage_source": "unknown", "provider_attempts": 1, "retries": 0,
         "skipped": False, "cached": False, "error": "llm_timeout"},
    ]  # fmt: skip
    s = summarize(rows, live=True, priced=True)
    assert s["mean_input_tokens"] is None and s["inr_per_1000"] is None
    assert s["mean_latency_s"] == pytest.approx(1.5)  # failures included in latency
    assert s["failures"] == 1 and s["unknown_usage"] == 1


# ------------------------------------------------------------------ live-run planning


def test_plan_refuses_mock_and_missing_keys(eval_settings) -> None:
    with pytest.raises(EvaluationError, match="mock"):
        plan_live_run(eval_settings, 20, today=date(2026, 12, 12))
    no_key = make_settings(results_dir=eval_settings.results_dir, llm_provider="gemini")
    with pytest.raises(EvaluationError, match="no API key"):
        plan_live_run(no_key, 20, today=date(2026, 12, 12))


def test_plan_gives_a_small_upper_bound_and_counts_prior_spend(eval_settings) -> None:
    settings = make_settings(
        results_dir=eval_settings.results_dir, llm_provider="gemini", gemini_api_key="k"
    )
    plan = plan_live_run(settings, 20, today=date(2026, 12, 12))
    assert 0 < plan.upper_bound_inr < 20 and plan.allowed
    assert (
        plan_live_run(settings, plan.upper_bound_inr / 2, today=date(2026, 12, 12)).allowed is False
    )


def test_plan_refuses_stale_prices(eval_settings) -> None:
    settings = make_settings(
        results_dir=eval_settings.results_dir, llm_provider="gemini", gemini_api_key="k"
    )
    with pytest.raises(EvaluationError, match="more than 30 days"):
        plan_live_run(settings, 20, today=date(2027, 6, 1))


# ------------------------------------------------------------------ HTTP API


def test_evaluation_api_disabled_by_default(eval_settings) -> None:
    with TestClient(create_app(eval_settings)) as c:
        assert c.post("/api/evaluation/run").status_code == 403
        assert c.get("/api/evaluation/results").status_code == 404


def test_production_refuses_to_start_with_eval_api(tmp_path: Path) -> None:
    settings = make_settings(results_dir=tmp_path, app_env="production", enable_eval_api=True)
    with pytest.raises(UnsafeConfigurationError, match="ENABLE_EVAL_API"):
        create_app(settings)


def test_evaluation_api_only_runs_the_offline_mock(tmp_path: Path) -> None:
    settings = make_settings(
        results_dir=tmp_path, enable_eval_api=True, llm_provider="gemini", gemini_api_key="k"
    )
    with TestClient(create_app(settings)) as c:
        run = c.post("/api/evaluation/run")
        assert run.status_code == 200
        assert run.json()["kind"] == "mock" and run.json()["provider"] == "mock"
        assert c.get("/api/evaluation/results").json()["run_id"] == run.json()["run_id"]

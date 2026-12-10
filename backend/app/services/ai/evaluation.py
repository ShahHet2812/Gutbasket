"""Run the 15-question set through baseline and optimised Brew Buddy and compare them.

Numbers come only from what the runs measured. Answer quality ("good answers") comes only
from a human-filled grades file; until it exists for the current run, it is reported as
pending rather than guessed.
"""

import json
import logging
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.core.config import Settings
from app.services.ai.factory import build_brew_buddy
from app.services.ai.pricing import PricingTable, cost_usd, load_pricing
from app.services.ai.prompts import PROMPT_VERSION
from app.services.ai.providers import LLMError, LLMProvider, build_provider

logger = logging.getLogger(__name__)

BASELINE_FILE = "results_baseline.json"
OPTIMIZED_FILE = "results_optimized.json"
COMPARISON_FILE = "comparison.json"
GRADES_FILE = "manual_grades.json"
VERSIONS = ("baseline", "optimized")


def load_questions(path: Path) -> list[str]:
    return [line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _price_fields(pricing: PricingTable, model: str, tok_in: int, tok_out: int) -> dict[str, Any]:
    price = pricing.get(model)
    if price is None:
        return {"cost_usd": None, "cost_inr": None}
    usd = cost_usd(price, tok_in, tok_out)
    return {"cost_usd": round(usd, 8), "cost_inr": round(usd * pricing.usd_to_inr, 6)}


def run_baseline(
    questions: list[str], provider: LLMProvider, pricing: PricingTable
) -> list[dict[str, Any]]:
    import baseline  # backend/baseline.py, the assignment's starter code

    results = []
    for i, question in enumerate(questions, start=1):
        try:
            row = baseline.answer(question, provider)
            row["llm_called"] = True
            row["error"] = None
        except LLMError as exc:
            row = {
                "question": question,
                "answer": None,
                "input_tokens": 0,
                "output_tokens": 0,
                "latency_s": None,
                "provider": provider.name,
                "model": provider.model,
                "usage_source": "none",
                "llm_called": False,
                "error": exc.code,
            }
        row = {
            "id": i,
            **row,
            **_price_fields(pricing, provider.model, row["input_tokens"], row["output_tokens"]),
        }
        results.append(row)
    return results


def run_optimized(
    questions: list[str], settings: Settings, provider: LLMProvider
) -> list[dict[str, Any]]:
    # Cache off: every question should be measured as a cold request.
    assistant = build_brew_buddy(settings, provider=provider, use_cache=False)
    return [{"id": i, **assistant.answer(q).to_dict()} for i, q in enumerate(questions, start=1)]


def summarize(
    results: list[dict[str, Any]], grades: dict[str, str | None] | None, live: bool = True
) -> dict[str, Any]:
    n = len(results)
    ok = [r for r in results if not r.get("error")]
    latencies = [r["latency_s"] for r in ok if r.get("latency_s") is not None]
    costs = [r["cost_usd"] for r in results if r.get("cost_usd") is not None]
    costs_inr = [r["cost_inr"] for r in results if r.get("cost_inr") is not None]
    graded = {k: v for k, v in (grades or {}).items() if v in ("good", "bad")}
    all_graded = n > 0 and len(graded) == n
    priced = live and len(costs) == n
    if not live:
        # Mock output text and latency are canned, so anything derived from them is meaningless.
        latencies = []
    summary = {
        "questions": n,
        "llm_calls": sum(1 for r in results if r.get("llm_called")),
        "errors": n - len(ok),
        "usage_sources": sorted({r.get("usage_source", "none") for r in results}),
        # Averages are per question (including questions answered without an LLM call),
        # because cost per 1,000 *questions* is what the business pays.
        "avg_input_tokens": round(sum(r["input_tokens"] for r in results) / n, 1) if n else None,
        "avg_output_tokens": round(sum(r["output_tokens"] for r in results) / n, 1) if n else None,
        "avg_latency_s": round(sum(latencies) / len(latencies), 3) if latencies else None,
        "cost_per_1000_usd": round(sum(costs) / n * 1000, 4) if priced and n else None,
        "cost_per_1000_inr": round(sum(costs_inr) / n * 1000, 2) if priced and n else None,
        "good_answers": sum(1 for v in graded.values() if v == "good") if all_graded else None,
        "graded": len(graded),
    }
    if not live:
        summary["avg_output_tokens"] = None
    return summary


def _pct_change(before: float | None, after: float | None) -> float | None:
    if before in (None, 0) or after is None:
        return None
    return round((after - before) / before * 100, 1)  # type: ignore[operator]


def load_grades(results_dir: Path, run_id: str) -> tuple[dict[str, dict[str, str | None]], bool]:
    path = results_dir / GRADES_FILE
    if not path.exists():
        return {}, False
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("run_id") != run_id:
        return {}, True  # grades belong to an older run
    return {v: data.get(v, {}) for v in VERSIONS}, False


def build_comparison(results_dir: Path, pricing: PricingTable) -> dict[str, Any]:
    runs = {v: json.loads((results_dir / f).read_text(encoding="utf-8"))
            for v, f in (("baseline", BASELINE_FILE), ("optimized", OPTIMIZED_FILE))}  # fmt: skip
    meta = runs["optimized"]["meta"]
    grades, stale = load_grades(results_dir, meta["run_id"])
    summaries = {v: summarize(runs[v]["results"], grades.get(v), meta["is_live"]) for v in VERSIONS}
    price = pricing.get(meta["model"])
    notes = []
    if not meta["is_live"]:
        notes.append(
            "NOT A LIVE BENCHMARK: run with the offline mock provider. Token counts are "
            "character-based estimates (~4 chars/token) of the prompts actually built; output "
            "tokens, latency and answer quality are not meaningful."
        )
    if stale:
        notes.append("manual_grades.json belongs to a different run_id and was ignored.")
    if summaries["optimized"]["good_answers"] is None:
        notes.append("Good answers pending: grade with `python ../eval/evaluation.py grade`.")
    b, o = summaries["baseline"], summaries["optimized"]
    return {
        "run_id": meta["run_id"],
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "is_live_benchmark": meta["is_live"],
        "provider": meta["provider"],
        "model": meta["model"],
        "prompt_version": meta["prompt_version"],
        "pricing": {
            "model": meta["model"],
            "input_per_million_usd": price.input_per_million_usd if price else None,
            "output_per_million_usd": price.output_per_million_usd if price else None,
            "usd_to_inr": pricing.usd_to_inr,
            "pricing_date": pricing.pricing_date,
        },
        "formula": "cost = (input_tokens × input $/1M + output_tokens × output $/1M) / 1,000,000; "
        "per-1,000 = average cost per question × 1,000; INR = USD × usd_to_inr",
        "baseline": b,
        "optimized": o,
        "change_pct": {
            "avg_input_tokens": _pct_change(b["avg_input_tokens"], o["avg_input_tokens"]),
            "avg_output_tokens": _pct_change(b["avg_output_tokens"], o["avg_output_tokens"]),
            "cost_per_1000": _pct_change(b["cost_per_1000_usd"], o["cost_per_1000_usd"]),
            "avg_latency_s": _pct_change(b["avg_latency_s"], o["avg_latency_s"]),
        },
        "notes": notes,
    }


def _write(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8"
    )


def run_evaluation(
    settings: Settings, provider: LLMProvider | None = None, versions: tuple[str, ...] = VERSIONS
) -> dict[str, Any]:
    provider = provider or build_provider(settings)
    pricing = load_pricing(settings.pricing_file)
    questions = load_questions(settings.eval_dir / "questions.txt")
    meta = {
        "run_id": uuid.uuid4().hex[:12],
        "started_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "provider": provider.name,
        "model": provider.model,
        "is_live": provider.reports_usage,
        "prompt_version": PROMPT_VERSION,
        "questions": len(questions),
    }
    results_dir = settings.results_dir
    if "baseline" in versions:
        rows = run_baseline(questions, provider, pricing)
        _write(
            results_dir / BASELINE_FILE, {"meta": {**meta, "version": "baseline"}, "results": rows}
        )
    if "optimized" in versions:
        rows = run_optimized(questions, settings, provider)
        _write(
            results_dir / OPTIMIZED_FILE,
            {"meta": {**meta, "version": "optimized"}, "results": rows},
        )
    comparison = build_comparison(results_dir, pricing)
    _write(results_dir / COMPARISON_FILE, comparison)
    logger.info("evaluation_complete", extra={"run_id": meta["run_id"], "live": meta["is_live"]})
    return comparison


def read_comparison(results_dir: Path) -> dict[str, Any] | None:
    path = results_dir / COMPARISON_FILE
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None

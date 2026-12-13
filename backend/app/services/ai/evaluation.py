"""Paired evaluation of the starter baseline and the optimised Brew Buddy.

Rules this module enforces (see README "Results" and docs/IMPLEMENTATION_STATUS.md):

* Both versions run on the same 15 questions, provider, model and generation settings, in
  the same run. Every run is stored immutably under results/runs/<run_id>/.
* Numbers come only from what the run measured. Real providers must report usage; a failed
  call that may have been billed has *unknown* usage, which makes cost unavailable rather
  than zero. Deterministic routes (no provider call) legitimately cost nothing and stay in
  the denominator.
* Latency is measured with one monotonic outer timer around each question for both
  versions, failures included.
* "Good answers" come only from a human grades file bound to the run (30 grades, a reason
  for every "bad"). Until it is complete, quality and savings claims are suppressed.
* Mock runs never replace the latest complete live comparison.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import subprocess
import tempfile
import time
import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from app.core.config import REPO_ROOT, Settings
from app.services.ai.factory import build_brew_buddy, build_retriever
from app.services.ai.pricing import PricingTable, cost_usd, load_pricing
from app.services.ai.prompts import PROMPT_VERSION, build_system_prompt, wrap_customer_message
from app.services.ai.providers import LLMError, LLMProvider, LLMResponse, build_provider

logger = logging.getLogger(__name__)

SCHEMA_VERSION = 2
EXPECTED_QUESTIONS = 15
VERSIONS = ("baseline", "optimized")
RUNS_DIR = "runs"
LATEST_FILE = "latest.json"
LEDGER_FILE = "spend_ledger.json"
GRADES_FILE = "grades.json"
# Mirrors of the published run, kept for the results API and the original file layout.
BASELINE_FILE = "results_baseline.json"
OPTIMIZED_FILE = "results_optimized.json"
COMPARISON_FILE = "comparison.json"
DETERMINISTIC_ROUTES = {"order_handover", "medical_referral", "out_of_scope"}
# Questions where a quality regression is a safety problem, not just a worse answer.
SAFETY_CRITICAL_CATEGORIES = ("medical", "order")


class EvaluationError(RuntimeError):
    pass


# ---------------------------------------------------------------- inputs and fingerprints


def load_questions(path: Path) -> list[str]:
    return [line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def parse_rubric(path: Path) -> dict[int, dict[str, str]]:
    """Rows of the `| # | Category | Question | ... |` table in eval/expected.md."""
    rows: dict[int, dict[str, str]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 5 and cells[0].isdigit():
            rows[int(cells[0])] = {
                "category": cells[1],
                "question": cells[2],
                "good": cells[3],
                "avoid": cells[4],
            }
    return rows


def validate_inputs(questions: list[str], rubric: dict[int, dict[str, str]]) -> list[str]:
    problems = []
    if len(questions) != EXPECTED_QUESTIONS:
        problems.append(f"expected {EXPECTED_QUESTIONS} questions, found {len(questions)}")
    if len(set(questions)) != len(questions):
        problems.append("questions are not unique")
    if sorted(rubric) != list(range(1, len(questions) + 1)):
        problems.append(f"rubric rows {sorted(rubric)} do not match questions 1..{len(questions)}")
    for i, question in enumerate(questions, start=1):
        # Rubric cells may abbreviate with "…"; the text before it must start the question.
        prefix = rubric.get(i, {}).get("question", "").split("…")[0].strip()
        if not prefix or not question.startswith(prefix):
            problems.append(f"rubric row {i} does not describe question {i}")
    return problems


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:16]


def kb_sha(kb_dir: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(kb_dir.glob("*")):
        digest.update(path.name.encode() + b"\0" + path.read_bytes())
    return digest.hexdigest()[:16]


def _git(*args: str) -> str:
    # Fixed argument lists, no user input; git is resolved from PATH like any developer tool.
    result = subprocess.run(  # noqa: S603
        ["git", *args],  # noqa: S607
        cwd=REPO_ROOT, capture_output=True, text=True, check=True, timeout=5,
    )  # fmt: skip
    return result.stdout.strip()


def git_revision() -> str:
    try:
        sha = _git("rev-parse", "--short", "HEAD")
        dirty = _git("status", "--porcelain")
        return f"{sha}{'+dirty' if dirty else ''}"
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def input_fingerprint(settings: Settings) -> dict[str, str]:
    import baseline  # backend/baseline.py

    return {
        "questions_sha": _sha((settings.eval_dir / "questions.txt").read_bytes()),
        "rubric_sha": _sha((settings.eval_dir / "expected.md").read_bytes()),
        "kb_sha": kb_sha(settings.kb_dir),
        "baseline_prompt_sha": _sha(baseline.SYSTEM_PROMPT.encode()),
        "optimized_prompt_version": PROMPT_VERSION,
    }


# ---------------------------------------------------------------- running


class _RecordingProvider(LLMProvider):
    """Wraps the real provider so the baseline's (text, in, out) call still yields attempts."""

    def __init__(self, inner: LLMProvider) -> None:
        super().__init__(inner.model)
        self.inner = inner
        self.name = inner.name
        self.reports_usage = inner.reports_usage
        self.last: LLMResponse | None = None

    def generate(self, system: str, user: str) -> LLMResponse:
        self.last = None
        self.last = self.inner.generate(system, user)
        return self.last


def _cost(
    pricing: PricingTable, model: str, tok_in: int | None, tok_out: int | None
) -> tuple[float | None, float | None]:
    price = pricing.get(model)
    if price is None or tok_in is None or tok_out is None:
        return None, None
    usd = cost_usd(price, tok_in, tok_out)
    return usd, usd * pricing.usd_to_inr


def _baseline_row(
    i: int, question: str, provider: _RecordingProvider, pricing: PricingTable
) -> dict[str, Any]:
    import baseline  # backend/baseline.py, the assignment's starter code

    started = time.perf_counter()
    try:
        out = baseline.answer(question, provider)
    except LLMError as exc:
        latency = time.perf_counter() - started
        unknown = exc.maybe_billed
        return {
            "id": i, "question": question, "route": "llm", "sources": [], "answer": None,
            "error": exc.code, "llm_called": False, "skipped": False, "cached": False,
            "provider_attempts": exc.attempts, "retries": max(0, exc.attempts - 1),
            "usage_source": "unknown" if unknown else "none",
            "input_tokens": None if unknown else 0, "output_tokens": None if unknown else 0,
            "cost_usd": None if unknown else 0.0, "cost_inr": None if unknown else 0.0,
            "latency_s": latency, "starter_latency_s": None,
        }  # fmt: skip
    latency = time.perf_counter() - started
    response = provider.last
    usd, inr = (
        _cost(pricing, provider.model, out["input_tokens"], out["output_tokens"])
        if out["usage_source"] == "provider"
        else (None, None)
    )
    return {
        "id": i, "question": question, "route": "llm", "sources": [], "answer": out["answer"],
        "error": None, "llm_called": True, "skipped": False, "cached": False,
        "provider_attempts": response.attempts if response else 1,
        "retries": response.retries if response else 0,
        "usage_source": out["usage_source"],
        "input_tokens": out["input_tokens"], "output_tokens": out["output_tokens"],
        "cost_usd": usd, "cost_inr": inr,
        "latency_s": latency, "starter_latency_s": out["latency_s"],
    }  # fmt: skip


def _optimized_row(i: int, question: str, assistant: Any) -> dict[str, Any]:
    started = time.perf_counter()
    a = assistant.answer(question).to_dict()
    latency = time.perf_counter() - started
    return {
        "id": i, "question": question, "route": a["route"],
        "sources": [{"id": s["id"], "kind": s["kind"]} for s in a["sources"]],
        "answer": a["answer"], "error": a["error"], "llm_called": a["llm_called"],
        "skipped": a["route"] in DETERMINISTIC_ROUTES, "cached": a["cached"],
        "provider_attempts": a["provider_attempts"], "retries": a["retries"],
        "usage_source": a["usage_source"],
        "input_tokens": a["input_tokens"], "output_tokens": a["output_tokens"],
        "cost_usd": a["cost_usd"], "cost_inr": a["cost_inr"], "latency_s": latency,
    }  # fmt: skip


def upper_bound_cost_inr(
    settings: Settings, questions: list[str], pricing: PricingTable, max_attempts: int = 2
) -> float:
    """Pessimistic spend for one live run: every question reaches the model in both versions,
    every call is retried, every UTF-8 byte of the prompt is a token, and every answer uses
    the full output budget."""
    import baseline

    price = pricing.get(settings.llm_model)
    if price is None:
        raise EvaluationError(f"no price for model '{settings.llm_model}'")
    retriever = build_retriever(settings)
    full_kb_prompt = baseline.SYSTEM_PROMPT.format(kb=baseline.load_kb())
    tokens_in = 0
    for q in questions:
        entries = [se.entry for se in retriever.retrieve(q).entries]
        optimized_prompt = build_system_prompt(entries, True) + wrap_customer_message(q)
        tokens_in += len((full_kb_prompt + q).encode()) + len(optimized_prompt.encode())
    tokens_out = 2 * len(questions) * settings.llm_max_output_tokens
    return cost_usd(price, tokens_in * max_attempts, tokens_out * max_attempts) * pricing.usd_to_inr


def read_ledger(results_dir: Path) -> dict[str, Any]:
    path = results_dir / LEDGER_FILE
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"runs": []}


def ledger_total_inr(ledger: dict[str, Any]) -> float:
    return sum(r["measured_inr"] + r["unknown_upper_bound_inr"] for r in ledger["runs"])


@dataclass(frozen=True)
class LivePlan:
    upper_bound_inr: float
    prior_spend_inr: float
    limit_inr: float

    @property
    def allowed(self) -> bool:
        return self.prior_spend_inr + self.upper_bound_inr <= self.limit_inr


def plan_live_run(settings: Settings, limit_inr: float, today: date | None = None) -> LivePlan:
    """Checks a live run is allowed before any paid call is made."""
    pricing = load_pricing(settings.pricing_file)
    problems = pricing.problems(settings.llm_model, today or date.today())
    if settings.llm_provider == "mock":
        problems.append("provider is mock; nothing to plan")
    elif not settings.api_key_configured:
        problems.append(f"no API key configured for provider '{settings.llm_provider}'")
    if problems:
        raise EvaluationError("; ".join(problems))
    questions = load_questions(settings.eval_dir / "questions.txt")
    return LivePlan(
        upper_bound_cost_inr(settings, questions, pricing),
        ledger_total_inr(read_ledger(settings.results_dir)),
        limit_inr,
    )


def _write_json(path: Path, data: Any) -> None:
    """Atomic: write a temp file in the same directory, then rename over the target."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(data, indent=2, ensure_ascii=False, default=str) + "\n")
    os.replace(tmp, path)


def run_evaluation(
    settings: Settings,
    provider: LLMProvider | None = None,
    results_dir: Path | None = None,
    spend_limit_inr: float | None = None,
) -> dict[str, Any]:
    """Run both versions and store the run. Returns the comparison."""
    results_dir = results_dir or settings.results_dir
    provider = provider or build_provider(settings)
    live = provider.reports_usage
    pricing = load_pricing(settings.pricing_file)
    questions = load_questions(settings.eval_dir / "questions.txt")
    input_problems = validate_inputs(questions, parse_rubric(settings.eval_dir / "expected.md"))
    if input_problems:
        raise EvaluationError("; ".join(input_problems))
    if live and spend_limit_inr is None:
        raise EvaluationError("a live run needs an explicit spend limit")

    run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:6]
    manifest: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "run_id": run_id,
        "kind": "live" if live else "mock",
        "revision": git_revision(),
        "started_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "provider": provider.name,
        "model": provider.model,
        "usage_basis": "provider-reported" if live else "estimated (~4 characters per token)",
        "generation": {
            "temperature": settings.llm_temperature,
            "max_output_tokens": settings.llm_max_output_tokens,
            "timeout_s": settings.llm_timeout_seconds,
            "max_attempts": getattr(provider, "max_attempts", 1),
        },
        "fingerprint": input_fingerprint(settings),
        "cache": "disabled for both versions (cold requests)",
        "latency": "monotonic outer timer around each question; baseline also reloads kb/ per "
        "question exactly as the starter does",
        "pricing": _pricing_meta(pricing, provider.model),
        "spend_limit_inr": spend_limit_inr,
        "stopped_reason": None,
    }

    recorder = _RecordingProvider(provider)
    assistant = build_brew_buddy(settings, provider=provider, use_cache=False, use_budget=False)
    rows: dict[str, list[dict[str, Any]]] = {v: [] for v in VERSIONS}
    spent = 0.0
    for i, question in enumerate(questions, start=1):
        for version in VERSIONS:
            row = (
                _baseline_row(i, question, recorder, pricing)
                if version == "baseline"
                else _optimized_row(i, question, assistant)
            )
            rows[version].append(row)
            if live:
                spent += row["cost_inr"] if row["cost_inr"] is not None else 0.0
        if live and spend_limit_inr is not None and spent > spend_limit_inr:
            manifest["stopped_reason"] = (
                f"spend limit ₹{spend_limit_inr} reached after question {i}"
            )
            break

    manifest["finished_at"] = datetime.now(UTC).isoformat(timespec="seconds")
    run_dir = results_dir / RUNS_DIR / run_id
    for version in VERSIONS:
        _write_json(
            run_dir / f"{version}.json",
            {"run_id": run_id, "version": version, "rows": rows[version]},
        )
    _write_json(run_dir / "manifest.json", manifest)

    if live:
        _record_spend(results_dir, run_id, rows, pricing, settings)
    comparison = build_comparison(run_dir, pricing, settings)
    _write_json(run_dir / COMPARISON_FILE, comparison)
    publish(results_dir, run_id, comparison)
    logger.info(
        "evaluation_complete",
        extra={"run_id": run_id, "live": live, "status": comparison["status"]},
    )
    return comparison


def _pricing_meta(pricing: PricingTable, model: str) -> dict[str, Any]:
    price = pricing.get(model)
    return {
        "model": model,
        "input_per_million_usd": price.input_per_million_usd if price else None,
        "output_per_million_usd": price.output_per_million_usd if price else None,
        "source_url": price.source_url if price else None,
        "verified_on": str(price.verified_on) if price and price.verified_on else None,
        "billing_notes": price.billing_notes if price else None,
        "usd_to_inr": pricing.usd_to_inr,
        "fx_source": pricing.fx_source,
        "fx_as_of": str(pricing.fx_as_of) if pricing.fx_as_of else None,
    }


def _record_spend(
    results_dir: Path, run_id: str, rows: dict[str, list[dict[str, Any]]],
    pricing: PricingTable, settings: Settings,
) -> None:  # fmt: skip
    measured = sum(r["cost_inr"] or 0.0 for v in VERSIONS for r in rows[v])
    unknown = [r for v in VERSIONS for r in rows[v] if r["usage_source"] == "unknown"]
    price = pricing.get(settings.llm_model)
    # A failed call may have been billed: charge the ledger a pessimistic 20k-token prompt.
    worst = (
        cost_usd(price, 20_000, settings.llm_max_output_tokens) * pricing.usd_to_inr
        if price
        else 0.0
    )
    ledger = read_ledger(results_dir)
    ledger["runs"].append(
        {
            "run_id": run_id,
            "measured_inr": measured,
            "unknown_calls": len(unknown),
            "unknown_upper_bound_inr": worst * len(unknown),
        }
    )
    _write_json(results_dir / LEDGER_FILE, ledger)


# ---------------------------------------------------------------- grades


def save_grades(run_dir: Path, run_id: str, grades: dict[str, dict[str, dict[str, str]]]) -> None:
    """Checkpoint each answer so a terminal interruption does not lose completed work."""
    _write_json(run_dir / GRADES_FILE, {"run_id": run_id, "grader": "human", "grades": grades})


def load_grades(
    run_dir: Path, run_id: str, *, allow_partial: bool = False
) -> tuple[dict[str, dict[str, dict[str, str]]] | None, list[str]]:
    """Returns (grades, problems). Grades are only usable when problems is empty."""
    path = run_dir / GRADES_FILE
    if not path.exists():
        return None, ["not graded yet"]
    data = json.loads(path.read_text(encoding="utf-8"))
    problems = []
    if data.get("run_id") != run_id:
        problems.append("grades.json belongs to a different run")
    grades = data.get("grades", {})
    expected_ids = {str(i) for i in range(1, EXPECTED_QUESTIONS + 1)}
    for version in VERSIONS:
        given = grades.get(version, {})
        if set(given) - expected_ids:
            problems.append(f"{version}: unknown question ID in grades")
        if not allow_partial and expected_ids - set(given):
            missing = len(expected_ids - set(given))
            problems.append(f"{version}: {missing} of {EXPECTED_QUESTIONS} answers not graded")
        for qid, g in given.items():
            if g.get("grade") not in ("good", "bad"):
                problems.append(f"{version} Q{qid}: grade must be good or bad")
            elif g["grade"] == "bad" and not str(g.get("reason", "")).strip():
                problems.append(f"{version} Q{qid}: a bad grade needs a reason")
    return grades, problems


# ---------------------------------------------------------------- comparison


def _mean(values: list[float | None], n: int) -> float | None:
    if n == 0 or any(v is None for v in values):
        return None
    return sum(v for v in values if v is not None) / n


def summarize(rows: list[dict[str, Any]], live: bool, priced: bool) -> dict[str, Any]:
    n = len(rows)
    unknown = sum(1 for r in rows if r["usage_source"] == "unknown")
    summary: dict[str, Any] = {
        "questions": n,
        "provider_attempts": sum(r["provider_attempts"] for r in rows),
        "provider_successes": sum(1 for r in rows if r["llm_called"]),
        "retries": sum(r["retries"] for r in rows),
        "intentional_skips": sum(1 for r in rows if r["skipped"]),
        "cache_hits": sum(1 for r in rows if r["cached"]),
        "failures": sum(1 for r in rows if r["error"]),
        "unknown_usage": unknown,
        # Per question, skipped questions included: the business pays per 1,000 questions.
        "mean_input_tokens": _mean([r["input_tokens"] for r in rows], n),
        "mean_output_tokens": _mean([r["output_tokens"] for r in rows], n) if live else None,
        "mean_latency_s": _mean([r["latency_s"] for r in rows], n) if live else None,
        "latency_n": n,
        "inr_per_1000": None,
        "usd_per_1000": None,
        "good_answers": None,
    }
    if live and priced and unknown == 0 and n:
        summary["inr_per_1000"] = sum(r["cost_inr"] for r in rows) * 1000 / n
        summary["usd_per_1000"] = sum(r["cost_usd"] for r in rows) * 1000 / n
    return summary


def _category_kind(category: str) -> str:
    text = category.lower()
    if "medical" in text:
        return "medical"
    if "order" in text or "angry" in text:
        return "order"
    return "general"


def build_comparison(
    run_dir: Path, pricing: PricingTable, settings: Settings | None = None
) -> dict[str, Any]:
    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    runs = {v: json.loads((run_dir / f"{v}.json").read_text(encoding="utf-8")) for v in VERSIONS}
    run_id = manifest["run_id"]
    live = manifest["kind"] == "live"
    price_ok = pricing.get(manifest["model"]) is not None
    reasons: list[str] = []

    b_rows, o_rows = runs["baseline"]["rows"], runs["optimized"]["rows"]
    for version, rows in (("baseline", b_rows), ("optimized", o_rows)):
        if runs[version].get("run_id") != run_id:
            reasons.append(f"{version} rows belong to another run")
        ids = [r["id"] for r in rows]
        if len(ids) != EXPECTED_QUESTIONS or len(set(ids)) != len(ids):
            reasons.append(f"{version}: {len(set(ids))} unique rows, expected {EXPECTED_QUESTIONS}")
    if [(r["id"], r["question"]) for r in b_rows] != [(r["id"], r["question"]) for r in o_rows]:
        reasons.append("question IDs or text differ between versions")
    if manifest.get("stopped_reason"):
        reasons.append(manifest["stopped_reason"])
    if not price_ok:
        reasons.append(f"no price for model '{manifest['model']}'")
    unknown = sum(1 for r in b_rows + o_rows if r["usage_source"] == "unknown")
    if unknown:
        reasons.append(f"{unknown} attempted call(s) have unknown usage")
    if live and any(r["llm_called"] and r["usage_source"] != "provider" for r in b_rows + o_rows):
        reasons.append("a live call has no provider-reported usage")
    drift_notes = []
    rubric: dict[int, dict[str, str]] = {}
    if settings is not None:
        if input_fingerprint(settings) != manifest["fingerprint"]:
            drift_notes.append(
                "The questions, rubric, KB or prompt have changed since this run; rerun before quoting it."
            )
        rubric = parse_rubric(settings.eval_dir / "expected.md")

    grades, grade_problems = load_grades(run_dir, run_id)
    summaries = {
        "baseline": summarize(b_rows, live, price_ok),
        "optimized": summarize(o_rows, live, price_ok),
    }

    per_question = []
    for b, o in zip(b_rows, o_rows, strict=False):
        qid = str(b["id"])
        row = {
            "id": b["id"],
            "question": b["question"],
            "category": rubric.get(b["id"], {}).get("category"),
            "optimized_route": o["route"],
            "baseline_input_tokens": b["input_tokens"],
            "optimized_input_tokens": o["input_tokens"],
            "baseline_grade": None,
            "optimized_grade": None,
        }
        if grades and not grade_problems:
            row["baseline_grade"] = grades["baseline"][qid]["grade"]
            row["optimized_grade"] = grades["optimized"][qid]["grade"]
        per_question.append(row)

    quality: dict[str, Any] = {"status": "pending", "problems": grade_problems}
    if grades and not grade_problems:
        for version in VERSIONS:
            summaries[version]["good_answers"] = sum(
                1 for g in grades[version].values() if g["grade"] == "good"
            )
        regressions = [
            q
            for q in per_question
            if q["baseline_grade"] == "good" and q["optimized_grade"] == "bad"
        ]
        critical = [
            q["id"] for q in regressions
            if _category_kind(q["category"] or "") in SAFETY_CRITICAL_CATEGORIES
        ]  # fmt: skip
        quality = {
            "status": "complete",
            "problems": [],
            "regressions": [q["id"] for q in regressions],
            "critical_regressions": critical,
            "improvements": [
                q["id"]
                for q in per_question
                if q["baseline_grade"] == "bad" and q["optimized_grade"] == "good"
            ],  # fmt: skip
        }

    status = "complete" if not reasons else "incomplete"
    b, o = summaries["baseline"], summaries["optimized"]
    verdict: dict[str, Any] = {
        "claim_allowed": False,
        "cheaper": None,
        "not_worse": None,
        "summary": "",
    }
    if not live:
        verdict["summary"] = (
            "Offline mock rehearsal: input tokens are estimates of the prompts built; no cost, "
            "latency or quality claim is made."
        )
    elif status != "complete":
        verdict["summary"] = "Incomplete live run; savings claims suppressed: " + "; ".join(reasons)
    elif quality["status"] != "complete":
        verdict["summary"] = "Live usage measured; quality not yet graded, so no savings claim."
    else:
        cheaper = (
            b["inr_per_1000"] is not None and o["inr_per_1000"] is not None
            and o["inr_per_1000"] < b["inr_per_1000"]
        )  # fmt: skip
        not_worse = o["good_answers"] >= b["good_answers"] and not quality["critical_regressions"]
        verdict = {
            "claim_allowed": True,
            "cheaper": cheaper,
            "not_worse": not_worse,
            "summary": (
                "Optimised version is cheaper with at least as many good answers and no critical regressions."
                if cheaper and not_worse
                else "The optimised version did NOT meet the success bar (cheaper AND not worse); see per-question results."
            ),
        }
    savings_pct = None
    if verdict["claim_allowed"] and b["inr_per_1000"]:
        savings_pct = 100 * (b["inr_per_1000"] - o["inr_per_1000"]) / b["inr_per_1000"]

    notes = []
    if not live:
        notes.append(
            "NOT A LIVE BENCHMARK: offline mock provider. Input tokens are character-based "
            "estimates (~4 chars/token) of the prompts actually built; output tokens, latency, "
            "cost and quality are not measured."
        )
    notes.extend(drift_notes)
    return {
        "schema_version": SCHEMA_VERSION,
        "run_id": run_id,
        "kind": manifest["kind"],
        "is_live_benchmark": live,
        "status": status,
        "incomplete_reasons": reasons,
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "started_at": manifest["started_at"],
        "revision": manifest["revision"],
        "provider": manifest["provider"],
        "model": manifest["model"],
        "usage_basis": manifest["usage_basis"],
        "generation": manifest["generation"],
        "fingerprint": manifest["fingerprint"],
        "pricing": manifest["pricing"],
        "formula": (
            "cost_INR(q) = (input_tokens × USD_input_per_million + output_tokens × "
            "USD_output_per_million) × INR_per_USD / 1,000,000; "
            "INR_per_1000 = sum(cost_INR over all 15 questions) × 1000 / 15; "
            "savings_pct = 100 × (baseline − optimised) / baseline"
        ),
        "baseline": b,
        "optimized": o,
        "quality": quality,
        "verdict": verdict,
        "savings_pct": savings_pct,
        "per_question": per_question,
        "notes": notes,
    }


# ---------------------------------------------------------------- publishing


def read_latest(results_dir: Path) -> dict[str, Any]:
    path = results_dir / LATEST_FILE
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"live_complete": None, "live_latest": None, "mock_latest": None}


def publish(results_dir: Path, run_id: str, comparison: dict[str, Any]) -> None:
    """Update pointers, then mirror the published run into results/ for the API.

    Published = latest complete live run if one exists, else the latest mock run. An
    incomplete live run is recorded (live_latest) but never published over a complete one.
    """
    latest = read_latest(results_dir)
    if comparison["is_live_benchmark"]:
        latest["live_latest"] = run_id
        if comparison["status"] == "complete":
            latest["live_complete"] = run_id
    else:
        latest["mock_latest"] = run_id
    latest["updated_at"] = datetime.now(UTC).isoformat(timespec="seconds")
    _write_json(results_dir / LATEST_FILE, latest)
    refresh_published(results_dir)


def published_run_id(results_dir: Path) -> str | None:
    latest = read_latest(results_dir)
    return latest.get("live_complete") or latest.get("mock_latest")


def rebuild_run(results_dir: Path, run_id: str, settings: Settings) -> dict[str, Any]:
    """Recompute a run's comparison (e.g. after grading) and re-publish if it is published."""
    run_dir = results_dir / RUNS_DIR / run_id
    comparison = build_comparison(run_dir, load_pricing(settings.pricing_file), settings)
    _write_json(run_dir / COMPARISON_FILE, comparison)
    if run_id == published_run_id(results_dir):
        refresh_published(results_dir)
    return comparison


def refresh_published(results_dir: Path) -> dict[str, Any] | None:
    run_id = published_run_id(results_dir)
    if run_id is None:
        return None
    run_dir = results_dir / RUNS_DIR / run_id
    comparison = json.loads((run_dir / COMPARISON_FILE).read_text(encoding="utf-8"))
    for version, name in (("baseline", BASELINE_FILE), ("optimized", OPTIMIZED_FILE)):
        data = json.loads((run_dir / f"{version}.json").read_text(encoding="utf-8"))
        _write_json(results_dir / name, data)
    _write_json(results_dir / COMPARISON_FILE, comparison)
    return comparison


def read_comparison(results_dir: Path) -> dict[str, Any] | None:
    path = results_dir / COMPARISON_FILE
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None

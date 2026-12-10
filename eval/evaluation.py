"""Brew Buddy evaluation CLI.

  python ../eval/evaluation.py run      # both versions on eval/questions.txt -> results/*.json
  python ../eval/evaluation.py grade    # mark each answer good/bad by hand (eval/expected.md)
  python ../eval/evaluation.py report   # recompute comparison.json and print the README table

Run from backend/ with the virtualenv active. The provider/model come from backend/.env
(LLM_PROVIDER, LLM_MODEL); override with --provider / --model.
"""

import argparse
import json
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND))

from app.core.config import Settings, get_settings  # noqa: E402
from app.services.ai.evaluation import (  # noqa: E402
    BASELINE_FILE,
    COMPARISON_FILE,
    GRADES_FILE,
    OPTIMIZED_FILE,
    VERSIONS,
    build_comparison,
    run_evaluation,
)
from app.services.ai.pricing import load_pricing  # noqa: E402


def _settings(args: argparse.Namespace) -> Settings:
    overrides = {}
    if getattr(args, "provider", None):
        overrides["llm_provider"] = args.provider
    if getattr(args, "model", None):
        overrides["llm_model"] = args.model
    return get_settings().model_copy(update=overrides)


def _fmt(value: object, suffix: str = "") -> str:
    return "pending" if value is None else f"{value}{suffix}"


def markdown_table(c: dict) -> str:
    live = c["is_live_benchmark"]
    tag = "" if live else " (est.)"
    rows = [
        "| Version | Avg input tokens | Avg output tokens | Est. cost per 1,000 questions (₹) | Avg latency (s) | Good answers (out of 15) | LLM calls |",
        "|---|---|---|---|---|---|---|",
    ]
    for name, key in (("Baseline", "baseline"), ("Optimised", "optimized")):
        s = c[key]
        # Mock output is canned text, so output tokens, latency and cost are not meaningful.
        out_tok = _fmt(s["avg_output_tokens"]) if live else "n/a (mock)"
        latency = _fmt(s["avg_latency_s"]) if live else "n/a (mock)"
        cost = _fmt(s["cost_per_1000_inr"]) if live else "n/a (mock)"
        rows.append(
            f"| {name} | {_fmt(s['avg_input_tokens'])}{tag} | {out_tok} | {cost} | {latency} | "
            f"{_fmt(s['good_answers'])} | {s['llm_calls']}/{s['questions']} |"
        )
    header = (
        f"Provider: `{c['provider']}`, model: `{c['model']}`, run `{c['run_id']}`, "
        f"live benchmark: **{'yes' if live else 'NO (offline mock run)'}**"
    )
    return header + "\n\n" + "\n".join(rows)


def cmd_run(args: argparse.Namespace) -> None:
    settings = _settings(args)
    versions = tuple(args.only) if args.only else VERSIONS
    if settings.llm_provider != "mock" and not settings.api_key_configured:
        sys.exit(
            f"No API key configured for provider '{settings.llm_provider}'. See backend/.env.example."
        )
    comparison = run_evaluation(settings, versions=versions)
    print(markdown_table(comparison))
    for note in comparison["notes"]:
        print("NOTE:", note)


def cmd_grade(args: argparse.Namespace) -> None:
    settings = _settings(args)
    results_dir = settings.results_dir
    runs = {
        v: json.loads((results_dir / f).read_text(encoding="utf-8"))
        for v, f in (("baseline", BASELINE_FILE), ("optimized", OPTIMIZED_FILE))
    }
    run_id = runs["optimized"]["meta"]["run_id"]
    path = results_dir / GRADES_FILE
    existing = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    grades = existing if existing.get("run_id") == run_id else {"run_id": run_id}
    print("Grade against eval/expected.md. g = good, b = bad, s = skip, q = save and quit.\n")
    for version in VERSIONS:
        grades.setdefault(version, {})
        for row in runs[version]["results"]:
            key = str(row["id"])
            if grades[version].get(key) in ("good", "bad"):
                continue
            print(f"--- [{version}] Q{key}: {row['question']}")
            print(
                f"route={row.get('route', 'llm')} sources={[s['id'] for s in row.get('sources', [])]}"
            )
            print(row.get("answer") or f"(error: {row.get('error')})", "\n")
            choice = input("good/bad? [g/b/s/q] ").strip().lower()
            if choice == "q":
                break
            if choice in ("g", "b"):
                grades[version][key] = "good" if choice == "g" else "bad"
        else:
            continue
        break
    path.write_text(json.dumps(grades, indent=2) + "\n", encoding="utf-8")
    print(f"saved {path}")


def cmd_report(args: argparse.Namespace) -> None:
    settings = _settings(args)
    comparison = build_comparison(settings.results_dir, load_pricing(settings.pricing_file))
    (settings.results_dir / COMPARISON_FILE).write_text(
        json.dumps(comparison, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(markdown_table(comparison))
    for note in comparison["notes"]:
        print("NOTE:", note)


def main() -> None:
    parser = argparse.ArgumentParser(description="Brew Buddy evaluation")
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="run baseline and optimised versions")
    run.add_argument("--provider", choices=["gemini", "openai", "mock"])
    run.add_argument("--model")
    run.add_argument("--only", nargs="+", choices=list(VERSIONS))
    run.set_defaults(func=cmd_run)
    sub.add_parser("grade", help="grade answers by hand").set_defaults(func=cmd_grade)
    sub.add_parser("report", help="rebuild comparison.json").set_defaults(func=cmd_report)
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()

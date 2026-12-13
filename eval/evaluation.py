"""Brew Buddy evaluation CLI (run from backend/ with the virtualenv active).

  python ../eval/evaluation.py run --provider mock                # offline rehearsal, no cost
  python ../eval/evaluation.py plan                               # live: worst-case ₹ before spending
  python ../eval/evaluation.py run --max-spend-inr 20 --yes       # live: provider/model from backend/.env
  python ../eval/evaluation.py grade [--blind]                    # grade all 30 answers by hand
  python ../eval/evaluation.py report                             # README table for the published run
  python ../eval/evaluation.py list                               # every stored run

Each run is stored under results/runs/<run_id>/. results/comparison.json mirrors the latest
complete live run, or the latest mock run if there is no live one. Use --results-dir to keep
a rehearsal away from the committed results.
"""

import argparse
import json
import random
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND))

from app.core.config import Settings, get_settings  # noqa: E402
from app.services.ai.evaluation import (  # noqa: E402
    COMPARISON_FILE,
    GRADES_FILE,
    RUNS_DIR,
    VERSIONS,
    EvaluationError,
    input_fingerprint,
    load_grades,
    parse_rubric,
    plan_live_run,
    published_run_id,
    read_latest,
    rebuild_run,
    run_evaluation,
    save_grades,
)
from app.services.ai.providers import build_provider  # noqa: E402

UNAVAILABLE = "Unavailable"


def _settings(args: argparse.Namespace) -> Settings:
    overrides: dict[str, object] = {}
    if getattr(args, "provider", None):
        overrides["llm_provider"] = args.provider
    if getattr(args, "model", None):
        overrides["llm_model"] = args.model
    if getattr(args, "results_dir", None):
        overrides["results_dir"] = args.results_dir.resolve()
    return get_settings().model_copy(update=overrides)


def _num(value: float | None, digits: int, reason: str) -> str:
    return f"{UNAVAILABLE} ({reason})" if value is None else f"{value:,.{digits}f}"


def markdown_table(c: dict) -> str:
    live = c["is_live_benchmark"]
    why = (
        "mock run"
        if not live
        else ("incomplete run" if c["status"] != "complete" else "not measured")
    )
    rows = [
        "| Version | Mean input tokens | Mean output tokens | Est. ₹ per 1,000 questions | Mean latency (s) | Good answers (of 15) | Provider calls |",
        "|---|---|---|---|---|---|---|",
    ]
    for name, key in (("Baseline (starter)", "baseline"), ("Optimised", "optimized")):
        s = c[key]
        tokens_in = _num(s["mean_input_tokens"], 1, "unknown usage") + ("" if live else " (est.)")
        problems = c["quality"].get("problems") or ["not graded yet"]
        good = (
            f"{s['good_answers']}" if s["good_answers"] is not None
            else f"Pending ({problems[0]})"
        )  # fmt: skip
        calls = f"{s['provider_successes']} of {s['questions']} (attempts {s['provider_attempts']}, retries {s['retries']}, failures {s['failures']})"
        rows.append(
            f"| {name} | {tokens_in} | {_num(s['mean_output_tokens'], 1, why)} | "
            f"{_num(s['inr_per_1000'], 2, why)} | {_num(s['mean_latency_s'], 2, why)} | {good} | {calls} |"
        )
    header = (
        f"Run `{c['run_id']}` ({c['kind']}, {c['status']}) · provider `{c['provider']}` · model "
        f"`{c['model']}` · revision `{c['revision']}` · started {c['started_at']}"
    )
    lines = [header, "", *rows, "", f"Verdict: {c['verdict']['summary']}"]
    if c.get("savings_pct") is not None:
        lines.append(
            f"Cost change: {c['savings_pct']:.1f}% lower per 1,000 questions (n = 15 questions)."
        )
    for reason in c["incomplete_reasons"]:
        lines.append(f"Incomplete: {reason}")
    for note in c["notes"]:
        lines.append(f"Note: {note}")
    return "\n".join(lines)


def per_question_table(c: dict) -> str:
    rows = [
        "| # | Category | Optimised route | Baseline in-tokens | Optimised in-tokens | Baseline grade | Optimised grade |",
        "|---|---|---|---|---|---|---|",
    ]
    for q in c["per_question"]:
        rows.append(
            f"| {q['id']} | {q['category'] or ''} | {q['optimized_route']} | {q['baseline_input_tokens']} | "
            f"{q['optimized_input_tokens']} | {q['baseline_grade'] or '-'} | {q['optimized_grade'] or '-'} |"
        )
    return "\n".join(rows)


def _run_id(args: argparse.Namespace, settings: Settings) -> str:
    run_id = args.run or published_run_id(settings.results_dir)
    if not run_id:
        sys.exit("No runs yet. Start with: python ../eval/evaluation.py run --provider mock")
    if not (settings.results_dir / RUNS_DIR / run_id).is_dir():
        sys.exit(f"Run {run_id} not found under {settings.results_dir / RUNS_DIR}")
    return run_id


def cmd_plan(args: argparse.Namespace) -> None:
    settings = _settings(args)
    try:
        plan = plan_live_run(settings, args.max_spend_inr)
    except EvaluationError as exc:
        sys.exit(f"Live run not allowed: {exc}")
    print(f"Provider {settings.llm_provider}, model {settings.llm_model}")
    print(
        f"Worst-case cost of one paired run (both versions, every call retried): ₹{plan.upper_bound_inr:.2f}"
    )
    print(
        f"Spend already recorded in the ledger: ₹{plan.prior_spend_inr:.2f}; limit ₹{plan.limit_inr:.2f}"
    )
    print(
        "Allowed." if plan.allowed else "NOT allowed: raise --max-spend-inr deliberately or stop."
    )


def cmd_run(args: argparse.Namespace) -> None:
    settings = _settings(args)
    if settings.llm_provider != "mock":
        try:
            plan = plan_live_run(settings, args.max_spend_inr)
        except EvaluationError as exc:
            sys.exit(f"Live run not allowed: {exc}")
        print(
            f"Worst-case cost ₹{plan.upper_bound_inr:.2f}; recorded so far ₹{plan.prior_spend_inr:.2f}; limit ₹{plan.limit_inr:.2f}"
        )
        if not plan.allowed:
            sys.exit("Refusing: the worst case would exceed the spend limit.")
        if not args.yes:
            sys.exit("This makes paid API calls. Re-run with --yes to confirm.")
    provider = build_provider(settings)
    try:
        comparison = run_evaluation(
            settings,
            provider=provider,
            spend_limit_inr=args.max_spend_inr if provider.reports_usage else None,
        )
    except EvaluationError as exc:
        sys.exit(f"Evaluation refused: {exc}")
    finally:
        provider.close()
    print(markdown_table(comparison))


def _show(row: dict, label: str, *, blind: bool) -> None:
    if blind:
        print(f"  [{label}]")
        text = row["answer"] or "(no answer)"
    else:
        print(f"  [{label}] route={row['route']} sources={[s['id'] for s in row['sources']]}")
        text = row["answer"] or f"(error: {row['error']})"
    print("   ", text.replace("\n", "\n    "), "\n")


def _ask(prompt: str) -> tuple[str, str] | None:
    while True:
        choice = input(prompt).strip().lower()
        if choice == "q":
            return None
        if choice == "g":
            return "good", ""
        if choice == "b":
            reason = input("    reason (one line): ").strip()
            if reason:
                return "bad", reason
            print("    a bad grade needs a reason")


def cmd_grade(args: argparse.Namespace) -> None:
    settings = _settings(args)
    run_id = _run_id(args, settings)
    run_dir = settings.results_dir / RUNS_DIR / run_id
    rows = {
        v: json.loads((run_dir / f"{v}.json").read_text(encoding="utf-8"))["rows"] for v in VERSIONS
    }
    path = run_dir / GRADES_FILE
    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    if manifest["kind"] == "mock":
        print("Offline rehearsal. These grades cannot establish live answer quality.")
    if manifest["fingerprint"]["rubric_sha"] != input_fingerprint(settings)["rubric_sha"]:
        sys.exit("The rubric has changed. Restore the run's expected.md before grading.")
    rubric = parse_rubric(settings.eval_dir / "expected.md")
    existing, problems = load_grades(run_dir, run_id, allow_partial=True)
    if existing is not None and problems:
        sys.exit("Cannot resume these grades. " + ". ".join(problems))
    grades = {v: (existing or {}).get(v, {}) for v in VERSIONS}
    print(
        f"Grading run {run_id} against eval/expected.md. g = good, b = bad (needs a reason), q = save and quit."
    )
    if args.blind:
        print("Blind mode: the two answers are shown as A and B in random order.\n")
    stop = False
    for b_row, o_row in zip(rows["baseline"], rows["optimized"], strict=True):
        qid = str(b_row["id"])
        pending = [v for v in VERSIONS if qid not in grades[v]]
        if not pending:
            continue
        print(f"--- Q{qid}: {b_row['question']}")
        criteria = rubric[b_row["id"]]
        print(f"  Required — {criteria['good']}")
        print(f"  Avoid — {criteria['avoid']}")
        pair = [("baseline", b_row), ("optimized", o_row)]
        if args.blind:
            random.Random(f"{run_id}:{qid}").shuffle(pair)
        labels = {
            version: (chr(65 + n) if args.blind else version) for n, (version, _) in enumerate(pair)
        }
        for version, row in pair:
            _show(row, labels[version], blind=args.blind)
        for version, _ in pair:
            if version not in pending:
                continue
            try:
                answer = _ask(f"  {labels[version]} good/bad? [g/b/q] ")
            except (EOFError, KeyboardInterrupt):
                print()
                answer = None
            if answer is None:
                stop = True
                break
            grades[version][qid] = {"grade": answer[0], "reason": answer[1]}
            save_grades(run_dir, run_id, grades)
        if stop:
            break
    comparison = rebuild_run(settings.results_dir, run_id, settings)
    if path.exists():
        print(f"Grades saved in {path}")
    print(f"Quality status: {comparison['quality']['status']}")


def cmd_report(args: argparse.Namespace) -> None:
    settings = _settings(args)
    run_id = _run_id(args, settings)
    comparison = rebuild_run(settings.results_dir, run_id, settings)
    print(markdown_table(comparison))
    print()
    print(per_question_table(comparison))


def cmd_list(args: argparse.Namespace) -> None:
    settings = _settings(args)
    latest = read_latest(settings.results_dir)
    print("pointers:", json.dumps(latest))
    for run_dir in sorted((settings.results_dir / RUNS_DIR).glob("*")):
        path = run_dir / COMPARISON_FILE
        if path.exists():
            c = json.loads(path.read_text(encoding="utf-8"))
            print(
                f"{c['run_id']}  {c['kind']:4}  {c['status']:10}  {c['provider']}/{c['model']}  quality={c['quality']['status']}"
            )


def main() -> None:
    parser = argparse.ArgumentParser(description="Brew Buddy evaluation")
    sub = parser.add_subparsers(dest="command", required=True)

    def common(p: argparse.ArgumentParser) -> argparse.ArgumentParser:
        p.add_argument("--results-dir", type=Path, help="defaults to the repo's results/")
        return p

    run = common(sub.add_parser("run", help="run baseline and optimised versions"))
    run.add_argument("--provider", choices=["gemini", "openai", "mock"])
    run.add_argument("--model")
    run.add_argument(
        "--max-spend-inr", type=float, default=20.0, help="stop limit incl. earlier runs"
    )
    run.add_argument("--yes", action="store_true", help="confirm paid calls for a live provider")
    run.set_defaults(func=cmd_run)

    plan = common(sub.add_parser("plan", help="worst-case cost of a live run; no calls made"))
    plan.add_argument("--provider", choices=["gemini", "openai"])
    plan.add_argument("--model")
    plan.add_argument("--max-spend-inr", type=float, default=20.0)
    plan.set_defaults(func=cmd_plan)

    grade = common(sub.add_parser("grade", help="grade answers by hand"))
    grade.add_argument("--run", help="run id (defaults to the published run)")
    grade.add_argument("--blind", action="store_true", help="hide which version wrote each answer")
    grade.set_defaults(func=cmd_grade)

    report = common(sub.add_parser("report", help="rebuild and print the comparison"))
    report.add_argument("--run", help="run id (defaults to the published run)")
    report.set_defaults(func=cmd_report)

    common(sub.add_parser("list", help="list stored runs")).set_defaults(func=cmd_list)
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()

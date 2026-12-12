"""Route timings and SQL query counts for the support API.

Builds a throwaway SQLite file from data/*.csv (or uses --database-url), calls each route
through FastAPI's TestClient and reports median / p95 latency and statements per request.

Usage (from backend/):  python scripts/bench_api.py [--repeat 50] [--json out.json]
"""

from __future__ import annotations

import argparse
import json
import platform
import statistics
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import sqlalchemy  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import event  # noqa: E402

from app.core.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402
from app.utils.clock import fixed_clock  # noqa: E402

AS_OF = datetime(2026, 11, 27, 18, 0)

ROUTES = [
    "/api/dashboard/stats",
    "/api/orders/search?q=9876500011",
    "/api/orders/search?q=DB10231",
    "/api/orders/search?q=DL883201",
    "/api/orders/search?q=DB99999",
    "/api/orders/flags/delayed",
    "/api/tickets?status=open",
    "/api/tickets/T501/suggested-reply",
    "/api/tickets/flags/multiple-open",
    "/api/dashboard/analytics",
]


def percentile(values: list[float], pct: float) -> float:
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round(pct / 100 * (len(ordered) - 1))))
    return ordered[index]


def run(database_url: str, repeat: int, warmup: int, headers: dict[str, str]) -> dict:
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        app_env="test",
        database_url=database_url,
        auto_seed=True,
        llm_provider="mock",
        log_level="WARNING",
    )
    app = create_app(settings, clock=fixed_clock(AS_OF))
    statements = 0

    @event.listens_for(app.state.engine, "before_cursor_execute")
    def _count(*_args, **_kwargs) -> None:  # type: ignore[no-untyped-def]
        nonlocal statements
        statements += 1

    results = []
    with TestClient(app, headers=headers) as client:
        for route in ROUTES:
            for _ in range(warmup):
                client.get(route)
            timings, counts = [], []
            for _ in range(repeat):
                before = statements
                started = time.perf_counter()
                response = client.get(route)
                timings.append((time.perf_counter() - started) * 1000)
                counts.append(statements - before)
                if response.status_code != 200:
                    raise SystemExit(
                        f"{route} returned {response.status_code}: {response.text[:200]}"
                    )
            results.append(
                {
                    "route": route,
                    "median_ms": round(statistics.median(timings), 2),
                    "p95_ms": round(percentile(timings, 95), 2),
                    "queries": max(counts),
                }
            )
    return {
        "machine": f"{platform.system()} {platform.release()} {platform.machine()}",
        "python": platform.python_version(),
        "sqlalchemy": sqlalchemy.__version__,
        "repeat": repeat,
        "warmup": warmup,
        "routes": results,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repeat", type=int, default=50)
    parser.add_argument("--warmup", type=int, default=5)
    parser.add_argument("--database-url", help="defaults to a fresh temp file seeded from data/")
    parser.add_argument("--header", action="append", default=[], help="extra header, Name:Value")
    parser.add_argument("--json", type=Path, help="also write results here")
    args = parser.parse_args()
    headers = dict(h.split(":", 1) for h in args.header)

    with tempfile.TemporaryDirectory() as tmp:
        url = args.database_url or f"sqlite:///{Path(tmp) / 'bench.db'}"
        report = run(url, args.repeat, args.warmup, headers)

    print(
        f"{report['machine']}, Python {report['python']}, {args.repeat} runs after {args.warmup} warm-up"
    )
    print(f"{'route':45} {'median ms':>10} {'p95 ms':>8} {'queries':>8}")
    for r in report["routes"]:
        print(f"{r['route']:45} {r['median_ms']:>10} {r['p95_ms']:>8} {r['queries']:>8}")
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

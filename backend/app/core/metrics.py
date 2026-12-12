"""In-process request metrics with bounded labels.

Labels are the matched route *template* (e.g. /api/orders/{order_id}) and the status class,
never the raw path or query, so customer data cannot become a metric label and the label
set cannot grow without bound.
"""

import threading
from collections import defaultdict
from dataclasses import dataclass, field

BUCKETS_MS = (5, 10, 25, 50, 100, 250, 500, 1000, 2500, 5000)


@dataclass
class RouteStats:
    count: int = 0
    errors_5xx: int = 0
    errors_4xx: int = 0
    total_ms: float = 0.0
    buckets: list[int] = field(default_factory=lambda: [0] * (len(BUCKETS_MS) + 1))

    def observe(self, status: int, duration_ms: float) -> None:
        self.count += 1
        self.total_ms += duration_ms
        self.errors_5xx += status >= 500
        self.errors_4xx += 400 <= status < 500
        index = next((i for i, b in enumerate(BUCKETS_MS) if duration_ms <= b), len(BUCKETS_MS))
        self.buckets[index] += 1


class RequestMetrics:
    def __init__(self) -> None:
        self._routes: dict[str, RouteStats] = defaultdict(RouteStats)
        self._lock = threading.Lock()

    def observe(self, route: str, status: int, duration_ms: float) -> None:
        with self._lock:
            stats = self._routes[route]
            stats.observe(status, duration_ms)

    def snapshot(self) -> dict:
        with self._lock:
            return {
                "bucket_upper_bounds_ms": [*BUCKETS_MS, "inf"],
                "routes": {
                    route: {
                        "count": s.count,
                        "errors_5xx": s.errors_5xx,
                        "errors_4xx": s.errors_4xx,
                        "mean_ms": round(s.total_ms / s.count, 2) if s.count else None,
                        "buckets": list(s.buckets),
                    }
                    for route, s in sorted(self._routes.items())
                },
            }

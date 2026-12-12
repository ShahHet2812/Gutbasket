import threading
import time
from collections import OrderedDict, deque


class SlidingWindowLimiter:
    """At most `limit` events per key in any `window_s` seconds. In-process only; behind
    several workers the effective limit is per worker (see docs/RUNBOOK.md)."""

    def __init__(self, limit: int, window_s: float = 60.0, max_keys: int = 10_000) -> None:
        self.limit = limit
        self.window_s = window_s
        self.max_keys = max_keys
        self._events: OrderedDict[str, deque[float]] = OrderedDict()
        self._lock = threading.Lock()

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        with self._lock:
            events = self._events.setdefault(key, deque())
            self._events.move_to_end(key)
            while events and now - events[0] >= self.window_s:
                events.popleft()
            if len(events) >= self.limit:
                return False
            events.append(now)
            while len(self._events) > self.max_keys:
                self._events.popitem(last=False)
            return True

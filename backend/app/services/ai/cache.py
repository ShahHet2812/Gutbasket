import hashlib
import re
import threading
from collections import OrderedDict
from dataclasses import dataclass
from typing import Generic, Protocol, TypeVar

V = TypeVar("V")

# Phone numbers, order IDs, AWBs and emails make a message personal; such answers are never
# shared through the cache.
_PERSONAL = re.compile(
    r"\d{5,}|\d(?:[ ()+.-]*\d){8,}|\bDB\d{3,}\b|[\w.+-]+@[\w-]+\.\w+", re.IGNORECASE
)


def normalize_question(question: str) -> str:
    return " ".join(question.lower().split()).strip(" ?!.")


def is_cacheable_question(question: str) -> bool:
    return not _PERSONAL.search(question)


@dataclass(frozen=True)
class CacheContext:
    """Everything besides the question that changes the answer."""

    provider: str
    model: str
    prompt_version: str
    kb_hash: str
    locale: str
    market: str


def make_cache_key(question: str, context: CacheContext, kb_ids: list[str], *, upset: bool) -> str:
    raw = "|".join(
        [
            normalize_question(question),
            "upset" if upset else "neutral",
            context.provider,
            context.model,
            context.prompt_version,
            context.kb_hash,
            context.locale,
            context.market,
            ",".join(kb_ids),
        ]
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class AnswerCache(Protocol[V]):
    def get(self, key: str) -> V | None: ...
    def set(self, key: str, value: V) -> None: ...
    def snapshot(self) -> dict: ...


class LRUCache(Generic[V]):
    def __init__(self, max_entries: int) -> None:
        self.max_entries = max_entries
        self._data: OrderedDict[str, V] = OrderedDict()
        self._lock = threading.Lock()
        self.hits = 0
        self.misses = 0

    def get(self, key: str) -> V | None:
        with self._lock:
            if key not in self._data:
                self.misses += 1
                return None
            self.hits += 1
            self._data.move_to_end(key)
            return self._data[key]

    def set(self, key: str, value: V) -> None:
        with self._lock:
            self._data[key] = value
            self._data.move_to_end(key)
            while len(self._data) > self.max_entries:
                self._data.popitem(last=False)

    def clear(self) -> None:
        with self._lock:
            self._data.clear()

    def __len__(self) -> int:
        return len(self._data)

    def snapshot(self) -> dict:
        with self._lock:
            return {"hits": self.hits, "misses": self.misses, "size": len(self._data)}

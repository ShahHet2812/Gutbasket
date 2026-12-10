import hashlib
import threading
from collections import OrderedDict
from typing import Generic, TypeVar

V = TypeVar("V")


def normalize_question(question: str) -> str:
    return " ".join(question.lower().split()).strip(" ?!.")


def make_cache_key(
    question: str, provider: str, model: str, prompt_version: str, kb_ids: list[str]
) -> str:
    """Key covers everything that changes the answer: text, model, prompt and KB context."""
    raw = "|".join(
        [normalize_question(question), provider, model, prompt_version, ",".join(kb_ids)]
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class LRUCache(Generic[V]):
    def __init__(self, max_entries: int) -> None:
        self.max_entries = max_entries
        self._data: OrderedDict[str, V] = OrderedDict()
        self._lock = threading.Lock()

    def get(self, key: str) -> V | None:
        with self._lock:
            if key not in self._data:
                return None
            self._data.move_to_end(key)
            return self._data[key]

    def set(self, key: str, value: V) -> None:
        with self._lock:
            self._data[key] = value
            self._data.move_to_end(key)
            while len(self._data) > self.max_entries:
                self._data.popitem(last=False)

    def __len__(self) -> int:
        return len(self._data)

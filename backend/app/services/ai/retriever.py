from dataclasses import dataclass

from app.services.ai.bm25 import BM25Index
from app.services.ai.knowledge_base import KBEntry
from app.services.ai.text import tokenize


@dataclass(frozen=True)
class ScoredEntry:
    entry: KBEntry
    score: float


@dataclass(frozen=True)
class RetrievalResult:
    entries: list[ScoredEntry]
    top_score: float
    confident: bool
    query_terms: list[str]


class Retriever:
    """BM25 over title + topic + text + keywords of each KB entry."""

    def __init__(
        self,
        entries: list[KBEntry],
        top_k: int = 3,
        min_k: int = 2,
        min_score: float = 3.0,
        relative_cutoff: float = 0.3,
    ) -> None:
        self.entries = entries
        self.by_id = {e.id: e for e in entries}
        self.top_k = top_k
        self.min_k = min(min_k, top_k)
        self.min_score = min_score
        self.relative_cutoff = relative_cutoff
        self.index = BM25Index([tokenize(e.searchable_text()) for e in entries])

    def retrieve(self, question: str, force_ids: tuple[str, ...] = ()) -> RetrievalResult:
        terms = tokenize(question)
        scores = self.index.score(terms)
        ranked = sorted(
            (ScoredEntry(e, s) for e, s in zip(self.entries, scores, strict=True) if s > 0),
            key=lambda se: se.score,
            reverse=True,
        )
        top = ranked[0].score if ranked else 0.0
        # Keep the strongest matches; drop weak tail matches unless needed to reach min_k.
        chosen = [
            se
            for i, se in enumerate(ranked[: self.top_k])
            if i < self.min_k or se.score >= top * self.relative_cutoff
        ]
        for forced_id in reversed(force_ids):
            if forced_id in self.by_id and all(se.entry.id != forced_id for se in chosen):
                forced_score = next((se.score for se in ranked if se.entry.id == forced_id), 0.0)
                chosen = [ScoredEntry(self.by_id[forced_id], forced_score), *chosen]
        chosen = chosen[: self.top_k]
        return RetrievalResult(
            entries=chosen,
            top_score=round(top, 4),
            confident=top >= self.min_score,
            query_terms=terms,
        )

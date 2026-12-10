"""Okapi BM25, implemented directly (≈30 lines) instead of pulling in a dependency."""

import math
from collections import Counter


class BM25Index:
    def __init__(self, documents: list[list[str]], k1: float = 1.5, b: float = 0.75) -> None:
        self.k1 = k1
        self.b = b
        self.doc_freqs = [Counter(doc) for doc in documents]
        self.doc_lens = [len(doc) for doc in documents]
        self.avg_len = sum(self.doc_lens) / len(documents) if documents else 0.0
        n_docs = len(documents)
        df: Counter[str] = Counter()
        for doc in documents:
            df.update(set(doc))
        # The "+1" inside the log keeps IDF positive even for very common terms.
        self.idf = {
            term: math.log((n_docs - freq + 0.5) / (freq + 0.5) + 1) for term, freq in df.items()
        }

    def score(self, query: list[str]) -> list[float]:
        scores = []
        for freqs, length in zip(self.doc_freqs, self.doc_lens, strict=True):
            total = 0.0
            norm = self.k1 * (1 - self.b + self.b * length / self.avg_len)
            for term in set(query):
                tf = freqs.get(term, 0)
                if tf:
                    total += self.idf[term] * tf * (self.k1 + 1) / (tf + norm)
            scores.append(total)
        return scores

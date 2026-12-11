"""BM25 search over one product's reviews.

Each product has its own small index (most have tens to a few thousand reviews), built on first use. The
review's title and text are indexed together.
"""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass

from .data import Review
from .text import content_tokens


@dataclass(frozen=True)
class Hit:
    review: Review
    score: float


class ReviewIndex:
    """Okapi BM25 with Lucene's IDF, over the reviews of a single product."""

    def __init__(self, reviews: list[Review], k1: float = 1.2, b: float = 0.75):
        self.reviews = reviews
        self.k1, self.b = k1, b
        self.term_counts = [Counter(content_tokens(f"{r.title} {r.text}")) for r in reviews]
        self.lengths = [sum(c.values()) for c in self.term_counts]
        self.mean_length = (sum(self.lengths) / len(self.lengths) if reviews else 0.0) or 1.0
        document_frequency: Counter = Counter()
        for counts in self.term_counts:
            document_frequency.update(counts.keys())
        n = len(reviews)
        self.idf = {t: math.log(1 + (n - df + 0.5) / (df + 0.5)) for t, df in document_frequency.items()}

    def search(self, query: str, k: int = 5) -> list[Hit]:
        """The k best-scoring reviews with a positive score, best first; ties go to the older review."""
        terms = [t for t in dict.fromkeys(content_tokens(query)) if t in self.idf]
        if not terms:
            return []
        scored = []
        for i, counts in enumerate(self.term_counts):
            norm = self.k1 * (1 - self.b + self.b * self.lengths[i] / self.mean_length)
            score = 0.0
            for t in terms:
                tf = counts.get(t, 0)
                if tf:
                    score += self.idf[t] * tf * (self.k1 + 1) / (tf + norm)
            if score > 0:
                scored.append((-score, i))
        scored.sort()
        return [Hit(self.reviews[i], -neg) for neg, i in scored[:k]]


class ReviewSearch:
    """Indexes for many products, built lazily."""

    def __init__(self, reviews_by_asin: dict[str, list[Review]]):
        self.reviews_by_asin = reviews_by_asin
        self._indexes: dict[str, ReviewIndex] = {}

    def index(self, asin: str) -> ReviewIndex:
        if asin not in self._indexes:
            self._indexes[asin] = ReviewIndex(self.reviews_by_asin.get(asin, []))
        return self._indexes[asin]

    def search(self, asin: str, query: str, k: int = 5) -> list[Hit]:
        return self.index(asin).search(query, k)

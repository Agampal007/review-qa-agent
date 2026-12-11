"""Scores for yes/no answers, with confidence intervals from a bootstrap over products.

A system answers "yes", "no" or "abstain". Abstaining counts as wrong in accuracy, so a system cannot
raise its accuracy by refusing; coverage and selective accuracy show what refusing buys.

Questions about the same product are not independent (they share reviews, and a system that misreads a
product tends to miss all of its questions), so the intervals resample products, not questions.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

VERDICTS = ("yes", "no", "abstain")
RESAMPLES = 2000
SEED = 0


@dataclass(frozen=True)
class Scored:
    question_id: str
    asin: str
    label: str
    verdict: str


def _point(rows: Sequence[Scored]) -> dict[str, float]:
    n = len(rows)
    answered = [r for r in rows if r.verdict != "abstain"]
    correct = sum(r.verdict == r.label for r in rows)
    recalls = []
    for cls in ("yes", "no"):
        of_class = [r for r in rows if r.label == cls]
        if of_class:
            recalls.append(sum(r.verdict == cls for r in of_class) / len(of_class))
    return {
        "accuracy": correct / n if n else 0.0,
        "balanced_accuracy": float(np.mean(recalls)) if recalls else 0.0,
        "coverage": len(answered) / n if n else 0.0,
        "selective_accuracy": correct / len(answered) if answered else 0.0,
        "yes_rate": sum(r.verdict == "yes" for r in answered) / len(answered) if answered else 0.0,
    }


def score(rows: Sequence[Scored], resamples: int = RESAMPLES, seed: int = SEED) -> dict:
    """Point estimates and 95% percentile intervals from resampling products with replacement."""
    for r in rows:
        if r.verdict not in VERDICTS:
            raise ValueError(f"{r.question_id}: verdict {r.verdict!r} is not one of {VERDICTS}")
    point = _point(rows)
    by_product: dict[str, list[Scored]] = {}
    for r in rows:
        by_product.setdefault(r.asin, []).append(r)
    groups = list(by_product.values())
    rng = np.random.default_rng(seed)
    samples: dict[str, list[float]] = {k: [] for k in point}
    for _ in range(resamples if groups else 0):
        picked = rng.integers(0, len(groups), size=len(groups))
        sample = [r for i in picked for r in groups[i]]
        for k, v in _point(sample).items():
            samples[k].append(v)
    intervals = {
        k: (float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))) if v else (0.0, 0.0)
        for k, v in samples.items()
    }
    return {
        "n_questions": len(rows),
        "n_products": len(groups),
        "metrics": point,
        "ci95": intervals,
    }

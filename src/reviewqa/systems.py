"""Systems that answer a yes/no question about a product, and the baselines every real system must beat.

A system gets the question and the product's id and returns a verdict ("yes", "no" or "abstain") with an
optional explanation and the ids of the reviews it relied on. Later milestones add systems backed by Claude
on Amazon Bedrock; the ones here need no model and no network.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Protocol

from .data import Product, Question


@dataclass
class Answer:
    verdict: str
    text: str = ""
    evidence: list[str] = field(default_factory=list)


class System(Protocol):
    name: str
    needs_products: bool

    def answer(self, question: Question, product: Product | None) -> Answer: ...


class AlwaysYes:
    """The majority class: about seven in ten answers in this data are yes."""

    name = "always-yes"
    needs_products = False

    def answer(self, question: Question, product: Product | None) -> Answer:
        return Answer("yes")


class CoinFlip:
    """Control: a fair coin, seeded per question so reruns agree."""

    name = "coin-flip"
    needs_products = False

    def answer(self, question: Question, product: Product | None) -> Answer:
        return Answer(random.Random(question.id).choice(("yes", "no")))


class AlwaysAbstain:
    """Control: refuses every question, so it scores zero accuracy and zero coverage."""

    name = "always-abstain"
    needs_products = False

    def answer(self, question: Question, product: Product | None) -> Answer:
        return Answer("abstain")


class RatingVote:
    """Says yes when the product's mean rating is at least the threshold.

    Tests whether "shoppers like it" predicts the answer, which a model reading reviews could fall back on.
    """

    name = "rating-vote"
    needs_products = True

    def __init__(self, threshold: float = 4.0):
        self.threshold = threshold

    def answer(self, question: Question, product: Product | None) -> Answer:
        if product is None:
            return Answer("abstain")
        return Answer("yes" if product.mean_rating >= self.threshold else "no")


BASELINES: dict[str, type] = {s.name: s for s in (AlwaysYes, CoinFlip, AlwaysAbstain, RatingVote)}


def make(name: str) -> System:
    if name not in BASELINES:
        raise KeyError(f"unknown system {name!r}; choose from {', '.join(BASELINES)}")
    return BASELINES[name]()

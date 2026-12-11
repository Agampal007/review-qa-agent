import pytest

from reviewqa.metrics import Scored, score


def rows(pairs, asins=None):
    return [
        Scored(f"q{i}", asins[i] if asins else f"p{i}", label, verdict)
        for i, (label, verdict) in enumerate(pairs)
    ]


def test_abstaining_counts_as_wrong_in_accuracy():
    s = score(rows([("yes", "yes"), ("no", "abstain"), ("no", "no"), ("yes", "no")]), resamples=10)
    m = s["metrics"]
    assert m["accuracy"] == pytest.approx(0.5)
    assert m["coverage"] == pytest.approx(0.75)
    assert m["selective_accuracy"] == pytest.approx(2 / 3)
    assert m["yes_rate"] == pytest.approx(1 / 3)


def test_balanced_accuracy_exposes_a_yes_bias():
    pairs = [("yes", "yes")] * 7 + [("no", "yes")] * 3
    m = score(rows(pairs), resamples=10)["metrics"]
    assert m["accuracy"] == pytest.approx(0.7)
    assert m["balanced_accuracy"] == pytest.approx(0.5)


def test_intervals_are_deterministic_and_bracket_the_point():
    pairs = [("yes", "yes"), ("yes", "no"), ("no", "no"), ("no", "yes"), ("yes", "yes")] * 8
    a, b = score(rows(pairs)), score(rows(pairs))
    assert a == b
    low, high = a["ci95"]["accuracy"]
    assert low <= a["metrics"]["accuracy"] <= high
    assert low < high


def test_resampling_is_by_product():
    # Two products: one answered all right, one all wrong. With only two clusters every resample is
    # all-right, all-wrong or half, so the interval spans 0 to 1 however many questions there are.
    pairs = [("yes", "yes")] * 50 + [("yes", "no")] * 50
    s = score(rows(pairs, asins=["A"] * 50 + ["B"] * 50))
    assert s["n_products"] == 2
    assert s["ci95"]["accuracy"] == (0.0, 1.0)


def test_unknown_verdict_is_rejected():
    with pytest.raises(ValueError):
        score(rows([("yes", "maybe")]))


def test_empty_input():
    s = score([])
    assert s["n_questions"] == 0
    assert s["metrics"]["accuracy"] == 0.0

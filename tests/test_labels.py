import pytest

from reviewqa.labels import answer_polarity, consensus


@pytest.mark.parametrize(
    "answer, expected",
    [
        ("Yes, mine did come with the pick guard", "yes"),
        ("yes.", "yes"),
        ('  "Yes!" it works', "yes"),
        ("Yep, that's what I use them for.", "yes"),
        ("Absolutely. Works great", "yes"),
        ("Of course", "yes"),
        ("No, it is a 3 pin XLR", "no"),
        ("Nope.", "no"),
        ("Not with the stock pickups", "no"),
        ("no 3 pin regular xlr connection", "no"),
        ("Not sure, I never tried", "unclear"),
        ("No idea", "unclear"),
        ("No problem, works fine", "unclear"),
        ("Yes and no. It depends on the amp", "unclear"),
        ("I don't think so", "unclear"),
        ("Umm no, LOL", "unclear"),
        ("Maybe", "unclear"),
        ("It comes with a case", "unclear"),
        ("Notably it has a case", "unclear"),
        ("Yesterday I tried it", "unclear"),
        ("", "unclear"),
    ],
)
def test_answer_polarity(answer, expected):
    assert answer_polarity(answer) == expected


def test_consensus_needs_two_clear_answers():
    assert consensus(["yes"]) is None
    assert consensus(["yes", "unclear", "unclear"]) is None
    assert consensus([]) is None


def test_consensus_unanimous_and_disputed():
    assert consensus(["yes", "unclear", "yes"]) == "yes"
    assert consensus(["no", "no", "no"]) == "no"
    assert consensus(["yes", "no", "yes"]) == "unclear"

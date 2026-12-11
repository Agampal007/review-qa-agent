"""Reading a yes or a no off the start of a community answer.

The source data marks questions as yes/no, but its answers are free text. An answer counts as a yes or a
no only when it opens with one ("Yes, it fits...", "Nope."). Anything hedged ("Not sure", "Yes and no",
"No problem", "I don't think so") is unclear, so the labels err towards leaving a question out rather than
guessing.
"""

from __future__ import annotations

import re
from typing import Literal

Polarity = Literal["yes", "no", "unclear"]

_LEADING = re.compile(r"^[\s\"'`*\-.,:;!>()\[\]]+")
_UNCLEAR = re.compile(
    r"^(not sure|not certain|not really sure|not 100|no idea|no clue|no problem|no worries|yes and no|"
    r"yes/no|yes or no|no or yes|not that i know|not to my knowledge|i'm not sure|im not sure|"
    r"i am not sure|i don'?t know|dont know|unsure|maybe|depends|it depends|possibly|probably)\b"
)
_YES = re.compile(r"^(yes|yeah|yea|yep|yup|yess+|absolutely|definitely|certainly|of course|affirmative)\b")
_NO = re.compile(r"^(no|nope|nah|not)\b")


def answer_polarity(answer: str) -> Polarity:
    """Whether an answer opens with a clear yes, a clear no, or neither."""
    text = _LEADING.sub("", answer.lower())
    if _UNCLEAR.match(text):
        return "unclear"
    if _YES.match(text):
        return "yes"
    if _NO.match(text):
        return "no"
    return "unclear"


def consensus(polarities: list[Polarity]) -> Polarity | None:
    """The shared label when at least two answers are clear and all clear answers agree.

    Returns None when fewer than two answers are clear, and "unclear" when clear answers disagree.
    """
    clear = [p for p in polarities if p != "unclear"]
    if len(clear) < 2:
        return None
    return clear[0] if len(set(clear)) == 1 else "unclear"

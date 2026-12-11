"""Tokenisation shared by the review search and the dataset statistics."""

from __future__ import annotations

import re

_TOKEN = re.compile(r"[a-z0-9]+(?:'[a-z]+)?")

# A short English stop list. Words that carry meaning in product questions ("not", "no", "will",
# "can", "work", "fit") are kept on purpose.
STOPWORDS = frozenset(
    """
    a an and are as at be been being but by did do does doing for from had has have having he her
    here hers him his how i i'm if in into is it it's its itself just me my of on or our ours she so
    than that that's the their theirs them then there these they this those to too was we were what
    when where which who whom why with would you your yours
    """.split()
)


def tokens(text: str) -> list[str]:
    """Lower-cased word tokens, apostrophe suffixes kept ("don't", "it's")."""
    return _TOKEN.findall(text.lower())


def content_tokens(text: str) -> list[str]:
    """Tokens with stop words removed."""
    return [t for t in tokens(text) if t not in STOPWORDS]

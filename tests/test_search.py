from reviewqa.data import Review
from reviewqa.search import ReviewIndex, ReviewSearch


def review(n: int, title: str, text: str) -> Review:
    return Review(f"A:r{n}", "A", 5, title, text, "2016-01-01", 0, True, "")


REVIEWS = [
    review(0, "Great tuner", "Clips on the headstock and tunes my bass quickly."),
    review(1, "Loud and clear", "The cable is long, about ten feet, and the sound is clear."),
    review(2, "Broke", "The clip broke after a week. The tuner itself was fine."),
    review(3, "Works with ukulele", "I use it on my ukulele and my guitar."),
]


def test_best_match_first():
    hits = ReviewIndex(REVIEWS).search("does it work on a bass?", k=2)
    assert hits[0].review.id == "A:r0"
    assert all(h.score > 0 for h in hits)


def test_only_reviews_sharing_a_term_are_returned():
    hits = ReviewIndex(REVIEWS).search("how long is the cable", k=5)
    assert [h.review.id for h in hits] == ["A:r1"]


def test_rare_terms_outweigh_common_ones():
    # "tuner" is in two reviews, "ukulele" in one: the ukulele review must rank first.
    hits = ReviewIndex(REVIEWS).search("tuner ukulele", k=4)
    assert hits[0].review.id == "A:r3"


def test_title_is_searched():
    hits = ReviewIndex(REVIEWS).search("loud", k=1)
    assert hits[0].review.id == "A:r1"


def test_no_hits_for_stop_words_or_unknown_terms():
    index = ReviewIndex(REVIEWS)
    assert index.search("is it the", k=5) == []
    assert index.search("saxophone", k=5) == []


def test_empty_product():
    assert ReviewIndex([]).search("anything") == []
    assert ReviewSearch({}).search("B000", "tuner") == []


def test_k_limits_results_and_search_is_cached():
    search = ReviewSearch({"A": REVIEWS})
    assert len(search.search("A", "tuner clip ukulele cable", k=2)) == 2
    assert search.index("A") is search.index("A")

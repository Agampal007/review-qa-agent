from collections import Counter

from reviewqa import build


def qa_product(asin, questions):
    return {
        "asin": asin,
        "questions": [
            {
                "questionType": kind,
                "questionText": text,
                "questionTime": "March 1, 2014",
                "answers": [{"answerText": a, "helpful": [0, 0]} for a in answers],
            }
            for kind, text, answers in questions
        ],
    }


QA = [
    qa_product(
        "B1",
        [
            ("yes/no", "Does it fit a Strat?", ["Yes it does", "Yep", "I think so"]),
            ("yes/no", "Is it loud?", ["Yes", "No, it is quiet"]),
            ("yes/no", "Is it heavy?", ["Not really sure", "No"]),
            ("open-ended", "How long is the cable?", ["About 10 feet", "10 ft"]),
        ],
    ),
    qa_product("B2", [("yes/no", "Does it come with a case?", ["No", "Nope", "no case"])]),
]


def test_collect_questions_keeps_unanimous_yes_no_only():
    funnel = build.Funnel()
    questions, asins = build.collect_questions(QA, funnel)
    assert asins == {"B1", "B2"}
    assert [(q["id"], q["label"]) for q in questions] == [("B1:q0", "yes"), ("B2:q0", "no")]
    assert (funnel.questions, funnel.yes_no, funnel.yes_no_two_clear) == (5, 4, 3)
    assert (funnel.yes_no_unanimous, funnel.yes_no_disputed) == (2, 1)
    first = questions[0]
    assert [a["polarity"] for a in first["answers"]] == ["yes", "yes", "unclear"]
    assert first["split"] == build.split_of("B1")


def test_leave_one_out_agreement():
    assert build._leave_one_out(["yes", "yes", "yes", "no"]) == (3, 4)
    # With two clear answers that disagree, each one's "others" is a single opposite answer.
    assert build._leave_one_out(["yes", "no"]) == (0, 2)
    # The lone yes disagrees with the two noes; each no's others are a tie and are skipped.
    assert build._leave_one_out(["yes", "no", "no"]) == (0, 1)
    assert build._leave_one_out(["yes", "yes", "no", "no"]) == (0, 4)


def test_split_is_by_product_and_near_the_target_share():
    assert build.split_of("B000068NZC") == build.split_of("B000068NZC")
    shares = Counter(build.split_of(f"B{i:09d}") for i in range(4000))
    assert 0.37 < shares["dev"] / 4000 < 0.43


def test_clean_title_rejects_markup():
    assert build.clean_title("Fender  Strat &amp; Case") == "Fender Strat & Case"
    assert build.clean_title('<span class="a">x</span>') == ""
    assert build.clean_title("var x = {getTime: 1}") == ""
    assert build.clean_title("") == ""


def test_collect_reviews_dedupes_sorts_and_numbers():
    row = {"asin": "B1", "overall": 5.0, "summary": "Good", "reviewText": "Fits my Strat", "vote": "1,204"}
    rows = [
        {**row, "reviewerID": "U2", "unixReviewTime": 1400000000},
        {**row, "reviewerID": "U1", "unixReviewTime": 1300000000, "style": {"Color:": " Red"}},
        {**row, "reviewerID": "U1", "unixReviewTime": 1300000000, "style": {"Color:": " Red"}},
        {**row, "asin": "B9", "reviewerID": "U3", "unixReviewTime": 1300000000},
        {**row, "reviewerID": "U4", "unixReviewTime": 1300000001, "summary": "", "reviewText": ""},
    ]
    funnel = build.Funnel()
    grouped = build.collect_reviews(rows, {"B1"}, funnel)
    reviews = grouped["B1"]
    assert funnel.reviews_duplicates == 1
    assert [r["id"] for r in reviews] == ["B1:r0", "B1:r1"]
    assert reviews[0]["date"] == "2011-03-13"
    assert reviews[0]["variant"] == "Color: Red"
    assert reviews[0]["votes"] == 1204
    assert set(grouped) == {"B1"}

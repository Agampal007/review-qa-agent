import json
import re
from collections import Counter
from pathlib import Path

from reviewqa import cli
from reviewqa.data import load_questions

ROOT = Path(__file__).resolve().parents[1]
QUESTIONS = ROOT / cli.QUESTIONS


def test_committed_questions_are_well_formed():
    questions = load_questions(QUESTIONS)
    assert len({q.id for q in questions}) == len(questions)
    assert {q.label for q in questions} == {"yes", "no"}
    assert {q.split for q in questions} == {"dev", "test"}
    splits_by_product: dict[str, set] = {}
    for q in questions:
        splits_by_product.setdefault(q.asin, set()).add(q.split)
        clear = [a["polarity"] for a in q.answers if a["polarity"] != "unclear"]
        assert len(clear) >= 2 and set(clear) == {q.label}, q.id
    assert all(len(s) == 1 for s in splits_by_product.values()), "a product is in both splits"


def test_committed_questions_match_the_documented_counts():
    counts = Counter(q.split for q in load_questions(QUESTIONS))
    stats = (ROOT / "results" / "dataset.md").read_text(encoding="utf-8")
    for split in ("dev", "test"):
        documented = re.search(rf"\| {split} \| ([\d,]+) \|", stats).group(1)
        assert counts[split] == int(documented.replace(",", ""))


def test_leaderboard_runs_on_the_committed_set(tmp_path, capsys):
    args = ["--questions", str(QUESTIONS), "--out", str(tmp_path)]
    assert cli.main(["leaderboard", "--split", "dev", *args]) == 0
    markdown = (tmp_path / "leaderboard-dev.md").read_text(encoding="utf-8")
    for name in ("always-yes", "coin-flip", "always-abstain"):
        assert f"`{name}`" in markdown
    assert "rating-vote" not in markdown, "needs the built data, which CI does not have"
    result = json.loads((tmp_path / "always-yes-dev.json").read_text(encoding="utf-8"))
    assert result["summary"]["metrics"]["coverage"] == 1.0
    assert result["summary"]["metrics"]["balanced_accuracy"] == 0.5


def test_eval_writes_one_result(tmp_path, capsys):
    args = ["--questions", str(QUESTIONS), "--out", str(tmp_path)]
    assert cli.main(["eval", "--system", "always-abstain", "--split", "test", *args]) == 0
    result = json.loads((tmp_path / "always-abstain-test.json").read_text(encoding="utf-8"))
    assert result["summary"]["metrics"]["accuracy"] == 0.0
    assert {row["verdict"] for row in result["rows"]} == {"abstain"}

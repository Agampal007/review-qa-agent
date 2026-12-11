"""Turns the raw files into the evaluation set and the review corpus the systems search.

Outputs:

- ``datasets/<category>/questions.jsonl`` (committed): yes/no questions whose community answers agree, with
  a dev/test split by product.
- ``data/processed/products.jsonl.gz`` and ``reviews.jsonl.gz``: metadata and de-duplicated reviews for
  every product that has questions, so later milestones can use the open-ended questions too.
- ``results/dataset.md``: how many questions survive each filter, and how often answerers disagree.
"""

from __future__ import annotations

import hashlib
import html
import re
import statistics
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from . import data
from .labels import answer_polarity, consensus

DEV_SHARE = 40  # percent of products whose questions go to the dev split
MIN_REVIEWS = 5

_TAG = re.compile(r"<[^>]+>")
_SPACE = re.compile(r"\s+")


def split_of(asin: str) -> str:
    """Deterministic dev/test assignment by product, so no product's reviews are seen in both splits."""
    bucket = int(hashlib.sha256(asin.encode()).hexdigest()[:8], 16) % 100
    return "dev" if bucket < DEV_SHARE else "test"


def clean(text: str, limit: int | None = None) -> str:
    text = _SPACE.sub(" ", _TAG.sub(" ", html.unescape(text or ""))).strip()
    return text[:limit] if limit else text


def clean_title(title: str) -> str:
    """Product title, or "" when the metadata holds page markup instead of a title."""
    raw = title or ""
    if "<" in raw or "getTime" in raw or "{" in raw:
        return ""
    text = clean(raw)
    return text if 0 < len(text) <= 300 else ""


def _votes(value) -> int:
    try:
        return int(str(value).replace(",", ""))
    except ValueError:
        return 0


def _variant(style) -> str:
    if not isinstance(style, dict):
        return ""
    return "; ".join(f"{k.strip(': ')}: {str(v).strip()}" for k, v in style.items())


@dataclass
class Funnel:
    products_with_questions: int = 0
    questions: int = 0
    yes_no: int = 0
    yes_no_two_clear: int = 0
    yes_no_unanimous: int = 0
    yes_no_disputed: int = 0
    loo_agree: int = 0
    loo_total: int = 0
    dropped_no_metadata: int = 0
    dropped_few_reviews: int = 0
    golden: int = 0
    by_split: Counter = field(default_factory=Counter)
    by_label: Counter = field(default_factory=Counter)
    reviews_per_golden_product: list[int] = field(default_factory=list)
    products_with_metadata: int = 0
    reviews_kept: int = 0
    reviews_duplicates: int = 0


def _leave_one_out(polarities: list[str]) -> tuple[int, int]:
    """How many clear answers agree with the majority of the other clear answers (ties skipped)."""
    clear = [p for p in polarities if p != "unclear"]
    agree = total = 0
    for i, p in enumerate(clear):
        others = Counter(clear[:i] + clear[i + 1 :])
        if len(others) == 2 and others["yes"] == others["no"]:
            continue
        majority = others.most_common(1)[0][0]
        agree += p == majority
        total += 1
    return agree, total


def collect_questions(qa_rows, funnel: Funnel) -> tuple[list[dict], set[str]]:
    """Yes/no questions with a unanimous answer, plus every ASIN that has any question."""
    candidates, asins = [], set()
    for product in qa_rows:
        asin = product["asin"]
        asins.add(asin)
        funnel.products_with_questions += 1
        for index, q in enumerate(product["questions"]):
            funnel.questions += 1
            if q["questionType"] != "yes/no":
                continue
            funnel.yes_no += 1
            polarities = [answer_polarity(a["answerText"]) for a in q["answers"]]
            label = consensus(polarities)
            if label is None:
                continue
            funnel.yes_no_two_clear += 1
            agree, total = _leave_one_out(polarities)
            funnel.loo_agree += agree
            funnel.loo_total += total
            if label == "unclear":
                funnel.yes_no_disputed += 1
                continue
            funnel.yes_no_unanimous += 1
            candidates.append(
                {
                    "id": f"{asin}:q{index}",
                    "asin": asin,
                    "split": split_of(asin),
                    "question": clean(q["questionText"]),
                    "label": label,
                    "answers": [
                        {"text": clean(a["answerText"]), "polarity": p, "helpful": list(a.get("helpful", []))}
                        for a, p in zip(q["answers"], polarities, strict=True)
                    ],
                    "asked": q.get("questionTime", ""),
                }
            )
    return candidates, asins


def collect_products(meta_rows, asins: set[str]) -> dict[str, dict]:
    products: dict[str, dict] = {}
    for row in meta_rows:
        asin = row.get("asin")
        if asin not in asins or asin in products:
            continue
        title = clean_title(row.get("title", ""))
        if not title:
            continue
        products[asin] = {
            "asin": asin,
            "title": title,
            "brand": clean(row.get("brand", ""), 100),
            "categories": [clean(c, 100) for c in row.get("category", [])][:6],
            "features": [f for f in (clean(x, 300) for x in row.get("feature", [])) if f][:15],
            "description": clean(" ".join(row.get("description", [])), 3000),
        }
    return products


def collect_reviews(review_rows, asins: set[str], funnel: Funnel) -> dict[str, list[dict]]:
    seen: set[tuple] = set()
    grouped: dict[str, list[dict]] = {}
    for row in review_rows:
        asin = row.get("asin")
        if asin not in asins:
            continue
        text = clean(row.get("reviewText", ""))
        title = clean(row.get("summary", ""))
        if not text and not title:
            continue
        key = (asin, row.get("reviewerID"), row.get("unixReviewTime"), text)
        if key in seen:
            funnel.reviews_duplicates += 1
            continue
        seen.add(key)
        grouped.setdefault(asin, []).append(
            {
                "asin": asin,
                "rating": int(float(row.get("overall", 0))),
                "title": title,
                "text": text,
                "time": int(row.get("unixReviewTime", 0)),
                "reviewer": row.get("reviewerID", ""),
                "votes": _votes(row.get("vote", 0)),
                "verified": bool(row.get("verified", False)),
                "variant": _variant(row.get("style")),
            }
        )
    for reviews in grouped.values():
        reviews.sort(key=lambda r: (r["time"], r["reviewer"], r["text"]))
        for n, r in enumerate(reviews):
            r["id"] = f"{r['asin']}:r{n}"
            r["date"] = _date(r.pop("time"))
            r.pop("reviewer")
    return grouped


def _date(unix: int) -> str:
    return datetime.fromtimestamp(unix, tz=timezone.utc).date().isoformat()


def build(out_questions: Path, out_stats: Path, log=print) -> Funnel:
    funnel = Funnel()
    names = {f.name.split("_")[0]: data.raw_path(f.name) for f in data.RAW_FILES}

    log("reading questions")
    candidates, asins = collect_questions(data.read_qa_multi(names["qa"]), funnel)
    log("reading product metadata")
    products = collect_products(data.read_json_lines(names["meta"]), asins)
    funnel.products_with_metadata = len(products)
    log("reading reviews")
    reviews = collect_reviews(data.read_json_lines(names["reviews"]), set(products), funnel)

    product_rows = []
    for asin, product in sorted(products.items()):
        mine = reviews.get(asin, [])
        product["review_count"] = len(mine)
        product["mean_rating"] = round(statistics.fmean(r["rating"] for r in mine), 3) if mine else 0.0
        product_rows.append(product)
    funnel.reviews_kept = sum(len(v) for v in reviews.values())

    golden = []
    for q in candidates:
        product = products.get(q["asin"])
        if product is None:
            funnel.dropped_no_metadata += 1
        elif product["review_count"] < MIN_REVIEWS:
            funnel.dropped_few_reviews += 1
        else:
            golden.append(q)
            funnel.by_split[q["split"]] += 1
            funnel.by_label[(q["split"], q["label"])] += 1
    funnel.golden = len(golden)
    funnel.reviews_per_golden_product = sorted(
        products[a]["review_count"] for a in {q["asin"] for q in golden}
    )

    data.write_json_lines(data.processed_path("products.jsonl.gz"), product_rows)
    data.write_json_lines(
        data.processed_path("reviews.jsonl.gz"), (r for asin in sorted(reviews) for r in reviews[asin])
    )
    data.write_json_lines(out_questions, sorted(golden, key=lambda q: (q["split"], q["id"])))
    out_stats.parent.mkdir(parents=True, exist_ok=True)
    out_stats.write_text(report(funnel), encoding="utf-8", newline="\n")
    return funnel


def _pct(part: int, whole: int) -> str:
    return f"{100 * part / whole:.1f}%" if whole else "n/a"


def report(f: Funnel) -> str:
    counts = f.reviews_per_golden_product
    quantile = (lambda p: counts[min(len(counts) - 1, int(p * len(counts)))]) if counts else (lambda p: 0)
    lines = [
        f"# Dataset: {data.CATEGORY.replace('_', ' ')}",
        "",
        "Built by `reviewqa build` from the raw files listed in `src/reviewqa/data.py`.",
        "",
        "## From questions to the evaluation set",
        "",
        "| Step | Questions |",
        "| --- | ---: |",
        f"| Questions on {f.products_with_questions:,} products | {f.questions:,} |",
        f"| Marked yes/no by the source data | {f.yes_no:,} |",
        f"| ... with at least two answers that open with a clear yes or no | {f.yes_no_two_clear:,} |",
        f"| ... whose clear answers all agree | {f.yes_no_unanimous:,} |",
        f"| ... whose product is in the 2018 {data.CATEGORY.replace('_', ' ')} metadata, with a title "
        f"| {f.yes_no_unanimous - f.dropped_no_metadata:,} |",
        f"| ... and at least {MIN_REVIEWS} reviews: **the evaluation set** | **{f.golden:,}** |",
        "",
        "## How often answerers disagree",
        "",
        f"- Of the {f.yes_no_two_clear:,} yes/no questions with two or more clear answers, "
        f"{f.yes_no_disputed:,} ({_pct(f.yes_no_disputed, f.yes_no_two_clear)}) have answers that "
        "contradict each other. The evaluation set leaves them out.",
        f"- A single clear answer agrees with the majority of the other clear answers to its question "
        f"{_pct(f.loo_agree, f.loo_total)} of the time ({f.loo_agree:,} of {f.loo_total:,}; ties skipped). "
        "That is roughly how well one shopper's answer predicts the crowd's.",
        "",
        "## Splits",
        "",
        "Questions are split by product (40% of products to dev), so a system tuned on dev never sees a "
        "test product.",
        "",
        "| Split | Questions | Yes | No | Yes share |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for split in ("dev", "test"):
        yes, no = f.by_label[(split, "yes")], f.by_label[(split, "no")]
        lines.append(f"| {split} | {f.by_split[split]:,} | {yes:,} | {no:,} | {_pct(yes, yes + no)} |")
    lines += [
        "",
        "## Reviews",
        "",
        f"- {f.products_with_metadata:,} of the {f.products_with_questions:,} products with questions are in "
        "the 2018 files; the rest were most likely re-categorised or re-listed after the questions were "
        "collected, and their questions are dropped.",
        f"- {f.reviews_kept:,} reviews of those products are kept ({f.reviews_duplicates:,} exact duplicates "
        "dropped).",
        f"- Reviews per product in the evaluation set: median {quantile(0.5):,}, "
        f"10th percentile {quantile(0.1):,}, 90th percentile {quantile(0.9):,}.",
        "",
    ]
    return "\n".join(lines)

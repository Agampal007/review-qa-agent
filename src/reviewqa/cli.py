"""Command line: download the data, build the evaluation set, search reviews, evaluate systems."""

from __future__ import annotations

import argparse
import sys
import textwrap
from pathlib import Path

from . import build, data, evaluate, systems
from .search import ReviewSearch

QUESTIONS = Path("datasets") / data.CATEGORY.lower().replace("_", "-") / "questions.jsonl"


def _questions(path: Path, split: str) -> list[data.Question]:
    questions = data.load_questions(path)
    return questions if split == "all" else [q for q in questions if q.split == split]


def cmd_download(args) -> int:
    data.download()
    return 0


def cmd_build(args) -> int:
    funnel = build.build(Path(args.questions), Path(args.stats))
    print(f"{funnel.golden} questions written to {args.questions}; statistics in {args.stats}")
    return 0


def cmd_search(args) -> int:
    products = data.load_products()
    product = products.get(args.asin)
    if product is None:
        print(f"no product {args.asin} in the processed data", file=sys.stderr)
        return 1
    reviews = data.load_reviews(asins={args.asin})
    print(f"{product.title} ({product.review_count} reviews, mean rating {product.mean_rating})\n")
    for hit in ReviewSearch(reviews).search(args.asin, args.query, args.k):
        r = hit.review
        print(f"[{r.id}] score {hit.score:.2f}, {r.rating} stars, {r.date}: {r.title}")
        print(textwrap.indent(textwrap.shorten(r.text, 400), "    "), "\n")
    return 0


def _evaluate(names: list[str], args) -> list[dict]:
    questions = _questions(Path(args.questions), args.split)
    chosen = [systems.make(n) for n in names]
    products = data.load_products() if any(s.needs_products for s in chosen) else None
    results = []
    for system in chosen:
        result = evaluate.run(system, questions, products)
        evaluate.write(result, Path(args.out), args.split)
        results.append(result)
    return results


def cmd_eval(args) -> int:
    print(evaluate.table(_evaluate([args.system], args)), end="")
    return 0


def cmd_leaderboard(args) -> int:
    names = [n for n, cls in systems.BASELINES.items() if args.with_products or not cls.needs_products]
    markdown = evaluate.table(_evaluate(names, args))
    out = Path(args.out) / f"leaderboard-{args.split}.md"
    out.write_text(markdown, encoding="utf-8", newline="\n")
    print(markdown, end="")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="reviewqa", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("download", help="download the raw files into $REVIEWQA_DATA/raw").set_defaults(
        func=cmd_download
    )

    p = sub.add_parser("build", help="build the evaluation set and the review corpus")
    p.add_argument("--questions", default=str(QUESTIONS))
    p.add_argument("--stats", default="results/dataset.md")
    p.set_defaults(func=cmd_build)

    p = sub.add_parser("search", help="search one product's reviews")
    p.add_argument("asin")
    p.add_argument("query")
    p.add_argument("-k", type=int, default=5)
    p.set_defaults(func=cmd_search)

    for name, func, help_text in (
        ("eval", cmd_eval, "evaluate one system"),
        ("leaderboard", cmd_leaderboard, "evaluate every baseline"),
    ):
        p = sub.add_parser(name, help=help_text)
        if name == "eval":
            p.add_argument("--system", required=True, choices=list(systems.BASELINES))
        else:
            p.add_argument(
                "--with-products", action="store_true", help="include baselines that need the built data"
            )
        p.add_argument("--split", default="dev", choices=("dev", "test", "all"))
        p.add_argument("--questions", default=str(QUESTIONS))
        p.add_argument("--out", default="results")
        p.set_defaults(func=func)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())

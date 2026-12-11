"""Runs a system over a split of the evaluation set and writes per-question rows and a summary."""

from __future__ import annotations

import json
from pathlib import Path

from .data import Product, Question
from .metrics import Scored, score
from .systems import System

METRIC_NAMES = {
    "accuracy": "Accuracy",
    "balanced_accuracy": "Balanced accuracy",
    "coverage": "Coverage",
    "selective_accuracy": "Accuracy when answering",
    "yes_rate": "Yes rate",
}


def run(system: System, questions: list[Question], products: dict[str, Product] | None = None) -> dict:
    rows, scored = [], []
    for q in questions:
        answer = system.answer(q, products.get(q.asin) if products else None)
        rows.append(
            {
                "id": q.id,
                "asin": q.asin,
                "label": q.label,
                "verdict": answer.verdict,
                "text": answer.text,
                "evidence": answer.evidence,
            }
        )
        scored.append(Scored(q.id, q.asin, q.label, answer.verdict))
    return {"system": system.name, "summary": score(scored), "rows": rows}


def write(result: dict, out_dir: Path, split: str) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{result['system']}-{split}.json"
    path.write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return path


def table(results: list[dict]) -> str:
    """A markdown table, one row per system: each metric with its 95% interval."""
    header = "| System | " + " | ".join(METRIC_NAMES.values()) + " |"
    lines = [header, "| --- |" + " ---: |" * len(METRIC_NAMES)]
    for r in results:
        s = r["summary"]
        cells = []
        for key in METRIC_NAMES:
            low, high = s["ci95"][key]
            cells.append(f"{s['metrics'][key]:.3f} ({low:.3f}-{high:.3f})")
        lines.append(f"| `{r['system']}` | " + " | ".join(cells) + " |")
    if results:
        s = results[0]["summary"]
        lines += [
            "",
            f"{s['n_questions']} questions on {s['n_products']} products. "
            "95% intervals from 2,000 bootstrap resamples of products.",
        ]
    return "\n".join(lines) + "\n"

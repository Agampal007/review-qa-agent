"""The raw Amazon files, how to download them, and readers for raw and processed records.

Two public datasets from Julian McAuley's lab at UC San Diego:

- Amazon question/answer data (Wan and McAuley, ICDM 2016; McAuley and Yang, WWW 2016): real questions
  shoppers asked on product pages, with the community's answers. The "multiple answers" version keeps
  every answer to a question.
- Amazon review data, 2018 version (Ni, Li and McAuley, EMNLP 2019): reviews and product metadata.

Questions and reviews are joined on the product's ASIN.
"""

from __future__ import annotations

import ast
import gzip
import hashlib
import json
import os
import urllib.request
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path

CATEGORY = "Musical_Instruments"
_BASE = "https://mcauleylab.ucsd.edu/public_datasets/data"


@dataclass(frozen=True)
class RawFile:
    name: str
    url: str
    size: int
    sha256: str


RAW_FILES = (
    RawFile(
        f"qa_multi_{CATEGORY}.json.gz",
        f"{_BASE}/amazon/qa/icdm/QA_{CATEGORY}.json.gz",
        6_491_318,
        "b445466321effc9c1ed5972116d6b24bf6c2a7116b5e18deec3d72dbb37031a6",
    ),
    RawFile(
        f"reviews_{CATEGORY}.json.gz",
        f"{_BASE}/amazon_v2/categoryFiles/{CATEGORY}.json.gz",
        229_754_720,
        "26f1ce2ade2b366115487bb46e24f84a5620283ef748752ebd5cf988300d0842",
    ),
    RawFile(
        f"meta_{CATEGORY}.json.gz",
        f"{_BASE}/amazon_v2/metaFiles2/meta_{CATEGORY}.json.gz",
        173_201_671,
        "8e3f0dbe4c6c1aa5b32d350aa26072232beb6160ff3c5dadb44bca2c473a8b41",
    ),
)


def data_dir() -> Path:
    """Where raw and processed data live: $REVIEWQA_DATA, or ./data."""
    return Path(os.environ.get("REVIEWQA_DATA", "data"))


def raw_path(name: str) -> Path:
    return data_dir() / "raw" / name


def processed_path(name: str) -> Path:
    return data_dir() / "processed" / name


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def download(files: Iterable[RawFile] = RAW_FILES, log=print) -> None:
    """Download each raw file unless a copy with the expected checksum is already there."""
    for spec in files:
        target = raw_path(spec.name)
        if target.exists() and target.stat().st_size == spec.size and sha256_of(target) == spec.sha256:
            log(f"{spec.name}: already present")
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        partial = target.with_suffix(target.suffix + ".part")
        log(f"{spec.name}: downloading {spec.size / 1e6:.0f} MB from {spec.url}")
        with urllib.request.urlopen(spec.url, timeout=60) as response, partial.open("wb") as out:
            while block := response.read(1 << 20):
                out.write(block)
        actual = sha256_of(partial)
        if actual != spec.sha256:
            partial.unlink()
            raise RuntimeError(f"{spec.name}: checksum {actual} does not match the expected {spec.sha256}")
        partial.replace(target)


# --- Raw readers -----------------------------------------------------------------------------------


def read_qa_multi(path: Path) -> Iterator[dict]:
    """Products with their questions and all answers. Each line is a Python literal, not JSON."""
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                yield ast.literal_eval(line)


def read_json_lines(path: Path) -> Iterator[dict]:
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)


def write_json_lines(path: Path, rows: Iterable[dict]) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    opener = gzip.open if path.suffix == ".gz" else open
    count = 0
    with opener(path, "wt", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False, sort_keys=True))
            f.write("\n")
            count += 1
    return count


# --- Processed records -----------------------------------------------------------------------------


@dataclass(frozen=True)
class Review:
    id: str
    asin: str
    rating: int
    title: str
    text: str
    date: str
    votes: int
    verified: bool
    variant: str

    @staticmethod
    def from_row(row: dict) -> Review:
        return Review(**row)


@dataclass(frozen=True)
class Product:
    asin: str
    title: str
    brand: str
    categories: list[str]
    features: list[str]
    description: str
    review_count: int
    mean_rating: float

    @staticmethod
    def from_row(row: dict) -> Product:
        return Product(**row)


@dataclass(frozen=True)
class Question:
    id: str
    asin: str
    split: str
    question: str
    label: str
    answers: list[dict]
    asked: str

    @staticmethod
    def from_row(row: dict) -> Question:
        return Question(**row)


def load_questions(path: Path) -> list[Question]:
    return [Question.from_row(row) for row in read_json_lines(path)]


def load_products(path: Path | None = None) -> dict[str, Product]:
    path = path or processed_path("products.jsonl.gz")
    return {row["asin"]: Product.from_row(row) for row in read_json_lines(path)}


def load_reviews(path: Path | None = None, asins: set[str] | None = None) -> dict[str, list[Review]]:
    """Reviews grouped by product, oldest first."""
    path = path or processed_path("reviews.jsonl.gz")
    grouped: dict[str, list[Review]] = {}
    for row in read_json_lines(path):
        if asins is None or row["asin"] in asins:
            grouped.setdefault(row["asin"], []).append(Review.from_row(row))
    return grouped

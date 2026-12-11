# review-qa-agent

[![CI](https://github.com/Agampal007/review-qa-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/Agampal007/review-qa-agent/actions/workflows/ci.yml)

An agent that answers a shopper's question about a product ("does this violin come with shoulder strap
and chin rest?") by searching the product's customer reviews, running on Claude in Amazon Bedrock and deployed on
AWS. It is scored on real questions that shoppers asked on Amazon, against the answers other shoppers
gave.

**Status: milestone 1 of 5 is done.** The evaluation set, the review corpus, review search and the
baselines are in place. There is no model in the loop yet; that is milestone 2.

## The question set

598 yes/no questions from Amazon's Musical Instruments category, each with at least two community answers
that open with a clear yes or no and all agree, on products with at least 5 reviews in the 2018 review
data. Questions are split by product: 249 for development, 349 held out for the final test.

Building it showed how noisy community answers are (`results/dataset.md`):

- **Shoppers contradict each other on 21.8% of yes/no questions** that have two or more clear answers
  (273 of 1,250). Those are left out, so a label here is what every clear answerer said.
- **One shopper's answer agrees with the rest of the crowd 88.7% of the time** (3,305 of 3,727 answers,
  ties skipped). That is a rough ceiling for any system scored against a single answer, and a reason this
  set requires agreement.
- **Over a third of the agreeing questions could not be used** (374 of 977), because their products are
  not in the 2018 review files (305 of 811 products), most likely re-listed after the questions were
  collected.
- Products in the set have a median of 68 reviews (10th percentile 15, 90th percentile 441).

## Baselines

`reviewqa leaderboard --with-products`. Accuracy counts an abstention as wrong; balanced accuracy is the
mean of the accuracy on yes questions and on no questions, so always saying yes scores 0.5. Intervals are
95% bootstrap intervals over products, because questions about one product share its reviews.

| System (test split, 349 questions) | Accuracy | Balanced accuracy | Coverage |
| --- | ---: | ---: | ---: |
| `always-yes` | 0.699 (0.650-0.749) | 0.500 | 1.000 |
| `rating-vote`: yes if the product averages 4 stars or more | 0.593 (0.541-0.649) | 0.506 (0.455-0.559) | 1.000 |
| `coin-flip` (control) | 0.516 (0.464-0.568) | 0.515 (0.459-0.570) | 1.000 |
| `always-abstain` (control) | 0.000 | 0.000 | 0.000 |

- **Seven in ten answers are yes** (72.3% on dev, 69.9% on test), so plain accuracy flatters any system
  that leans yes. Balanced accuracy is the number to beat.
- **A product's star rating says nothing about the answer.** Saying yes for well-rated products scores
  0.506 balanced accuracy on test and 0.449 on dev, no better than the coin. A model that answers from the
  reviews' overall tone, rather than from what they say about the question, should score the same way.

Full tables for both splits: `results/leaderboard-dev.md`, `results/leaderboard-test.md`.

## Plan

| # | Milestone | Done when |
| --- | --- | --- |
| 1 | **Data and evaluation set** | Questions, reviews, review search, metrics with intervals and baselines, tested in CI. **Done** |
| 2 | **Claude on Bedrock** | Three systems on the dev split: Claude with the product title only (no reviews), Claude with the top reviews pasted in, and an agent that searches the reviews with tools and cites them. Cost and latency per question are measured, and responses are cached so the evaluation replays without calls |
| 3 | **Deployed on AWS** | A CDK stack: the agent on Lambda behind API Gateway, reviews in S3, least-privilege IAM, a budget alarm. A test calls the deployed endpoint |
| 4 | **Evaluation gate** | CI replays the cached responses and fails if scores fall below a stored baseline. The held-out test split is run once, at the end |
| 5 | **Hardening** | Reviews are untrusted text, so planted reviews that try to steer the agent are tested. Open-ended questions are scored, and semantic search is added if keyword search is where answers are missed |

## Run it

```bash
pip install -e ".[dev]"
pytest
reviewqa leaderboard --split dev        # baselines that need only the committed questions

reviewqa download                       # about 410 MB into ./data (or $REVIEWQA_DATA), checksummed
reviewqa build                          # rebuilds the question set, the review corpus and results/dataset.md
reviewqa leaderboard --split test --with-products
reviewqa search B000BCY56M "does this violin come with shoulder strap and chin rest?"
```

`reviewqa build` takes about 40 seconds and reproduces `datasets/musical-instruments/questions.jsonl`
byte for byte.

## Layout

| Path | What it is |
| --- | --- |
| `src/reviewqa/data.py` | Raw file list with checksums, download, readers and record types |
| `src/reviewqa/labels.py` | Reads a yes or a no off the start of an answer |
| `src/reviewqa/build.py` | Builds the question set, the review corpus and the dataset statistics |
| `src/reviewqa/search.py` | BM25 over one product's reviews |
| `src/reviewqa/metrics.py` | Accuracy, balanced accuracy, coverage, with product-level bootstrap intervals |
| `src/reviewqa/systems.py` | The system interface and the baselines |
| `datasets/musical-instruments/` | The committed question set, how it was filtered, and data credits |
| `results/` | Dataset statistics and baseline tables |

## Data

Questions: Amazon question/answer data (Wan and McAuley, ICDM 2016; McAuley and Yang, WWW 2016). Reviews
and metadata: Amazon review data, 2018 (Ni, Li and McAuley, EMNLP 2019). Both are from Julian McAuley's
lab at UC San Diego; see `datasets/musical-instruments/README.md`.

# Dataset: Musical Instruments

Built by `reviewqa build` from the raw files listed in `src/reviewqa/data.py`.

## From questions to the evaluation set

| Step | Questions |
| --- | ---: |
| Questions on 2,976 products | 17,971 |
| Marked yes/no by the source data | 2,688 |
| ... with at least two answers that open with a clear yes or no | 1,250 |
| ... whose clear answers all agree | 977 |
| ... whose product is in the 2018 Musical Instruments metadata, with a title | 603 |
| ... and at least 5 reviews: **the evaluation set** | **598** |

## How often answerers disagree

- Of the 1,250 yes/no questions with two or more clear answers, 273 (21.8%) have answers that contradict each other. The evaluation set leaves them out.
- A single clear answer agrees with the majority of the other clear answers to its question 88.7% of the time (3,305 of 3,727; ties skipped). That is roughly how well one shopper's answer predicts the crowd's.

## Splits

Questions are split by product (40% of products to dev), so a system tuned on dev never sees a test product.

| Split | Questions | Yes | No | Yes share |
| --- | ---: | ---: | ---: | ---: |
| dev | 249 | 180 | 69 | 72.3% |
| test | 349 | 244 | 105 | 69.9% |

## Reviews

- 1,889 of the 2,976 products with questions are in the 2018 files; the rest were most likely re-categorised or re-listed after the questions were collected, and their questions are dropped.
- 283,019 reviews of those products are kept (14,947 exact duplicates dropped).
- Reviews per product in the evaluation set: median 68, 10th percentile 15, 90th percentile 441.

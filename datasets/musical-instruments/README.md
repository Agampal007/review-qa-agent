# Musical Instruments: yes/no questions with agreeing answers

`questions.jsonl` holds 598 real questions that shoppers asked on Amazon product pages in the Musical
Instruments category between 2012 and 2015, each with a yes or no answer that every clear community answer
agrees on. It is built by `reviewqa build`; `results/dataset.md` shows how many questions each filter
removes.

## Fields

| Field | Meaning |
| --- | --- |
| `id` | `<asin>:q<n>`, the n-th question on that product in the source file |
| `asin` | The product, joined to the 2018 review data |
| `split` | `dev` (40% of products) or `test`, assigned by a hash of the ASIN |
| `question` | The shopper's question |
| `label` | `yes` or `no` |
| `answers` | Every community answer, with the polarity read off its first words and its helpful votes |
| `asked` | When the question was asked, as the source wrote it |

## How a question gets in

1. The source data marks it as a yes/no question.
2. At least two of its answers open with a clear yes or no ("Yes, it fits", "Nope"). Hedged answers
   ("Not sure", "Yes and no", "I don't think so") count as unclear; see `src/reviewqa/labels.py`.
3. All of its clear answers agree. About a fifth of the candidates fail this, because shoppers contradict
   each other.
4. The product is in the 2018 review data with a title and at least 5 reviews.

The label is the community's answer, not a verified fact. A model that reads the reviews and disagrees can
still be right. Step 3 removes the questions where shoppers themselves could not agree, which also makes
the set easier than the full stream of questions a shopping assistant would get.

## Source and credit

The questions come from the Amazon question/answer data and the reviews and product metadata from the
Amazon review data (2018), both published by Julian McAuley's lab at UC San Diego
(<https://mcauleylab.ucsd.edu/public_datasets/data/amazon/qa/>,
<https://mcauleylab.ucsd.edu/public_datasets/data/amazon_v2/>). The source pages state no licence and ask
that users cite:

- Mengting Wan and Julian McAuley. Modeling ambiguity, subjectivity, and diverging viewpoints in opinion
  question answering systems. ICDM 2016.
- Julian McAuley and Alex Yang. Addressing complex and subjective product-related queries with customer
  reviews. WWW 2016.
- Jianmo Ni, Jiacheng Li and Julian McAuley. Justifying recommendations using distantly-labeled reviews and
  fine-grained aspects. EMNLP 2019.

Only the questions and answers are committed here. Reviews and metadata are downloaded by
`reviewqa download` and checked against the SHA-256 digests in `src/reviewqa/data.py`.

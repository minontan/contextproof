# ContextProof

A long-context honesty harness: does a model's answer actually **depend** on the
whole context, or did it pattern-match a nearby chunk?

Every probe is asked twice over the same large corpus:

1. once with the documents as they are,
2. once with **exactly one distant fact swapped**.

An answer counts only if it is a **short value**, correct the first time, and
**moved to the new value** the second time. A recap of the documents, or a hedge
listing both values, is rejected by design - the swapped context contains the new
fact, so a naive "new value present" test would score an echo as success.

## How SubQ Savant is used

Savant does the long-context work. Each probe is a single request carrying the
entire corpus in the prompt (no chunking, no retrieval, no embeddings), and the
swap is a second request over the same corpus with one fact changed. The harness
never splits the context: the point is to see whether one distant sentence
changes the answer.

## Demo runs (real; reports in `reports/`)

    model: subq-savant-latest      seed: 20261215

    run_40docs.md       40 RFCs  ~764k tokens   3 probes  3/3 dependent
    run_multisample.md  12 RFCs  ~144k tokens   6 probes  6/6 dependent
    run_reverse.md      12 RFCs  ~144k tokens   2 probes  2/2 dependent  (ordering control)

Base accuracy was 100% in every run, and every swapped answer landed in the
`new_only` class (no "both", no "neither"). The ordering control regenerates the
same two probes with the planted documents REVERSED, so the deciding document is
no longer last; both still moved with the swap.

Six probes is a demonstration, not a benchmark. The harness is built to be run
at `--n 20` and beyond.

## Run it

```bash
python -m contextproof.cli run --kinds distant_pair,contradiction,order_trap \
    --n 2 --docs 12 --seed 20261215 --out reports/run.md
python -m contextproof.cli run --kinds distant_pair --n 2 --docs 12 --reverse
```

`SUBQ_API_KEY` is read from the environment (or a `.env` file at the repo root);
it is never
printed or logged. `--mock` runs the whole pipeline with no key and no model
(plumbing only: the mock is handed the answers, so its scorecard proves nothing).

Corpora are fetched at runtime and cached under `data/` (git-ignored) - no corpus
text is redistributed here.

## What it does NOT prove

- A high dependency rate shows the answer moved with one distant fact; it does
  not show the model read *everything*.
- A low rate is not proof of retrieval: the model may simply have failed.
- Small samples (2-6 probes): a 100% rate is indicative, not an estimate.
- Recency: the deciding document normally sits last. The ordering control
  weakens that confound but does not eliminate it.
- Token counts are 4-chars-per-token estimates, not the provider's count.

## Tests

```bash
python -m pytest tests -q     # 18 passed
```

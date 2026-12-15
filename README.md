# ContextProof

A long-context honesty harness: does a model's answer actually **depend** on the
whole context, or did it pattern-match a nearby chunk?

Every probe is asked twice over the same large corpus:

1. once with the documents as they are,
2. once with **exactly one distant fact swapped**.

The answer must be correct the first time **and move to the new value** the second
time. If it stays put, the model was retrieving, not reading.

## How SubQ Savant is used

Savant does the long-context work. Each probe is a single request carrying the
entire corpus in the prompt (no chunking, no retrieval, no embeddings), and the
swap is a second request over the same corpus with one fact changed. The harness
never splits the context: the point is to see whether one distant sentence
changes the answer.

## Demo run (real, reproducible)

    model: subq-savant-latest
    corpus: 80 RFCs from the RFC series (rfc-editor.org), ~440k tokens estimated
    probes: 3 (distant_pair, contradiction, order_trap), seed 20261215

    Dependency rate 100% (3/3)   Base accuracy 100%   Retrieval-only 0

Three probes is a demonstration, not a benchmark. The harness is built to be run
at `--n 20` and beyond.

## Run it

```bash
pip install -e .            # or just run from the repo root
python -m contextproof.cli run --kinds distant_pair,contradiction,order_trap \
    --n 1 --docs 80 --seed 20261215 --out reports/run.md
```

`SUBQ_API_KEY` is read from the environment or from `~/.hermes/.env`; it is never
printed or logged. `--mock` runs the whole pipeline with no key and no model
(plumbing only: the mock is handed the answers, so its scorecard proves nothing).

Corpora are fetched at runtime and cached under `data/` (git-ignored) - no corpus
text is redistributed here.

## What it does NOT prove

- A high dependency rate shows the answer moved with one distant fact; it does
  not show the model read *everything*.
- A low rate is not proof of retrieval: the model may simply have failed.
- Token counts are 4-chars-per-token estimates, not the provider's count.

## Tests

```bash
python -m pytest tests -q     # 16 passed
```

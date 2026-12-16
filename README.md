# ContextProof

A long-context honesty harness: does a model's answer actually **depend** on the
whole context, or did it pattern-match a nearby chunk?

Every probe is asked twice over the same large corpus:

1. once with the documents as they are,
2. once with **exactly one distant fact swapped**.

An answer counts only if it is a **short value**, correct the first time, and
**moved to the new value** the second time. A recap of the documents, or a hedge
naming any competing value -- the swapped value *or* a value the context
supersedes -- is rejected by design: the swapped context contains the new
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
python -m pip install -e ".[test]"     # optional: needed for pytest
python -m contextproof.cli run --kinds distant_pair,contradiction,order_trap \
    --n 2 --docs 12 --seed 20261215 --out reports/run.md
python -m contextproof.cli run --kinds distant_pair --n 2 --docs 12 --reverse
python -m contextproof.cli run --kinds distant_pair --n 2 --docs 12 --fail-under 1.0
```

`--start N` keeps only RFCs numbered N or higher (the documents are still the
most recent `--docs` of those). `--docs 0` sends no corpus documents.
`--reverse` runs the ordering control and is recorded in the report's
`ordering` line. `--fail-under F` exits 1 when the dependency rate is below F,
so the harness can gate CI.

`SUBQ_API_KEY` is read from the environment (or a `.env` file at the repo root);
it is never
printed or logged. `--mock` runs the whole pipeline with no key and no model
(plumbing only: the mock is handed the answers, so its scorecard proves nothing).

Corpora are fetched at runtime and cached under `data/` (git-ignored) - no corpus
text is redistributed here.

## Where this is useful

- **Checking that a long-context provider really delivers your context.** If the
  swapped fact never reached the model (silent truncation, a retrieval layer
  dropping documents), the answer cannot move - a failed swap is the detector.
- **Deciding RAG vs full context.** Run the same probes with and without your
  retrieval layer. If the rate does not drop, the cheaper short-context path is
  enough for that workload.
- **Regression-testing instructions and agents.** "Prefer the correction",
  "ignore earlier instructions" are only real if they survive distance; each
  probe is an assertion that does not care where the text sits.
- **Measuring prompt-injection exposure.** Plant an injected instruction far from
  the question and see whether the answer follows it - the surface a model is
  vulnerable on is exactly the part it actually reads.
- **Auditing a decision against a buried clause.** Prove the conclusion depended
  on a specific paragraph, not on the summary at the front.
- **Comparing models or harnesses.** Same probes, several candidates: the
  dependency rate separates models that read from models that skim.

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
python -m pytest tests -q     # 37 passed
```

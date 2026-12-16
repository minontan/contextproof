"""Command line entry point.

    python -m contextproof.cli run --kinds distant_pair,contradiction --n 1 --docs 4

`--mock` runs the whole pipeline with no API key (plumbing smoke test only: the
mock is given the probe answers, so its scorecard proves nothing about a model).
"""
from __future__ import annotations

import argparse
import hashlib
import re
import sys

from .client import MockClient, SubqClient
from .corpus import estimate_tokens, fetch_index, fetch_rfc
from .probes import generate
from .runner import run_all
from .score import render_report, summarise

ENTRY = re.compile(r"^(\d+)\s")


def entry_numbers(index_text):
    """RFC numbers in index order, skipping 'Not Issued' slots.

    The index mixes 1-5 digit numbers and wraps entries over several lines, so
    this matches an entry START (digits at column 0) and reads the whole entry
    before deciding whether it was issued.
    """
    numbers = []
    pending = None
    body = []
    for line in index_text.splitlines():
        match = ENTRY.match(line)
        if match:
            if pending is not None and not any("Not Issued" in b for b in body):
                numbers.append(pending)
            pending = int(match.group(1))
            body = [line]
        elif pending is not None:
            body.append(line)
    if pending is not None and not any("Not Issued" in b for b in body):
        numbers.append(pending)
    return numbers


def build_parser():
    parser = argparse.ArgumentParser(prog="contextproof")
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="generate probes over an RFC slice and score a model")
    run.add_argument("--kinds", default="distant_pair,contradiction,order_trap")
    run.add_argument("--n", type=int, default=1, help="probes per kind")
    run.add_argument("--docs", type=int, default=4, help="RFC documents used as filler")
    run.add_argument("--start", type=int, default=None,
                     help="only RFCs with this number or higher (default: the most recent --docs RFCs)")
    run.add_argument("--seed", type=int, default=20261215)
    run.add_argument("--model", default="subq-savant-latest")
    run.add_argument("--max-tokens", type=int, default=None)
    run.add_argument("--mock", action="store_true")
    run.add_argument("--reverse", action="store_true", help="ordering control: swap the planted documents")
    run.add_argument("--fail-under", type=float, default=None,
                     help="exit 1 when the dependency rate is below this fraction (0-1)")
    run.add_argument("--refresh", action="store_true",
                     help="re-download the cached corpus files (backfills the sha256 sidecars)")
    run.add_argument("--out", default=None, help="write the markdown report here")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    index_text = fetch_index(refresh=args.refresh)

    numbers = entry_numbers(index_text)
    if args.start is not None:
        numbers = [n for n in numbers if n >= args.start]
    # numbers[-0:] would be the WHOLE list, so an explicit 0 means "no filler".
    numbers = numbers[-args.docs:] if args.docs > 0 else []

    documents = [(("RFC%d" % n), fetch_rfc(n, refresh=args.refresh)) for n in numbers]
    filler = [text for _, text in documents]
    tokens = sum(estimate_tokens(t) for t in filler)

    probes = []
    for kind in [k.strip() for k in args.kinds.split(",") if k.strip()]:
        try:
            probes.extend(generate(kind, args.n, args.seed, filler=filler, reverse=args.reverse))
        except ValueError as error:
            print("error: %s" % error, file=sys.stderr)
            return 2

    if args.mock:
        client = MockClient()
        # give the mock the ground truth so the pipeline runs end to end
        rules = []
        for probe in probes:
            rules.append((probe.expected_after_mutation, probe.expected_after_mutation))
            rules.append((probe.expected, probe.expected))
        client.rules = rules
        model_name = "mock (not a model)"
    else:
        client = SubqClient(model=args.model)
        if not client.available:
            print("SUBQ_API_KEY not found; use --mock for a plumbing run", file=sys.stderr)
            return 2
        model_name = args.model

    def progress(i, total, probe):
        print("[%d/%d] %s (%s)" % (i, total, probe.id, probe.kind), file=sys.stderr)

    results = run_all(client, probes, max_tokens=args.max_tokens, progress=progress)

    meta = {
        "model": model_name,
        "corpus": "RFC series (rfc-editor.org)",
        "documents": "%d RFCs: %s" % (len(numbers), ", ".join("RFC%d" % n for n in numbers)),
        "estimated_tokens": "~%d (4 chars/token estimate, %d docs)" % (tokens, len(numbers)),
        "seed": args.seed,
        "kinds": args.kinds,
        "documents_sha256": ", ".join(
            "%s=%s" % (doc_id, hashlib.sha256(text.encode("utf-8")).hexdigest())
            for doc_id, text in documents),
    }
    if args.reverse:
        meta["ordering"] = "reverse (planted documents reversed)"
    report = render_report(results, meta)
    print(report)
    if args.out:
        import os

        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(report)
        print("\nreport written to %s" % args.out, file=sys.stderr)
    if args.fail_under is not None:
        rate = summarise(results)["dependency_rate"]
        if rate < args.fail_under:
            print("\ndependency rate %.2f is below --fail-under %.2f" % (rate, args.fail_under),
                  file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

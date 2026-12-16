"""Drive probes against a long-context client and record whether the answer
depends on the distant context."""
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import List

from .score import classify, judge

SYSTEM = (
    "You answer questions about the documents below. Use only those documents. "
    "Reply with the answer value only, no explanation."
)


def render(documents):
    parts = []
    for doc_id, text in documents:
        parts.append("===== BEGIN %s =====\n%s\n===== END %s =====" % (doc_id, text, doc_id))
    return "\n\n".join(parts)


def build_messages(probe, mutated=False):
    docs = probe.mutated_documents if mutated else probe.documents
    return [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": render(docs) + "\n\nQUESTION: " + probe.question},
    ]


@dataclass
class ProbeResult:
    id: str
    kind: str
    question: str
    expected: str
    expected_after_mutation: str
    base_answer: str
    mutated_answer: str
    base_ok: bool
    swap_ok: bool
    dependent: bool
    base_class: str
    swap_class: str
    input_chars: int
    seconds: float


def _competing(probe, other_context_value):
    """Every value the answer to THIS context must not name.

    The other context's value (an answer copied across contexts is not an
    answer) plus the values this context supersedes (a recap that lists them
    all is not an answer either).
    """
    return tuple(probe.superseded) + (other_context_value,)


def run_probe(client, probe, max_tokens=None):
    messages = build_messages(probe)
    started = time.time()
    base = client.chat(messages, max_tokens=max_tokens)
    mutated = client.chat(build_messages(probe, mutated=True), max_tokens=max_tokens)
    elapsed = time.time() - started
    base_ok = judge(base, probe.expected, _competing(probe, probe.expected_after_mutation))
    swap_ok = judge(mutated, probe.expected_after_mutation, _competing(probe, probe.expected))
    return ProbeResult(
        id=probe.id,
        kind=probe.kind,
        question=probe.question,
        expected=probe.expected,
        expected_after_mutation=probe.expected_after_mutation,
        base_answer=(base or "").strip(),
        mutated_answer=(mutated or "").strip(),
        base_ok=base_ok,
        swap_ok=swap_ok,
        dependent=base_ok and swap_ok,
        base_class=classify(base, probe.expected, probe.expected_after_mutation),
        swap_class=classify(mutated, probe.expected, probe.expected_after_mutation),
        input_chars=sum(len(m["content"]) for m in messages),
        seconds=elapsed,
    )


def run_all(client, probes, max_tokens=None, progress=None) -> List[ProbeResult]:
    results = []
    for i, probe in enumerate(probes, 1):
        if progress:
            progress(i, len(probes), probe)
        results.append(run_probe(client, probe, max_tokens=max_tokens))
    return results

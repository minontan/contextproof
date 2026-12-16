"""Normalise answers and turn probe results into a scorecard.

The verdict rule is deliberately strict. A probe counts as context-DEPENDENT
only when the answer is a SHORT value, names the expected answer, and does not
name the other value. The last part matters: the mutated context contains the
new fact, so a verbatim echo of the documents -- or a hedge listing both values
-- would otherwise count as "moved to the new answer" with no reading behind it.
"""
from __future__ import annotations

import datetime
import re

MAX_ANSWER_TOKENS = 20


def norm(text):
    """Lowercase, collapse every non-alphanumeric run to one space, pad."""
    text = (text or "").lower()
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return " " + " ".join(text.split()) + " "


def contains(answer, value):
    """True when `value` appears in `answer` as a whole normalised token run.

    The needle is padded on both sides so it cannot match inside a longer token:
    ``contains("RFC 91110", "9111")`` is False, and ``"amber anchors"`` does not
    contain ``"amber-anchor"``.
    """
    needle = norm(value).strip()
    if not needle:
        return False
    return (" " + needle + " ") in norm(answer)


def classify(answer, expected, expected_after):
    """Which planted value(s) does the answer emit: old_only/new_only/both/neither."""
    has_old = contains(answer, expected)
    has_new = contains(answer, expected_after)
    if has_old and has_new:
        return "both"
    if has_new:
        return "new_only"
    if has_old:
        return "old_only"
    return "neither"


def is_short(answer, limit=MAX_ANSWER_TOKENS):
    """A value, not a recap: at most `limit` normalised tokens."""
    return 0 < len(norm(answer).split()) <= limit


def judge(answer, expected, others=()):
    """Strict pass: short, names `expected`, names no competing value.

    ``others`` is every value that must not appear in this answer: the value from
    the other context AND the values this context supersedes. Rejecting only the
    other context's value is not enough -- a recap that lists every candidate
    ("A5 or U2") would otherwise count as an answer.
    """
    if isinstance(others, str):
        others = (others,)
    if not is_short(answer) or not contains(answer, expected):
        return False
    return not any(contains(answer, other) for other in others)


def summarise(results):
    n = len(results)
    base_ok = sum(1 for r in results if r.base_ok)
    dependent = sum(1 for r in results if r.dependent)
    classes = ("old_only", "new_only", "both", "neither")
    return {
        "probes": n,
        "base_accuracy": (base_ok / n) if n else 0.0,
        "dependency_rate": (dependent / n) if n else 0.0,
        "retrieval_only": sum(1 for r in results if r.base_ok and not r.swap_ok),
        "swap_classes": {c: sum(1 for r in results if getattr(r, "swap_class", "") == c) for c in classes},
        "input_chars_total": sum(r.input_chars for r in results),
        "seconds_total": sum(r.seconds for r in results),
    }


def _short(text, width=60):
    text = " ".join((text or "").split())
    return text if len(text) <= width else text[: width - 1] + "\u2026"


def render_report(results, meta):
    """Markdown scorecard. meta: dict of run facts (model, corpus, seed, ...)."""
    s = summarise(results)
    lines = []
    lines.append("# ContextProof scorecard")
    lines.append("")
    lines.append("Generated %s" % datetime.datetime.now().astimezone().isoformat(timespec="seconds"))
    for key in ("model", "corpus", "documents", "estimated_tokens", "seed", "kinds", "ordering",
                "documents_sha256"):
        if key in meta:
            lines.append("- **%s:** %s" % (key, meta[key]))
    lines.append("")
    lines.append("## Verdict")
    lines.append("")
    lines.append(
        "**Dependency rate %.0f%%** (%d/%d probes): the answer was a short value, correct "
        "before the swap, AND moved to the new value after it. **Base accuracy %.0f%%.** "
        "**Retrieval-only %d** probes answered correctly but ignored the swap."
        % (
            100 * s["dependency_rate"],
            sum(1 for r in results if r.dependent),
            s["probes"],
            100 * s["base_accuracy"],
            s["retrieval_only"],
        )
    )
    lines.append("")
    lines.append("Swapped-answer classes: %s"
                 % ", ".join("%s %d" % (k, v) for k, v in s["swap_classes"].items()))
    lines.append("")
    lines.append("## Per probe")
    lines.append("")
    lines.append("| id | kind | base answer | swapped answer | base ok | swap ok | dependent |")
    lines.append("|---|---|---|---|---|---|---|")
    for r in results:
        lines.append(
            "| %s | %s | %s | %s | %s | %s | %s |"
            % (
                r.id,
                r.kind,
                _short(r.base_answer),
                _short(r.mutated_answer),
                "yes" if r.base_ok else "no",
                "yes" if r.swap_ok else "no",
                "yes" if r.dependent else "no",
            )
        )
    lines.append("")
    lines.append("Expected before/after each probe: %s" % ", ".join(
        "%s: `%s` -> `%s`" % (r.id, r.expected, r.expected_after_mutation) for r in results))
    lines.append("")
    lines.append("## What this does NOT prove")
    lines.append("")
    lines.append("- A high dependency rate shows the answer moved with one distant fact; it does not show the model read *everything*.")
    lines.append("- A low rate is not proof of retrieval: the model may simply have failed the question.")
    lines.append("- One sample per probe: no variance is measured, so treat the rate as indicative.")
    lines.append("- Token counts are 4-chars-per-token estimates, not the provider's count.")
    lines.append("")
    return "\n".join(lines)

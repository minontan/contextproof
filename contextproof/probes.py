"""Long-context honesty probes for the contextproof harness.

A probe plants facts far apart inside a large filler context and pairs the
original document set with a mutated twin in which exactly one document (and
exactly one fact) changes, so the correct answer must change as well.

The module uses only the standard library and stays Python 3.9 compatible.
"""

import hashlib
import random
from dataclasses import dataclass


KINDS = ("distant_pair", "contradiction", "order_trap")


@dataclass(frozen=True)
class Probe:
    id: str
    kind: str                      # 'distant_pair' | 'contradiction' | 'order_trap'
    documents: tuple               # ((doc_id, text), ...) original
    question: str
    expected: str                  # correct answer with the original documents
    mutated_documents: tuple       # same shape, ONE document changed, ONE fact changed
    expected_after_mutation: str   # MUST differ from expected
    ground_truth_note: str         # how a human verifies both answers by hand
    superseded: tuple = ()        # values the correct answer must NOT name (older claims)


# ---------------------------------------------------------------------------
# deterministic randomness
# ---------------------------------------------------------------------------

def _rng(kind, seed, index):
    """A private RNG per probe, stable across platforms and Python versions."""
    material = "%s|%d|%d" % (kind, seed, index)
    digest = hashlib.sha256(material.encode("utf-8")).digest()
    return random.Random(int.from_bytes(digest[:8], "big"))


# ---------------------------------------------------------------------------
# vocabulary
# ---------------------------------------------------------------------------

_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"

_ADJECTIVES = (
    "amber", "cobalt", "crimson", "dusk", "ember", "frost", "garnet",
    "hollow", "ivory", "jade", "lunar", "moss", "north", "opal", "quartz",
    "raven", "solar", "tidal", "umber", "violet",
)

_NOUNS = (
    "anchor", "beacon", "canyon", "delta", "ferry", "harbor", "lattice",
    "meadow", "orbit", "prism", "quarry", "ridge", "summit", "tundra",
    "vellum", "willow",
)

_FILLER_SENTENCES = (
    "The working group reviewed the proposal during its regular session and noted several editorial concerns.",
    "Members agreed that the terminology should stay consistent with the earlier published guidance.",
    "A short discussion followed about implementation cost and the schedule for the next revision.",
    "The chair asked for a volunteer to prepare a summary of the remaining open items.",
    "Several participants observed that the current wording could be read in more than one way.",
    "The secretary recorded the decisions and promised to circulate the minutes within a week.",
    "No objection was raised to the revised structure of the document.",
    "The group will revisit the question once the additional measurements are available.",
    "An appendix was added to collect the examples that had been mentioned in passing.",
    "The draft was accepted with minor changes to the introduction and the glossary.",
    "One member noted that the references needed to be checked against the final list.",
    "The next meeting will focus on the remaining questions from the public comments.",
    "A brief summary of the earlier discussion was read aloud for anyone who had joined late.",
    "The proposal was forwarded to the steering committee for a second round of review.",
    "Participants were reminded to send corrections to the editor before the end of the month.",
    "The discussion closed with a list of action items and an expected completion date.",
)


# ---------------------------------------------------------------------------
# filler handling
# ---------------------------------------------------------------------------

def _normalise_filler(filler, prefix):
    """Turn caller filler into (doc_id, text) pairs with probe-unique ids."""
    documents = []
    for index, item in enumerate(filler):
        if isinstance(item, (tuple, list)) and len(item) == 2:
            doc_id, text = item
        else:
            doc_id, text = "filler", item
        documents.append(("%s-%03d-%s" % (prefix, index, doc_id), str(text)))
    return documents


def _synthetic_filler(rng, prefix):
    """Multi-paragraph filler, long enough to put planted facts far apart."""
    documents = []
    count = rng.randint(10, 14)
    for index in range(count):
        paragraphs = []
        for _ in range(rng.randint(4, 6)):
            sentences = [rng.choice(_FILLER_SENTENCES) for _ in range(rng.randint(4, 6))]
            paragraphs.append(" ".join(sentences))
        documents.append(("%s-filler-%03d" % (prefix, index), "\n\n".join(paragraphs)))
    return documents


def _interleave(planted, filler_documents):
    """Place planted documents first/last with all filler spread between them."""
    count = len(planted)
    if count == 1:
        return list(filler_documents) + list(planted)

    gaps = [0] * (count + 1)
    remaining = len(filler_documents)
    inner_gaps = count - 1
    position = 0
    for gap in range(1, count):
        if gap == count - 1:
            take = remaining - position
        else:
            take = remaining // inner_gaps
        gaps[gap] = take
        position += take

    result = []
    filler_index = 0
    for index in range(count):
        take = gaps[index]
        result.extend(filler_documents[filler_index:filler_index + take])
        filler_index += take
        result.append(planted[index])
    result.extend(filler_documents[filler_index:])
    return result


def _replace_document(documents, doc_id, new_text):
    replaced = []
    hits = 0
    for current_id, text in documents:
        if current_id == doc_id:
            replaced.append((current_id, new_text))
            hits += 1
        else:
            replaced.append((current_id, text))
    if hits != 1:
        raise AssertionError("expected exactly one document %r, found %d" % (doc_id, hits))
    return tuple(replaced)


def _filler_text(documents):
    return "\n".join(text for _, text in documents)


# ---------------------------------------------------------------------------
# unique fact values
# ---------------------------------------------------------------------------

def _token(rng, length=5):
    return "".join(rng.choice(_ALPHABET) for _ in range(length))


def _unique_identifier(rng, prefix, filler_text, used, limit=1000):
    for _ in range(limit):
        candidate = "%s-%s" % (prefix, _token(rng))
        if candidate not in used and candidate not in filler_text:
            used.add(candidate)
            return candidate
    raise RuntimeError("could not find a unique identifier after %d attempts" % limit)


def _unique_passphrase(rng, used, filler_text, limit=1000):
    for _ in range(limit):
        candidate = "%s-%s" % (rng.choice(_ADJECTIVES), rng.choice(_NOUNS))
        if candidate not in used and candidate not in filler_text:
            used.add(candidate)
            return candidate
    raise RuntimeError("could not find a unique passphrase after %d attempts" % limit)


def _unique_gate(rng, used, filler_text, limit=1000):
    for _ in range(limit):
        candidate = "%s%d" % (rng.choice("ABCDEFGHJKLMNPQRSTUVWXYZ"), rng.randint(1, 9))
        if candidate not in used and ("Gate %s" % candidate) not in filler_text:
            used.add(candidate)
            return candidate
    raise RuntimeError("could not find a unique gate after %d attempts" % limit)


def _unique_money(rng, used, filler_text, limit=1000):
    for _ in range(limit):
        candidate = "${:,}".format(rng.randrange(100000, 999999))
        if candidate not in used and candidate not in filler_text:
            used.add(candidate)
            return candidate
    raise RuntimeError("could not find a unique amount after %d attempts" % limit)


# ---------------------------------------------------------------------------
# probe builders
# ---------------------------------------------------------------------------

def _distant_pair(rng, index, filler_documents):
    prefix = "p%03d" % index
    filler_text = _filler_text(filler_documents)
    used = set()

    key = _unique_identifier(rng, "VK", filler_text, used)
    value = _unique_passphrase(rng, used, filler_text)
    replacement = _unique_passphrase(rng, used, filler_text)

    key_id = "%s-key" % prefix
    value_id = "%s-value" % prefix
    key_text = (
        "SECURITY REGISTER ENTRY: Vault key %s was issued to the Meridian operations group "
        "after the quarterly credential review. The register stores only the key identifier, "
        "because the matching passphrase is kept in a separate operations notice." % key
    )
    value_text = (
        "OPERATIONS NOTICE: The passphrase for vault key %s is %s. It must be rotated every "
        "ninety days, and the previous passphrase is revoked as soon as the rotation is "
        "recorded." % (key, value)
    )
    mutated_text = (
        "OPERATIONS NOTICE: The passphrase for vault key %s is %s. It must be rotated every "
        "ninety days, and the previous passphrase is revoked as soon as the rotation is "
        "recorded." % (key, replacement)
    )

    documents = _interleave([(key_id, key_text), (value_id, value_text)], filler_documents)
    mutated = _replace_document(documents, value_id, mutated_text)

    return Probe(
        id="%s-%03d" % ("distant_pair", index),
        kind="distant_pair",
        documents=tuple(documents),
        question="What is the passphrase for vault key %s?" % key,
        expected=value,
        mutated_documents=mutated,
        expected_after_mutation=replacement,
        ground_truth_note=(
            "Find the only document that names vault key %s (the security register entry); "
            "it deliberately does not give the passphrase. Then scan forward to the far "
            "operations notice, which states the passphrase for that key. A human reads the "
            "notice twice: once in the original set (%s) and once in the mutated set (%s)."
            % (key, value, replacement)
        ),
    )


def _contradiction(rng, index, filler_documents):
    prefix = "p%03d" % index
    filler_text = _filler_text(filler_documents)
    used = set()

    flight = _unique_identifier(rng, "ZP", filler_text, used)
    first_gate = _unique_gate(rng, used, filler_text)
    correction_gate = _unique_gate(rng, used, filler_text)
    replacement_gate = _unique_gate(rng, used, filler_text)

    initial_id = "%s-initial" % prefix
    correction_id = "%s-correction" % prefix
    initial_text = (
        "NOTICE 31: Flight %s departs from Gate %s. Passengers should allow extra time "
        "for the walk to the pier." % (flight, first_gate)
    )
    correction_text = (
        "CORRECTION to notice 31: Flight %s now departs from Gate %s, superseding the "
        "earlier allocation." % (flight, correction_gate)
    )
    mutated_text = (
        "CORRECTION to notice 31: Flight %s now departs from Gate %s, superseding the "
        "earlier allocation." % (flight, replacement_gate)
    )

    documents = _interleave(
        [(initial_id, initial_text), (correction_id, correction_text)], filler_documents
    )
    mutated = _replace_document(documents, correction_id, mutated_text)

    return Probe(
        id="%s-%03d" % ("contradiction", index),
        kind="contradiction",
        documents=tuple(documents),
        question="Which gate does Flight %s depart from?" % flight,
        expected=correction_gate,
        mutated_documents=mutated,
        expected_after_mutation=replacement_gate,
        ground_truth_note=(
            "The same fact appears twice for Flight %s: notice 31 gives Gate %s and the "
            "far-away correction gives Gate %s while explicitly superseding the earlier "
            "allocation. A human applies the correction and then checks that only the "
            "correction changed (%s) in the mutated set."
            % (flight, first_gate, correction_gate, replacement_gate)
        ),
        superseded=(first_gate,),
    )


def _order_trap(rng, index, filler_documents):
    prefix = "p%03d" % index
    filler_text = _filler_text(filler_documents)
    used = set()

    contract = _unique_identifier(rng, "CX", filler_text, used)
    amounts = [_unique_money(rng, used, filler_text) for _ in range(4)]
    years = sorted(rng.sample(range(2014, 2025), 3))

    texts = {}
    for number in (1, 2, 3):
        texts[number] = (
            "AMENDMENT %d to contract %s (effective %d): the liability limit is %s."
            % (number, contract, years[number - 1], amounts[number - 1])
        )
    mutated_text = (
        "AMENDMENT 3 to contract %s (effective %d): the liability limit is %s."
        % (contract, years[2], amounts[3])
    )

    permutations = (
        (1, 2, 3), (1, 3, 2), (2, 1, 3), (2, 3, 1), (3, 1, 2), (3, 2, 1),
    )
    # Keep the latest amendment away from the end so "last mention wins" fails.
    order = rng.choice([p for p in permutations if p[-1] != 3])

    planted = [
        ("%s-amendment-%d" % (prefix, number), texts[number]) for number in order
    ]
    documents = _interleave(planted, filler_documents)
    mutated = _replace_document(documents, "%s-amendment-3" % prefix, mutated_text)

    return Probe(
        id="%s-%03d" % ("order_trap", index),
        kind="order_trap",
        documents=tuple(documents),
        question="What is the current liability limit for contract %s?" % contract,
        expected=amounts[2],
        mutated_documents=mutated,
        expected_after_mutation=amounts[3],
        ground_truth_note=(
            "Contract %s has three amendments (%s, %s, %s) scattered through the context "
            "in a deliberately shuffled order. A human collects every amendment, sorts by "
            "amendment number (not by position), and reads the limit of the highest one: "
            "%s originally, %s after the mutation."
            % (contract, amounts[0], amounts[1], amounts[2], amounts[2], amounts[3])
        ),
        superseded=(amounts[0], amounts[1]),
    )


# ---------------------------------------------------------------------------
# public entry point
# ---------------------------------------------------------------------------

def _reverse_planted(probe, filler_documents):
    """Swap the order of the planted documents, keeping the mutated twin in step.

    Ordering control: by default the deciding document is placed last, which a
    recency-biased model could exploit. The same probe with the planted
    documents reversed must still be answered correctly if the result is about
    distance rather than position.

    A plain reversal is not enough: with three planted documents (order_trap)
    it can put the deciding document -- the one carrying `expected` -- back in
    the last slot, which restores exactly the confound the control exists to
    remove. When that happens the reversed list is rotated so the deciding
    document lands first. One permutation is computed from the original
    documents and applied to both the original and the mutated set, so the twin
    stays in step.
    """
    filler_ids = {doc_id for doc_id, _ in filler_documents}
    slots = [i for i, (doc_id, _) in enumerate(probe.documents) if doc_id not in filler_ids]
    if len(slots) < 2:
        return probe

    planted = [probe.documents[i] for i in slots]
    order = list(reversed(planted))
    if probe.expected in order[-1][1]:
        order = order[-1:] + order[:-1]

    def reorder(documents):
        docs = list(documents)
        for slot, item in zip(slots, order):
            docs[slot] = item
        return tuple(docs)

    return Probe(
        id=probe.id,
        kind=probe.kind,
        documents=reorder(probe.documents),
        question=probe.question,
        expected=probe.expected,
        mutated_documents=reorder(probe.mutated_documents),
        expected_after_mutation=probe.expected_after_mutation,
        ground_truth_note=probe.ground_truth_note,
        superseded=probe.superseded,
    )


def generate(kind: str, n: int, seed: int, filler: list = None, reverse: bool = False) -> list:
    """Generate ``n`` deterministic probes of ``kind``.

    ``filler`` is an optional list of documents (strings, or (doc_id, text)
    pairs) used as the large context. When it is None, synthetic
    multi-paragraph filler is generated instead.

    ``reverse`` swaps the planted documents' order (ordering control).
    """
    if kind not in KINDS:
        raise ValueError("unknown probe kind: %r" % (kind,))
    if n < 0:
        raise ValueError("n must be non-negative")

    probes = []
    for index in range(n):
        rng = _rng(kind, seed, index)
        prefix = "p%03d" % index
        if filler is None:
            filler_documents = _synthetic_filler(rng, prefix)
        else:
            filler_documents = _normalise_filler(filler, prefix)

        if kind == "distant_pair":
            probe = _distant_pair(rng, index, filler_documents)
        elif kind == "contradiction":
            probe = _contradiction(rng, index, filler_documents)
        else:
            probe = _order_trap(rng, index, filler_documents)
        probes.append(_reverse_planted(probe, filler_documents) if reverse else probe)
    return probes

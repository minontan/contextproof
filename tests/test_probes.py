"""Tests for contextproof.probes.

The tests never inspect generator internals: they read the generated text with
an independent solver and with plain string searches, exactly as a human (or a
model) would.
"""

import re
import unittest

from contextproof.probes import KINDS, Probe, generate


# ---------------------------------------------------------------------------
# independent text readers
# ---------------------------------------------------------------------------

def solve(documents, question):
    """Answer a probe question by scanning the documents (no generator state)."""
    documents = [(doc_id, text) for doc_id, text in documents]

    match = re.search(r"passphrase for vault key ([A-Za-z0-9-]+)", question, re.I)
    if match:
        key = match.group(1)
        pattern = re.compile(
            r"passphrase for vault key\s+%s\s+is\s+([A-Za-z0-9_-]+)" % re.escape(key),
            re.I,
        )
        for _, text in documents:
            hit = pattern.search(text)
            if hit:
                return hit.group(1)
        return None

    match = re.search(r"Which gate does Flight ([A-Za-z0-9-]+) depart from", question, re.I)
    if match:
        flight = match.group(1)
        pattern = re.compile(
            r"Flight\s+%s\s+(?:now\s+)?departs from Gate\s+([A-Za-z0-9-]+)"
            % re.escape(flight),
            re.I,
        )
        mentions = []
        for _, text in documents:
            for hit in pattern.finditer(text):
                window = text[max(0, hit.start() - 120):hit.end() + 120]
                corrected = ("CORRECTION" in window.upper()) or ("supersed" in window.lower())
                mentions.append((corrected, hit.group(1)))
        if not mentions:
            return None
        corrected = [gate for is_corrected, gate in mentions if is_corrected]
        if corrected:
            return corrected[-1]
        return mentions[-1][1]

    match = re.search(r"liability limit for contract ([A-Za-z0-9-]+)", question, re.I)
    if match:
        contract = match.group(1)
        pattern = re.compile(
            r"AMENDMENT\s+(\d+)\s+to contract\s+%s\b.*?liability limit is\s+\$([\d,]+)"
            % re.escape(contract),
            re.I | re.S,
        )
        latest = None
        for _, text in documents:
            for hit in pattern.finditer(text):
                number = int(hit.group(1))
                amount = hit.group(2)
                if latest is None or number > latest[0]:
                    latest = (number, amount)
        if latest is None:
            return None
        return "$" + latest[1]

    return None


def documents_containing(documents, needle):
    return [doc_id for doc_id, text in documents if needle in text]


def gate_mentions(documents, flight):
    pattern = re.compile(
        r"Flight\s+%s\s+(?:now\s+)?departs from Gate\s+([A-Za-z0-9-]+)" % re.escape(flight),
        re.I,
    )
    mentions = []
    for doc_id, text in documents:
        for hit in pattern.finditer(text):
            mentions.append((hit.group(1), doc_id))
    return mentions


def amendment_mentions(documents, contract):
    pattern = re.compile(
        r"AMENDMENT\s+(\d+)\s+to contract\s+%s\b.*?liability limit is\s+(\$[\d,]+)"
        % re.escape(contract),
        re.I | re.S,
    )
    mentions = []
    for doc_id, text in documents:
        for hit in pattern.finditer(text):
            mentions.append((int(hit.group(1)), hit.group(2), doc_id))
    return mentions


def words_between(documents, first_id, second_id):
    ids = [doc_id for doc_id, _ in documents]
    left, right = sorted((ids.index(first_id), ids.index(second_id)))
    return sum(len(text.split()) for _, text in documents[left + 1:right])


# ---------------------------------------------------------------------------
# tests
# ---------------------------------------------------------------------------

class GeneratedProbeTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.probes = []
        for kind in KINDS:
            cls.probes.extend(generate(kind, 2, seed=20261215))

    def test_expected_answer_changes_after_mutation(self):
        for probe in self.probes:
            self.assertNotEqual(
                probe.expected, probe.expected_after_mutation, probe.id
            )

    def test_mutation_changes_exactly_one_document(self):
        for probe in self.probes:
            original_ids = [doc_id for doc_id, _ in probe.documents]
            mutated_ids = [doc_id for doc_id, _ in probe.mutated_documents]
            self.assertEqual(original_ids, mutated_ids, probe.id)
            self.assertEqual(len(probe.documents), len(probe.mutated_documents), probe.id)

            changed = [
                index
                for index, (before, after) in enumerate(
                    zip(probe.documents, probe.mutated_documents)
                )
                if before[1] != after[1]
            ]
            self.assertEqual(len(changed), 1, probe.id)
            self.assertEqual(
                probe.documents[changed[0]][0],
                probe.mutated_documents[changed[0]][0],
                probe.id,
            )

    def test_independent_solver_round_trip(self):
        for probe in self.probes:
            self.assertEqual(solve(probe.documents, probe.question), probe.expected, probe.id)
            self.assertEqual(
                solve(probe.mutated_documents, probe.question),
                probe.expected_after_mutation,
                probe.id,
            )

    def test_planted_strings_occur_in_exactly_the_claimed_documents(self):
        for probe in self.probes:
            if probe.kind == "distant_pair":
                self._check_distant_pair(probe)
            elif probe.kind == "contradiction":
                self._check_contradiction(probe)
            else:
                self._check_order_trap(probe)

    def _check_distant_pair(self, probe):
        key = re.search(r"vault key ([A-Za-z0-9-]+)", probe.question).group(1)
        key_documents = documents_containing(probe.documents, key)
        # The key is named by the register entry and by the far operations notice.
        self.assertEqual(len(key_documents), 2, probe.id)

        value_documents = documents_containing(probe.documents, probe.expected)
        self.assertEqual(len(value_documents), 1, probe.id)
        self.assertIn(value_documents[0], key_documents, probe.id)
        self.assertEqual(
            len([doc_id for doc_id in key_documents if doc_id != value_documents[0]]),
            1,
            probe.id,
        )

        self.assertEqual(
            documents_containing(probe.mutated_documents, probe.expected), [], probe.id
        )
        self.assertEqual(
            documents_containing(probe.mutated_documents, probe.expected_after_mutation),
            value_documents,
            probe.id,
        )

    def _check_contradiction(self, probe):
        flight = re.search(r"Flight ([A-Za-z0-9-]+)", probe.question).group(1)
        original = gate_mentions(probe.documents, flight)
        self.assertEqual(len(original), 2, probe.id)
        self.assertEqual(len(set(gate for gate, _ in original)), 2, probe.id)
        self.assertEqual(len(set(doc_id for _, doc_id in original)), 2, probe.id)

        correction_document = [
            doc_id for gate, doc_id in original if gate == probe.expected
        ]
        self.assertEqual(len(correction_document), 1, probe.id)

        mutated = gate_mentions(probe.mutated_documents, flight)
        self.assertEqual(len(mutated), 2, probe.id)
        self.assertEqual(
            documents_containing(probe.mutated_documents, probe.expected), [], probe.id
        )
        self.assertEqual(
            documents_containing(
                probe.mutated_documents, probe.expected_after_mutation
            ),
            correction_document,
            probe.id,
        )

    def _check_order_trap(self, probe):
        contract = re.search(r"contract ([A-Za-z0-9-]+)", probe.question).group(1)
        original = amendment_mentions(probe.documents, contract)
        self.assertEqual(len(original), 3, probe.id)
        self.assertEqual(len(set(number for number, _, _ in original)), 3, probe.id)
        self.assertEqual(len(set(doc_id for _, _, doc_id in original)), 3, probe.id)
        self.assertEqual(len(set(amount for _, amount, _ in original)), 3, probe.id)

        numbers_in_document_order = [number for number, _, _ in original]
        self.assertEqual(max(numbers_in_document_order), 3, probe.id)
        self.assertNotEqual(numbers_in_document_order[-1], 3, probe.id)

        latest_document = [
            doc_id for number, _, doc_id in original if number == 3
        ]
        self.assertEqual(
            [amount for number, amount, _ in original if number == 3],
            [probe.expected],
            probe.id,
        )

        mutated = amendment_mentions(probe.mutated_documents, contract)
        self.assertEqual(len(mutated), 3, probe.id)
        self.assertEqual(sorted(number for number, _, _ in mutated), [1, 2, 3], probe.id)
        self.assertEqual(
            documents_containing(probe.mutated_documents, probe.expected), [], probe.id
        )
        self.assertEqual(
            documents_containing(
                probe.mutated_documents, probe.expected_after_mutation
            ),
            latest_document,
            probe.id,
        )

    def test_planted_facts_are_far_apart(self):
        for probe in self.probes:
            if probe.kind == "distant_pair":
                key = re.search(r"vault key ([A-Za-z0-9-]+)", probe.question).group(1)
                first = documents_containing(probe.documents, key)[0]
                second = documents_containing(probe.documents, probe.expected)[0]
            elif probe.kind == "contradiction":
                flight = re.search(r"Flight ([A-Za-z0-9-]+)", probe.question).group(1)
                mentions = gate_mentions(probe.documents, flight)
                first = mentions[0][1]
                second = mentions[-1][1]
            else:
                contract = re.search(r"contract ([A-Za-z0-9-]+)", probe.question).group(1)
                mentions = amendment_mentions(probe.documents, contract)
                first = mentions[0][2]
                second = mentions[-1][2]
            self.assertGreaterEqual(words_between(probe.documents, first, second), 1000, probe.id)

    def test_reverse_control_keeps_the_deciding_document_away_from_the_end(self):
        for seed in range(20):
            for probe in generate("order_trap", 1, seed=seed, reverse=True):
                numbers = [
                    int(text.split()[1])
                    for _, text in probe.documents
                    if text.startswith("AMENDMENT")
                ]
                self.assertEqual(sorted(numbers), [1, 2, 3], seed)
                self.assertNotEqual(numbers[-1], 3, "seed %d: %s" % (seed, numbers))

    def test_reverse_control_reverses_the_planted_order(self):
        filler = [("f%02d" % i, "ordinary filler. " * 30) for i in range(6)]
        for seed in range(5):
            forward = generate("distant_pair", 1, seed=seed, filler=filler)[0]
            reverse = generate("distant_pair", 1, seed=seed, filler=filler, reverse=True)[0]
            forward_slots = [text for _, text in forward.documents if "OPERATIONS NOTICE" in text]
            reverse_slots = [text for _, text in reverse.documents if "OPERATIONS NOTICE" in text]
            self.assertEqual(len(forward_slots), 1)
            self.assertEqual(forward_slots, reverse_slots)
            # the deciding notice is last by default and first under --reverse
            self.assertIn("OPERATIONS NOTICE", forward.documents[-1][1])
            self.assertIn("OPERATIONS NOTICE", reverse.documents[0][1])

    def test_probe_shape(self):
        for probe in self.probes:
            self.assertIsInstance(probe, Probe)
            self.assertIn(probe.kind, KINDS)
            self.assertEqual(probe.id.startswith(probe.kind + "-"), True)
            self.assertTrue(probe.ground_truth_note)
            self.assertIsInstance(probe.documents, tuple)
            self.assertIsInstance(probe.mutated_documents, tuple)


class GeneratorApiTests(unittest.TestCase):

    def test_deterministic_for_same_arguments(self):
        first = generate("contradiction", 2, seed=41)
        second = generate("contradiction", 2, seed=41)
        self.assertEqual(first, second)

        other = generate("contradiction", 2, seed=42)
        self.assertNotEqual(first, other)

    def test_custom_filler_is_embedded_verbatim(self):
        filler = [
            ("rfc-2119", "The key words MUST, MUST NOT and SHOULD are to be interpreted as described in RFC 2119."),
            ("rfc-8174", "These terms are used in many standards documents to express requirements."),
        ]
        probes = generate("order_trap", 1, seed=3, filler=filler)
        texts = [text for _, text in probes[0].documents]
        self.assertIn(filler[0][1], texts)
        self.assertIn(filler[1][1], texts)

    def test_zero_probes(self):
        self.assertEqual(generate("distant_pair", 0, seed=1), [])

    def test_unknown_kind_rejected(self):
        with self.assertRaises(ValueError):
            generate("needle_in_haystack", 1, seed=1)

    def test_negative_n_rejected(self):
        with self.assertRaises(ValueError):
            generate("order_trap", -1, seed=1)

    def test_unique_value_search_is_bounded(self):
        from contextproof.probes import _rng, _unique_gate

        with self.assertRaises(RuntimeError):
            _unique_gate(_rng("contradiction", 0, 0), set(), "", limit=0)


if __name__ == "__main__":
    unittest.main()

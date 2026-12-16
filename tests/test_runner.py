"""Plumbing tests for the runner and the scorecard (no API key needed)."""
from __future__ import annotations

import re
import unittest

from contextproof.client import MockClient
from contextproof.probes import Probe, generate
from contextproof.runner import run_probe
from contextproof.score import contains, judge, norm, summarise


def make_probe():
    original = (("DOC-A", "Session 7f3a uses vault key VK-1."), ("DOC-B", "VK-1 passphrase: garnet-meadow."))
    mutated = (("DOC-A", "Session 7f3a uses vault key VK-1."), ("DOC-B", "VK-1 passphrase: raven-anchor."))
    return Probe(
        id="p1",
        kind="distant_pair",
        documents=original,
        question="What is the passphrase for VK-1?",
        expected="garnet-meadow",
        mutated_documents=mutated,
        expected_after_mutation="raven-anchor",
        ground_truth_note="read DOC-B",
    )


class NormaliseTests(unittest.TestCase):
    def test_norm_collapses_punctuation(self):
        self.assertEqual(norm("Garnet-Meadow!"), " garnet meadow ")

    def test_contains_is_token_exact(self):
        self.assertTrue(contains("the passphrase is garnet-meadow", "garnet-meadow"))
        self.assertFalse(contains("garnet meadow", "garnet-meadow-x"))

    def test_contains_does_not_match_inside_a_longer_token(self):
        self.assertFalse(contains("RFC 91110 is current", "9111"))
        self.assertFalse(contains("amber anchors", "amber-anchor"))
        self.assertFalse(contains("the total is 123 4567", "123 456"))
        self.assertTrue(contains("the total is 123 456.", "123 456"))

    def test_judge_rejects_a_correct_value_prefixed_by_the_other(self):
        # a correct answer must not be rejected just because `other` is a prefix
        self.assertTrue(judge("91110", "91110", "9111"))


class RunnerTests(unittest.TestCase):
    def test_dependent_probe(self):
        client = MockClient(rules=[("raven-anchor", "raven-anchor"), ("garnet-meadow", "garnet-meadow")])
        result = run_probe(client, make_probe())
        self.assertTrue(result.base_ok)
        self.assertTrue(result.swap_ok)
        self.assertTrue(result.dependent)

    def test_retrieval_only_probe(self):
        # always answers the original value: correct before, unchanged after
        client = MockClient(rules=[("garnet-meadow", "garnet-meadow")])
        result = run_probe(client, make_probe())
        self.assertTrue(result.base_ok)
        self.assertFalse(result.swap_ok)
        self.assertFalse(result.dependent)

    def test_summary_counts(self):
        client = MockClient(rules=[("raven-anchor", "raven-anchor"), ("garnet-meadow", "garnet-meadow")])
        results = [run_probe(client, make_probe())]
        summary = summarise(results)
        self.assertEqual(summary["probes"], 1)
        self.assertEqual(summary["dependency_rate"], 1.0)


class GameabilityTests(unittest.TestCase):
    """A probe must never count as dependent without the distant fact being read."""

    def test_echo_of_whole_context_is_not_dependent(self):
        # the mutated context contains the new value, so an echo would satisfy
        # a naive "new value present" test; the strict judge rejects recaps
        class Echo:
            model = "echo"

            def chat(self, messages, max_tokens=None):
                return messages[-1]["content"]

        result = run_probe(Echo(), make_probe())
        self.assertFalse(result.base_ok)
        self.assertFalse(result.dependent)

    def test_hedge_listing_both_values_is_not_dependent(self):
        client = MockClient(rules=[("raven-anchor", "garnet-meadow or raven-anchor")])
        result = run_probe(client, make_probe())
        self.assertFalse(result.swap_ok)
        self.assertFalse(result.dependent)
        self.assertEqual(result.swap_class, "both")


class ReportTests(unittest.TestCase):
    def test_ordering_control_is_recorded_in_the_report(self):
        from contextproof.score import render_report

        client = MockClient(rules=[("raven-anchor", "raven-anchor"), ("garnet-meadow", "garnet-meadow")])
        results = [run_probe(client, make_probe())]
        plain = render_report(results, {"model": "m"})
        reverse = render_report(results, {"model": "m", "ordering": "reverse (planted documents reversed)"})
        self.assertNotIn("ordering", plain)
        self.assertIn("**ordering:** reverse", reverse)


class RecapTests(unittest.TestCase):
    """A client that decides nothing must never score as context-dependent.

    It lists every candidate value it can see in the context. On probes that
    plant several competing values (contradiction, order_trap) that recap
    contains the expected value in both contexts -- so a judge that only
    rejects the OTHER context's value scores it as dependent.
    """

    class RecapClient:
        model = "recap"

        def chat(self, messages, max_tokens=None, temperature=None):
            text = messages[-1]["content"]
            values = re.findall(r"Gate ([A-Z]\d)", text) or re.findall(
                r"liability limit is (\$[\d,]+)", text
            )
            seen = []
            for value in values:
                if value not in seen:
                    seen.append(value)
            return " or ".join(seen)

    def _probe(self, kind):
        filler = [("f%02d" % i, "ordinary filler sentence. " * 40) for i in range(12)]
        return generate(kind, 1, seed=20261215, filler=filler)[0]

    def test_recap_is_not_dependent_on_contradiction(self):
        result = run_probe(self.RecapClient(), self._probe("contradiction"))
        self.assertFalse(result.base_ok)
        self.assertFalse(result.swap_ok)
        self.assertFalse(result.dependent)

    def test_recap_is_not_dependent_on_order_trap(self):
        result = run_probe(self.RecapClient(), self._probe("order_trap"))
        self.assertFalse(result.base_ok)
        self.assertFalse(result.swap_ok)
        self.assertFalse(result.dependent)

    def test_superseded_values_are_declared_by_the_generator(self):
        self.assertEqual(self._probe("contradiction").superseded,
                         (self._probe("contradiction").superseded[0],))
        self.assertEqual(len(self._probe("order_trap").superseded), 2)
        self.assertEqual(self._probe("distant_pair").superseded, ())


class NonceTests(unittest.TestCase):
    def test_documents_are_delimited_by_a_shared_nonce(self):
        from contextproof.runner import build_messages

        nonce = "0123456789abcdef"
        base = build_messages(make_probe(), nonce=nonce)[-1]["content"]
        mutated = build_messages(make_probe(), mutated=True, nonce=nonce)[-1]["content"]
        self.assertIn("===== BEGIN %s DOC-A =====" % nonce, base)
        self.assertIn("===== END %s DOC-B =====" % nonce, base)
        self.assertIn("garnet-meadow", base)
        self.assertIn("raven-anchor", mutated)


if __name__ == "__main__":
    unittest.main()

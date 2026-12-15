"""Plumbing tests for the runner and the scorecard (no API key needed)."""
from __future__ import annotations

import unittest

from contextproof.client import MockClient
from contextproof.probes import Probe
from contextproof.runner import run_probe
from contextproof.score import contains, norm, summarise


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


if __name__ == "__main__":
    unittest.main()

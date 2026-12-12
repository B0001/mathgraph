"""Audit the frozen n1oc comparison without repeating a scored walk."""
import json
import unittest

from mathgraph.discovery.verify_normal import ROOT, verify


class NormalRecord(unittest.TestCase):
    def setUp(self):
        self.record = json.loads((ROOT / "results/mathgraph-n1oc.json").read_text())

    def test_decisions(self):
        self.assertEqual(verify(self.record), self.record["verdicts"])

    def test_missing_descriptive_cell(self):
        self.record["systems"]["beh2"]["arms"]["NO-eqL"]["cells"].pop()
        with self.assertRaises(AssertionError):
            verify(self.record)

    def test_bad_control_endpoint(self):
        cell = self.record["systems"]["h4_chain_r1.5"]["arms"]["NO-off"]["cells"][-1]
        cell["exact_dm"]["steps"][-1]["trace_error"] = 1.01e-10
        with self.assertRaises(AssertionError):
            verify(self.record)

    def test_inconsistent_verdict(self):
        verdict = self.record["verdicts"]
        verdict["H3"] = "mixed" if verdict["H3"] == "harmful" else "harmful"
        with self.assertRaises(AssertionError):
            verify(self.record)

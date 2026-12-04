"""`bench_pfr.at_thresholds` on synthetic records; no corpus needed."""

import unittest

from mathgraph.bench_pfr import at_thresholds


class AtThresholds(unittest.TestCase):
    present = {"n": 3, "records": [(0.5, 0.5, True), (0.5, 0.5, False), (0.5, 0.1, True)]}
    absent = {"n": 2, "records": [(0.1, 0.9), (0.5, 0.1)]}

    def test_counts_and_baseline(self):
        r = at_thresholds(self.present, self.absent, 0.3, 0.3)
        self.assertEqual(r["present"]["status"], {"matched": 2, "ambiguous": 1, "unmatched": 0})
        self.assertEqual(r["present"]["matched_correct"], 1)
        self.assertEqual(r["absent"]["status"], {"matched": 0, "ambiguous": 1, "unmatched": 1})
        self.assertEqual(r["absent"]["correct_abstention"], 1.0)
        self.assertFalse(r["same_as_always_abstain"])

    def test_answering_nothing_is_always_abstain(self):
        r = at_thresholds(self.present, self.absent, 0.9, 0.9)
        self.assertEqual(r["present"]["matched"], 0)
        self.assertTrue(r["same_as_always_abstain"])


if __name__ == "__main__":
    unittest.main()

"""Regression checks for the delayed-choice memory tradeoff."""
import subprocess
import sys
import unittest
from unittest.mock import patch

import numpy as np

from mathgraph.discovery.syndrome_memory import tradeoff as t


class TradeoffTests(unittest.TestCase):
    def test_predictions_are_bounds(self):
        self.assertEqual(t.predictions()[3], [4, 3, "6.6987"])
        self.assertEqual(t.brute_count(4, 3), 0)
        self.assertEqual(t.three_level(), 32)
        self.assertLess(t.error_bound(4, 3) + 1/18432, 1/12)
        self.assertEqual(t.error_bound(1, 1), 0)

    def test_exact_classification_scope(self):
        self.assertEqual(t.classify(16, 12), "difference set obstruction")
        self.assertEqual(t.classify(16, 6), "order obstruction")
        self.assertEqual(t.classify(16, 8), "Walsh corner")
        with self.assertRaises(ValueError):
            t.classify(1024, 12)
        rows, cols = t.order_twelve()
        self.assertTrue(t.is_hadamard(t.walsh(1024)[np.ix_(rows, cols)]))
        for d, q in [(0, 1), (4, 0), (4, 5), (3, 2)]:
            with self.assertRaises(ValueError):
                t.error_bound(d, q)

    def test_joint_retains_entangled_correlations(self):
        z, x = t.dyadic_effects(4, 2)
        bell = np.array([1, 0, 0, 1]) / np.sqrt(2)
        p = t.error_bound(4, 2)
        for effects in (z, x):
            t.check_close(bell @ effects @ bell, np.array([1-p, p, p, 1-p])/2)
        with self.assertRaises(ValueError):
            t.dyadic_effects(4, 3)

    def test_event_oracle_detects_coherences(self):
        ideal = np.repeat([np.eye(2) / 4], 4, axis=0)
        altered = ideal.astype(complex)
        for i, sign in enumerate((1, 1, -1, -1)):
            altered[i] += sign * np.array([[0, 0.1j], [-0.1j, 0]])
        self.assertEqual(t.event_check(altered, ideal, 0.2), 16)
        with self.assertRaises(AssertionError):
            t.event_check(altered, ideal, 0.1)

    def test_raw_logical_shear(self):
        original = t.raw.label

        def without_shear(k, pivots, inputs, s, x):
            logical, chars = original(k, pivots, inputs, s, x)
            return logical, tuple(c ^ (logical & u & 1) for c, u in zip(chars, sorted(inputs)))

        with patch.object(t.raw, "label", without_shear):
            with self.assertRaises(AssertionError):
                t.raw_check()

    def test_frozen_in_fresh_process(self):
        subprocess.run([sys.executable, "-m", t.__name__, "--verify"], check=True, cwd=t.ROOT)

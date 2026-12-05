"""Independent hand checks for the rank, collapse, and scoring conventions."""
from fractions import Fraction
import unittest

from run import (
    ACYCLIC,
    Complex,
    average_precision,
    betti,
    complex_from,
    controls,
    exact_collapse,
    histogram_score,
    peel,
    rank_inversion,
)


class OracleTests(unittest.TestCase):
    def test_hand_controls(self):
        for name, (complex_, expected_betti, collapsible, depth) in controls().items():
            with self.subTest(control=name):
                self.assertEqual(betti(complex_), expected_betti)
                self.assertEqual(exact_collapse(complex_)[0], collapsible)
                self.assertEqual(peel(complex_)[0], depth)

    def test_second_round_and_empty_core(self):
        # The central triangle has no initial free edge. Its three ears do.
        complex_ = complex_from([(0, 1, 2), (0, 1, 3), (0, 2, 4), (1, 2, 5)])
        self.assertEqual(betti(complex_), ACYCLIC)
        self.assertTrue(exact_collapse(complex_)[0])
        self.assertEqual(peel(complex_), (2, frozenset(), (0, 6, 3)))

    def test_euler_characteristic_one_is_insufficient(self):
        # A detached vertex raises the Euler characteristic of a cycle to one.
        cycle = controls()["cycle"][0]
        union = Complex(cycle.vertices | {3}, cycle.edges, cycle.triangles)
        self.assertEqual(betti(union), (2, 1, 0))
        self.assertFalse(exact_collapse(union)[0])

    def test_depth_counterexample(self):
        witness = rank_inversion()
        self.assertLess(witness["positive"]["depth"], witness["negative"]["depth"])
        self.assertEqual(witness["minimality"]["single_triangle_deletions_checked"], 27)

    def test_grouped_ap(self):
        # First threshold gains one positive at precision 1/2, then another at 2/3.
        self.assertEqual(average_precision([(2, False), (2, True), (1, True)]), Fraction(7, 12))
        self.assertIsNone(average_precision([(2, False)]))

    def test_histogram_tie_at_kth_neighbor(self):
        rows = [{"histogram": (0, 1), "collapsible": i >= 3} for i in range(8)]
        self.assertEqual(histogram_score((0, 1), rows), Fraction(3, 8))


if __name__ == "__main__":
    unittest.main()

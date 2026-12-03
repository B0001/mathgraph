"""Independent small-domain checks for the width-sensitivity experiment."""

import unittest

from run import assess, oracle_checks


class ExactOracleTest(unittest.TestCase):
    def test_all_two_by_two_by_two_dags(self):
        self.assertEqual(
            oracle_checks(),
            {"graphs": 256, "edge_deletions": 1024, "detour_scores": 1024},
        )


    def test_cover_removal_can_increase_width_by_two(self):
        layers = [(0, 1), (2,), (3,), (4, 5)]
        edges = {(0, 2), (1, 2), (2, 3), (3, 4), (3, 5)}
        self.assertEqual(assess(layers, edges)[(2, 3)][:2], (2, 4))


    def test_detours_must_use_distinct_relaxed_targets(self):
        layers = [(0,), (1, 2, 3), (4, 5)]
        edges = {(0, 1), (0, 2), (0, 3), (1, 4), (1, 5), (2, 4), (3, 4)}
        self.assertEqual(assess(layers, edges)[(0, 1)][2], 1)
        self.assertEqual(assess(layers, edges | {(2, 5)})[(0, 1)][2], 2)


if __name__ == "__main__":
    unittest.main()

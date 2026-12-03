"""Independent small-poset oracles for the experiment."""

from itertools import combinations, permutations
import math
import unittest

from experiment import ridge, summarize


class ExactOracleTests(unittest.TestCase):
    def test_all_forward_edge_dags_through_five_vertices(self):
        for n in range(1, 6):
            possible = list(combinations(range(n), 2))
            for mask in range(1 << len(possible)):
                edges = [edge for i, edge in enumerate(possible) if mask & (1 << i)]
                extensions = []
                for order in permutations(range(n)):
                    positions = {v: i for i, v in enumerate(order)}
                    if all(positions[u] < positions[v] for u, v in edges):
                        extensions.append(positions)
                # A pair is incomparable iff both orders occur in some extensions.
                incomparable = {
                    (u, v) for u, v in possible
                    if len({position[u] < position[v] for position in extensions}) == 2
                }
                width = max(size for size in range(1, n + 1)
                            if any(all(pair in incomparable for pair in combinations(group, 2))
                                   for group in combinations(range(n), size)))
                with self.subTest(n=n, edges=edges):
                    self.assertEqual(summarize(n, edges)[:2], (len(extensions), width))

    def test_hand_cases(self):
        self.assertEqual(summarize(3, []), (6, 3, 0, 0))
        chain = summarize(3, [(2, 1), (1, 0)])
        self.assertEqual(chain[:3], (1, 1, 2 / 3))
        self.assertAlmostEqual(chain[3], 1)
        entropy = -(math.log(1/3) + 2 * math.log(2/3)) / (3 * math.log(2))
        self.assertAlmostEqual(summarize(3, [(0, 1), (0, 2)])[3], entropy)

    def test_ridge_penalty_and_constant_column(self):
        rows = [{"features": [0, 3], "log_count": 1},
                {"features": [2, 3], "log_count": 3}]
        predict, fit = ridge(rows, 2)
        self.assertAlmostEqual(fit["coefficients"][1], 2 / 3)
        self.assertAlmostEqual(predict([1, 3]), 2)
        self.assertAlmostEqual(predict([2, 3]), 8 / 3)


if __name__ == "__main__":
    unittest.main(failfast=True)

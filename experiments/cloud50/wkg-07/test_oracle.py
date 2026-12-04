"""Independent exact checks for the deletion and ranking implementations."""

from collections import defaultdict
from fractions import Fraction
from itertools import combinations
import unittest

from run import DAG, inclusion


def dfs_pairs(n, edges, radius):
    reached = set()
    for source in range(n):
        stack = [(source, 0)]
        while stack:
            u, depth = stack.pop()
            if depth:
                reached.add((source, u))
            if depth < radius:
                stack.extend((v, depth + 1) for a, v in edges if a == u)
    return reached


def shortest_path_oracle(n, edges):
    counts = dict.fromkeys(edges, Fraction(0))
    for source in range(n):
        paths = defaultdict(list)
        stack = [(source, ())]
        while stack:
            u, path = stack.pop()
            if path:
                paths[u].append(path)
            stack.extend((v, (*path, (a, v))) for a, v in edges if a == u)
        for choices in paths.values():
            length = min(map(len, choices))
            shortest = [path for path in choices if len(path) == length]
            for path in shortest:
                for edge in path:
                    counts[edge] += Fraction(1, len(shortest))
    return [counts[edge] for edge in edges]


class OracleTests(unittest.TestCase):
    def test_all_forward_dags_on_four_vertices(self):
        n = 4
        candidates = list(combinations(range(n), 2))
        for mask in range(1 << len(candidates)):
            edges = [e for i, e in enumerate(candidates) if mask & (1 << i)]
            with self.subTest(edges=edges):
                graph = DAG(n, edges)
                for radius, actual in [(n, graph.losses()), (3, graph.interval())]:
                    original = dfs_pairs(n, edges, radius)
                    expected = [
                        len(original - dfs_pairs(n, [e for e in edges if e != edge], radius))
                        for edge in edges
                    ]
                    self.assertEqual(actual, expected)
                self.assertEqual(graph.betweenness(), shortest_path_oracle(n, edges))
                relabeled = DAG(n, [(n - 1 - u, n - 1 - v) for u, v in edges])
                self.assertEqual(graph.losses(), relabeled.losses())
                self.assertEqual(graph.scores(), relabeled.scores())

    def test_long_bypass_distinguishes_proxy_from_exact_loss(self):
        edges = [(0, 1), (0, 4), (1, 2), (2, 3), (3, 4)]
        graph = DAG(5, edges)
        self.assertEqual(graph.interval()[1], 1)
        self.assertEqual(graph.losses()[1], 0)
        self.assertEqual(graph.betweenness(), shortest_path_oracle(5, edges))

    def test_fractional_boundary(self):
        self.assertEqual(inclusion([9, 6, 6, 6, 2], 2),
                         [1, Fraction(1, 3), Fraction(1, 3), Fraction(1, 3), 0])


if __name__ == "__main__":
    unittest.main()

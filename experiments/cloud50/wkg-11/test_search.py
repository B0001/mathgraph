import unittest
from fractions import Fraction
from math import factorial

import networkx as nx
import numpy as np

from search import (
    TERMS,
    bucket_key,
    characteristic,
    graph6,
    heat_lower_bounds,
    intervals_separate,
    laplacian,
    power_diagonals,
    signatures,
    switched_graphs,
    tail_bound,
)


class ExactChecks(unittest.TestCase):
    def test_path_three(self):
        graph = nx.path_graph(3)
        matrix = laplacian(graph)
        self.assertEqual(characteristic(matrix), (1, -4, 3, 0))
        self.assertEqual(list(power_diagonals(matrix, 2)), [(1, 2, 1), (2, 6, 2)])

    def test_heat_series_on_single_edge(self):
        # I - L for K2 alternates between the identity and a swap.
        shifted = np.eye(2, dtype=object) - laplacian(nx.path_graph(2))
        shifted_powers = power_diagonals(shifted, TERMS)
        expected = sum(Fraction(1, 2**k * factorial(k)) for k in range(0, TERMS + 1, 2))
        self.assertEqual(heat_lower_bounds(shifted_powers, 2, 2), (expected, expected))
        self.assertGreaterEqual(tail_bound(1, 2), Fraction(1, 2**98 * factorial(98)))

    def test_interval_separation(self):
        width = Fraction(1, 10)
        self.assertTrue(intervals_separate([0], [2 * width], width))
        self.assertFalse(intervals_separate([0], [width], width))

    def test_relabeling(self):
        graph = nx.path_graph(4)
        permuted = nx.Graph()
        permuted.add_nodes_from([2, 0, 3, 1])
        permuted.add_edges_from(graph.edges())
        self.assertNotEqual(graph6(graph), graph6(permuted))
        self.assertEqual(bucket_key(graph), bucket_key(permuted))
        self.assertEqual(signatures(graph6(graph)), signatures(graph6(permuted)))

    def test_switch(self):
        first, second = switched_graphs(0)
        self.assertEqual(dict(first.degree()), dict(second.degree()))
        self.assertEqual(bucket_key(first), bucket_key(second))


if __name__ == "__main__":
    unittest.main()

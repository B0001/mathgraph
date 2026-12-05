import unittest
from itertools import combinations

from homology import Ranks, adjacency, oracle, rebuild, shortcuts, update
from run import small_graphs


class HomologyTests(unittest.TestCase):
    def check_case(self, n, edges, shortcut, before, after):
        edges = frozenset(edges)
        old = rebuild(n, edges)
        new = edges | {shortcut}
        self.assertIn(shortcut, shortcuts(old.children))
        self.assertEqual(old.ranks, before)
        self.assertEqual(oracle(n, edges), before)
        self.assertEqual(update(old, shortcut), after)
        self.assertEqual(rebuild(n, new).ranks, after)
        self.assertEqual(oracle(n, new), after)

    def test_directed_triangle(self):
        self.check_case(3, [(0, 1), (1, 2)], (0, 2), Ranks(0, 0), Ranks(1, 0))

    def test_diamond_chord_uses_one_new_generator(self):
        edges = [(0, 1), (0, 2), (1, 3), (2, 3)]
        self.check_case(4, edges, (0, 3), Ranks(1, 0), Ranks(2, 0))

    def test_longer_path_shortcut_creates_a_class(self):
        self.check_case(5, [(0, 1), (1, 2), (2, 3)], (0, 3), Ranks(0, 0), Ranks(0, 1))

    def test_new_diamond_fills_a_class_in_either_orientation(self):
        edges = [(0, 1), (1, 2), (2, 3), (0, 4), (4, 3)]
        self.check_case(5, edges, (0, 2), Ranks(0, 1), Ranks(2, 0))
        self.check_case(5, [(v, u) for u, v in edges], (2, 0), Ranks(0, 1), Ranks(2, 0))

    def test_update_keeps_the_base_basis_for_another_shortcut(self):
        old = rebuild(4, frozenset([(0, 1), (1, 2), (2, 3)]))
        original_basis = old.basis.copy()
        self.assertEqual(update(old, (0, 2)), Ranks(1, 0))
        self.assertEqual(update(old, (0, 3)), Ranks(0, 1))
        self.assertEqual(old.basis, original_basis)

    def test_all_dags_to_order_four_are_unique_and_reachability_matches_warshall(self):
        for n, expected in enumerate((1, 1, 3, 25, 543)):
            graphs = list(small_graphs(n))
            self.assertEqual(len(graphs), expected)
            self.assertEqual(len(set(graphs)), expected)
            for edges in graphs:
                self.assertTrue(all(not ({(a, b), (b, a)} <= edges)
                                    for a, b in combinations(range(n), 2)))
                reachable = set(edges)
                for b in range(n):
                    for a in range(n):
                        for c in range(n):
                            if (a, b) in reachable and (b, c) in reachable:
                                reachable.add((a, c))
                self.assertTrue(all((a, a) not in reachable for a in range(n)))
                self.assertEqual(set(shortcuts(adjacency(n, edges)[1])), reachable - edges)


if __name__ == "__main__":
    unittest.main()

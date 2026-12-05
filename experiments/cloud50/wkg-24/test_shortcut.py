import itertools
import unittest

from homology import Ranks, State, oracle


class PathHomologyTest(unittest.TestCase):
    def compare(self, n, edges, shortcut, before, after):
        edges = set(edges)
        state = State(n, edges)
        self.assertEqual(state.ranks, before)
        self.assertEqual(oracle(n, edges), before)
        self.assertEqual(state.after(*shortcut), after)
        self.assertEqual(oracle(n, edges | {shortcut}), after)
        self.assertEqual(State(n, edges | {shortcut}).ranks, after)
        self.assertEqual(state.after(*shortcut), after)

    def test_triangle_and_diamond(self):
        for mids in [(1,), (1, 2)]:
            edges = {(0, b) for b in mids} | {(b, 3) for b in mids}
            self.compare(4, edges, (0, 3), Ranks(len(mids)-1, 0), Ranks(len(mids), 0))

    def test_long_path_birth(self):
        self.compare(4, {(0, 1), (1, 2), (2, 3)}, (0, 3), Ranks(0, 0), Ranks(0, 1))

    def test_shortcut_kills_cycle(self):
        edges = {(0, 1), (1, 2), (2, 4), (0, 3), (3, 4)}
        self.compare(5, edges, (0, 2), Ranks(0, 1), Ranks(2, 0))

    def test_literal_allowed_chains(self):
        # Enumerate every wedge subset, then count distinct allowed boundaries.
        for mask in range(64):
            edges = {e for i, e in enumerate(itertools.combinations(range(4), 2))
                     if mask & (1 << i)}
            def bit(a, b):
                return 1 << (4*a + b)
            allowed = sum(bit(a, b) for a, b in edges)
            span = {0}
            for a, b in edges:
                for x, c in edges:
                    if b == x:
                        col = bit(a, b) ^ bit(b, c) ^ bit(a, c)
                        span |= {v ^ col for v in span}
            size = sum(v & ~allowed == 0 for v in span)
            self.assertEqual(1 << oracle(4, edges).boundary, size)
            self.assertEqual(1 << State(4, edges).ranks.boundary, size)

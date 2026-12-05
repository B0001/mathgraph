"""Check boundary rank by counting all allowed boundaries on four vertices."""

import itertools
import unittest

from homology import oracle, rebuild


def bit(a, b):
    return 1 << (4 * a + b)


class LiteralChainTest(unittest.TestCase):
    def test_all_forward_edge_subsets(self):
        for mask in range(64):
            edges = frozenset(e for i, e in enumerate(itertools.combinations(range(4), 2))
                              if mask & (1 << i))
            allowed = sum(bit(a, b) for a, b in edges)
            span = {0}
            for a, b in edges:
                for x, c in edges:
                    if b == x:
                        boundary = bit(a, b) ^ bit(b, c) ^ bit(a, c)
                        span |= {value ^ boundary for value in span}
            size = sum(value & ~allowed == 0 for value in span)
            self.assertEqual(1 << oracle(4, edges).boundary_rank, size)
            self.assertEqual(1 << rebuild(4, edges).ranks.boundary_rank, size)

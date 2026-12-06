import io
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import independent  # noqa: E402
import run  # noqa: E402


def rows_of(n, edges):
    mask = 0
    pairs = [(i, j) for i in range(n) for j in range(i + 1, n)]
    for edge in edges:
        mask |= 1 << pairs.index(edge)
    return run.closure_rows(n, mask, run.offsets(n))


DISCRETE4 = tuple(1 << v for v in range(4))


class ConfluenceTests(unittest.TestCase):
    def test_wkg8_missed_pair_is_safe_in_both_enumerators(self):
        edges = [(0, 1), (0, 2), (1, 3)]
        self.assertIn((1, 2), run.safe_pairs(DISCRETE4, rows_of(4, edges)))
        blocks = frozenset(frozenset([v]) for v in range(4))
        self.assertTrue(independent.step_safe(blocks, edges, frozenset([1]), frozenset([2])))

    def test_unsafe_merge_rejected_by_both(self):
        edges = [(0, 2), (1, 3)]  # merging 0 and 3 creates 1 -> 2
        self.assertNotIn((0, 3), run.safe_pairs(DISCRETE4, rows_of(4, edges)))
        blocks = frozenset(frozenset([v]) for v in range(4))
        self.assertFalse(independent.step_safe(blocks, edges, frozenset([0]), frozenset([3])))

    def test_oracle_catches_wrong_decision(self):
        edges = [(0, 2), (1, 3)]
        original = run.bfs_pairs(4, edges)
        with self.assertRaises(run.OracleMismatch):
            run.oracle_check(4, edges, original, DISCRETE4, [(0, 3)])

    def test_isomorphic_posets_share_canonical_form(self):
        a = run.canonical_poset((1, 2, 4), rows_of(3, [(0, 1)]))
        b = run.canonical_poset((1, 2, 4), rows_of(3, [(1, 2)]))
        c = run.canonical_poset((1, 2, 4), rows_of(3, [(0, 1), (1, 2)]))
        self.assertEqual(a, b)
        self.assertNotEqual(a, c)

    def test_pipeline_matches_independent_enumerator_through_n3(self):
        for n in range(4):
            stats, counterexample, by_closure = run.run_level(n, io.StringIO(), {}, lambda _: None)
            self.assertEqual(stats["closures"], run.A006455[n])
            self.assertIsNone(counterexample)
            self.assertEqual(run.independent_check(n, by_closure), 1 << (n * (n - 1) // 2))

    def test_n_poset_is_the_smallest_counterexample(self):
        _, witness, _ = run.run_level(4, io.StringIO(), {}, lambda _: None)
        self.assertEqual(witness["edges"], [(0, 1), (0, 3), (2, 3)])
        self.assertEqual((witness["min_size"], witness["max_size"]), (2, 3))
        edges = [(0, 1), (0, 3), (2, 3)]
        self.assertEqual(independent.replay(4, edges, [[1, 2]]), 3)
        self.assertEqual(independent.replay(4, edges, [[0, 2], [1, 3]]), 2)


if __name__ == "__main__":
    unittest.main()

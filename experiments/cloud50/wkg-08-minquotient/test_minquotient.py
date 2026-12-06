"""Regression checks using the frozen parent example and degenerate domains."""

import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("minquotient", Path(__file__).with_name("run.py"))
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)


class MinQuotientTest(unittest.TestCase):
    def test_class_order_after_merge(self):
        state = (2, 4, 9)  # numeric mask order differs from least-vertex order
        self.assertEqual(run.named_pair(state, (0, 2)), (0, 1))

    def test_parent_nonconfluent_example(self):
        edges = ((0, 1), (0, 3), (2, 3))
        rows = (10, 0, 8, 0)
        memo, greedy = run.exact_search(rows)
        self.assertEqual(memo[run.discrete(4)][:2], (2, 3))
        self.assertEqual(greedy, [(0, 2), (1, 3)])
        self.assertEqual(run.replay(4, edges, greedy, False, True), 2)
        with self.assertRaises(run.exact.OracleMismatch):
            run.replay(4, edges, [(1, 2)], False, True)

    def test_no_vertices(self):
        witness = run.verify_witness(0, (), (0, 0, 0, 0))
        self.assertEqual(witness["restricted_terminal_sizes"], [0])
        level = run.Level(0)
        level.add((), (0, 0, 0, 0))
        self.assertIsNone(level.summary()["max_ratio"])

    def test_raw_edges_change_two_hop_signatures(self):
        # 0 and 1 start twin chains into 2->3->4. A shortcut from 0 puts 4
        # within two hops of 0 while preserving both strict closures.
        edges = ((0, 2), (1, 2), (2, 3), (3, 4))
        rows = (28, 28, 24, 16, 0)
        self.assertEqual(run.restricted_search(5, edges, rows)[0], ((0, 1),))
        self.assertEqual(run.restricted_search(5, edges + ((0, 3),), rows)[0], ())

    def test_verdicts_require_completed_domain_and_agreement(self):
        required = run.Level(6)
        self.assertEqual(set(run.verdicts([required], None).values()), {"INCONCLUSIVE"})
        required.complete = True
        required.local_fail = 1
        self.assertEqual(run.verdicts([required], {"type": "TimeoutError"}),
                         {"greedy_le_double_min": "PASS", "two_hop_attains_min": "FALSIFIED"})
        self.assertEqual(set(run.verdicts([required], {"type": "OracleMismatch"}).values()),
                         {"INCONCLUSIVE"})


if __name__ == "__main__":
    unittest.main()

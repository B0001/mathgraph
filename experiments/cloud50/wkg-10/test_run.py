"""Focused checks for neutral slots, repeated state, and the oracle."""

import unittest

from run import Incremental, Replay, exact_cases, execute, stream, FAMILIES


class IntervalRepairTest(unittest.TestCase):
    def test_neutral_vertices_stay_in_place(self):
        order = range(8)
        edges = [(0, 5), (2, 7)]
        candidate = Incremental(order, edges, "bidirectional")
        baseline = Incremental(order, edges, "forward")
        self.assertEqual(candidate.insert(5, 2), (True, 4, 2))
        self.assertEqual(candidate.order, [0, 1, 5, 3, 4, 2, 6, 7])
        self.assertEqual(baseline.insert(5, 2), (True, 5, 4))
        self.assertEqual(baseline.order, [0, 1, 3, 4, 5, 2, 6, 7])

    def test_long_cycle_then_valid_request(self):
        replay = Replay(range(7), [(0, 1), (1, 3), (3, 5), (5, 6)])
        self.assertFalse(replay.step(6, 0, exact=False)[0])
        self.assertTrue(replay.step(4, 2, exact=True)[0])
        self.assertFalse(replay.step(2, 4, exact=False)[0])
        self.assertTrue(replay.step(4, 2, exact=True)[0])

    def test_full_exact_domain(self):
        count = 0
        for order, initial, requests, oracle in exact_cases():
            self.assertIsNone(execute(order, initial, requests, exact=oracle))
            count += 1
        self.assertEqual(count, sum(k * k * orders
                                   for k, orders in enumerate((0, 1, 4, 48, 1536))))

    def test_generator_contract(self):
        for family, count in FAMILIES.items():
            for seed in range(count):
                requests = stream(family, seed)
                self.assertEqual(len(requests), 512)
                if family == "forced_cycle":
                    self.assertEqual(requests[0], (0, 0))
                    self.assertEqual(requests[1:511:2], [e[::-1] for e in requests[2:511:2]])
                    self.assertEqual(requests[-1], requests[-3])
                else:
                    self.assertEqual(len(set(requests)), len(requests))
                    if family == "sparse":
                        self.assertTrue(all(0 < abs(u - v) <= 16 for u, v in requests))
                    else:
                        self.assertTrue(all(u > v for u, v in requests))


if __name__ == "__main__":
    unittest.main()

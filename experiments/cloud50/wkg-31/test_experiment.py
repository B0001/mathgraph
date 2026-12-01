import unittest

from experiment import adjacency, certify, exact_cases, verify


class ReductionTests(unittest.TestCase):
    def test_all_small_topologically_numbered_dags(self):
        for adj in exact_cases():
            self.assertIsNone(verify(adj), adj)

    def test_certificate_rejects_extra_redundant_and_missing_edges(self):
        graph = adjacency(3, [(0, 1), (0, 2), (1, 2)])
        self.assertEqual(certify(graph, graph), "dispensable edge (0, 2)")
        self.assertEqual(certify(graph, ((), (), ())), "lost reachability (0, 1)")
        self.assertEqual(certify(((), (), ()), graph), "new edge")

    def test_alternate_paths_can_start_at_a_later_child(self):
        graph = adjacency(7, [(0, 1), (0, 3), (0, 6), (2, 3), (3, 5), (5, 6)])
        self.assertIsNone(verify(graph, relabel_seed=3))

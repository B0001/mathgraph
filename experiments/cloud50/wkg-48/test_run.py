import itertools
import unittest
from fractions import Fraction

import networkx as nx

from run import cut_probabilities, fit, reachability_graph, score, strata_for


class CutChecks(unittest.TestCase):
    def test_reachability_and_depth(self):
        dag = nx.DiGraph([(0, 1), (0, 2), (1, 3), (2, 3)])
        dag.add_node(4)
        graph = reachability_graph(dag)
        self.assertEqual(set(graph), set(range(5)))
        self.assertEqual(set(graph.edges), {(0, 1), (0, 2), (0, 3), (1, 3), (2, 3)})
        self.assertEqual(strata_for(dag), {
            0: (0, 0, 2), 1: (1, 1, 1), 2: (1, 1, 1),
            3: (2, 2, 0), 4: (0, 0, 0),
        })

    def test_conditioned_cut_matches_exhaustive_label_permutations(self):
        groups = dict(enumerate([0, 0, 1, 0, 1]))
        strata = dict(enumerate(["a", "a", "a", "b", "b"]))
        edges = list(itertools.combinations(groups, 2))
        assignments = [a + b for a, b in itertools.product(
            itertools.permutations([0, 0, 1]), itertools.permutations([0, 1])
        )]
        expected = [
            Fraction(sum(labels[u] != labels[v] for labels in assignments), len(assignments))
            for u, v in edges
        ]
        self.assertEqual(list(cut_probabilities(edges, groups, strata)), expected)

    def test_relabeling_at_fixed_tie_ranks(self):
        edges = [(0, 1), (0, 2), (0, 4), (1, 3), (2, 3), (3, 4), (4, 5), (5, 6)]
        original = [str(i) for i in range(7)]
        renamed = list("gfacbed")
        first, details, _ = score(original, edges, 3)
        second, renamed_details, _ = score(renamed, edges, 3)
        self.assertEqual(first, second)
        self.assertGreater(first["held"], 0)
        self.assertEqual([details["communities"].get(label) for label in original],
                         [renamed_details["communities"].get(label) for label in renamed])
        dag = nx.DiGraph(edges)
        mapping = {node: 3 * node + 7 for node in dag}
        self.assertEqual({mapping[node]: group for node, group in fit(dag).items()},
                         fit(nx.relabel_nodes(dag, mapping)))


if __name__ == "__main__":
    unittest.main()

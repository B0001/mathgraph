"""Brute-force checks for the colored directed twin count and swap invariants."""

from collections import Counter
from itertools import combinations, permutations
import unittest

import networkx as nx

from run import depths, rewire, score


def oracle_code(graph, depth, root):
    nodes = {node for node in graph if nx.has_path(graph, node, root)
             and nx.shortest_path_length(graph, node, root) <= 2}
    return min(
        (tuple((depth[v], v == root) for v in order),
         tuple(graph.has_edge(u, v) for u in order for v in order))
        for order in permutations(nodes)
    )


class TwinChecks(unittest.TestCase):
    def test_all_four_vertex_forward_dags(self):
        vertices = tuple(range(4))
        possible = tuple(combinations(vertices, 2))
        for mask in range(1 << len(possible)):
            with self.subTest(mask=mask):
                graph = nx.DiGraph()
                graph.add_nodes_from(vertices)
                graph.add_edges_from(edge for i, edge in enumerate(possible) if mask & (1 << i))
                depth = depths(graph)
                codes = [oracle_code(graph, depth, root) for root in graph if graph.in_degree(root)]
                expected = sum(a == b for a, b in combinations(codes, 2))
                actual = score(graph, depth)
                self.assertEqual(actual["pairs"], expected)
                self.assertEqual(actual["eligible_pairs"],
                                 sum(depth[u] == depth[v] for u, v in combinations(
                                     (node for node in graph if graph.in_degree(node)), 2)))
                relabeled = nx.relabel_nodes(graph, {v: f"vertex-{3 - v}" for v in vertices})
                self.assertEqual(score(relabeled, depths(relabeled))["pairs"], expected)

    def test_rewire_preserves_depth_and_directed_degrees(self):
        graph = nx.DiGraph([(0, 3), (1, 4), (2, 5), (3, 6), (4, 6), (2, 6)])
        depth = depths(graph)
        edges, accepted, proposed = rewire(frozenset(graph.edges), depth, 0, 120)
        rewired = nx.DiGraph()
        rewired.add_nodes_from(graph)
        rewired.add_edges_from(edges)
        self.assertGreater(accepted, 0)
        self.assertEqual(proposed, 120)
        self.assertEqual(depths(rewired), depth)
        self.assertEqual(dict(rewired.in_degree()), dict(graph.in_degree()))
        self.assertEqual(dict(rewired.out_degree()), dict(graph.out_degree()))
        self.assertEqual(Counter((v, depth[u]) for u, v in edges),
                         Counter((v, depth[u]) for u, v in graph.edges))


if __name__ == "__main__":
    unittest.main()

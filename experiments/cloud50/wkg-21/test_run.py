"""Exact small-state oracle for the experiment."""
import itertools
import unittest

import networkx as nx

from run import Graph


def oracle(nodes, edges):
    dag = nx.DiGraph()
    dag.add_nodes_from(nodes)
    dag.add_edges_from(edges)
    short_paths = set(edges)
    for a, b in itertools.permutations(nodes, 2):
        if any((a, m) in edges and (m, b) in edges for m in nodes):
            short_paths.add((a, b))
    diamonds = sum(
        a < b and {(u, a), (u, b), (a, w), (b, w)} <= edges
        and (a, b) not in short_paths and (b, a) not in short_paths
        for u, a, b, w in itertools.permutations(nodes, 4)
    )
    triangles = sum(nx.triangles(dag.to_undirected()).values()) // 3
    return dag, diamonds, triangles


class ExactOracle(unittest.TestCase):
    def test_all_four_vertex_dags_and_swaps(self):
        nodes = range(4)
        possible = list(itertools.permutations(nodes, 2))
        visited = 0
        for mask in range(1 << len(possible)):
            edges = [edge for i, edge in enumerate(possible) if mask & (1 << i)]
            dag, diamonds, triangles = oracle(nodes, set(edges))
            if not nx.is_directed_acyclic_graph(dag):
                continue
            visited += 1
            original = Graph(len(nodes), edges)
            self.assertEqual(original.diamonds(), diamonds)
            self.assertEqual(original.triangles, triangles)
            for i, j in itertools.combinations(range(len(edges)), 2):
                a, b = edges[i]
                c, d = edges[j]
                proposed = set(edges) - {edges[i], edges[j]} | {(a, d), (c, b)}
                changed, _, changed_triangles = oracle(nodes, proposed)
                legal = (
                    len(proposed) == len(edges) and proposed != set(edges)
                    and nx.is_directed_acyclic_graph(changed)
                )
                for band in (None, (triangles, triangles)):
                    graph = Graph(len(nodes), edges)
                    expected = legal and (band is None or changed_triangles == triangles)
                    self.assertEqual(graph.swap(i, j, band) == "accepted", expected)
                    after = proposed if expected else set(edges)
                    rebuilt = Graph(len(nodes), after)
                    self.assertEqual(set(graph.edges), after)
                    self.assertEqual(graph.out, rebuilt.out)
                    self.assertEqual(graph.inc, rebuilt.inc)
                    self.assertEqual(graph.adj, rebuilt.adj)
                    self.assertEqual(graph.triangles, rebuilt.triangles)
                    self.assertEqual(graph.degrees(), original.degrees())
                    self.assertEqual(graph.wedges(), original.wedges())
        self.assertEqual(visited, 543)

    def test_mediator_and_label_permutations(self):
        diamond = {(0, 1), (0, 2), (1, 3), (2, 3), (0, 3)}
        closed = diamond | {(1, 4), (4, 2)}
        for edges, count in ((diamond, 1), (closed, 0)):
            for labels in itertools.permutations(range(5)):
                graph = Graph(5, [(labels[a], labels[b]) for a, b in edges])
                self.assertEqual(graph.diamonds(), count)


if __name__ == "__main__":
    unittest.main()

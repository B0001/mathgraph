"""Finite exact oracle and masking checks for the blueprint role experiment."""
from fractions import Fraction
from itertools import combinations
import unittest

import networkx as nx

from run import degree_distance, predict, role_labels, wl_distance, wl_features


def oracle(graph):
    terminal = {}
    interior = set()
    for v in graph:
        incoming = any(dst == v for _, dst in graph.edges)
        outgoing = any(src == v for src, _ in graph.edges)
        terminal[v] = {
            (False, False): "background",
            (False, True): "source",
            (True, False): "sink",
            (True, True): "background",
        }[incoming, outgoing]
        if incoming and outgoing:
            interior.add(v)
    counts = dict.fromkeys(interior, 0)
    for s, source_role in terminal.items():
        if source_role != "source":
            continue
        for t, sink_role in terminal.items():
            if sink_role == "sink":
                paths = list(nx.all_simple_paths(graph, s, t))
                if paths:
                    for v in set.intersection(*(set(path[1:-1]) for path in paths)):
                        counts[v] += 1
    for v, count in counts.items():
        if count:
            terminal[v] = "bottleneck"
    return terminal, counts


def run_checks():
    edges = list(combinations(range(4), 2))
    mapping = {v: f"vertex {3 - v}" for v in range(4)}
    orientations = 0
    for mask in range(1 << len(edges)):
        graph = nx.DiGraph()
        graph.add_nodes_from(range(4))
        graph.add_edges_from(edge for i, edge in enumerate(edges) if mask & (1 << i))
        reduced = nx.transitive_reduction(graph)
        assert set(nx.transitive_closure_dag(graph).edges) == set(nx.transitive_closure_dag(reduced).edges)
        assert role_labels(reduced) == oracle(reduced)
        for arm_graph in (graph, reduced):
            renamed = nx.relabel_nodes(arm_graph, mapping)
            for actual, expected in zip(role_labels(renamed), role_labels(arm_graph), strict=True):
                assert actual == {mapping[v]: value for v, value in expected.items()}
            for v in arm_graph:
                signature = wl_features(arm_graph, v)
                assert signature == wl_features(renamed, mapping[v])
                # Reverse each subset of focal edges for which the result is a DAG.
                incident = list(arm_graph.in_edges(v)) + list(arm_graph.out_edges(v))
                for subset in range(1, 1 << len(incident)):
                    changed = arm_graph.copy()
                    for i, (src, dst) in enumerate(incident):
                        if subset & (1 << i):
                            changed.remove_edge(src, dst)
                            changed.add_edge(dst, src)
                    if nx.is_directed_acyclic_graph(changed):
                        assert signature == wl_features(changed, v)
                        assert changed.degree(v) == arm_graph.degree(v)
                        orientations += 1
    forward = nx.DiGraph([(0, 1)])
    backward = forward.reverse()
    assert wl_features(forward, 0) == wl_features(backward, 0)
    assert role_labels(forward)[0][0] == "source"
    assert role_labels(backward)[0][0] == "sink"
    return {
        "four_vertex_forward_edge_subsets": 1 << len(edges),
        "focal_orientation_checks": orientations,
        "status": "pass",
        "minimal_mask_collision": {
            "vertices": [0, 1], "focal": 0,
            "first_edges": [[0, 1]], "first_role": "source",
            "second_edges": [[1, 0]], "second_role": "sink",
        },
    }


class RoleChecks(unittest.TestCase):
    def test_exact_dags(self):
        self.assertEqual(run_checks()["four_vertex_forward_edge_subsets"], 64)

    def test_distance_and_voting(self):
        a = (2, ((("a", 1), ("b", 1)), (("a", 2),)))
        b = (1, ((("a", 1),), (("a", 1),)))
        self.assertEqual(wl_distance(a, b), Fraction(1))
        self.assertEqual(wl_distance(a, a), 0)
        self.assertEqual(wl_distance(a, (0, ((), ()))), 2)
        self.assertEqual(predict([3], [(2, "source"), (4, "sink")], degree_distance), ["sink"])
        self.assertEqual(
            predict([3], [(2, "source"), (4, "sink"), (2, "source")], degree_distance),
            ["source"],
        )


if __name__ == "__main__":
    unittest.main()

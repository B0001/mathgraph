"""Exact fixtures for distances, withheld adjacency and the empirical decision."""
from itertools import combinations, permutations

import networkx as nx

from run import NAMES, certify, diamond, distances, signature, trial, verdict


def test_roles_and_relabeling():
    joined = nx.DiGraph([(0, 1), (0, 2), (1, 3), (2, 3)])
    split = nx.DiGraph([(0, 1), (4, 2), (1, 3), (2, 3)])
    assert distances(signature(joined, 3), signature(split, 3)) == (0.0, 0.0)
    assert diamond(joined, 3)[0] and not diamond(split, 3)[0]
    mixed = joined.copy()
    mixed.add_edge(4, 1)
    assert distances(signature(joined, 3), signature(mixed, 3)) == (0.0, 0.5)
    relabel = {v: 11 - v for v in mixed}
    renamed = nx.relabel_nodes(mixed, relabel)
    for root in mixed:
        assert signature(mixed, root) == signature(renamed, relabel[root])
        edges = diamond(mixed, root)[0]
        assert {(relabel[u], relabel[v]) for u, v in edges} == set(diamond(renamed, relabel[root])[0])
    for u, v in [(0, 3), (1, 2)]:
        extra = joined.copy()
        extra.add_edge(u, v)
        assert not diamond(extra, 3)[0]


def test_four_vertex_oracle():
    choices = list(combinations(range(4), 2))
    for mask in range(64):
        graph = nx.DiGraph()
        graph.add_nodes_from(range(4))
        graph.add_edges_from(e for i, e in enumerate(choices) if mask & 1 << i)
        for root in graph:
            actual, _ = diamond(graph, root)
            expected = any(set(graph.edges) == {(a, b), (a, c), (b, root), (c, root)}
                           for a, b, c in permutations(set(graph) - {root}))
            assert bool(actual) == expected, (mask, root, actual)


def test_trials_and_decision():
    graphs = [nx.path_graph(5, create_using=nx.DiGraph) for _ in NAMES]
    row = trial(graphs, 0, 0)
    assert row == trial(graphs, 0, 0)
    assert row["candidates"] == 5 + 2 + len(row["branches"]) + sum(row["branches"])
    assert all(len(g) == 5 for g in graphs)
    rows = {p: {"delta": 2 / 16 if i < 4 else 1 / 16} for i, p in enumerate(NAMES)}
    both = [{"shared_diamond": True}] * 2
    assert verdict(rows, both)["verdict"] == "PASS"
    rows[NAMES[0]]["delta"] = 1 / 16
    assert verdict(rows, both)["verdict"] == "KILL"
    rows[NAMES[0]]["delta"] = 2 / 16
    assert verdict(rows, both[:1] + [{"shared_diamond": False}])["verdict"] == "KILL"
    labels = [dict(enumerate("ABCDE")) for _ in graphs]
    assert not certify(graphs, labels, [0, 1, 1, 2])["shared_diamond"]


def run_checks():
    test_roles_and_relabeling()
    test_four_vertex_oracle()
    test_trials_and_decision()
    return dict(four_vertex_forward_dags=64, rooted_diamond_checks=256,
                normalized_distance=True, relabeling=True, independent_witness_control=True,
                planted_trial_and_thresholds=True)

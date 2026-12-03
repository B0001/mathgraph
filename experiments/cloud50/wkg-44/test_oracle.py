"""Small exact checks, runnable without the blueprint corpus."""
from fractions import Fraction
from itertools import combinations, permutations
from math import isclose
import random

import networkx as nx

from study import baseline, entropy, exact_one_loss, layers, measure, reach, rewire


def run_checks():
    pairs = list(combinations(range(4), 2))
    for mask in range(64):
        graph = nx.DiGraph()
        graph.add_nodes_from(range(4))
        graph.add_edges_from(edge for i, edge in enumerate(pairs) if mask & (1 << i))
        # Enumerate every simple path independently of the graph routines.
        paths = [p for n in (2, 3, 4) for p in permutations(graph, n)
                 if all(graph.has_edge(a, b) for a, b in zip(p, p[1:]))]
        depths = [max((len(p) - 1 for p in paths if p[-1] == v), default=0) for v in graph]
        assert layers(graph) == [depths.count(d) for d in range(max(depths) + 1)]
        assert reach(graph) == len({(p[0], p[-1]) for p in paths})

    chain = nx.DiGraph([(0, 1), (1, 2)])
    diamond = nx.DiGraph([(0, 1), (0, 2), (1, 3), (2, 3)])
    assert exact_one_loss(chain) == Fraction(2, 3) and isclose(entropy(chain), 1)
    assert exact_one_loss(diamond) == Fraction(1, 5) and isclose(entropy(diamond), 0.75)
    # 10 edges distinguish rounding half-up, nested masks, and index pairing.
    graph = nx.DiGraph(combinations(range(5), 2))
    measured = measure(graph)
    labels = {v: 4 - v for v in graph}
    renamed = nx.relabel_nodes(graph, labels)
    assert isclose(entropy(graph), entropy(renamed))
    assert measured["masked_counts"] == [1, 1, 2]
    for seed, row in enumerate(measured["remaining_pairs"]):
        order = sorted(graph.edges)
        random.Random(seed).shuffle(order)
        for k, expected in zip([1, 1, 2], row):
            residual = renamed.copy()
            residual.remove_edges_from((labels[u], labels[v]) for u, v in order[:k])
            assert nx.transitive_closure_dag(residual).number_of_edges() == expected

    graph = nx.DiGraph([(0, 1), (0, 2), (1, 3), (2, 4), (3, 5), (4, 5)])
    reordered = nx.DiGraph()
    reordered.add_nodes_from(reversed(list(graph)))
    reordered.add_edges_from(graph.edges)
    assert baseline(reordered) == baseline(graph)
    control, accepted = rewire(graph, random.Random(0))
    assert accepted > 0 and nx.is_directed_acyclic_graph(control) and nx.is_weakly_connected(control)
    assert dict(control.in_degree) == dict(graph.in_degree)
    assert dict(control.out_degree) == dict(graph.out_degree)
    return dict(forward_four_vertex_DAGs=64, analytic_graphs=2, transported_masks=60,
                degree_preserving_null=True)


def test_oracles():
    run_checks()


if __name__ == "__main__":
    print(run_checks())

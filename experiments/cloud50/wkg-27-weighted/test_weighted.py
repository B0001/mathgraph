import itertools
import json
from pathlib import Path

import networkx as nx

from run import Complex, cycles_of, evaluate, msz_key, weights_of
from verify import (Q6, all_admissible_supports, geometry, maximum_packing, minimal,
                    minimum_fill, q6_minor, verify_case, verify_minor)


def test_cycle_canonicalization_and_baseline_key():
    graph = nx.Graph([(2, 3), (3, 1), (1, 2), (0, 1)])
    assert cycles_of(graph) == [(1, 2, 3)]
    assert msz_key(4, sorted(tuple(sorted(e)) for e in graph.edges), (1, 2, 3)) == 'K4_C3_1'


def test_exhaustive_and_seeded_weight_domains():
    small = list(weights_of(3, [(0, 1), (0, 2), (1, 2)], [0, 1, 2], 1))
    assert small[:2] == [('binary_exhaustive', 0, (0,)), ('binary_exhaustive', 1, (1,))]
    assert [(arm, seed) for arm, seed, _ in small[2:]] == [
        ('ternary_sample', seed) for seed in range(64)
    ]
    assert len(list(weights_of(7, [], [], 10))) == 1024 + 64
    edges = list(itertools.combinations(range(7), 2))
    large = list(weights_of(7, edges, [0, 1, 2], 35))
    assert len(large) == 128
    assert [arm for arm, _, _ in large] == ['binary_sample'] * 64 + ['ternary_sample'] * 64
    assert large[0][:2] == ('binary_sample', 0)
    assert large[0][2][:11] == (0, 1, 1, 0, 1, 0, 0, 1, 0, 0, 0)


def test_multiplicity_is_not_binary():
    g = Complex(3, [(0, 1), (0, 2), (1, 2)])
    row = evaluate(g, (0, 1, 2), (2,))
    assert (row['opt'], row['pack']) == (2, 2)
    assert len(set(row['packing_phis'])) == 1
    zero = evaluate(g, (0, 1, 2), (0,))
    assert (zero['opt'], zero['pack'], zero['method']) == (0, 0, 'zero_cost_certificate')


def test_gauged_minimal_supports_against_every_edge_cochain():
    graph = nx.complete_graph(5)
    g = Complex(len(graph), graph.edges)
    for cycle in [(0, 1, 2), (0, 2, 3, 1), (0, 1, 2, 3, 4)]:
        c = sum(1 << g.index[tuple(sorted(e))] for e in zip(cycle, cycle[1:] + cycle[:1]))
        masks = all_admissible_supports(len(g.edges), g.columns, c, [1] * g.m)
        assert tuple(d for d, _ in g.odd_supports(c)) == minimal(masks)
        for weights in [(1,) * g.m, tuple(j % 3 for j in range(g.m))]:
            row = g.score(c, g.odd_supports(c), weights)
            admissible = all_admissible_supports(len(g.edges), g.columns, c, weights)
            assert row['opt'] == minimum_fill(g.columns, weights, c)
            assert row['pack'] == maximum_packing(admissible, weights)


def test_q6_minor_by_contraction():
    assert maximum_packing(Q6, (1,) * 6) == 1
    assert maximum_packing(Q6, (2,) * 6) == 4
    assert all(any(member & (1 << j) == 0 for member in Q6) for j in range(6))
    pairs = [(1 << a) | (1 << b) for a, b in itertools.combinations(range(6), 2)]
    assert any(all(member & pair for member in Q6) for pair in pairs)
    minor = q6_minor({member | 64 for member in Q6}, (1,) * 7)
    assert minor['status'] == 'found'
    assert minor['steps'] == [('contract', 6)]


def test_reported_gap_and_all_local_moves():
    result = json.loads(Path(__file__).with_name('result.json').read_text())
    case = result['minimized_gap']
    assert verify_case(case) == {'opt': 2, 'pack': 1, 'admissible_supports': 4}
    verify_minor(case, result['q6_minor'])
    n, edges, cycle = (case[key] for key in ('n', 'edges', 'cycle'))
    weights = dict(zip(map(tuple, case['triangles']), case['weights']))
    ring = {tuple(sorted((a, b))) for a, b in zip(cycle, cycle[1:] + cycle[:1])}

    def audit(trial_edges, decreased=None):
        triangles, columns, boundary = geometry(n, trial_edges, cycle)
        w = [weights[t] - (t == decreased) for t in triangles]
        try:
            opt = minimum_fill(columns, w, boundary)
        except ValueError:  # No pair of half-subsets has the target boundary.
            return None
        masks = all_admissible_supports(len(trial_edges), columns, boundary, w)
        assert maximum_packing(masks, w) == opt
        return opt

    deletions = [audit(edges[:i] + edges[i+1:]) for i, e in enumerate(edges)
                 if tuple(e) not in ring]
    assert deletions.count(None) == 2
    assert deletions.count(2) == 5
    assert [audit(edges, t) for t, w in weights.items() if w] == [1] * 7

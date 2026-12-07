"""Independent replay. Run as a script: test_unit8.py ARTIFACT_DIR RESULT_JSON.

The replay never imports the scorer or SciPy. It reuses gx8's scorer-free
checker (cycle sets from cyclic orders of K_n subsets, triangle rebuilding,
certificate checks).
"""
from collections import Counter, defaultdict
import gzip
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from itertools import combinations
import json
from math import comb, factorial
from pathlib import Path
import sys

import networkx as nx

HERE = Path(__file__).resolve().parent
_spec = spec_from_file_location('unit7_replay', HERE.parent / 'wkg-27-unit7' / 'test_unit7.py')
unit7 = module_from_spec(_spec)
_spec.loader.exec_module(unit7)
graph_domain, check_row, ring = unit7.graph_domain, unit7.check_row, unit7.ring


def decode(path):
    graphs = []
    for line in path.read_bytes().split():
        g = nx.Graph()
        g.add_nodes_from(range(8))
        g.add_edges_from(nx.from_graph6_bytes(line).edges)
        graphs.append(g)
    return graphs


def coverage(graphs, n):
    """Pairwise nonisomorphic; Σ n!/|Aut| equals the number of labeled graphs."""
    buckets = defaultdict(list)
    for g in graphs:
        key = (sorted(d for _, d in g.degree), sorted(Counter(map(len, nx.find_cliques(g))).items()))
        bucket = buckets[repr(key)]
        assert len(g) == n and not any(nx.is_isomorphic(g, h) for h in bucket)
        bucket.append(g)
    labeled = sum(factorial(n) // sum(1 for _ in nx.isomorphism.GraphMatcher(g, g).isomorphisms_iter())
                  for g in graphs)
    assert labeled == 2 ** comb(n, 2)
    return labeled


def audit_log(path, graphs, summary, gap=None):
    counts, by_length, routes = Counter(), Counter(), Counter()
    with gzip.open(path, 'rt') as stream:
        rows = map(json.loads, stream)
        row = next(rows, None)
        for i, g in enumerate(graphs):
            counts['graphs_entered'] += 1
            index, columns, cycles = graph_domain(g)
            if cycles:
                assert row == dict(row, graph=i, cycles=len(cycles)) and 'cycle' not in row
                assert row['g6'] == nx.to_graph6_bytes(g, nodes=range(len(g)), header=False).decode().strip()
                row = next(rows, None)
            for cycle in cycles:
                assert row and (row['graph'], tuple(row['cycle'])) == (i, cycle)
                rep, perm = tuple(row['rep']), row['permutation']
                assert rep <= cycle and sorted(perm) == list(range(len(g)))
                assert all(g.has_edge(perm[a], perm[b]) for a, b in index)
                assert ring(tuple(perm[v] for v in rep)) == ring(cycle)
                outcome = check_row(index, columns, cycle, row)
                counts[outcome] += 1
                counts['cycles'] += 1
                counts['representatives'] += int(rep == cycle)
                by_length[str(len(cycle))] += 1
                if rep == cycle:
                    routes[row['route']] += 1
                row = next(rows, None)
                if outcome == 'gap':
                    assert gap and (gap['graph'], tuple(gap['cycle'])) == (i, cycle) and row is None
                    break
            if counts['gap']:
                break
        assert row is None
    assert counts == summary['counts'] and by_length == summary['by_length']
    assert routes == summary['routes']
    return counts, routes


def audit(art, result):
    assert sha256((art / 'order8.g6').read_bytes()).hexdigest() == result['graphs_sha256']
    graphs = decode(art / 'order8.g6')
    assert len(graphs) == 12346 and coverage(graphs, 8) == result['labeled_graphs_covered']
    domain = sum(len(graph_domain(g)[2]) for g in graphs)
    assert domain == result['order8']['planned']['cycles']
    out = dict(planned_cycles=domain)
    for name, key, family in (('gx8-replay', 'gx8_replay', nx.graph_atlas_g()), ('cases', 'order8', graphs)):
        path = art / f'{name}.jsonl.gz'
        assert sha256(path.read_bytes()).hexdigest() == result[f'{name.replace("-", "_")}_sha256']
        gap = result.get('gap', {}).get('original') if key == 'order8' else None
        out[key] = audit_log(path, family, result[key], gap)
    if result['verdict'] == 'EXHAUSTIVE PASS':
        assert out['gx8_replay'][0]['cycles'] == 41839 and out['gx8_replay'][0]['equal'] == 34286
        assert out['order8'][0]['cycles'] == domain and not out['order8'][0]['gap']
        assert result['timeouts'] == 0
    return out


def _run():
    spec = spec_from_file_location('unit8', HERE / 'run.py')
    run = module_from_spec(spec)
    spec.loader.exec_module(run)
    return run


def test_generator_and_coverage_certificate():
    run = _run()
    three = [run.standard(3, g.edges) for g in nx.graph_atlas_g() if len(g) == 3]
    four = run.classes(run.extend(three, 4))
    assert len(four) == 11 and run.certify(four, 4) == coverage(four, 4) == 64
    try:
        coverage(four[1:], 4)
    except AssertionError:
        pass
    else:
        raise AssertionError('missing class not detected')


def test_shortcut_polygon_and_residual_routes():
    run = _run()
    wheel = nx.wheel_graph(6)  # hub 0, rim 1..5: rim has no chords, OPT = 5 > L-2 = 3
    k5 = nx.complete_graph(5)
    for graph, cycle, route, opt in ((k5, (0, 1, 2, 3, 4), 'polygon', 3),
                                     (wheel, (1, 2, 3, 4, 5), 'joint', 5)):
        g = run.Geometry(graph.edges)
        phis = g.shortcut(cycle, len(graph))
        index, columns, _ = graph_domain(graph)
        row = g.score(cycle, Counter(), len(graph))
        assert (row['route'], row['opt'], row['pack']) == (route, opt, opt)
        assert check_row(index, columns, cycle, row) == 'equal'
        used = 0
        for p in phis:  # L-2 disjoint nonempty odd supports on a fillable cycle
            support = {j for j, col in enumerate(columns) if (p & col).bit_count() % 2}
            assert support and not used & sum(1 << j for j in support)
            used |= sum(1 << j for j in support)
    assert run.Geometry(wheel.edges).polygon((1, 2, 3, 4, 5)) is None


if __name__ == '__main__':
    art, result = Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text())
    print(json.dumps(audit(art, result), sort_keys=True))

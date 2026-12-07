"""Independent certificate replay. Run as a script on cases.jsonl and result.json."""
from collections import Counter
from functools import lru_cache, reduce
from hashlib import sha256
from itertools import combinations, permutations
import json
from operator import xor
from pathlib import Path
import sys

import networkx as nx


@lru_cache(maxsize=None)
def possible_cycles(n):
    """All canonically oriented cyclic orders on subsets of a complete graph."""
    bit = {pair: 1 << i for i, pair in enumerate(combinations(range(n), 2))}
    cycles = []
    for length in range(3, n + 1):
        for first, *others in combinations(range(n), length):
            for tail in permutations(others):
                if tail[0] < tail[-1]:
                    cycle = (first, *tail)
                    mask = sum(bit[tuple(sorted(pair))] for pair in zip(cycle, cycle[1:] + cycle[:1]))
                    cycles.append((cycle, mask))
    return sorted(cycles)


def graph_domain(g):
    edges = sorted(tuple(sorted(e)) for e in g.edges)
    complete = sum(1 << i for i, e in enumerate(combinations(range(len(g)), 2))
                   if g.has_edge(*e))
    cycles = [c for c, m in possible_cycles(len(g)) if m & complete == m]
    index = {e: 1 << i for i, e in enumerate(edges)}
    columns = []
    for triple in combinations(sorted(g), 3):
        pairs = list(combinations(triple, 2))
        if all(e in index for e in pairs):
            columns.append(sum(index[e] for e in pairs))
    return index, columns, cycles


def ring(cycle):
    return {frozenset(pair) for pair in zip(cycle, cycle[1:] + cycle[:1])}


def check_row(index, columns, cycle, row):
    target = sum(index[tuple(sorted(e))] for e in zip(cycle, cycle[1:] + cycle[:1]))

    def odd_support(p):
        assert 0 <= p < 1 << len(index) and (p & target).bit_count() % 2 == 1
        return {j for j, col in enumerate(columns) if (p & col).bit_count() % 2}

    if row['opt'] is None:
        assert row['pack'] is None and not odd_support(row['obstruction'])
        return 'unfillable'
    fill = row['fill']
    assert 0 < fill < 1 << len(columns) and fill.bit_count() == row['opt']
    assert reduce(xor, (col for j, col in enumerate(columns) if fill >> j & 1), 0) == target
    used = set()
    assert len(row['phis']) == row['pack'] <= row['opt']
    for p in row['phis']:
        support = odd_support(p)
        assert support and used.isdisjoint(support)
        used.update(support)
    return 'equal' if row['pack'] == row['opt'] else 'gap'


def audit(path, result):
    """Audit full pass coverage and partial logs up to their reported stopping case."""
    complete = result['verdict'] == 'EXHAUSTIVE PASS'
    assert sha256(path.read_bytes()).hexdigest() == result['cases_sha256']
    search = Counter()
    by_n = {}
    control_hamiltonian = {}
    representatives = 0
    opt_hist = Counter()
    controls = {t['atlas']: Counter() for t in result['controls'].values()}
    first_gap = None
    with path.open() as stream:
        rows = map(json.loads, stream)
        row = next(rows, None)
        for i, g in enumerate(nx.graph_atlas_g()):
            counts = by_n.setdefault(str(len(g)), Counter())
            counts['graphs_entered'] += 1
            index, columns, cycles = graph_domain(g)
            for cycle in cycles:
                if first_gap and i not in controls:
                    break
                if row is None and not complete and 'error' in result:
                    break
                assert row and (row['atlas'], tuple(row['cycle'])) == (i, cycle)
                assert row['control_only'] == bool(first_gap)
                rep = tuple(row['rep'])
                perm = row['permutation']
                assert rep <= cycle and sorted(perm) == list(range(len(g)))
                assert all(g.has_edge(perm[a], perm[b]) for a, b in index)
                image = tuple(perm[v] for v in rep)
                assert ring(image) == ring(cycle)
                outcome = check_row(index, columns, cycle, row)
                if not first_gap:
                    search[outcome] += 1
                    counts[outcome] += 1
                    counts['cycles'] += 1
                    counts['representatives'] += int(rep == cycle)
                    representatives += int(rep == cycle)
                    if outcome == 'gap':
                        assert result['gap']['original']['atlas'] == i
                        assert tuple(result['gap']['original']['cycle']) == cycle
                        first_gap = (i, cycle)
                    if len(g) == 7 and outcome == 'equal':
                        opt_hist[row['opt']] += 1
                if i in controls:
                    controls[i][outcome] += 1
                    if len(cycle) == len(g) and outcome == 'equal':
                        control_hamiltonian.setdefault(i, Counter())[row['opt']] += 1
                row = next(rows, None)
        assert row is None
    assert bool(first_gap) == (result['verdict'] == 'FALSIFIED')
    for outcome in ('equal', 'gap', 'unfillable'):
        assert sum(c.get(outcome, 0) for c in result['by_n'].values()) == search[outcome]
    assert sum(c.get('representatives', 0) for c in result['by_n'].values()) == representatives
    for t in result['controls'].values():
        assert controls[t['atlas']] == t['counts']
    if complete:
        assert by_n == result['by_n']
        assert (search['equal'], search['unfillable'], search['gap']) == (34286, 7553, 0)
        assert result['timeouts'] == 0 and result['msz_comparisons'] == 2151
    return dict(search=search, representatives=representatives, seven_vertex_opt=opt_hist,
                control_hamiltonian_equal_by_opt=control_hamiltonian)


def test_independent_domain_includes_chorded_cycles_and_isolates():
    graph = nx.complete_graph(4)
    graph.add_node(4)
    _, _, cycles = graph_domain(graph)
    assert Counter(map(len, cycles)) == {3: 4, 4: 3}
    assert (0, 1, 2, 3) in cycles
    assert len(possible_cycles(7)) == 1172


def test_certificates_detect_corruption():
    import pytest
    index, columns, _ = graph_domain(nx.complete_graph(4))
    cycle = (0, 1, 2, 3)
    row = dict(fill=5, opt=2, pack=2, phis=[index[(0, 1)], index[(2, 3)]])
    assert check_row(index, columns, cycle, row) == 'equal'
    with pytest.raises(AssertionError):
        check_row(index, columns, cycle, dict(row, phis=row['phis'][:1] * 2))
    with pytest.raises(AssertionError):
        check_row(index, columns, cycle, dict(row, fill=6))
    index, columns, _ = graph_domain(nx.cycle_graph(4))
    assert check_row(index, columns, cycle, dict(opt=None, pack=None, obstruction=1)) == 'unfillable'


def test_different_orbits_of_equal_length_and_transport():
    import importlib.util
    spec = importlib.util.spec_from_file_location('unit7', Path(__file__).with_name('run.py'))
    run = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(run)
    graph = nx.complete_graph(4)
    graph.add_edge(0, 4)
    aut = list(nx.isomorphism.GraphMatcher(graph, graph).isomorphisms_iter())
    cycle = (0, 1, 2)
    images = run.orbit(cycle, aut)
    assert set(images) == {(0, 1, 2), (0, 1, 3), (0, 2, 3)}
    g = run.Geometry(graph.edges)
    row = g.score(cycle, Counter())
    index, columns, _ = graph_domain(graph)
    for image, perm in images.items():
        assert check_row(index, columns, image, g.transport(row, perm)) == 'equal'


if __name__ == '__main__':
    print(json.dumps(audit(Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text())),
                     sort_keys=True))

"""Independent small-domain gates for mathgraph-3cfx."""

import itertools
import json
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import seven


def test_counts_against_nauty():
    for n in (4, 5):
        for d in (0, n-2):
            graphs = subprocess.check_output(['geng', '-q', f'-d{d}', str(n)], text=True)
            totals = [0, 0]
            for g in graphs.splitlines():
                pairs = seven.edges(g)
                expected = seven.burnside(pairs, seven.automorphisms(n, pairs))
                for i, oriented in enumerate((True, False)):
                    count = 0
                    for arcs in seven.direct(g, oriented, float('inf')):
                        assert {tuple(sorted(e)) for e in arcs} == pairs
                        count += 1
                    assert count == expected[i]
                    totals[i] += count
            assert tuple(totals) == seven.global_counts(n, d)


def test_reverse_arc_monotonicity():
    for n in range(1, 5):
        pairs = list(itertools.permutations(range(n), 2))
        table = {}
        for mask in range(1 << len(pairs)):
            arcs = frozenset(e for i, e in enumerate(pairs) if mask >> i & 1)
            b = seven.run.betti(n, arcs, kmax=1)
            table[arcs] = [b[2][1], b[3][1]] + [
                seven.run.link_classes(n, arcs, u) for u in range(n)]
        for arcs, before in table.items():
            for a, b in arcs:
                if (b, a) not in arcs:
                    after = table[arcs | {(b, a)}]
                    assert all(y <= x for x, y in zip(before, after))


def test_evidence_and_dense_extremizer():
    """Audit the saved totals and certify the lower bound without run.betti."""
    evidence = json.loads((seven.ROOT / 'results/mathgraph-3cfx.json').read_text())
    rows = evidence['supports']
    assert len(rows) == 29
    assert evidence['verdict'] == 'PASS' and evidence['link_failures'] == 0
    totals = [sum(r[k] for r in rows) for k in ('orientations', 'digraphs')]
    assert totals == [evidence['orientations'], evidence['digraphs']]
    assert totals == evidence['global_burnside'] == [303453, 320628607]
    assert sum(r['labelled_covered'] for r in rows) == evidence['labelled_covered'] == 6717440
    for row in rows:
        assert row['labelled_covered'] == 2**row['edges']
        for hist in [row['min_link'], *row['beta1'].values()]:
            assert sum(hist.values()) == row['orientations']
    assert max(int(k) for r in rows for k in r['min_link']) == 2

    for p in ('2', '3'):
        assert max(int(k) for r in rows for k in r['beta1'][p]) == evidence['dense_max_beta1'][p] == 4
        arcs = set(map(tuple, evidence['dense_argmax'][p]))
        assert len(arcs) == 14 and all(0 <= i < 7 and 0 <= j < 7 and (j, i) not in arcs for i, j in arcs)
        # Minimum degree four implies connectivity. Thus cycle dimension 14-7+1=8.
        assert all(sum(v in e for e in arcs) == 4 for v in range(7))
        paths = [(a, b, c) for a, b in arcs for x, c in arcs if b == x]
        assert len({(a, c) for a, b, c in paths}) == len(paths)  # no squares
        triangles = [(a, b, c) for a, b, c in paths if (a, c) in arcs]
        # Four boundary vectors with a private shortcut coordinate each.
        assert len(triangles) == 4
        assert {(a, c) for a, b, c in triangles}.isdisjoint(
            {e for a, b, c in triangles for e in [(a, b), (b, c)]})

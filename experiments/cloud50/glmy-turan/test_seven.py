"""Independent small-domain gates for mathgraph-3cfx."""

import itertools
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

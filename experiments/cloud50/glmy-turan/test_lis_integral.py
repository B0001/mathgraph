"""Small independent checks of the LiS cycle criterion."""

import itertools
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lis
import lis_integral as integral
import run
from test_lis import dicycle, labelled, rotational


def test_labelled_through_four():
    for n in range(1, 5):
        for arcs in labelled(n, range(4)):
            if not lis.is_lis(n, arcs):
                continue
            _, g = integral.ranks(n, arcs)
            assert all(b[1] == g for b in run.betti(n, arcs, integral.PRIMES, kmax=1).values())
            if not lis.is_strong(n, arcs):
                continue
            out, inn = lis.adjacency(n, arcs)
            f = integral.certificate(set(range(n)), out, inn)
            assert (f is not None) == bool(g)
            if f:
                check_certificate(n, arcs, f)


def check_certificate(n, arcs, f):
    assert set(f) == set(arcs) | {(v, u) for u, v in arcs}
    for u, v in arcs:
        assert f[u, v] == -f[v, u]
        for w in range(n):
            if (v, w) in arcs and (u, w) in arcs:
                assert f[u, v] + f[v, w] == f[u, w]
    cycles = integral.induced_cycles(range(n), *lis.adjacency(n, arcs))
    weights = {abs(sum(f[c[i - 1], v] for i, v in enumerate(c))) for c in cycles}
    assert 1 in weights and weights <= {0, 1}


def test_insertions_and_rotations():
    for n in (5, 7, 9):
        arcs = rotational(n)
        f = integral.certificate(set(range(n)), *lis.adjacency(n, arcs))
        check_certificate(n, arcs, f)
        assert integral.ranks(n, arcs) == (1, 1)


def test_external_predecessor_clique():
    cycle = dicycle(3)
    # An attached digon with one predecessor preserves H1. A common sink kills it.
    attached = cycle + [(0, 3), (0, 4), (3, 4), (4, 3)]
    assert lis.is_lis(5, attached)
    assert integral.ranks(5, attached) == (1, 1)
    assert integral.ranks(6, attached + [(i, 5) for i in range(3)]) == (1, 0)
    assert integral.ranks(6, cycle + [(a + 3, b + 3) for a, b in cycle]) == (2, 2)


def test_cycle_enumerator_excludes_disjoint_unions_and_chords():
    for arcs in (dicycle(3) + [(3, 4), (4, 5), (5, 3)], dicycle(6) + [(0, 3)]):
        out, inn = lis.adjacency(6, arcs)
        expected = set()
        for k in range(3, 7):
            for seq in itertools.permutations(range(6), k):
                if seq[0] == min(seq) and {(a, b) for a, b in arcs if a in seq and b in seq} == {
                        (seq[i - 1], v) for i, v in enumerate(seq)}:
                    expected.add(seq)
        assert set(map(tuple, integral.induced_cycles(range(6), out, inn))) == expected

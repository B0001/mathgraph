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


def test_only_a_nonzero_triangle_can_kill_the_generator():
    # A -> b -> c -> A with A itself cyclic. The first trial (A) must fail.
    base = dicycle(3) + [(3, 4)] + [(v, 3) for v in range(3)] + [(4, v) for v in range(3)]
    f = integral.certificate(set(range(5)), *lis.adjacency(5, base))
    check_certificate(5, base, f)
    assert sum(f[e] for e in dicycle(3)) == 0
    assert abs(f[0, 3] + f[3, 4] + f[4, 0]) == 1
    for clique, rank in [((0, 1, 2), 1), ((0, 3, 4), 0)]:
        arcs = base + [(v, 5) for v in clique]
        assert lis.is_lis(6, arcs)
        assert integral.ranks(6, arcs) == (1, rank)
        assert all(b[1] == rank for b in run.betti(6, arcs, integral.PRIMES, kmax=1).values())


def test_census_stops_before_next_order_on_bad_count_or_witness(monkeypatch):
    import pytest

    def first_order(n, *_):
        assert n == 2
        yield [(0, 1)]

    monkeypatch.setattr(lis, "stream", first_order)
    with pytest.raises(RuntimeError, match="L2 count gate"):
        integral.census({"domains": {}}, {"L2": {"count": 2}})

    monkeypatch.setattr(integral, "ranks", lambda n, arcs: (0, 1))
    result = {"domains": {}}
    assert integral.census(result, {}) == "FALSIFIED"
    assert result["witness"]["arcs"] == [(0, 1)]
    assert result["witness"]["oracle_D_G"] == {p: [0, 0] for p in integral.PRIMES}

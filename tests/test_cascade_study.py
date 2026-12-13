"""Building blocks of the mathgraph-1qqh study (numpy only)."""
import itertools
import math

import numpy as np

from mathgraph.discovery import cascade as cs, cascade_study as st, fermionic_floor as ff, verify_cascade as vc


def test_ibm_strings_match_cascade_fermion_convention():
    x = np.arange(1 << 6)
    pairs = [((1,), (4,)), ((0, 3), (2, 5)), ((1, 5), (0, 2)), ((2, 4), (1, 3))]
    for I, J in pairs:
        # A_I^dag A_J in cascade.ladder order: a+_{I0} a+_{I1} a_{J1} a_{J0}, then its adjoint string.
        fwd = [[1, i] for i in I] + [[0, j] for j in reversed(J)]
        adj = [[1, j] for j in J] + [[0, i] for i in reversed(I)]
        for c in (1., -1.):
            g, f = st.group_term([fwd, adj], [c, c]), cs.fermion(I, J, c)
            assert g.mask == f.mask
            assert np.array_equal(g.o(x), f.o(x)) and not np.any(g.d(x))
    diag = st.group_term([[[1, 4], [1, 1], [0, 4], [0, 1]]], [1.])
    assert diag.mask == 0
    # a+_4 a+_1 a_4 a_1 = -n_4 n_1
    assert np.array_equal(diag.d(x).real, -((x >> 4 & 1) * (x >> 1 & 1)))


def test_projector_rule_and_public_rule():
    F = 0b0101
    projector = ((), (), 1., (0,), (1,))
    assert not st.rails_or_touched(projector, ~F, F)
    assert st.rails_or_touched(projector, ~F | 1, F | 1)
    hop = ((1,), (0,), 1., (), ())
    assert st.rails_or_touched(hop, ~F, F) == cs.rails(hop, ~F, F)
    assert st.intersects_both(((0, 1), (), 1., (), ()), ~F, F)
    assert not st.intersects_both(((0, 2), (), 1., (), ()), ~F, F)


def test_markov_chain_is_the_ensemble_cascade():
    part = cs.vacuum_partition(*cs.small_integrals([cs.SEED, 3]))
    F, lam = 0b0101, sum(abs(t[2]) for t in part)
    basis = np.arange(16)
    pos = np.arange(16)
    p = cs.weights(part)
    a, b, w = [], [], []
    for (I, J, c, _, _), pj in zip(part, p):
        if I != J:
            ex = ff.excitation(I, J, c, basis, pos)
            a.append(ex.src), b.append(ex.dst), w.append(np.full(len(ex.src), pj))
    a, b, w = map(np.concatenate, (a, b, w))
    for N in (1, 2, 3):
        theta = lam * .5 / N
        _, C, _ = cs.ensemble(part, F, N, theta)
        pooled = st.chain(a, b, w, 16, F, theta, N, steps=2)
        want = np.zeros(16)
        want[F] += .5
        for k, v in C.items():
            want[k] += v / 2
        assert np.abs(pooled - want).max() <= 1e-12


def cell(rule, N, E1=0., E2=0., noise=0., dC=0., dS=0.):
    return dict(partition="V", rule=rule, N=N, E1=E1, E2=E2, noise_tv=noise, det_dE_C=dC, str_dE_C=dC,
                det_dE_S=[dS] * 3, str_dE_S=[0.] * 3)


def test_decision_rules():
    good = [cell(r, n) for r, n in itertools.product(("plain", "effective"), vc.PRIMARY_N)]
    strong = [dict(tv=.5, det_dE=0.)] * 3
    assert vc.h1(good) == "cascade-equivalent at hardware depth"
    assert vc.h2(good, strong) == "sign-blind"
    assert vc.h2(good, [dict(tv=.1, det_dE=1e-3)] * 3) == "uninformative"
    assert vc.h1(good[:-1] + [cell("plain", 25, E1=.21)]) == "not equivalent"
    assert vc.h1(good[:-1] + [cell("plain", 25, E1=.1)]) == "mixed"
    assert vc.h2(good[:-1] + [cell("plain", 25, dS=-1.7e-3)], strong) == "not sign-blind"
    assert vc.h2(good[:-1] + [cell("plain", 25, E2=.08, noise=.05)], strong) == "sign-blind"
    assert vc.h2(good[:-1] + [cell("plain", 25, E2=.08, noise=.03)], strong) == "mixed"
    assert math.isclose(vc.LARGE, 1.6e-3) and math.isclose(vc.SMALL, 5e-4)

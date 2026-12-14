"""Fast checks for the path-mask theorem and its weighted T6 counterexample."""

from itertools import product
from math import pi

import numpy as np
import pytest

from mathgraph.discovery import cascade as c
from mathgraph.discovery import fermionic_floor as ff
from mathgraph.discovery import naphthalene_floor as nf


def dense_law(steps, F, n, *, law=False):
    strings, values = c.evolve(steps, F, law=law)
    result = np.zeros(1 << n, dtype=values.dtype)
    result[strings] = values
    return result


def test_fermionic_signs_including_spectators_and_shared_indices():
    pool = c.fermion_pool(4, np.random.default_rng([c.SEED, 0]), full=False)
    basis = np.arange(16)
    for _, _, _, specs in pool.items:
        for I, J, coeff, occupied, empty in specs:
            excitation = ff.excitation(I, J, coeff, basis, basis, occupied, empty)
            src, dst, sign = excitation.entries()
            expected = np.zeros((16, 16))
            expected[dst, src] = coeff * sign
            np.testing.assert_array_equal(c.matrix(c.fermion(I, J, coeff, occupied, empty), 4), expected)


def test_hermitian_blocks_and_phase_blindness():
    hop = c.fermion((0,), (1,), 1 - 2j)
    h = c.merge(hop, c.fermion((0,), (0,), 0.8))
    H = c.matrix(h, 2)
    np.testing.assert_array_equal(H, H.conj().T)
    eigenvalues, eigenvectors = np.linalg.eigh(H)
    phi = np.array([0.4, -0.7, 1.3, 9.2])
    for theta in (0, *c.ANGLES):
        expected = (eigenvectors * np.exp(-1j * theta * eigenvalues)) @ eigenvectors.conj().T
        gate = c.gate(h, theta, 2)[0]
        np.testing.assert_allclose(gate, expected, atol=c.TOL, rtol=0)
        phased = c.gate(c.phased(h, phi), theta, 2)[0]
        np.testing.assert_allclose(c.abs2(gate), c.abs2(phased), atol=c.TOL, rtol=0)
        np.testing.assert_allclose(c.abs2(gate), c.abs2(c.gate(-h, theta, 2)[0]), atol=c.TOL, rtol=0)
    np.testing.assert_array_equal(c.matrix(c.pauli("YZ"), 2), c.pauli_dense("YZ"))
    with pytest.raises(ValueError, match="masks differ"):
        c.merge(c.pauli("XI"), c.pauli("IX"))


def test_independent_masks_and_pattern_fibers():
    steps = [(c.pauli("XI"), pi / 2), (c.pauli("IX"), 0.3), (c.pauli("ZZ"), 1.1)]
    assert c.structure(steps, 0) == ([0, 1], 2, 0)
    np.testing.assert_allclose(c.abs2(dense_law(steps, 0, 2)), dense_law(steps, 0, 2, law=True), atol=c.TOL)
    endpoints, amplitudes, patterns = c.patterns(steps, 0)
    assert set(endpoints) == set(patterns) == {0, 1, 2, 3}
    for b, a in zip(endpoints, amplitudes, strict=True):
        np.testing.assert_allclose(c.coset(steps, 0, int(b)), [a], atol=c.TOL)


class FixedRng:
    def __init__(self, values):
        self.values = iter(values)

    def random(self):
        return next(self.values)

    def choice(self, n, p):
        return next(self.values)


def test_rejection_sampler_rejects_cancelled_endpoint():
    hop = c.fermion((1,), (0,))
    steps = [(hop, pi / 4), (-hop, pi / 4)]
    assert c.structure(steps, 1) == ([0, 1], 1, 1)
    P = c.abs2(dense_law(steps, 1, 2))
    C = dense_law(steps, 1, 2, law=True)
    np.testing.assert_allclose(P, [0, 1, 0, 0], atol=c.TOL, rtol=0)
    np.testing.assert_allclose(C, [0, 0.5, 0.5, 0], atol=c.TOL, rtol=0)
    np.testing.assert_allclose(C * c.acceptance_probability(P, C, 1), P / 2, atol=c.TOL, rtol=0)
    assert c.sample(steps, 1, FixedRng([0.1, 0.9, 0.5, 0.9, 0.9, 0.2])) == (1, 2)


def test_weighted_t6_counterexample_and_corrected_random_directions():
    witness = c.weighted_t6_counterexample()
    assert witness["confirmed"]
    assert witness["exact"]["P"] == [0, 1]
    assert witness["exact"]["actual_C"] == ["1/2", "1/2"]
    assert witness["exact"]["C_with_printed_q"] == [1, 0]

    X = c.pauli("X", 0.5)
    terms, angles = [X, c.pauli("Z"), c.pauli("Y", 2), X], [pi / 2, 0.6, 0.75, pi / 7]
    steps = list(zip(terms, angles, strict=True))
    expected = dense_law(steps, 0, 1, law=True)
    averaged = sum(
        c.abs2(dense_law([(term, angle * sign) for (term, angle), sign in zip(steps, signs, strict=True)], 0, 1))
        for signs in product((-1, 1), repeat=len(steps))
    ) / 2**len(steps)
    matrices = np.array([[c.gate(term, angle, 1)[0] for term, angle in steps]])
    masks = np.array([[term.mask for term in terms]])
    np.testing.assert_allclose(averaged, expected, atol=c.TOL, rtol=0)
    np.testing.assert_allclose(c.average_directions(matrices, masks, np.array([[[1.], [0.]]]))[0, 0],
                               averaged, atol=c.TOL, rtol=0)


def test_effective_draw_tracks_all_modes_and_keeps_full_partition_angle():
    diagonal = ((2,), (2,), 5., (), ())
    hop = ((1,), (0,), -3., (2,), (3,))
    part = [diagonal, hop]
    assert c.draw(part, 2, FixedRng([0, 1, 0]), F=1, accept=c.oriented).tolist() == [1, 0]
    assert c.draw(part, 0, FixedRng([]), F=1, accept=c.rails).size == 0
    assert c.circuit(part, [], 0.3) == []
    term, theta = c.circuit(part, [1], 0.25, k=2)[0]
    assert theta == 4
    assert term.mask == 3
    assert term.o(0b0101) == -1
    assert c.scramble_signs(part, [1, -1])[1][2] == 3.
    with pytest.raises(ValueError, match="expected one real sign"):
        c.scramble_signs(part, [1])
    crossed = ((0, 1), (2, 3), 1., (), ())
    assert c.rails(crossed, ~0b0110, 0b0110)
    assert not c.oriented(crossed, ~0b0110, 0b0110)


def test_even_nullity_explains_the_triangle_and_drives_the_parity_sampler():
    triangle = [(c.fermion((1,), (0,)), pi / 4), (c.fermion((2,), (1,)), pi / 4), (c.fermion((0,), (2,)), pi / 4)]
    square = [(c.fermion(((k + 1) % 4,), (k,)), pi / 4) for k in range(4)]
    for steps, nullities in ((triangle, (1, 0)), (square, (1, 1))):
        K, _, nu = c.structure(steps, 1)
        assert (nu, c.even_nullity(steps, K)) == nullities
    np.testing.assert_allclose(c.abs2(dense_law(triangle, 1, 3)), dense_law(triangle, 1, 3, law=True),
                               atol=c.TOL, rtol=0)
    # At nu_e = 0 the parity sampler accepts every proposal.
    assert c.sample(triangle, 1, FixedRng([0.9, 0.9, 0.9, 0.99]), parity=True) == (1, 1)
    imaginary = c.build([("XI", "pi/4"), ("IX", "pi/4"), ("XY", "pi/4")])
    with pytest.raises(ValueError, match="hypotheses"):
        c.sample(imaginary, 0, FixedRng([0.9, 0.9, 0.9]), parity=True)
    part = [((1,), (0,), 1., (), ()), ((2,), (1,), -2., (), ()), ((0,), (2,), 1.5, (), ())]
    P, C, bad, bad_e = c.ensemble(part, 1, 3, 0.7, parity=True)
    assert bad_e < bad and c.tv(P, C) <= bad_e + c.TOL


def test_printed_r1_witnesses_and_corrected_parity_formula():
    printed = c.case_record(c.build([("X", "pi/4"), ("X", "pi/4")]), 0)
    np.testing.assert_allclose([printed["P"]["0"], printed["literal_P"]["0"]], [0, 1], atol=c.TOL)
    gated = c.build([([((2,), (3,), 1., (), ())], "pi/4"),
                     ([((1,), (0,), 1., (2,), ()), ((0,), (0,), 2., (), (2,))], "pi/4"),
                     ([((0, 3), (1, 2), 1., (), ())], "pi/4")])
    assert all(c.printed_r1(t, 4) for t, _ in gated) and not c.real_offdiagonal(gated[1][0], 4)
    record = c.case_record(gated, 0b1001)
    assert record["nu_e"] == 0 and record["max_abs_P_minus_C"] > 0.35 and record["max_imag_rho"] > 0.49

    pool = c.r1_pool(c.pauli_pool(2))
    assert len(pool.items) == 6
    m = c.parity_exhaustive(pool, lengths=(0, 1, 2, 3), angles=(1.1, 12.373))
    s = c.parity_seeded(25)
    for metrics in (m, s):
        for key, value in metrics.items():
            if key.startswith("max_") and not key.startswith("max_desc_"):
                assert value <= (c.TOL_T1 if key.endswith(("_vs_dense", "_vs_eigh")) else c.TOL), key
            elif key.startswith("n_bad_"):
                assert value == 0, key
    assert m["n_nu_positive_nue_zero"] > 0 and s["n_literal_formula_wrong"] > 0


def string(actions, n):
    a = c.annihilators(n)
    return np.linalg.multi_dot([np.eye(1 << n)] + [a[m].T if dag else a[m] for dag, m in actions])


def test_ibm_groups_match_dense_operator_strings():
    groups = [
        # two pairings on one mode set; the second adjoint is written unsorted
        [([[1, 3], [1, 1], [0, 2], [0, 0]], .3), ([[1, 2], [1, 0], [0, 3], [0, 1]], .3),
         ([[1, 3], [1, 0], [0, 2], [0, 1]], -.7), ([[1, 1], [1, 2], [0, 0], [0, 3]], -.7)],
        [([[1, 1], [1, 0], [0, 1], [0, 0]], -.2)],
        [([[1, 2], [0, 0]], .5), ([[1, 0], [0, 2]], .5)],
        [([[1, 3], [1, 1], [0, 1], [0, 0]], .1), ([[1, 0], [1, 1], [0, 1], [0, 3]], .1)],
    ]
    for terms in groups:
        group = dict(terms=terms)
        expected = sum(np.sign(coeff) * string(actions, 4) for actions, coeff in terms)
        np.testing.assert_allclose(c.matrix(c.ibm_generator(group), 4), expected, atol=c.TOL, rtol=0)
    # Members 1 and 2 hold the smaller canonical (I, J) of their pairs, so both pairs flip.
    group = dict(terms=groups[0])
    expected = -sum(np.sign(coeff) * string(actions, 4) for actions, coeff in groups[0])
    np.testing.assert_allclose(c.matrix(c.ibm_generator(group, [1, -1, -1, 1]), 4), expected, atol=c.TOL, rtol=0)
    with pytest.raises(ValueError, match="Hermitian pairs"):
        c.ibm_generator(dict(terms=groups[0][:3]))
    assert c.intersects_both(((0, 2), (), 1., (), ()), ~0b0011, 0b0011)
    assert not c.intersects_both(((0, 1), (), 1., (), ()), ~0b0011, 0b0011)


def test_dense_closure_matches_sparse_evolution():
    pool = c.fermion_pool(4, np.random.default_rng([c.SEED, 0]), full=False)
    rng = np.random.default_rng([c.SEED, 11])
    for _ in range(200):
        steps = [(pool.items[i][2] if rng.random() < .5 else -pool.items[i][2], rng.uniform(0, 4 * pi))
                 for i in rng.integers(len(pool.items), size=6)]
        F = int(rng.integers(16))
        x, a = c.evolve(steps, F)
        law = c.evolve(steps, F, law=True)[1]
        gap_P, gap_C, size = c.closure_check(steps, F, x, a, law)
        assert gap_P <= c.TOL and gap_C <= c.TOL and len(x) <= size
    assert c.closure_check(steps, F, x, a, law, limit=0) is None or size == 1


def test_vacuum_partition_and_single_swap_coverage():
    h1, eri = c.small_integrals(2)
    part = c.vacuum_partition(h1, eri)
    assert [item[:3] for item in part] == list(nf.coefficients(h1, eri))
    rng = np.random.default_rng(c.SEED)
    assert c.draw(part, 5, rng).shape == (5,)

    # From F=1, swap 0<->1 moves directly to D=2. The swap 0<->2
    # fixes D, and 1<->2 fixes F. The number term fixes both.
    part = [((1,), (0,), -1., (), ()), ((2,), (0,), 2., (), ()),
            ((2,), (1,), 3., (), ()), ((0,), (0,), 4., (), ())]
    p, cascade, *_ = c.ensemble(part, 1, 3, pi / 4)
    a, t, f, g = 0.1, 0.4, 0.7, 0.6
    q0 = 0.5 * a * 3 * t**2
    q1 = 0.5 * a * (f**2 + f*g + g**2)
    assert q0 < q1 <= min(p[2], cascade[2]) + c.TOL


def test_monomial_permutation_can_destroy_sign_blindness():
    # SWAP transports the first X mask onto the second. Equal signs add, opposite signs cancel.
    swap = np.eye(4)[[0, 2, 1, 3]]
    first = c.gate(c.pauli("XI"), pi / 4, 2)[0]
    for sign in (1, -1):
        last = c.gate(c.pauli("IX", sign), pi / 4, 2)[0]
        p00 = abs((last @ swap @ first)[0, 0]) ** 2
        assert p00 == pytest.approx(0 if sign == 1 else 1, abs=1e-12)


def test_fixed_flip_noise_keeps_independent_circuits_sign_blind():
    """Each Pauli or damping Kraus operator translates surviving strings by a fixed XOR mask."""
    from functools import reduce
    n, F = 6, 0b110100
    one = dict(X=np.array([[0, 1], [1, 0]]), Y=np.array([[0, -1j], [1j, 0]]), Z=np.diag([1., -1.]))

    def on(q, m):
        return reduce(np.kron, [m if k == q else np.eye(2) for k in reversed(range(n))])

    def law(terms, signs, F=F, thetas=(.9, 1.7, .6, 1.1)):
        rho = np.zeros((1 << n,) * 2, complex)
        rho[F, F] = 1
        for j, (t, s, theta) in enumerate(zip(terms, signs, thetas)):
            U = c.gate(t if s > 0 else -t, theta, n)[0]
            rho = U @ rho @ U.conj().T
            q, r = j % n, (j + 3) % n   # depolarizing p = 0.2 on q, amplitude damping 0.3 on r
            for kraus in ([np.sqrt(.8) * np.eye(1 << n)] + [np.sqrt(.2 / 3) * on(q, m) for m in one.values()],
                          [on(r, np.diag([1, np.sqrt(.7)])), on(r, np.sqrt(.3) * np.array([[0, 1], [0, 0]]))]):
                rho = sum(K @ rho @ K.conj().T for K in kraus)
        return np.real(np.diag(rho))

    independent = [c.fermion((0,), (2,), .7, n=(5,), h=(1,)), c.fermion((1, 3), (4, 5), -1.3),
                   c.fermion((2,), (3,), .4), c.pauli("IIIIIX", .9)]   # masks {0,2}, {1,3,4,5}, {2,3}, {5}
    base = law(independent, (1,) * 4)
    for signs in product((1, -1), repeat=4):
        np.testing.assert_allclose(law(independent, signs), base, atol=1e-12, rtol=0)
    cycle = [c.fermion((b,), (a,)) for a, b in ((0, 1), (1, 2), (2, 3), (3, 0))]   # rem:necessity, nullity 1
    base = law(cycle, (1,) * 4, 1, (pi / 4,) * 4)
    assert np.abs(law(cycle, (1, 1, 1, -1), 1, (pi / 4,) * 4) - base).max() > 0.05


def test_readout_channel_classical_vs_coherent_sign_sensitivity():
    """Classical readout assignment preserves sign blindness; coherent readout can restore sign sensitivity."""
    # Classical asymmetric readout assignment matrix on 2 qubits after independent-mask rotations
    terms = [c.pauli("IX", .7), c.pauli("XI", 1.1)]
    F, thetas = 0b01, (pi / 5, pi / 7)
    rng = np.random.default_rng(c.SEED)
    M = rng.uniform(0.1, 1.0, size=(4, 4))
    M /= M.sum(axis=0, keepdims=True)
    probs = [M @ c.abs2(dense_law([(t if s > 0 else -t, th) for t, s, th in zip(terms, signs, thetas)], F, 2))
             for signs in product((1, -1), repeat=2)]
    for p in probs[1:]:
        np.testing.assert_allclose(p, probs[0], atol=1e-12, rtol=0)

    # Coherent readout rotation V = exp(i alpha X) before Z measurement breaks sign blindness on nu=0 circuit
    alpha = 0.2
    V = np.array([[np.cos(alpha), 1j * np.sin(alpha)], [1j * np.sin(alpha), np.cos(alpha)]])
    p0 = {}
    for sign in (1, -1):
        U = c.gate(c.pauli("X", sign), pi / 4, 1)[0]
        p0[sign] = abs((V @ U)[0, 0]) ** 2
    assert p0[1] - p0[-1] == pytest.approx(np.sin(2 * alpha), abs=1e-12)
    assert abs(p0[1] - p0[-1]) > 0.38


def test_t6_inactive_block_with_unequal_diagonal():
    """T6 hop probability is 0 on inactive blocks even when unequal diagonal entries make r > 0."""
    t_inact = c.Term(
        mask=1,
        d=lambda x: np.where(x == 2, 1.0, np.where(x == 3, -1.0, 0.0)),
        o=lambda x: np.where((x & 2) == 0, 1.0, 0.0),
    )
    # Starting on the inactive block (F=2 = 10_2), r = |delta| = 1 > 0 so E[sin^2(theta r)] = 0.5, yet hop prob is 0.
    for th in (-pi / 4, pi / 4):
        np.testing.assert_allclose(c.abs2(dense_law([(t_inact, th)], F=2, n=2)), [0.0, 0.0, 1.0, 0.0], atol=1e-12)

    # 3-step circuit averaging exactly over all 8 angle triples in {-0.7, +0.7}^3 matches active-only cascade.
    t_flip = c.pauli("IX")
    P_avg = np.zeros(4)
    for th1, th2, th3 in product((-0.7, 0.7), repeat=3):
        P_avg += c.abs2(dense_law([(t_flip, th1), (t_inact, th2), (t_flip, th3)], F=0, n=2)) / 8.0
    C_expected = dense_law([(t_flip, 0.7), (t_inact, 0.7), (t_flip, 0.7)], F=0, n=2, law=True)
    np.testing.assert_allclose(P_avg, C_expected, atol=1e-12, rtol=0)

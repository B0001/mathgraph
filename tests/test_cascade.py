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
    p, cascade, _ = c.ensemble(part, 1, 3, pi / 4)
    a, t, f, g = 0.1, 0.4, 0.7, 0.6
    q0 = 0.5 * a * 3 * t**2
    q1 = 0.5 * a * (f**2 + f*g + g**2)
    assert q0 < q1 <= min(p[2], cascade[2]) + c.TOL

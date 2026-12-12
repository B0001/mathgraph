"""Independent four-mode oracle for mathgraph-zn2s."""
import itertools
import math
import unittest
from functools import reduce

import numpy as np

from mathgraph.discovery import coherent_floor as cf, fermionic_floor as ff


def toy():
    # Spinless JW annihilators from tensor products, qubit 0 rightmost.
    pauli = dict(I=np.eye(2), X=np.array([[0, 1], [1, 0]]),
                 Y=np.array([[0, -1j], [1j, 0]]), Z=np.diag([1, -1]))
    a = [reduce(np.kron, [pauli["I"]] * (3 - i) + [np.array([[0, 1], [0, 0]])]
                + [pauli["Z"]] * i) for i in range(4)]
    spec = [((0,), (0,), -0.8), ((0,), (3,), 0.4), ((1,), (2,), -0.2),
            ((0, 1), (0, 1), 0.7), ((0, 1), (1, 3), -0.3),
            ((0, 1), (2, 3), 0.6), ((0, 2), (1, 3), -0.5)]
    mats = []
    for I, J, _ in spec:
        m = reduce(np.matmul, [a[i].T for i in I] + [a[j] for j in reversed(J)])
        mats.append(m if I == J else m + m.T)
    H = sum(c * m for (_, _, c), m in zip(spec, mats))
    labels, coeffs = [], []
    for label in itertools.product(pauli, repeat=4):
        P = reduce(np.kron, [pauli[l] for l in label])
        coeff = np.vdot(P, H + 2.3 * np.eye(16)) / 16
        if abs(coeff) > 1e-14:
            labels.append("".join(label))
            coeffs.append(coeff.real)
    x, z = cf.masks(labels)
    s = dict(n_qubits=4, idx=np.arange(16), c=np.array(coeffs), x=x, z=z,
             iy=cf.IPOW[np.bitwise_count(x & z) % 4], hf_index=3,
             sector=np.flatnonzero(np.bitwise_count(np.arange(16)) == 2))
    return s, spec, mats, H


class FermionicOracle(unittest.TestCase):
    def test_exhaustive_floor_and_walks(self):
        s, spec, mats, H = toy()
        part = ff.Partition(s, s["idx"])
        self.assertAlmostEqual(part.vacuum, 2.3)
        self.assertEqual(len(part.terms), len(spec))
        np.testing.assert_allclose(part.H, H, atol=1e-13)
        theta = 0.73
        p = np.abs([c for _, _, c in spec])
        p /= p.sum()
        gates = []
        for term, (I, J, c), m in zip(part.terms, spec, mats):
            self.assertEqual((term.creators, term.annihilators), (I, J))
            self.assertAlmostEqual(term.coeff, c)
            got = np.zeros_like(H)
            i, j, sign = term.entries()
            got[i, j] = sign
            np.testing.assert_array_equal(got, m)
            e, V = np.linalg.eigh(m)
            gates.append((V * np.exp(-1j * theta * np.sign(c) * e)) @ V.T)
        np.testing.assert_allclose(np.diag(part.K), sum(q * m @ m for q, m in zip(p, mats)), atol=1e-13)
        U = sum(q * g for q, g in zip(p, gates))
        np.testing.assert_allclose(part.mean(theta), U, atol=1e-13)
        apply = ff.channel(part, theta)
        psi = np.eye(16)[s["hf_index"]]
        rho = np.outer(psi, psi)
        for n in range(1, 4):
            draws = np.array(list(itertools.product(range(len(p)), repeat=n)))
            states = part.states(theta, draws[:, :, None], s["hf_index"])
            mix = np.zeros_like(U)
            for seq, path in zip(draws, states):
                v = psi
                for j, state in zip(seq, path[1:]):
                    v = gates[j] @ v
                    np.testing.assert_allclose(state, v, atol=1e-13)
                mix += math.prod(p[seq]) * np.outer(v, v.conj())
            if n > 1:
                endpoints = part.states(theta, draws[:, None, :], s["hf_index"])
                np.testing.assert_allclose(endpoints[:, -1], states[:, -1], atol=1e-13)
            rho = apply(rho)
            np.testing.assert_allclose(rho, mix, atol=1e-13)
            phi = np.linalg.matrix_power(U, n) @ psi
            cov = mix - np.outer(phi, phi.conj())
            self.assertGreaterEqual(np.linalg.eigvalsh(cov)[0], -1e-13)
            self.assertGreaterEqual(np.diag(cov).real.min(), -1e-13)
            self.assertAlmostEqual(np.trace(cov).real, 1 - np.vdot(phi, phi).real, places=13)

    def test_sector_cell(self):
        s, _, _, _ = toy()
        se = cf.sector_setup(s)
        part = ff.Partition(s, s["sector"])
        dt = 0.3
        level = np.bitwise_count(s["sector"] ^ s["hf_index"]) // 2
        ex = cf.sector_states(se, np.exp(-1j * np.outer(np.arange(cf.D) * dt, se["e"])))
        P = np.mean(np.abs(ex)**2, axis=0)
        M = cf.m_star(se, P)
        c = ff.cell(part, se, dt, 1, [0], P, M, level, True, 300)
        self.assertTrue(ff.cell_passed(c))
        self.assertFalse(ff.cell_passed(dict(c, floor_min_slack=-1e-8)))
        c["exact_dm"]["steps"][1]["min_eig_C"] = -1e-7
        self.assertFalse(ff.cell_passed(c))

    def test_thresholds_and_ties(self):
        self.assertEqual(cf.selection_verdict([0.0016] * 3 + [0.0]), "harmful")
        self.assertEqual(cf.selection_verdict([0.0005] * 3 + [0.01]), "neutral-or-helpful")
        self.assertEqual(cf.selection_verdict([0.0, 0.0006, 0.0016, 0.1]), "mixed")
        np.testing.assert_array_equal(cf.top_indices(np.array([0.1, 0.8, 0.1, 1e-20]), 4), [1, 0, 2])

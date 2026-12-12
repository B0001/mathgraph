"""Independent four-mode oracles for mathgraph-zn2s and mathgraph-v0uf."""
import itertools
import math
import unittest
from functools import reduce

import numpy as np

from mathgraph.discovery import coherent_floor as cf, fermionic_floor as ff, fermionic_structure as fs


def toy(seed=None):
    # Spinless JW annihilators from tensor products, qubit 0 rightmost.
    pauli = dict(I=np.eye(2), X=np.array([[0, 1], [1, 0]]),
                 Y=np.array([[0, -1j], [1j, 0]]), Z=np.diag([1, -1]))
    a = [reduce(np.kron, [pauli["I"]] * (3 - i) + [np.array([[0, 1], [0, 0]])]
                + [pauli["Z"]] * i) for i in range(4)]
    spec = [((0,), (0,), -0.8), ((0,), (3,), 0.4), ((1,), (2,), -0.2),
            ((0, 1), (0, 1), 0.7), ((0, 1), (1, 3), -0.3),
            ((0, 1), (2, 3), 0.6), ((0, 2), (1, 3), -0.5)]
    if seed is not None:
        rng = np.random.default_rng(seed)
        spec = [(I, J, rng.normal()) for r in (1, 2) for I, J in
                itertools.combinations_with_replacement(itertools.combinations(range(4), r), 2)]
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
    def test_normal_order_one_step(self):
        try:
            from scipy.linalg import expm
        except ImportError:
            # The standard environment has only NumPy for linear algebra.
            def expm(x):
                e, V = np.linalg.eigh(1j * x)
                return (V * np.exp(-1j * e)) @ V.conj().T

        s, _, _, H = toy(seed=20261212)
        hf = s["hf_index"] = 0b0101
        other = s["idx"] != hf
        theta = .73
        rho = np.zeros_like(H)
        rho[hf, hf] = 1
        for normal in (False, True):
            part = ff.Partition(s, s["idx"], normal=normal)
            np.testing.assert_allclose(part.H + part.vacuum * np.eye(16), H + 2.3 * np.eye(16),
                                       rtol=0, atol=1e-12)
            gates, amplitudes = [], []
            for t in part.terms:
                i, j, sign = t.entries()
                m = np.zeros_like(H)
                m[i, j] = np.sign(t.coeff) * sign
                np.testing.assert_array_equal(m @ m @ m, m)
                gates.append(expm(-1j * theta * m))
                amplitudes.append(m[other, hf])
            x = np.array(amplitudes)
            mean = np.einsum("i,ijk->jk", part.p, gates)
            mix = sum(p * g @ rho @ g.conj().T for p, g in zip(part.p, gates))
            np.testing.assert_allclose(part.mean(theta), mean, rtol=0, atol=1e-12)
            np.testing.assert_allclose(ff.channel(part, theta)(rho), mix, rtol=0, atol=1e-12)
            sampled = mix.diagonal()[other]
            coherent = abs(mean[other, hf])**2
            factor = math.sin(theta)**2
            np.testing.assert_allclose(sampled, factor * (part.p @ x**2), rtol=0, atol=1e-12)
            np.testing.assert_allclose(coherent, factor * (H[other, hf] / part.lam)**2,
                                       rtol=0, atol=1e-12)
            variance = part.p @ (x - part.p @ x)**2
            np.testing.assert_allclose(sampled - coherent, factor * variance, rtol=0, atol=1e-12)
            if normal:
                self.assertAlmostEqual(part.vacuum, 2.3 + H[hf, hf], delta=1e-12)
                self.assertEqual(np.count_nonzero(x, axis=0).max(), 1)
                np.testing.assert_allclose(sampled, factor * abs(H[other, hf]) / part.lam,
                                           rtol=0, atol=1e-12)
            else:
                self.assertGreater(np.count_nonzero(x, axis=0).max(), 1)

    def test_spectator_cancellation(self):
        # Mode 1 between 0 and 2 reverses the sign of the stripped hop.
        specs = [((0,), (2,), 1.), ((0, 1), (1, 2), 1.)]
        scalar, normal = ff.normal_order(specs, 0b011)
        self.assertEqual(scalar, 0.)
        self.assertEqual(normal, [((0,), (2,), 1., (), (1,))])

    def test_sparse_structure(self):
        basis = np.array([5, 6, 9, 10])
        terms = [((0,), (1,), 1.), ((0, 2), (1, 2), -.75), ((0, 2), (0, 2), 2.)]
        row = fs.check(basis, 2, 5, .5, terms)
        self.assertEqual(row["normal"]["reconstruction_max_error"], 0.)
        self.assertEqual(row["normal"]["scalar"], 2.5)
        self.assertEqual(row["vacuum"]["singles_kick"], 1.75)
        self.assertEqual(row["normal"]["singles_kick"], .25)
        self.assertEqual(row["faithfulness_error"], 0.)

    if all((cf.DATA / f"{name}.json").exists() for name in cf.ORACLE):
        def test_normal_control_sectors(self):
            for name in cf.ORACLE:
                s = cf.load(name)
                basis = s["sector"]
                H = cf.block(s, basis, basis)
                part = ff.Partition(s, basis, normal=True)
                np.testing.assert_allclose(part.H + part.vacuum * np.eye(len(basis)), H,
                                           rtol=0, atol=1e-12)
                row = fs.check(basis, s["num_spatial_orbitals"], s["hf_index"], *ff.recover(s), H)
                self.assertAlmostEqual(row["normal"]["lam"], part.lam, delta=1e-12)
                self.assertLessEqual(row["faithfulness_error"], 1e-12)
                self.assertEqual(row["normal"]["max_terms_per_target"], 1)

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

    def test_off_diagonal_partitions_and_equal_length(self):
        s, _, _, H = toy()
        O = H - np.diag(H.diagonal())
        se = cf.sector_setup(s)
        S = s["sector"]
        level = np.bitwise_count(S ^ s["hf_index"]) // 2
        v = ff.Partition(s, S)
        no = ff.Partition(s, S, normal=True)
        for normal in (False, True):
            p = ff.Partition(s, s["idx"], normal=normal, off=True)
            self.assertEqual(p.vacuum, 0)
            self.assertTrue(all(t.creators != t.annihilators for t in p.terms))
            np.testing.assert_allclose(p.H, O, atol=1e-12, rtol=0)
            psi = np.eye(16)[s["hf_index"]]
            draws = np.arange(len(p.p))[:, None, None]
            states = p.states(.73, draws, s["hf_index"])[:, 1]
            np.testing.assert_allclose(p.p @ states, p.mean(.73) @ psi, atol=1e-12)
            mix = (states.T * p.p) @ states.conj()
            np.testing.assert_allclose(mix, ff.channel(p, .73)(np.outer(psi, psi)), atol=1e-12)

        dt = .5
        length = ff.step_length(v, dt, 1)
        self.assertNotEqual(length, ff.step_length(no, dt, 1))
        ex = cf.sector_states(se, np.exp(-1j * np.outer(np.arange(cf.D) * dt, se["e"])))
        P = np.mean(np.abs(ex)**2, axis=0)
        c = ff.cell(no, se, dt, 1, [0], P, 3, level, True, 300, length=length)
        self.assertTrue(ff.cell_passed(c))
        self.assertEqual(c["L"], length)
        self.assertEqual(c["theta"], no.lam * dt / length)
        for key in ("added", "lost"):
            self.assertEqual(sum(c[key + "_by_level"]), c[key])

    def test_replay_and_primary(self):
        ref = dict(r=1, L=3, dE_Mstar=.002, E_Mstar_error=dict(exact=.001, qdrift=.003))
        ff.check_replay([ref.copy()], [ref])
        for change in (dict(L=4), dict(dE_Mstar=.002000000002),
                       dict(E_Mstar_error=dict(exact=.002, qdrift=.004))):
            with self.assertRaises(ValueError):
                ff.check_replay([ref | change], [ref])
        bad = dict(dE_Mstar=.002, singles_mass=dict(qdrift=.25))
        good = dict(dE_Mstar=.0005, singles_mass=dict(qdrift=.0025))
        arms = {a: dict(cells=[good if a == "NO" else bad, bad]) for a in ff.NORMAL.arms}
        result = ff.decisions({m: dict(arms=arms) for m in cf.MAIN}, ff.NORMAL)
        self.assertEqual(result["H3"], "neutral-or-helpful")
        self.assertEqual(result["predictions"]["h2o"], dict(energy=True, singles=True))

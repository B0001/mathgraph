"""Exhaustive oracle for mathgraph.discovery.coherent_floor on a 3-qubit number-conserving toy."""
import itertools
import math
import unittest

import numpy as np

from mathgraph.discovery import coherent_floor as cf

PAULI = dict(I=np.eye(2), X=np.array([[0, 1], [1, 0]]), Y=np.array([[0, -1j], [1j, 0]]),
             Z=np.diag([1, -1]))


def toy():
    """Spinless hopping on 3 sites (JW, qiskit label order) plus Z terms: conserves particle number."""
    rng = np.random.default_rng(7)
    labels, coeffs = [], []
    for a, b in (("IXX", "IYY"), ("XXI", "YYI"), ("XZX", "YZY")):
        t = rng.uniform(-1, 1)
        labels += [a, b]
        coeffs += [t, t]
    for z in ("IIZ", "IZI", "ZII", "IZZ", "ZZI"):
        labels.append(z)
        coeffs.append(rng.uniform(-1, 1))
    x, z = cf.masks(labels)
    idx = np.arange(8)
    s = dict(n_qubits=3, c=np.array(coeffs), x=x, z=z, iy=cf.IPOW[np.bitwise_count(x & z) % 4],
             idx=idx, hf_index=0b011, sector=np.flatnonzero(np.bitwise_count(idx) == 2))
    mats = [np.kron(np.kron(PAULI[l[0]], PAULI[l[1]]), PAULI[l[2]]) for l in labels]
    return s, mats


class CoherentFloorTest(unittest.TestCase):
    def test_exhaustive_decomposition(self):
        s, mats = toy()
        c = s["c"]
        H = sum(cj * m for cj, m in zip(c, mats))
        np.testing.assert_allclose(cf.block(s, s["idx"], s["idx"]), H, atol=1e-14)
        lam, p, theta = np.abs(c).sum(), np.abs(c) / np.abs(c).sum(), 0.7
        V = [math.cos(theta) * np.eye(8) - 1j * math.sin(theta) * np.sign(cj) * m
             for cj, m in zip(c, mats)]
        Ubar = math.cos(theta) * np.eye(8) - 1j * math.sin(theta) * H / lam
        np.testing.assert_allclose(sum(pj * v for pj, v in zip(p, V)), Ubar, atol=1e-14)
        psi0 = np.eye(8)[s["hf_index"]]
        rho0, sg = np.outer(psi0, psi0), cf.signs(s)
        se = cf.sector_setup(s)
        inside = np.zeros(8, bool)
        inside[s["sector"]] = True
        rho = rho0
        for N in (1, 2, 3):
            mix = np.zeros((8, 8), complex)
            for seq in itertools.product(range(len(c)), repeat=N):
                W = np.eye(8)
                for j in seq:
                    W = V[j] @ W
                mix += math.prod(p[j] for j in seq) * W @ rho0 @ W.conj().T
            rho = cf.channel(s, sg, theta, rho)
            np.testing.assert_allclose(rho, mix, atol=1e-13)
            phi = np.linalg.matrix_power(Ubar, N) @ psi0
            g = math.cos(theta) - 1j * math.sin(theta) * se["e"] / lam
            np.testing.assert_allclose(cf.sector_states(se, (g**N)[None, :])[0], phi[inside],
                                       atol=1e-13)
            C = mix - np.outer(phi, phi.conj())
            self.assertGreaterEqual(np.linalg.eigvalsh(C)[0], -1e-13)
            self.assertAlmostEqual(np.trace(C).real, 1 - np.vdot(phi, phi).real, places=13)
            leak = np.trace(mix).real - np.trace(mix[np.ix_(inside, inside)]).real
            self.assertGreater(leak, 1e-3)  # single Pauli strings leak ...
            self.assertLessEqual(leak, np.trace(C).real + 1e-13)  # ... at most the incoherent weight

    def test_walk_matches_explicit_product(self):
        s, mats = toy()
        seq = [3, 0, 7, 3]

        class Fixed:
            def choice(self, n, size, p):
                return [seq.pop(0) for _ in range(size)]

        got = []
        cf.walks(s, cf.signs(s), 0.4, 2, 3, 1, Fixed(), lambda r, k, v: got.append(v.copy()))
        psi = np.eye(8)[s["hf_index"]]
        for k, js in ((1, [3, 0]), (2, [7, 3])):
            for j in js:
                psi = (math.cos(0.4) * np.eye(8)
                       - 1j * math.sin(0.4) * np.sign(s["c"][j]) * mats[j]) @ psi
            np.testing.assert_allclose(got[k - 1], psi, atol=1e-14)

    def test_cell_pipeline_on_toy(self):
        s, _ = toy()
        se = cf.sector_setup(s)
        out = cf.cell(s, cf.signs(s), se, 0.3, 1, 300, [0], exact_dm=True)
        self.assertEqual(out["floor_violations"], 0)
        self.assertLessEqual(out["exact_dm"]["mc_vs_exact_max_excess"], 0)
        for st in out["exact_dm"]["steps"]:
            self.assertGreaterEqual(st["min_eig_C"], -1e-10)
            self.assertLessEqual(st["leak"], st["trace_C"] + 1e-10)
        self.assertLessEqual(out["E_Mstar_error"]["exact"], cf.CHEM_ACC)
        self.assertGreaterEqual(min(out["E_Mstar_error"].values()), -1e-12)


if __name__ == "__main__":
    unittest.main()

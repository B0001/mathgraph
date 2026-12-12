"""Small dense oracles for the qins sparse statevector implementation."""
import importlib.util
import unittest

import numpy as np

from mathgraph.discovery import coherent_floor as cf, naphthalene_floor as nf


def example():
    # Two spatial orbitals. Opposite-spin direct integrals and same-spin exchange.
    h = np.array([[-1., .2], [.2, -.6]])
    B = np.array([[.5, -.4], [-.4, .3]])
    eri = np.einsum("ij,kl->ijkl", B, B)
    return list(nf.coefficients(h, eri)), h, B


class NaphthaleneTests(unittest.TestCase):
    def test_integrals(self):
        terms, h, B = example()
        c = {(i, j): v for i, j, v in terms}
        self.assertEqual(c[(0,), (1,)], h[0, 1])
        self.assertNotIn(((0,), (2,)), c)
        self.assertAlmostEqual(c[(0, 1), (0, 1)], np.linalg.det(B))
        self.assertAlmostEqual(c[(0, 2), (1, 3)], .16)
        self.assertAlmostEqual(c[(0, 2), (0, 3)], -.2)

    def test_decisions(self):
        def verdict(rho, se, de):
            return nf.decisions(dict(coherent_share=rho, coherent_share_se=se, dE_Mstar=de))
        self.assertEqual(verdict(.19, .05, .0016), dict(H2="incoherence-dominated", H3="harmful"))
        self.assertEqual(verdict(.51, 0, .0005), dict(H2="coherence-dominated", H3="neutral-or-helpful"))
        for rho in (.2, .5):
            self.assertEqual(verdict(rho, .01, .001), dict(H2="mixed", H3="mixed"))
        self.assertEqual(verdict(.1, .051, .001)["H2"], "inconclusive")

    def test_angles(self):
        self.assertEqual(nf.angles(4., .25, 10, False), [.1]*4)
        self.assertEqual(nf.angles(4., 1., 10, True), [.4, .8, 1.2])


# The project environment is NumPy-only. Run these additional tests in the
# preregistered chemistry environment before using the sparse scorer.
if importlib.util.find_spec("scipy"):
    class SparseTests(unittest.TestCase):
        def test_cancelled_edge(self):
            terms = [((0,), (1,), 1.), ((0, 2), (1, 2), -1.)]
            part = nf.SparsePartition(terms, np.array([5, 6]), 4)
            self.assertEqual(part.H.nnz, 0)
            np.testing.assert_array_equal(part.reachable(0), [0, 1])

        def test_dense_comparison(self):
            from scipy.linalg import expm
            from scipy.sparse import csr_matrix

            terms, h, B = example()
            basis = np.array([5, 6, 9, 10])
            part = nf.SparsePartition(terms, basis, 4)
            H = np.kron(h, np.eye(2)) + np.kron(np.eye(2), h) + np.kron(B, B)
            np.testing.assert_allclose(part.H.toarray(), H, atol=1e-14)
            e, V = np.linalg.eigh(H)
            pi = V[:, 0]**2
            for paper, dt in [(False, .25), (True, 1.)]:
                times = np.arange(1, 4) if paper else np.arange(5)
                exact = np.mean([abs(expm(-1j*k*dt*H)[:, 0])**2 for k in times], axis=0)
                np.testing.assert_allclose(nf.exact_probabilities(part.H, dt, paper)[0], exact,
                                           atol=1e-13)
                sel = nf.Selection(part.H, e[0], exact)
                self.assertEqual(sel.M, cf.m_star(dict(H=H, e=e), exact))
                N, R = 3, 67
                angles = nf.angles(part.lam, dt, N, paper)
                draws = np.random.default_rng(7).choice(len(terms), (R, len(angles), N), p=part.p)
                phi = psi = np.eye(4)[:, 0]
                paths, means = [], []
                for k, angle in enumerate(angles):
                    gates = part.states(angle, np.arange(len(terms))[:, None, None], 0)
                    cols = [gates[:, 1]]
                    for start in range(1, 4):
                        cols.append(part.states(angle, np.arange(len(terms))[:, None, None], start)[:, 1])
                    matrices = np.stack(cols, axis=2)
                    U = np.einsum("i,ijk->jk", part.p, matrices)
                    np.testing.assert_allclose(U, part.mean(angle).toarray(), atol=1e-14)
                    if paper or k == 0:
                        psi = np.tile(np.eye(4)[:, 0], (R, 1))
                        phi = np.eye(4)[:, 0]
                    for j in range(N):
                        psi = np.einsum("ijk,ik->ij", matrices[draws[:, k, j]], psi)
                        phi = U @ phi
                    paths.append(abs(psi)**2)
                    means.append(abs(phi)**2)
                d = np.mean(paths, axis=0) @ pi
                if not paper:
                    paths.insert(0, np.tile(np.eye(4)[:, 0], (R, 1)))
                    means.insert(0, np.eye(4)[:, 0])
                np.testing.assert_allclose(nf.coherent(part, angles, N, paper), means, atol=1e-13)
                mc, var, den, err = nf.moments(part, angles, N, paper, pi, 7, R)
                y = np.mean(paths, axis=0)
                np.testing.assert_allclose(mc, y.mean(axis=0), atol=1e-14)
                np.testing.assert_allclose(var, y.var(axis=0, ddof=1), atol=1e-14)
                np.testing.assert_allclose(den, d, atol=1e-14)
                self.assertLess(err, 1e-13)

            # Also exercise the iterative, non-tiny eigensolver branch.
            mat = np.kron(H, H)
            self.assertAlmostEqual(nf.lowest(csr_matrix(mat))[0], np.linalg.eigvalsh(mat)[0])

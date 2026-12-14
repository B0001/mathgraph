"""Independent dense checks of the spin chains and saved experiment witnesses."""

import json
import unittest
from functools import reduce

import numpy as np

from experiments import falsify_sqdrift_krylov as sq


def dense_terms(model, n):
    x = np.array([[0, 1], [1, 0]])
    y = np.array([[0, -1j], [1j, 0]])
    z = np.diag([1, -1])

    def embed(i, *factors):
        ops = [np.eye(2)] * n
        ops[i : i + len(factors)] = factors
        return reduce(np.kron, ops)

    if model == "Heisenberg":
        return np.array([embed(i, p, p) for i in range(n - 1) for p in (x, y, z)]).real
    return np.array(
        [-embed(i, z, z) for i in range(n - 1)] + [-embed(i, x) for i in range(n)]
    )


class TestSqdriftKrylov(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads(sq.OUTPUT.read_text())

    def test_dense_channel_witnesses(self):
        self.assertEqual(len(self.report["channels"]), 90)
        for key in ("pairwise", "frozen_variance"):
            index = self.report["summary"][key]["worst_channel_index"]
            case = self.report["channels"][index]
            model, n, N = case["model"], case["n"], case["N"]
            P = dense_terms(model, n)
            weights = np.ones(len(P))
            if model == "TFIM":
                weights[-n:] = 0.8
            lam = weights.sum()
            H = sum(w * p for w, p in zip(weights, P))
            ref = int(("01" * n)[:n], 2) if model == "Heisenberg" else 0
            psi = np.eye(2**n)[ref]
            eig, V = np.linalg.eigh(H)
            t = case["k"] * np.pi / np.ptp(eig)
            x = V @ (np.exp(-1j * t * eig) * V[ref])
            rho = np.outer(psi, psi)
            if key == "pairwise":
                # A nonzero Pauli commutator has norm 2 on every unit vector.
                bound = (
                    sum(
                        a * b * np.linalg.norm((p @ q - q @ p) @ psi)
                        for a, p in zip(weights, P)
                        for b, q in zip(weights, P)
                    )
                    * t
                    * t
                    / (2 * N)
                )
            else:
                var = sum(
                    w / lam * (A @ A @ rho - 2 * A @ rho @ A + rho @ A @ A)
                    for w, A in zip(weights, lam * P - H)
                )
                bound = np.linalg.norm(var, ord="nuc") * t * t / (4 * N)
            theta = lam * t / N
            U = np.cos(theta) * np.eye(len(psi)) - 1j * np.sin(theta) * P
            for _ in range(N):
                rho = sum(w / lam * (u @ rho @ u.conj().T) for w, u in zip(weights, U))
            distance = np.linalg.norm(rho - np.outer(x, x.conj()), ord="nuc") / 2
            self.assertAlmostEqual(distance, case["distance"], places=10)
            self.assertAlmostEqual(bound, case["bounds"][key], places=10)
            self.assertGreater(distance, bound + sq.TOL)

    def test_energy_witnesses(self):
        self.assertEqual(len(self.report["energies"]), 54)
        for row in self.report["energies"]:
            model, n = row["model"], row["n"]
            H, psi, w, _, _, P = sq.chain(model, n)
            np.testing.assert_array_equal(P, dense_terms(model, n))
            E0 = np.linalg.eigvalsh(H)[0]
            self.assertAlmostEqual(row["E0"], E0)
            for key in ("sqdrift_abs_error", "exact_sampling_abs_error"):
                labels = row[key]["worst_labels"]
                energy = np.linalg.eigvalsh(H[np.ix_(labels, labels)])[0]
                self.assertAlmostEqual(abs(energy - E0), row[key]["max"])
            states = [psi]
            span = row["noisy_span_abs_error"]
            for k, seq in enumerate(span["worst_circuits_hex"], 1):
                self.assertEqual(len(seq), row["N"])
                theta = k * np.pi * w.sum() / (row["width"] * row["N"])
                x = psi
                for j in seq:
                    x = np.cos(theta) * x - 1j * np.sin(theta) * (P[int(j, 16)] @ x)
                states.append(x)
            self.assertEqual(len(states), row["m"])
            energy, _ = sq.ritz(H, np.column_stack(states))
            self.assertAlmostEqual(abs(energy - E0), span["max"])

    def test_ritz_drops_duplicate_columns(self):
        H = np.diag([-3.0, 2.0])
        e, proj = sq.ritz(H, np.array([[0.0, 0.0], [1.0, 1.0]]))
        self.assertAlmostEqual(e, 2.0)
        np.testing.assert_allclose(proj, np.diag([0.0, 1.0]), atol=1e-12)

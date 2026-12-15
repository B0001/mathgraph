"""Replay mathgraph-1l5p and independently check the small-system formulas."""

import hashlib
import json
import unittest
from itertools import product
from pathlib import Path

import numpy as np

from experiments import falsify_drift_split_qdrift as ds
from experiments.stress_sqdrift_prx_theorem import hubbard_jw_terms


class TestDriftSplit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads(ds.OUTPUT.read_text())

    def test_seal_and_verdict(self):
        payload = self.report.copy()
        seal = payload.pop("sha256")
        raw = json.dumps(
            payload, sort_keys=True, separators=(",", ":"), allow_nan=False
        )
        self.assertEqual(seal, hashlib.sha256(raw.encode()).hexdigest())
        for key, path in (("script", Path(ds.__file__)), ("protocol", ds.PROTOCOL)):
            self.assertEqual(
                payload[key + "_sha256"], hashlib.sha256(path.read_bytes()).hexdigest()
            )
        self.assertEqual(payload["seed"], 1515)
        self.assertEqual(payload["tolerance"], 1e-9)
        summary = ds.summarize(payload["operators"], payload["channels"])
        self.assertEqual(summary, payload["summary"])
        self.assertEqual(summary["verdict"], "no violation observed")
        self.assertEqual(summary["total_violations"], 0)

    def replay(self, key, grid):
        saved = self.report[key]
        rows = list(grid)
        self.assertEqual(len(rows), len(saved))
        for i, (actual, expected) in enumerate(zip(rows, saved)):
            self.assertEqual(actual.keys(), expected.keys())
            for field, value in actual.items():
                if field == "ratio":
                    # Dividing by tiny Peano budgets amplifies LAPACK roundoff.
                    self.assertAlmostEqual(
                        expected[field], expected["strang"] / expected["peano"]
                    )
                elif isinstance(value, float):
                    self.assertAlmostEqual(
                        value, expected[field], delta=1e-9, msg=f"{key}[{i}].{field}"
                    )
                else:
                    self.assertEqual(value, expected[field])
        return rows

    def test_peano_replay(self):
        rows = self.replay("operators", ds.operator_grid())
        scales = [(1, 1), (1, 0.001), (0.001, 1)]
        self.assertEqual(
            [(r["d"], r["i"], (r["a"], r["b"]), r["s"]) for r in rows],
            list(product([2, 4, 8], range(12), scales, [0.04, 0.4])),
        )
        for r in rows:
            self.assertLessEqual(r["strang"] - r["peano"], 1e-9)
            self.assertLessEqual(r["lie"] - r["lie_bound"], 1e-9)
            if r["i"] == 0:
                self.assertLessEqual(r["quadrature_error"], 1e-9)
        for scale in scales[1:]:
            self.assertGreaterEqual(
                max(r["ratio"] for r in rows if (r["a"], r["b"]) == scale), 0.99
            )
        self.assertTrue(any(r["lie"] > r["peano"] + 1e-9 for r in rows))

    def test_channel_replay(self):
        rows = self.replay("channels", ds.channel_grid())
        depths = [1, 8, 32]
        self.assertEqual(
            [(r["i"], r["N"]) for r in rows if r["family"] == "dense"],
            list(product(range(4), depths)),
        )
        self.assertEqual(
            [
                (r["sites"], r["U"], r["t"], r["N"])
                for r in rows
                if r["family"] == "Hubbard"
            ],
            list(product([2, 4], [8, 16], [0.125, 0.5], depths)),
        )
        for r in rows:
            self.assertLessEqual(r["distance"], r["state_bound"] + 1e-9)
            self.assertLessEqual(r["state_bound"], r["asymmetric_bound"] + 1e-9)
            self.assertLessEqual(r["asymmetric_bound"], r["mass_bound"] + 1e-9)
            self.assertLessEqual(r["lie_distance"], 1 + 1e-9)
            if r.get("sites") == 2:
                self.assertLessEqual(r["max_leakage"], 1e-9)
                self.assertLessEqual(r["max_unsupported"], 1e-9)
            else:
                self.assertNotIn("max_leakage", r)

    def test_hubbard_against_pauli_decomposition(self):
        for sites, u in product([2, 4], [8, 16]):
            a, terms, psi, sector = ds.hubbard(sites, u)
            h, weights, paulis, offset = hubbard_jw_terms(sites, u)
            h += offset * np.eye(len(h))
            basis = [
                k
                for k in range(len(h))
                if (k >> sites).bit_count()
                == (k % (1 << sites)).bit_count()
                == sites // 2
            ]
            neel = int("10" * (sites // 2) + "01" * (sites // 2), 2)
            if sector is None:
                neel = basis.index(neel)
                h = h[np.ix_(basis, basis)]
            else:
                np.testing.assert_array_equal(np.flatnonzero(sector), basis)
            np.testing.assert_array_equal(np.flatnonzero(psi), [neel])
            np.testing.assert_array_equal(a + terms.sum(axis=0), h)
            for j, hop in enumerate(terms):
                pair = slice(2 * j, 2 * j + 2)
                expected = np.einsum("i,ijk->jk", weights[pair], paulis[pair])
                if sector is None:
                    expected = expected[np.ix_(basis, basis)]
                np.testing.assert_array_equal(hop, expected)

    def test_two_step_oracle(self):
        # Enumerate all paths and use closed-form Pauli rotations and vectorized
        # superoperators, independent of the eigensolver and commutator routine.
        x = np.array([[0, 1], [1, 0]], complex)
        y = np.array([[0, -1j], [1j, 0]])
        z = np.diag([1.0, -1.0])
        eye = np.eye(2)
        a, b = 3 * z, (2 * x + y) / 3
        psi = np.array([2, 1j]) / np.sqrt(5)
        tau = 0.15
        row = ds.trajectory(
            a, np.array([x, y]), np.array([2 / 3, 1 / 3]), psi, 2 * tau, 2
        )

        def rot(h, t):
            w = np.sqrt(np.trace(h @ h).real / 2)
            return np.cos(w * t) * eye - 1j * np.sin(w * t) * h / w

        def generator(h):
            return -1j * (np.kron(h, eye) - np.kron(eye, h.T))

        def norm(v):
            return abs(np.linalg.eigvalsh(v.reshape(2, 2))).sum()

        half = rot(a, tau / 2)
        probabilities = [2 / 3, 1 / 3]
        target = np.outer(psi, psi.conj())
        v = c = 0.0
        for _ in range(2):
            sigma = (half @ target @ half.conj().T).ravel()
            centered = sum(
                p * np.linalg.matrix_power(generator(j - b), 2)
                for p, j in zip(probabilities, (x, y))
            )
            v += norm(centered @ sigma)
            for p, h in zip([1, *probabilities], (b, x, y)):
                c += p * norm(np.linalg.matrix_power(generator(h), 3) @ sigma)
            u = rot(a + b, tau)
            target = u @ target @ u.conj().T
        self.assertAlmostEqual(row["variance"], tau**2 * v / 4, delta=1e-12)
        self.assertAlmostEqual(row["cubic"], tau**3 * c / 12, delta=1e-12)
        # For perpendicular Pauli axes the double commutator norms are
        # 4 |a|² |b| and 4 |b|² |a|. This catches interchanged constants.
        beta = np.sqrt(5) / 3
        split = 2 * tau**3 * (36 * beta / 24 + 12 * beta**2 / 12)
        base = split + tau**2 * v / 4
        self.assertAlmostEqual(row["split"], split, delta=1e-12)
        self.assertAlmostEqual(row["state_bound"], base + tau**3 * c / 12, delta=1e-12)
        self.assertAlmostEqual(
            row["asymmetric_bound"], base + 4 * tau**3 * (beta**3 + 1) / 3, delta=1e-12
        )
        for key in ("distance", "lie_distance"):
            paths = [
                half @ rot(j, tau) @ half
                if key == "distance"
                else rot(j, tau) @ rot(a, tau)
                for j in (x, y)
            ]
            rho = np.zeros_like(target)
            for i, j in product(range(2), repeat=2):
                out = paths[j] @ paths[i] @ psi
                rho += probabilities[i] * probabilities[j] * np.outer(out, out.conj())
            self.assertAlmostEqual(row[key], norm(rho - target) / 2, delta=1e-12)

    def test_leakage_requires_termwise_commutation(self):
        # The mean residual is zero, yet both rotations leave the sector.
        x = np.array([[0.0, 1.0], [1.0, 0.0]])
        row = ds.trajectory(
            0 * x,
            np.array([x, -x]),
            np.array([0.5, 0.5]),
            np.array([1.0, 0.0]),
            np.pi / 2,
            1,
            np.array([True, False]),
        )
        self.assertAlmostEqual(row["max_leakage"], 1, delta=1e-12)
        self.assertAlmostEqual(row["max_unsupported"], 1, delta=1e-12)

    def test_verdict_controls(self):
        ops, channels = self.report["operators"], self.report["channels"]
        fake = dict(ops[0], strang=ops[0]["peano"] + 2e-9)
        summary = ds.summarize([fake, *ops[1:]], channels)
        self.assertEqual(summary["verdict"], "falsified")
        self.assertEqual(summary["violations"][0]["row"], 0)
        insensitive = [dict(row, lie=0.0) for row in ops]
        self.assertEqual(ds.summarize(insensitive, channels)["verdict"], "inconclusive")
        with self.assertRaisesRegex(ValueError, "inconclusive"):
            ds.check_density(np.diag([1.01, -0.01]))

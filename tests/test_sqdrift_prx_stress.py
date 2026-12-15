"""Unit and witness-verification checks for the PRX SqDRIFT stress test (mathgraph-orqn.1)."""

from __future__ import annotations

import json
import unittest

import numpy as np

from experiments import stress_sqdrift_prx_theorem as st


class TestSqdriftPrxStress(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads(st.OUTPUT.read_text())

    def test_oracles_and_summary_verdict(self):
        self.assertEqual(
            self.report["script_sha256"],
            st.hashlib.sha256(st.Path(st.__file__).read_bytes()).hexdigest(),
        )
        self.assertEqual(
            self.report["protocol_sha256"],
            st.hashlib.sha256(st.PROTOCOL.read_bytes()).hexdigest(),
        )
        oracles = st.check_oracles()
        self.assertLess(oracles["taylor_quadrature_max_err"], 1e-12)
        self.assertLess(oracles["hubbard_dimer_abs_err"], 1e-12)
        self.assertLess(oracles["fast_qr_trace_norm_max_err"], 1e-10)
        self.assertEqual(self.report["summary"]["verdict"], "no violation observed")
        self.assertEqual(self.report["summary"]["total_violations"], 0)
        self.assertGreater(
            self.report["summary"]["arm_a_skew_50x_N256_gain_over_static"], 10.0
        )
        self.assertTrue(self.report["summary"]["arm_c_all_N512_nonvacuous"])

    def test_majorana_anticommutation_and_skew_separation(self):
        paulis = st.majorana_clique(4)
        self.assertEqual(paulis.shape, (9, 16, 16))
        eye = np.eye(16)
        for i in range(9):
            np.testing.assert_allclose(paulis[i], paulis[i].conj().T, atol=1e-14)
            for j in range(9):
                anticomm = paulis[i] @ paulis[j] + paulis[j] @ paulis[i]
                expected = 2.0 * eye if i == j else np.zeros_like(eye)
                np.testing.assert_allclose(anticomm, expected, atol=1e-14)

        for row in self.report["arm_a"]["rows"]:
            b = row["bounds"]
            self.assertLessEqual(row["tv_distance"], row["distance"] + st.TOL)
            self.assertLessEqual(row["distance"], b["traj_state3"] + st.TOL)
            self.assertLessEqual(b["traj_state3"], b["traj_Hnorm"] + st.TOL)
            self.assertLessEqual(b["traj_Hnorm"], b["traj_orig"] + st.TOL)

    def test_arm_b_hybrid_and_prefix_envelope(self):
        self.assertGreaterEqual(len(self.report["arm_b"]["hybrid_rows"]), 36)
        for row in self.report["arm_b"]["hybrid_rows"]:
            self.assertLessEqual(
                row["dist_to_krylov"], row["hybrid_bound"] + st.TOL
            )
            self.assertLessEqual(
                row["dist_to_exact"], row["aposteriori_bound"] + st.TOL
            )
        for row in self.report["arm_b"]["prefix_rows"]:
            self.assertLessEqual(row["max_prefix_excess"], st.TOL)
            self.assertLessEqual(row["max_floor_excess"], st.TOL)
            self.assertGreaterEqual(row["slack_reduction_factor"], 1.0)

    def test_arm_c_complete_unshortcircuited_trajectories(self):
        self.assertEqual(len(self.report["arm_c"]["rows"]), 8)
        for row in self.report["arm_c"]["rows"]:
            self.assertEqual(row["terms_used"], row["N"])
            self.assertLessEqual(
                row["distance_lower_99pct"], row["bounds"]["traj_state3"] + st.TOL
            )


if __name__ == "__main__":
    unittest.main()

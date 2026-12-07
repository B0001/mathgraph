#!/usr/bin/env python3
"""Unit tests verifying the Lean 4 formalization and axiom audit for mathgraph-5c3."""

from __future__ import annotations

import hashlib
import json
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESULT_PATH = HERE / "result.json"
STANDARD_AXIOMS = {"propext", "Classical.choice", "Quot.sound"}

EXPECTED_MAIN_THEOREMS = (
    "Wkg24Bound.theorem_1_tightened_and_coarse_local_bounds",
    "Wkg24Bound.theorem_2_exact_plus_one_characterization",
    "Wkg24Bound.theorem_3_universal_order_bound",
    "Wkg24Bound.theorem_3_sharp_attainment_family",
    "Wkg24Bound.Digraph.beta1_eq_glmy",
    "Wkg24Bound.Digraph.B_insertEdge_eq_sup_span_genSet",
    "Wkg24Bound.Digraph.delta_beta1_tightened_local_bound",
    "Wkg24Bound.Digraph.delta_beta1_coarse_degree_bound",
    "Wkg24Bound.Digraph.delta_beta1_eq_one_iff_mStar_eq_zero",
    "Wkg24Bound.Digraph.delta_beta1_universal_order_bound",
    "Wkg24Bound.Attainment.attainmentDAG_delta_beta1",
    "Wkg24Bound.Attainment.attainmentDAG_mStar",
    "Wkg24Bound.Attainment.path3DAG_delta_beta1",
)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class TestWkg24BoundLeanAudit(unittest.TestCase):
    """Verify Lean source digests, zero sorrys, and standard-only axioms."""

    def test_result_json_integrity_and_axioms(self) -> None:
        self.assertTrue(RESULT_PATH.is_file(), f"Missing {RESULT_PATH}")
        data = json.loads(RESULT_PATH.read_text(encoding="utf-8"))

        self.assertEqual(data["bead"], "mathgraph-5c3")
        self.assertEqual(data["parent_bead"], "mathgraph-oll")
        self.assertEqual(data["verdict"], "PASS")
        self.assertEqual(data["toolchain"], "leanprover/lean4:v4.36.0-rc2")
        self.assertFalse(data["network_used"])

        # Verify every recorded file digest matches on-disk source.
        for rel_path, expected_sha in data["file_sha256"].items():
            full_path = HERE / rel_path
            self.assertTrue(full_path.is_file(), f"Missing tracked Lean file {rel_path}")
            self.assertEqual(sha256_file(full_path), expected_sha, f"SHA-256 drift on {rel_path}")

        # Verify zero source-level sorrys and zero kernel-level sorryAx / nonstandard axioms.
        self.assertEqual(sum(data["source_sorry_occurrences"].values()), 0)
        summary = data["audit_summary"]
        self.assertEqual(summary["missing_key_theorems"], [])
        self.assertEqual(summary["declarations_with_sorry"], [])
        self.assertEqual(summary["declarations_with_nonstandard_axioms"], [])
        self.assertTrue(set(summary["observed_axioms_union"]).issubset(STANDARD_AXIOMS))

        # Verify all expected main theorems are present and clean.
        key_thms = data["key_theorems"]
        for thm in EXPECTED_MAIN_THEOREMS:
            self.assertIn(thm, key_thms)
            rec = key_thms[thm]
            self.assertEqual(rec["kind"], "theorem")
            self.assertFalse(rec["type_has_sorry"])
            self.assertFalse(rec["value_has_sorry"])
            self.assertTrue(set(rec["axioms"]).issubset(STANDARD_AXIOMS))

        # Verify built .olean exists after lake build.
        olean = HERE / ".lake" / "build" / "lib" / "lean" / "Wkg24Bound.olean"
        self.assertTrue(olean.is_file(), f"Missing compiled olean {olean}")


if __name__ == "__main__":
    unittest.main()

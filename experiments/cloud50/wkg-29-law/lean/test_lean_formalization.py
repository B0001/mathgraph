#!/usr/bin/env python3
"""Unit tests verifying the Lean 4 formalization and axiom audit for mathgraph-xhj."""

from __future__ import annotations

import hashlib
import json
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESULT_PATH = HERE / "result.json"
STANDARD_AXIOMS = {"propext", "Classical.choice", "Quot.sound"}

EXPECTED_MAIN_THEOREMS = (
    "Wkg29Law.law_b_shortcut_rank_and_invariance",
    "Wkg29Law.law_c_transitive_closure_order_complex",
    "Wkg29Law.family_a_unbounded_decrease",
    "Wkg29Law.Digraph.delta_q_eq_one_sub_finrank_quotient",
    "Wkg29Law.Digraph.q_insertEdge_eq_iff",
    "Wkg29Law.Digraph.delta_q_eq_zero_iff",
    "Wkg29Law.Digraph.delta_q_eq_zero_iff_anchor",
    "Wkg29Law.Digraph.delta_q_eq_one_iff_newGens_empty",
    "Wkg29Law.Digraph.newGens_eq_localNewGens",
    "Wkg29Law.Digraph.B_insertEdge_eq_sup_span_newGens",
    "Wkg29Law.Digraph.q_eq_glmyBeta1",
    "Wkg29Law.Digraph.qNat_transitiveClosure_eq_orderComplexBeta1Nat",
    "Wkg29Law.Digraph.q_transitiveClosure_eq_orderComplexBeta1",
    "Wkg29Law.orderComplexBeta1_eq_card_sub_ranks",
    "Wkg29Law.DecreaseFamily.decreaseDAG_q",
    "Wkg29Law.DecreaseFamily.decreaseDAG_insertEdge_q",
    "Wkg29Law.DecreaseFamily.decreaseDAG_delta_q",
    "Wkg29Law.DecreaseFamily.statement_a_unbounded_decrease",
)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class TestWkg29LawLeanAudit(unittest.TestCase):
    """Verify Lean source digests, zero sorrys, and standard-only axioms."""

    def test_result_json_integrity_and_axioms(self) -> None:
        self.assertTrue(RESULT_PATH.is_file(), f"Missing {RESULT_PATH}")
        data = json.loads(RESULT_PATH.read_text(encoding="utf-8"))

        self.assertEqual(data["bead"], "mathgraph-xhj")
        self.assertEqual(data["parent_bead"], "mathgraph-lgb")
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

        # Verify #print axioms output covers every key theorem without truncation.
        self.assertEqual(len(data["print_axioms_output"]), len(key_thms))
        for line in data["print_axioms_output"]:
            self.assertTrue(
                line.endswith("]") or line.endswith("does not depend on any axioms"),
                f"Truncated #print axioms line: {line}",
            )

        # Verify built .olean exists after lake build.
        olean = HERE / ".lake" / "build" / "lib" / "lean" / "Wkg29Law.olean"
        self.assertTrue(olean.is_file(), f"Missing compiled olean {olean}")


if __name__ == "__main__":
    unittest.main()

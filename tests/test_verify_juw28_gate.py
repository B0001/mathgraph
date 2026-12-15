"""Unit tests for scripts/verify_juw28_gate.sh and SqDriftFormal static invariants."""

from pathlib import Path
import re
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[1]
GATE_SCRIPT = ROOT / "scripts" / "verify_juw28_gate.sh"


class TestVerifyJuw28Gate(unittest.TestCase):
    def test_gate_script_syntax_and_help(self):
        self.assertTrue(GATE_SCRIPT.is_file(), f"Missing {GATE_SCRIPT}")
        syntax = subprocess.run(
            ["bash", "-n", str(GATE_SCRIPT)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(syntax.returncode, 0, syntax.stderr)

        help_run = subprocess.run(
            ["bash", str(GATE_SCRIPT), "--help"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(help_run.returncode, 0, help_run.stderr)
        self.assertIn("--dry-run", help_run.stdout)
        self.assertIn("--skip-chem", help_run.stdout)

    def test_gate_script_dry_run_covers_all_four_gates(self):
        dry = subprocess.run(
            ["bash", str(GATE_SCRIPT), "--dry-run"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(dry.returncode, 0, dry.stderr)
        for token in (
            "-DwarningAsError=true",
            "AuditAxioms.lean",
            "cargo clippy",
            "pytest tests",
            "unittest discover -s tests",
            "score-parents --prereg juw28",
            "sqdrift_lookup",
        ):
            self.assertIn(token, dry.stdout)

        dry_no_chem = subprocess.run(
            ["bash", str(GATE_SCRIPT), "--dry-run", "--skip-chem"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(dry_no_chem.returncode, 0, dry_no_chem.stderr)
        self.assertNotIn("test_qdrift_krylov_spec.py", dry_no_chem.stdout)

    def test_sqdrift_lean_sources_have_zero_sorry_tokens(self):
        lean_roots = [
            ROOT / "sqdrift" / "SqDriftFormal",
            ROOT / "sqdrift" / "SqDriftFormal.lean",
            ROOT / "sqdrift" / "Probe.lean",
            ROOT / "sqdrift" / "checks",
        ]
        files = []
        for r in lean_roots:
            if r.is_file():
                files.append(r)
            else:
                files.extend(sorted(r.rglob("*.lean")))
        self.assertGreaterEqual(len(files), 12)

        pattern = re.compile(r"\b(sorry|sorryAx|admit)\b")
        for path in files:
            for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                code = line.split("--", 1)[0]
                self.assertIsNone(
                    pattern.search(code),
                    f"Forbidden sorry/admit token in {path}:{lineno}: {line}",
                )


if __name__ == "__main__":
    unittest.main()

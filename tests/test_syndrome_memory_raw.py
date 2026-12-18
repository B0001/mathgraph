import json
import subprocess
import sys
import unittest
from unittest import mock

from mathgraph.discovery.syndrome_memory import raw

# Two anticommuting pivots on two syndrome wires, k = 0: X on wire 0, then Z0 X1.
CROSS = ((1, 0b01, 0), (1, 0b10, 0b01))
# One pivot carrying a logical Z (wire 2) with k = 1.
FRAME = ((1, 0b001, 0b100),)


class TestRawReadout(unittest.TestCase):
    def test_hand_amplitudes_and_classes(self):
        rows = {s: a for (s, _), (a, _) in raw.effects(0, CROSS, {0, 1}).items()}
        expected = {0: [1, -1j], 1: [-1j, 1], 2: [-1j, -1], 3: [1, 1j]}
        for s, amplitudes in expected.items():
            self.assertEqual(list(rows[s][0][0] + 1j * rows[s][1][0]), amplitudes)
        labels = [raw.label(0, CROSS, {0, 1}, s, 0) for s in range(4)]
        self.assertEqual((labels[0], labels[1]), (labels[2], labels[3]))
        self.assertNotEqual(labels[0], labels[1])
        self.assertEqual(raw.check_case(0, CROSS, frozenset({0, 1})), 1)

    def test_commutation_bits_matter(self):
        raw.check_case(0, CROSS, frozenset({0, 2}))
        with mock.patch.object(raw, "_symplectic", lambda p, q: 0):
            with self.assertRaisesRegex(raw.Discrepancy, "classes"):
                raw.check_case(0, CROSS, frozenset({0, 2}))

    def test_logical_frame_matters(self):
        raw.check_case(1, FRAME, frozenset({0}))
        unframed = lambda k, p, D, s, x, real=raw.label: (x, real(k, p, D, s, x)[1])
        with mock.patch.object(raw, "label", unframed):
            with self.assertRaisesRegex(raw.Discrepancy, "classes"):
                raw.check_case(1, FRAME, frozenset({0}))

    def test_missing_rotation_breaks_flat_rows(self):
        # Reading with one pivot dropped leaves outcomes it should reach at zero.
        with mock.patch.object(raw, "_unitary", lambda k, p, real=raw._unitary: real(k, p[:1])):
            with self.assertRaisesRegex(raw.Discrepancy, "flat diagonal"):
                raw.check_case(0, CROSS, frozenset({0, 1}))

    def test_route_control(self):
        control = raw.route_control()
        self.assertEqual(control["worst_tv"]["Z"], 0.125)
        self.assertLess(control["worst_tv"]["X"], 0.125)
        self.assertTrue(control["below_target"])

    def test_full_domain(self):
        # Fresh interpreter: the resource guard reads the process's peak RSS.
        code = ("import json; from mathgraph.discovery.syndrome_memory import raw; "
                "print(json.dumps(raw.exhaustive()))")
        run = subprocess.run([sys.executable, "-c", code], cwd=raw.ROOT,
                             capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        result = json.loads(run.stdout)
        self.assertNotIn("first_failure", result)
        self.assertEqual((result["lists"], result["cases"]), (6650, 32882))

    def test_replay_rejects_drift(self):
        saved = {"run": {"usage": {"wall_seconds": 1, "peak_rss_bytes": 100}},
                 "checks": {"cases": 1}}
        fresh = json.loads(json.dumps(saved))
        fresh["run"]["usage"]["wall_seconds"] = 2
        raw._compare(saved, fresh)
        fresh["checks"]["cases"] += 1
        with self.assertRaises(ValueError):
            raw._compare(saved, fresh)
        with self.assertRaises(RuntimeError):
            raw._check_limits(dict(wall_seconds=5401, peak_rss_bytes=1))

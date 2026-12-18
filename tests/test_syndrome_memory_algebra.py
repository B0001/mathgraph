import json
import subprocess
import sys
import unittest

from mathgraph.discovery.syndrome_memory import algebra


class TestSyndromeAlgebra(unittest.TestCase):
    def test_empty_and_invalid(self):
        self.assertEqual(algebra.minimal_span(0, (0, 0)).widths, (0, 0, 0))
        empty = algebra.minimal_span(3, ())
        self.assertEqual(empty.intervals, (None,) * 3)
        self.assertEqual(empty.change, (1, 2, 4))
        for args in ((-1, ()), (2, (-1,)), (2, (4,))):
            with self.assertRaises(ValueError):
                algebra.minimal_span(*args)

    def test_crossing_with_gap_and_simultaneous_events(self):
        form = algebra.minimal_span(3, (1, 0, 3, 2))
        self.assertEqual(form.intervals, ((0, 2), (2, 3), None))
        self.assertEqual(form.widths, (0, 1, 1, 1, 0))
        self.assertEqual(algebra._check_matrix((1, 0, 3, 2), form), 2)

    def test_duplicate_ends_and_singleton(self):
        form = algebra.minimal_span(2, (1, 2, 3, 3))
        self.assertEqual(form.rows, (3, 14))
        self.assertEqual(form.change, (3, 2))
        # At cut three the suffix contains only column 3, in the prefix span.
        self.assertEqual(form.widths, (0, 1, 1, 1, 0))
        self.assertEqual(algebra.minimal_span(2, (3, 1)).widths, (0, 0, 0))

    def test_y_pair_and_logical_spectator(self):
        form = algebra.minimal_span(2, (3, 2, 3))
        self.assertEqual(form.change, (1, 3))
        self.assertEqual(form.dual, (3, 2))
        # -YYY -> +XZY, with the third (logical) Y untouched.
        self.assertEqual(form.transform_pauli(-1, 7, 7), (1, 5, 6))

    def test_phase_traps(self):
        a, b, c = algebra.phase_traps()
        self.assertEqual(a["scaled_blocks"][1], [[(-2, -2)]])
        self.assertEqual(b["scaled_blocks"][1][1][0], (2, 2))
        self.assertEqual(c["scaled_blocks"][2], [[(0, -2)]])

    def test_full_domain(self):
        # Fresh interpreter: the resource guard reads the process's peak RSS,
        # which earlier corpus tests in a full suite run push past 4 GB.
        code = ("import json; from mathgraph.discovery.syndrome_memory import algebra; "
                "c = algebra.exhaustive(); print(json.dumps([c['matrices'], c['cuts']]))")
        run = subprocess.run([sys.executable, "-c", code], cwd=algebra.ROOT,
                             capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        matrices, cuts = json.loads(run.stdout)
        self.assertEqual(matrices, sum(2**(a*m) for a in range(4) for m in range(6)))
        self.assertEqual(cuts, sum((m+1)*2**(a*m) for a in range(4) for m in range(6)))

    def test_replay_rejects_drift(self):
        saved = {"run": {"usage": {"wall_seconds": 1, "peak_rss_bytes": 100}},
                 "checks": {"cuts": 1}}
        fresh = json.loads(json.dumps(saved))
        fresh["run"]["usage"]["wall_seconds"] = 2
        algebra._compare(saved, fresh)
        fresh["checks"]["cuts"] += 1
        with self.assertRaises(ValueError):
            algebra._compare(saved, fresh)
        with self.assertRaises(RuntimeError):
            algebra._check_limits(dict(wall_seconds=7201, peak_rss_bytes=1))

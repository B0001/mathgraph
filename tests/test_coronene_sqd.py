import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from mathgraph.discovery import coronene_sqd as m


class ScoreTest(unittest.TestCase):
    def test_every_hardware_point_is_scored(self):
        """Digitized D values carry ~5e-7 relative error; no plotted point may drop out of the verdicts."""
        with tempfile.TemporaryDirectory() as d:
            t = Path(d)
            (t / "ham.json").write_text("{}")
            rows = [dict(arm=arm, N=N, D_target=D, energy=-916.2 - 1e-4 * (arm == "C"),
                         **({"readoff": {str(x): -916.3 for x in m.HW_D}} if D == max(m.TARGETS) else {}))
                    for N in m.NS for D in sorted(set(m.TARGETS) | set(m.HW_D))
                    for arm in (m.ARMS if D in m.TARGETS else ("P",))]
            (t / "sqd.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
            with mock.patch.multiple(m, RESULT=t / "r.json", HAM=t / "ham.json", NPZ=t):
                m.score(t / "sqd.jsonl", t / "none.jsonl")
            r = json.loads((t / "r.json").read_text())
        self.assertEqual(len(r["hardware"]), len(m.NS) * (len(m.HW_D) - 1))
        self.assertEqual(r["verdict"], "equivalent")
        self.assertEqual(r["hardware_verdict"], "replay at least as good as hardware")
        self.assertEqual(r["hardware_verdict_equal_cost"], "replay worse than hardware somewhere")



class ReplicateScoreTest(unittest.TestCase):
    def test_z_uses_the_replicate_spread(self):
        from mathgraph.discovery import coronene_replicates as r
        main = [dict(arm=a, N=5, D_target=29737, energy=-916.2 + d) for a, d in (("P", 0), ("C", 3e-4), ("Pscr", -1e-4))]
        reps = [dict(arm=f"R{b}", N=5, D_target=29737, energy=-916.2 + 1e-4 * x) for b, x in enumerate((1, -1, 2, -2, 0, 1))]
        with tempfile.TemporaryDirectory() as d:
            t = Path(d)
            for name, rows in (("m.jsonl", main), ("r.jsonl", reps)):
                (t / name).write_text("".join(json.dumps(x) + "\n" for x in rows))
            r.score(t / "m.jsonl", t / "r.jsonl", out=t / "s.json")
            out = json.loads((t / "s.json").read_text())
        sd = float(__import__("numpy").std([1e-4 * x for x in (1, -1, 2, -2, 0, 1)], ddof=1))
        self.assertAlmostEqual(out["cells"]["N5_D29737"]["z"]["C"], 3e-4 / (2 ** .5 * sd), places=6)
        self.assertEqual(out["verdict"], "consistent with shot noise")



class CompareLawsTest(unittest.TestCase):
    def test_equal_laws_are_equivalent_and_a_shift_is_different(self):
        from mathgraph.discovery import coronene_replicates as r
        import numpy as np
        g = np.random.default_rng(0)
        def rows(shift):
            return [dict(arm=f"{pre}{b}", N=N, D_target=D, energy=-916.2 + 1e-4 * g.standard_normal() + (shift if pre == "S" else 0))
                    for pre in "RCS" for b in range(10) for N in (5, 10) for D in (29737, 100000, 1000000)]
        verdicts = []
        for shift in (0., 2e-3):
            with tempfile.TemporaryDirectory() as d:
                t = Path(d)
                (t / "a.jsonl").write_text("".join(json.dumps(x) + "\n" for x in rows(shift)))
                r.compare([t / "a.jsonl"], t / "o.json")
                verdicts.append(json.loads((t / "o.json").read_text())["verdict"])
        self.assertEqual(verdicts, ["equivalent", "different"])


if __name__ == "__main__":
    unittest.main()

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


if __name__ == "__main__":
    unittest.main()

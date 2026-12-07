import importlib.util
import json
import os
import subprocess
import sys
from itertools import combinations
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location("n12", Path(__file__).with_name("run.py"))
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)


class N12(unittest.TestCase):
    def test_predicates(self):
        k4 = list(combinations(range(4), 2))           # tetrahedron boundary: dependent, t(e) = 2, chi = 2
        self.assertEqual(run.predicates(4, k4), 2)
        tri = [(0, 1), (0, 2), (1, 2)]                 # one triangle: independent, free edges, chi = 1
        self.assertEqual(run.predicates(3, tri), 1 | 4)
        octa = [(i, j) for i, j in combinations(range(6), 2) if j != i + 3]
        self.assertEqual(run.predicates(6, octa), 2)   # octahedron: K4-free but a mod-2 2-cycle

    @unittest.skipUnless(run.t98.geng_path() and run.TARBALL.exists(), "geng or nauty tarball missing")
    def test_build_and_validate_small(self):
        # CLI, not cmd_*: Pool workers must import run.py as __main__ under spawn.
        with tempfile.TemporaryDirectory() as d:
            cli = lambda *a: subprocess.run([sys.executable, run.__file__, *a, "--bins", d, "--out", f"{d}/r.json"],
                                            check=True, env=os.environ | {"MATHGRAPH_ARTIFACT_DIR": d})
            cli("build")
            cli("validate", "--max-n", "8", "--procs", "2")
            r = json.loads(Path(f"{d}/r.json").read_text())
            self.assertTrue(r["verdict"].startswith("PASS"), r)
            self.assertEqual({k: r["per_n"]["8"][k] for k in "1247"}, {"1": 5506, "2": 325, "4": 2059, "7": 0})


if __name__ == "__main__":
    unittest.main()

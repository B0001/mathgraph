import importlib.util
import json
import os
import subprocess
import sys
from itertools import combinations
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location("z3", Path(__file__).with_name("run.py"))
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)


class Z3(unittest.TestCase):
    def test_predicates(self):
        tri = [(0, 1), (0, 2), (1, 2)]
        self.assertEqual(run.predicates(3, tri), 1 | 4 | 8)
        octa = [(i, j) for i, j in combinations(range(6), 2) if j != i + 3]
        self.assertEqual(run.predicates(6, octa), 2)        # S^2: dependent mod 2 and mod 3
        # 0zo's n = 13 graph: GF(2)-acyclic, H1 = Z/3, so GF(3)-dependent triangles
        self.assertEqual(run.predicates(*run.bw4.decode("L?qa``{wttym~o")), 7)

    @unittest.skipUnless(run.t98.geng_path() and run.n12.TARBALL.exists(), "geng or nauty tarball missing")
    def test_build_and_validate_small(self):
        with tempfile.TemporaryDirectory() as d:
            cli = lambda *a: subprocess.run([sys.executable, run.__file__, *a, "--bins", d, "--out", f"{d}/r.json"],
                                            check=True, env=os.environ | {"MATHGRAPH_ARTIFACT_DIR": d})
            cli("build")
            out = subprocess.run([f"{d}/geng-m15", "-cq", "7"], capture_output=True, check=True).stdout
            self.assertEqual(out, b"")
            cli("validate", "--max-n", "7", "--procs", "2")
            r = json.loads(Path(f"{d}/r.json").read_text())
            self.assertTrue(r["verdict"].startswith("PASS"), r)


if __name__ == "__main__":
    unittest.main()

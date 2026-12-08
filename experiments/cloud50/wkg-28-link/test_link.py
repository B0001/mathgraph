import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

spec = importlib.util.spec_from_file_location("link", Path(__file__).with_name("run.py"))
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)


class LinkPruneTests(unittest.TestCase):
    def test_level_predicates_four_cells(self):
        # Cell (P1=True, P2=True): every vertex deletion of 0zo's torsion graph
        nt, et = run.bw4.decode(run.TORSION_G6)
        for v in range(nt):
            nh, eh = run.t98.delete_vertex(nt, et, v)
            self.assertTrue(run.level_p1(nh, eh))
            self.assertTrue(run.level_p2(nh, eh))
            self.assertTrue(run.level_m55(nh, eh))

        # Cell (P1=True, P2=False): triangulated cylinder
        nc, ec = run.cylinder_graph(6)
        self.assertTrue(run.level_p1(nc, ec))
        self.assertFalse(run.level_p2(nc, ec))
        self.assertFalse(run.level_m55(nc, ec))

        # Cell (P1=False, P2=True): C_10-bipyramid minus one spoke
        ns, es = run.slit_bipyramid(12)
        self.assertFalse(run.level_p1(ns, es))
        self.assertTrue(run.level_p2(ns, es))
        self.assertFalse(run.level_m55(ns, es))

        # Cell (P1=False, P2=False): triangle fan on one hub edge
        nf, ef = run.fan_graph(12)
        self.assertFalse(run.level_p1(nf, ef))
        self.assertFalse(run.level_p2(nf, ef))
        self.assertFalse(run.level_m55(nf, ef))

        # Both n = 11 flag RP^2 graphs satisfy mask 6 and P1 on every vertex deletion
        for g6 in run.RP2_N11_G6:
            nr, er = run.bw4.decode(g6)
            self.assertEqual(run.n12.predicates(nr, er), 6)
            run.verify_vertex_deletions(nr, er, 6)

    @unittest.skipUnless(run.t98.geng_path() and run.n12.TARBALL.exists(), "geng or nauty tarball missing")
    def test_build_and_validate_small(self):
        with tempfile.TemporaryDirectory() as d:
            cli = lambda *a: subprocess.run(
                [sys.executable, run.__file__, *a, "--bins", d, "--out", f"{d}/r.json"],
                check=True, env=os.environ | {"MATHGRAPH_ARTIFACT_DIR": d})
            cli("build")
            out = subprocess.run([f"{d}/geng-m55", "-cq", "7"], capture_output=True, check=True).stdout
            self.assertEqual(out, b"")
            cli("validate", "--max-n", "7", "--procs", "2")
            r = json.loads(Path(f"{d}/r.json").read_text())
            self.assertTrue(r["verdict"].startswith("PASS"), r)
            self.assertEqual(r["hook_level_n_minus_1"]["general_graphs"], sum(run.OEIS_A000088[:7]))


if __name__ == "__main__":
    unittest.main()

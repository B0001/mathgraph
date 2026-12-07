import importlib.util
from itertools import combinations
from pathlib import Path
import shutil
import subprocess
import unittest

spec = importlib.util.spec_from_file_location("bw4", Path(__file__).with_name("run.py"))
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)


def complex_from(tris):
    labels = sorted({v for t in tris for v in t})
    idx = {v: i for i, v in enumerate(labels)}
    tris = sorted(tuple(sorted(idx[v] for v in t)) for t in tris)
    edges = sorted({e for t in tris for e in run.sides(t)})
    return len(labels), edges, tris


def dunce_hat():  # wkg-28 control, 13 vertices
    outer = (0, 1, 2, 0, 1, 2, 0, 2, 1)
    tris = []
    for i, u in enumerate(outer):
        j = (i + 1) % 9
        v, w, x = outer[j], 3 + i, 3 + j
        tris += [tuple(sorted((u, v, w))), tuple(sorted((v, w, x))), (min(w, x), max(w, x), 12)]
    return complex_from(tris)


RP2 = complex_from([(1, 2, 4), (1, 2, 6), (1, 3, 5), (1, 3, 6), (1, 4, 5),
                    (2, 3, 4), (2, 3, 5), (2, 5, 6), (3, 4, 6), (4, 5, 6)])


class Bw4(unittest.TestCase):
    def test_decode_and_triangles(self):
        n, edges = run.decode("Bw")
        self.assertEqual((n, edges), (3, [(0, 1), (0, 2), (1, 2)]))
        self.assertEqual(run.triangles(n, edges), [(0, 1, 2)])
        octa = [(i, j) for i, j in combinations(range(6), 2) if j != i + 3]
        self.assertEqual(len(run.triangles(6, octa)), 8)

    def test_smith(self):
        self.assertEqual(run.smith([[2, 4, 4], [-6, 6, 12], [10, -4, -16]]), [2, 6, 12])

    def test_dunce_hat(self):
        n, edges, tris = dunce_hat()
        self.assertEqual((n, len(edges), len(tris)), (13, 39, 27))
        self.assertTrue(run.core_nonempty(run.peel(n, edges, tris)))
        self.assertTrue(run.homology(n, edges, tris)["acyclic"])
        self.assertEqual(run.exact_collapse(n, edges, tris)[0], False)

    def test_rp2_torsion(self):
        h = run.homology(*RP2)
        self.assertEqual((h["torsion"], h["det"], h["GF2"], h["GF3"]), ([2], 2, [0, 1, 1], [0, 0, 0]))
        self.assertFalse(h["acyclic"])

    def test_octahedron_and_cone(self):
        octa = [(i, j) for i, j in combinations(range(6), 2) if j != i + 3]
        h = run.homology_snf(6, octa, run.triangles(6, octa))
        self.assertEqual(h["betti"], (0, 0, 1))
        cone = [(0, 1), (0, 2), (0, 3), (1, 2), (2, 3)]
        tris = run.triangles(4, cone)
        self.assertFalse(run.core_nonempty(run.peel(4, cone, tris)))
        self.assertEqual(run.exact_collapse(4, cone, tris)[0], True)
        self.assertTrue(run.homology(4, cone, tris)["acyclic"])

    def test_greedy_matches_oracle_on_five_labels(self):
        """Every triangle set on five labels with chi 1, flag or not."""
        triples = list(combinations(range(5), 3))
        checked = 0
        for mask in range(1, 1 << 10):
            n, edges, tris = complex_from([t for k, t in enumerate(triples) if mask >> k & 1])
            if n - len(edges) + len(tris) != 1:
                continue
            greedy = not run.core_nonempty(run.peel(n, edges, tris))
            self.assertEqual(greedy, run.exact_collapse(n, edges, tris)[0])
            checked += 1
        self.assertGreater(checked, 500)

    @unittest.skipUnless(shutil.which("geng"), "nauty geng not installed")
    def test_small_orders_match_oeis(self):
        for n in range(1, 7):
            out = sum(run.work((n, r, False))["counts"].get("graphs", 0) for r in range(run.MOD))
            self.assertEqual(out, run.OEIS_A001349[n - 1])
        whole = subprocess.run(["geng", "-cq", "6"], capture_output=True, text=True).stdout.split()
        self.assertEqual(len(whole), 112)


if __name__ == "__main__":
    unittest.main()

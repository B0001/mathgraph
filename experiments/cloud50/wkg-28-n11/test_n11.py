import importlib.util
from itertools import combinations
from pathlib import Path
import shutil
import unittest

spec = importlib.util.spec_from_file_location("t98", Path(__file__).with_name("run.py"))
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)
bw4 = run.bw4


class T98(unittest.TestCase):
    def test_tree_link(self):
        path = [(0, 1), (1, 2)]                      # end vertex: link is a point
        self.assertEqual(run.tree_link(run.adjacency(3, path)), 0)
        c4 = [(0, 1), (1, 2), (2, 3), (0, 3)]        # every link is two points
        self.assertIsNone(run.tree_link(run.adjacency(4, c4)))
        k4 = list(combinations(range(4), 2))         # every link is a triangle
        self.assertIsNone(run.tree_link(run.adjacency(4, k4)))
        fan = [(0, 1), (0, 2), (0, 3), (1, 2), (2, 3)]  # cone over a path: apex link is P3
        self.assertEqual(run.tree_link(run.adjacency(4, fan)), 0)

    def test_gf2_b2_matches_bw4(self):
        octa = [(i, j) for i, j in combinations(range(6), 2) if j != i + 3]
        self.assertEqual(run.gf2_b2(6, bw4.triangles(6, octa)), 1)
        rp2 = [(1, 2, 4), (1, 2, 6), (1, 3, 5), (1, 3, 6), (1, 4, 5),
               (2, 3, 4), (2, 3, 5), (2, 5, 6), (3, 4, 6), (4, 5, 6)]
        self.assertEqual(run.gf2_b2(7, rp2), 1)  # labels < 7; Z/2 torsion shows over GF(2)

    def test_delete_vertex(self):
        self.assertEqual(run.delete_vertex(4, [(0, 1), (1, 3), (2, 3)], 1), (3, [(1, 2)]))

    @unittest.skipUnless(run.geng_path(), "nauty geng not installed")
    def test_validate_small(self):
        for n in range(1, 8):
            parts = [run.work((n, r, 8, True)) for r in range(8)]
            self.assertEqual(run.total(parts)["graphs"], run.OEIS_A001349[n - 1])
        self.assertEqual(run.geng_counts(8), 8)


if __name__ == "__main__":
    unittest.main()

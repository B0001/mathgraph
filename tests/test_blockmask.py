"""Block masking vs equal-k controls (mathgraph-6ns): the masks, the equal-k
ceiling, and the kill criteria, on synthetic data. Pure logic."""

import unittest

import numpy as np

from mathgraph.blockmask import (W, added, conditions, draw, eligible, global_top_k,
                                 kill_test, paired, verdict, window)


class FreshArm(unittest.TestCase):
    def rows(self):
        r = lambda n, kind="theorem", doc="A fact.": {"name": n, "kind": kind, "doc": doc}
        return [r("a"), r("b"), r("c", kind="def"), r("d", doc=""), r("e"), r("e"), r("f")]

    def test_eligible(self):
        got = [x["name"] for x in eligible(self.rows(), scored={"b"})]
        self.assertEqual(got, ["a", "f"])  # no def, no empty doc, no repeated name, no scored

    def test_draw_is_seeded_and_order_free(self):
        pool = eligible(self.rows(), set())
        self.assertEqual([x["name"] for x in draw(pool, 1, 1)],
                         [x["name"] for x in draw(list(reversed(pool)), 1, 1)])

    def test_window_is_inclusive(self):
        self.assertEqual(window([10, 10 + W, 11 + W, 10 - W], 10).tolist(),
                         [True, True, False, True])


class Conditions(unittest.TestCase):
    # positions: 0 own row, 1 twin (base mask); 2-3 block; 4-6 module outside
    # the window; 7-9 elsewhere
    s = np.array([1.0, .99, .90, .50, .95, .80, .40, .93, .70, .10], dtype=np.float32)

    def run_(self, **kw):
        args = dict(base_mask=[0, 1], block=[2, 3], outside=[4, 5, 6], fam=[7])
        args.update(kw)
        return conditions(self.s.copy(), **args)

    def test_each_condition(self):
        c = self.run_()
        self.assertEqual(c["k"], 2)
        self.assertEqual(c["base"], (np.float32(.95), 4))     # own row and twin masked
        self.assertEqual(c["a"][1], 4)                          # block held no top-1
        self.assertEqual(c["b"][1], 7)                          # 4 and 5 removed
        self.assertEqual(c["c"][1], 2)                          # global top-2: 4 and 7
        self.assertEqual(c["d"][1], 4)
        self.assertEqual(c["t1"][1], 7)
        self.assertFalse(c["top1_in_block"])
        self.assertEqual(c["short"], 0)

    def test_scores_are_untouched(self):
        s = self.s.copy()
        conditions(s, [0, 1], [2, 3], [4, 5, 6], [7])
        np.testing.assert_array_equal(s, self.s)

    def test_top1_outside_block_cannot_move(self):
        # the pre-registered C3 is mechanically zero for a max-cosine score
        rng = np.random.default_rng(0)
        for _ in range(200):
            s = rng.random(30).astype(np.float32)
            blk = rng.choice(np.arange(2, 30), 5, replace=False).tolist()
            c = conditions(s, [0, 1], blk, [], [])
            if not c["top1_in_block"]:
                self.assertEqual(c["a"][0], c["base"][0])

    def test_global_top_k_is_a_ceiling(self):
        rng = np.random.default_rng(1)
        for _ in range(200):
            s = rng.random(40).astype(np.float32)
            idx = rng.permutation(np.arange(3, 40))
            c = conditions(s, [0, 1, 2], idx[:4].tolist(), idx[4:12].tolist(), idx[12:14].tolist())
            self.assertLessEqual(c["c"][0], c["a"][0])
            self.assertLessEqual(c["c"][0], c["b"][0])
            self.assertLessEqual(c["d"][0], c["a"][0])

    def test_empty_block_is_base(self):
        c = self.run_(block=[])
        for x in ("a", "b", "c"):
            self.assertEqual(c[x], c["base"])

    def test_shortfall(self):
        c = self.run_(outside=[6])
        self.assertEqual(c["short"], 1)
        self.assertEqual(c["b"][1], 4)                          # only row 6 could go

    def test_global_top_k_skips_mask_and_breaks_ties_by_position(self):
        s = np.array([9, 5, 5, 5, 1], dtype=np.float32)
        self.assertEqual(global_top_k(s, [0], 2).tolist(), [1, 2])

    def test_added(self):
        sn = np.array([.2, .9, .6, .95], dtype=np.float32)
        r = added(.5, sn, block=[0, 2], outside=[1, 3], every=[0, 1, 2])
        self.assertAlmostEqual(r["sib_block"], .6, places=5)
        self.assertAlmostEqual(r["sib_outside"], .95, places=5)    # equal k = 2: rows 3, 1
        self.assertAlmostEqual(r["sib_all"], .9, places=5)         # row 3 excluded
        self.assertEqual(r["short"], 0)


class Kill(unittest.TestCase):
    def v(self, base, a, b, c=None, d=None):
        arr = lambda x: np.array(x, dtype=float)
        return {"base": arr(base), "a": arr(a), "b": arr(b),
                "c": arr(c if c is not None else a), "d": arr(d if d is not None else a)}

    def test_strong_block_survives_c1_c2(self):
        n = 400
        base = [1] * 100 + [0] * (n - 100)
        a = [0] * n
        v = self.v(base, a, base)
        kt = kill_test(v, [0] * 400, [False] * 100 + [True] * 300, np.random.default_rng(0), 2000)
        self.assertEqual(kt["C1"]["closure"], 1.0)
        self.assertFalse(kt["C1"]["kill"])
        self.assertFalse(kt["C2"]["kill"])
        self.assertTrue(kt["C3"]["kill"])                       # zero in the subset
        self.assertEqual(kt["C3"]["base_minus_a"]["diff"], 0.0)
        vd = verdict(kt)
        self.assertTrue(vd["killed"])
        self.assertFalse(vd["killed_without_mechanical_C3"])

    def test_weak_block_killed_by_c1_and_c2(self):
        base = [1] * 100 + [0] * 300
        a = [0] * 20 + [1] * 80 + [0] * 300
        b = [0] * 40 + [1] * 60 + [0] * 300               # the control wins
        kt = kill_test(self.v(base, a, b), [0] * 400, [True] * 400,
                       np.random.default_rng(0), 2000)
        self.assertAlmostEqual(kt["C1"]["closure"], 0.2)
        self.assertTrue(kt["C1"]["kill"])
        self.assertTrue(kt["C2"]["kill"])

    def test_no_gap_kills_c1(self):
        base = [1] * 10 + [0] * 390
        kt = kill_test(self.v(base, [0] * 400, base), [1] * 10 + [0] * 390,
                       [True] * 400, np.random.default_rng(0), 2000)
        self.assertTrue(kt["C1"]["kill"])
        self.assertEqual(kt["C1"]["reason"], "no gap to close")

    def test_equal_k_ratio(self):
        base = [1] * 100 + [0] * 300
        a = [0] * 30 + [1] * 70 + [0] * 300
        c = [0] * 60 + [1] * 40 + [0] * 300
        kt = kill_test(self.v(base, a, base, c), [0] * 400, [True] * 400,
                       np.random.default_rng(0), 2000)
        self.assertAlmostEqual(kt["equal_k_ratio_a_over_c"]["point"], 0.5)

    def test_paired_p(self):
        r = paired([1, 1, 1, 0], [0, 0, 0, 0], np.random.default_rng(0), 2000)
        self.assertEqual(r["diff"], 0.75)
        self.assertLess(r["p"], 0.05)
        r = paired([0, 0], [0, 0], np.random.default_rng(0), 2000)
        self.assertEqual((r["diff"], r["half_width"], r["p"]), (0.0, 0.0, 1.0))


if __name__ == "__main__":
    unittest.main()

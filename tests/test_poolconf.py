"""mathgraph-33z: poolconf's rules, conformal row, selection rule and dump, on synthetic data."""

import hashlib
import json
import math
import os
import subprocess
import tempfile
import unittest

import numpy as np

from mathgraph import poolconf as pc
from mathgraph.replay import Repo
from tests.test_replay import TEX, commit, stmt


def fake_encoder(texts):
    out = []
    for t in texts:
        v = np.random.default_rng(int(hashlib.sha1(t.encode()).hexdigest()[:8], 16)).normal(size=8)
        out.append(v / np.linalg.norm(v))
    return np.asarray(out, np.float32).reshape(len(texts), 8)


def ev(project, seq, positive, top, n=None, gold_pos=(), commit=None, top1="x", gold=("g",)):
    return {"project": project, "seq": seq, "commit": commit or f"{project}{seq}", "positive": positive,
            "top": list(top), "n_cand": len(top) if n is None else n, "gold_pos": list(gold_pos),
            "gold": list(gold) if positive else [], "bge": {"top": top1, "cos": top[0] if top else None}}


class Rules(unittest.TestCase):
    def test_pwm_recovers_gpd(self):
        rng = np.random.default_rng(0)
        xi, sig = pc.gpd_pwm(rng.exponential(2.0, 200_000))
        self.assertAlmostEqual(xi, 0.0, delta=0.02)
        self.assertAlmostEqual(sig, 2.0, delta=0.05)
        u = rng.uniform(size=200_000)
        xi, sig = pc.gpd_pwm(1.5 * (u ** -0.2 - 1) / 0.2)          # GPD(xi=0.2, sigma=1.5)
        self.assertAlmostEqual(xi, 0.2, delta=0.03)
        self.assertAlmostEqual(sig, 1.5, delta=0.06)

    def test_evt_monotone_finite_and_gumbel_branch(self):
        tail = [0.8 - 0.004 * i for i in range(99)]
        vals = [pc.evt([s1] + tail, 5000) for s1 in (0.8, 0.85, 0.9, 1.0, 1.5)]
        self.assertTrue(all(math.isfinite(v) for v in vals))
        self.assertEqual(vals, sorted(vals))
        self.assertLess(vals[0], vals[-1])
        self.assertEqual(pc.evt([0.9, 0.8, 0.7, 0.6], 4), -math.inf)
        s, n = [0.9] + tail[:29], 30                                  # N < 40: exponential tail
        k, u = 20, s[19]
        y = np.asarray(s[1:19]) - u
        x = (18 / 29) * math.exp(-(s[0] - u) / y.mean())
        self.assertAlmostEqual(pc.evt(s, n), -math.log10(1 - (1 - x) ** n), places=9)

    def test_pool_correction_nearly_cancels(self):
        # zeta * N = m * N / (N - 1): the max-of-N factor tracks the tail fraction, so N barely moves it
        s = [0.84] + [0.8 - 0.004 * i for i in range(99)]
        a, b = pc.evt(s, 50), pc.evt(s, 50_000)
        self.assertLess(a, b)
        self.assertAlmostEqual(a, b, delta=0.02)

    def test_features(self):
        s = [0.9, 0.8, 0.7, 0.7, 0.7, 0.7, 0.7, 0.7, 0.7, 0.1]
        f = pc.features({"top": s, "n_cand": 1000}, b=0.05)
        self.assertAlmostEqual(f["margin"], 0.1)
        self.assertAlmostEqual(f["sep"], 1 - np.mean(s[1:9]) / 0.9)      # ranks 2..9 only
        self.assertAlmostEqual(f["cosN"], 0.9 - 0.15)
        f1 = pc.features({"top": [0.5], "n_cand": 1}, b=0.05)
        self.assertEqual((f1["margin"], f1["sep"], f1["evt"]), (-math.inf,) * 3)
        self.assertEqual(set(pc.features({"top": [], "n_cand": 0}, 0.1).values()), {-math.inf})

    def test_fit_b_prefers_the_pool_correction_that_separates(self):
        # positives in small pools, negatives in big pools with inflated cos: b > 0 should win
        dev = [ev("a", i, True, [0.70 + 0.001 * i, 0.5], n=100) for i in range(20)]
        dev += [ev("b", i, False, [0.72 + 0.001 * i, 0.5], n=100_000) for i in range(20)]
        b, curve = pc.fit_b(dev)
        self.assertGreater(b, 0)
        self.assertEqual(curve[b], max(curve.values()))
        self.assertEqual(pc.fit_b([ev("a", 0, True, [0.9, 0.1], n=10), ev("a", 1, False, [0.1, 0.0], n=10)])[0], 0.0)


class Conformal(unittest.TestCase):
    def test_past_only_with_refusal(self):
        evs = [ev("p", i, True, [0.5 + 0.01 * i, 0.4 + 0.01 * i], gold_pos=[0]) for i in range(12)]
        evs.append(ev("p", 12, False, [0.6, 0.3]))
        evs.append(ev("q", 0, False, [0.99, 0.1]))             # another project: no calibration
        pc.conformal(evs)
        self.assertIsNone(evs[3]["dnull"])                      # 3 past positives < 9
        self.assertEqual(evs[3]["dnull_n"], 3)
        e = evs[12]
        nulls = sorted(0.4 + 0.01 * i for i in range(12))       # gold deleted: rank 2 stands in
        self.assertAlmostEqual(e["q"], nulls[math.ceil(13 * 0.9) - 1])
        self.assertEqual(e["dnull"], 0.6 > e["q"])
        self.assertIsNone(evs[13]["dnull"])
        before = evs[10]["q"]
        evs.append(ev("p", 13, True, [0.0, -1.0], gold_pos=[0]))   # a later event changes nothing earlier
        pc.conformal(evs)
        self.assertEqual(evs[10]["q"], before)

    def test_same_commit_is_not_calibration(self):
        evs = [ev("p", 0, True, [0.5, 0.4], gold_pos=[0], commit="c") for _ in range(20)]
        pc.conformal(evs)
        self.assertTrue(all(e["dnull"] is None for e in evs))

    def test_null_score(self):
        self.assertEqual(pc.null_score({"top": [0.9, 0.8, 0.7], "gold_pos": [0, 1]}), 0.7)
        self.assertEqual(pc.null_score({"top": [0.9, 0.8], "gold_pos": []}), 0.9)


class Selection(unittest.TestCase):
    def test_stop_rule(self):
        self.assertFalse(pc.stop({"a": 100, "b": 100, "c": 100}))
        self.assertFalse(pc.stop({"a": 20, "b": 20, "c": 20, "d": 20, "e": 19}))      # 80 < 150
        self.assertTrue(pc.stop({"a": 20, "b": 20, "c": 20, "d": 100, "e": 5}))

    def test_paired_p(self):
        a, b = np.array([0.6, 0.7, np.nan, 0.5]), np.array([0.5, 0.5, 0.5, 0.5])
        self.assertEqual(pc.paired_p(a, b), 0.5)

    def test_registered_list_is_ordered_and_unique(self):
        slugs = [s for s, _ in pc.FRESH]
        self.assertEqual(slugs[:4], ["AlexKontorovich/PrimeNumberTheoremAnd", "leanprover-community/sphere-eversion",
                                     "leanprover-community/flt-regular", "RemyDegenne/brownian-motion"])
        self.assertEqual(slugs[4:], sorted(slugs[4:], key=str.lower))
        self.assertEqual(len(set(slugs)), len(slugs))


def history(d: str, n: int, tag: str = "A") -> None:
    """n tag-existing-declaration commits and one planned-name commit, over an untagged root."""
    subprocess.run(["git", "init", "-q", d], check=True)
    lean = "".join(f"theorem {tag}.t{i} : True := trivial\n" for i in range(n + 3))
    body = stmt("u0")
    commit(d, {"P/A.lean": lean, TEX: body}, "root")
    for i in range(n):
        body += stmt(f"s{i}", f"{tag}.t{i}")
        commit(d, {TEX: body}, f"tag {i}")
    body += stmt("plan", f"{tag}.later")
    commit(d, {TEX: body}, "planned")
    commit(d, {"P/B.lean": f"theorem {tag}.later : True := trivial\n"}, "declare it")


class Dump(unittest.TestCase):
    def test_rank_dump_and_selection(self):
        with tempfile.TemporaryDirectory() as d:
            dev, fresh = os.path.join(d, "dev"), os.path.join(d, "src")
            os.makedirs(dev)
            history(os.path.join(dev, "devproj"), 2, "D")
            history(os.path.join(fresh, "one"), 3, "A")
            history(os.path.join(fresh, "two"), 1, "B")
            subprocess.run(["git", "clone", "-q", os.path.join(dev, "devproj"), os.path.join(fresh, "fork")],
                           check=True)

            repo = Repo(os.path.join(fresh, "one"))
            _, evs, _ = pc.census(repo, set())
            self.assertEqual([e["positive"] for e in evs], [True, True, True, False])
            self.assertEqual([e["seq"] for e in evs], sorted(e["seq"] for e in evs))
            pc.rank_dump(repo, evs, fake_encoder, topk=3)
            for e in evs:
                self.assertEqual(e["top"], sorted(e["top"], reverse=True))
                self.assertEqual(len(e["top"]), min(3, e["n_cand"]))
                self.assertAlmostEqual(e["bge"]["cos"], e["top"][0], places=6)
                if e["positive"] and e["bge"]["rank"] <= 3:
                    self.assertIn(e["bge"]["rank"] - 1, e["gold_pos"])

            fetcher = lambda slug, pin, dest: os.path.join(fresh, slug)   # noqa: E731
            old = pc.MIN_EVENTS, pc.MIN_PROJECTS, pc.MIN_POOL
            pc.MIN_EVENTS, pc.MIN_PROJECTS, pc.MIN_POOL = 3, 1, 3
            try:
                rec, kept = pc.select(fresh, dev, set(), fetcher,
                                      [("fork", "x"), ("two", "x"), ("one", "x"), ("never", "x")])
            finally:
                pc.MIN_EVENTS, pc.MIN_PROJECTS, pc.MIN_POOL = old
            self.assertEqual([(w["project"], w["status"]) for w in rec["walk"]],
                             [("fork", "duplicate_history"), ("two", "too_few_events"), ("one", "qualified")])
            self.assertEqual(list(kept), ["one"])
            self.assertTrue(rec["stopped_by_rule"])


class Score(unittest.TestCase):
    def test_score_end_to_end(self):
        rng = np.random.default_rng(1)

        def mk(projects, per):
            out = []
            for p in projects:
                for i in range(per):
                    pos = bool(i % 2)
                    top = sorted(rng.uniform(0.3, 0.7, 30).tolist() + [0.75 + 0.1 * pos * rng.uniform()],
                                 reverse=True)
                    e = ev(p, i, pos, top, n=int(rng.integers(40, 5000)), gold_pos=[0] if pos else [],
                           top1="g" if pos else "x")
                    e["date"], e["block"], e["labels"] = "2025-01-01", f"b{i}", ["pre" if pos else "same"]
                    out.append(e)
            return out

        with tempfile.TemporaryDirectory() as d:
            for name, evs in (("dev", mk("abcdef", 30)), ("fresh", mk("wxyz", 40))):
                with open(os.path.join(d, f"{name}.json"), "w") as fh:
                    json.dump({"events": evs, "census": {"walk": []}}, fh)
            res = pc.score(os.path.join(d, "dev.json"), os.path.join(d, "fresh.json"),
                           os.path.join(d, "out.json"), n_boot=50)
            self.assertFalse(res["kill_test"]["inconclusive"])
            self.assertEqual(set(res["kill_test"]["rules"]), set(pc.RULES))
            for r in pc.TESTED:
                self.assertIn(res["kill_test"]["rules"][r]["killed"], (True, False))
            self.assertIn("P4_auroc_gain_below_0.03", res["kill_test"]["rules"]["evt"])
            dev_cov = res["dev"]["rules"]["cos"]["at_tau"]["coverage"]
            self.assertLessEqual(dev_cov, 0.10 + 1e-9)
            with open(os.path.join(d, "out.json")) as fh:
                self.assertEqual(len(json.load(fh)["fresh_events"]), 160)


if __name__ == "__main__":
    unittest.main()

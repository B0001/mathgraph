"""mathgraph.discovery.ablation_bench on synthetic graphs only.

Nothing here reads a blueprint: the prereg forbids any score on those graphs
before it is committed (mathgraph-juw.2)."""

import hashlib
import math
import os
import random
import tempfile
import unittest
from unittest import mock

import networkx as nx

from mathgraph.discovery import ablation_bench as ab
from mathgraph.discovery.gap_detector import GapDetector


def random_dag(n=40, p=0.12, seed=0):
    rng = random.Random(seed)
    G = nx.DiGraph()
    names = [f"n{i:02d}" for i in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            if rng.random() < p:
                G.add_edge(names[i], names[j])
    return G


def two_cliques_dag(k=7):
    """Two dense blocks, edges only inside a block (i < j). Masked edges are
    within-block pairs that share many neighbours: easy for AA, hard for PA-free
    random."""
    G = nx.DiGraph()
    for blk in "ab":
        for i in range(k):
            for j in range(i + 1, k):
                G.add_edge(f"{blk}{i}", f"{blk}{j}")
    return G


class Masking(unittest.TestCase):
    def test_n_masked_rounds_half_up(self):
        self.assertEqual([ab.n_masked(e) for e in (497, 220, 320, 293, 74, 195)],
                         [50, 22, 32, 29, 7, 20])
        self.assertEqual(ab.n_masked(5), 1)
        with self.assertRaises(ValueError):
            ab.n_masked(4)

    def test_pinned_counts_match_prereg_table(self):
        text = open(ab.PREREG, encoding="utf-8").read()
        for p, n, e in ab.PROJECTS:
            self.assertIn(f"| {p} |", text)
            row = next(l for l in text.splitlines() if l.startswith(f"| {p} |"))
            self.assertIn(f"| {n} | {e} |", row)

    def test_run_seed_deterministic_and_well_formed(self):
        G = random_dag()
        a, b = ab.run_seed(G, 3), ab.run_seed(G, 3)
        self.assertEqual(a, b)
        self.assertEqual(a["masked"], ab.n_masked(G.number_of_edges()))
        self.assertNotEqual(a, ab.run_seed(G, 4))
        for m in ab.METHODS:
            self.assertTrue(0.0 <= a["recall"][m] <= 1.0)
        self.assertLessEqual(a["gap_candidates"], a["candidates"])
        self.assertTrue(0.0 <= a["ceiling"] <= 1.0)

    def test_input_graph_untouched(self):
        G = random_dag()
        before = set(G.edges())
        ab.run_seed(G, 0)
        self.assertEqual(set(G.edges()), before)


class Scores(unittest.TestCase):
    def test_oracle_detector_gets_full_recall(self):
        """A detector that knows the masked edges ranks them first: recall 1.0.
        Checks the ranking/recall plumbing, including that it reads raw_score."""
        G = random_dag(seed=1)
        seed = 2
        rng = random.Random(seed)
        masked = set(rng.sample(sorted(G.edges()), ab.n_masked(G.number_of_edges())))

        class Oracle(GapDetector):
            def detect_missing_prerequisite_bridges(self, top_k=None, min_score=0.0):
                out = super().detect_missing_prerequisite_bridges(top_k=None, min_score=-1e9)
                for c in out:
                    c.metadata["raw_score"] = 1.0 if (c.source_node, c.target_node) in masked else 0.0
                return out
        r = ab.run_seed(G, seed, detector=Oracle)
        self.assertEqual(r["recall"]["gap_detector"], r["ceiling"])

    def test_ceiling_excludes_transitively_implied_edges(self):
        # a->b->c plus a->c: masking a->c leaves it reachable, so gap_detector
        # cannot propose it, while the baselines can
        G = nx.DiGraph([("a", "b"), ("b", "c"), ("a", "c"), ("c", "d"), ("d", "e")])
        ceilings = []
        for s in range(30):
            rng = random.Random(s)
            (m,) = rng.sample(sorted(G.edges()), 1)
            r = ab.run_seed(G, s)
            ceilings.append((m, r["ceiling"]))
        self.assertTrue(any(m == ("a", "c") and c == 0.0 for m, c in ceilings))
        # c->d is a component bridge: gap_detector's proposals depend on node
        # insertion order (the per-seed shuffle), and on seed 27 it is missed
        self.assertTrue(all(c == 1.0 for m, c in ceilings if m not in (("a", "c"), ("c", "d"))))

    def test_adamic_adar_beats_random_on_dense_blocks(self):
        G = two_cliques_dag()
        res = ab.evaluate({"blocks": G}, seeds=range(10), b=200)
        rec = res["projects"]["blocks"]["recall"]
        self.assertGreater(rec["adamic_adar"], rec["random"])
        self.assertGreater(rec["common_neighbours"], rec["random"])

    def test_random_baseline_near_chance(self):
        G = random_dag(n=30, p=0.15, seed=5)
        runs = [ab.run_seed(G, s) for s in range(40)]
        k = 2 * runs[0]["masked"]
        chance = sum(k / r["candidates"] for r in runs) / len(runs)
        got = sum(r["recall"]["random"] for r in runs) / len(runs)
        self.assertLess(abs(got - chance), 0.1)

    def test_baseline_formulas_on_hand_graph(self):
        # x and y share neighbours h (degree 4) and k (degree 2); z touches only h
        G = nx.DiGraph([("h", "x"), ("h", "y"), ("h", "z"), ("w", "h"),
                        ("k", "x"), ("k", "y")])
        cn, aa, pa = ab.neighbour_scores(G)
        self.assertEqual(cn(("x", "y")), 2)
        self.assertAlmostEqual(aa(("x", "y")), 1 / math.log(4) + 1 / math.log(2))
        self.assertEqual(pa(("x", "y")), 4)
        self.assertEqual(pa(("x", "z")), 2)
        self.assertEqual(cn(("x", "w")), 1)
        self.assertEqual(aa(("w", "k")), 0)


class Aggregation(unittest.TestCase):
    def test_bootstrap_constant_and_order(self):
        for v in ab.cluster_bootstrap([0.2] * 6, b=500):
            self.assertAlmostEqual(v, 0.2)
        lo, hi = ab.cluster_bootstrap([0.0, 0.1, 0.2, 0.3, 0.4, 0.5], b=2000)
        self.assertLess(lo, 0.25)
        self.assertGreater(hi, 0.25)
        self.assertEqual(ab.cluster_bootstrap([0.0, 0.5, 1.0], b=300),
                         ab.cluster_bootstrap([0.0, 0.5, 1.0], b=300))

    def test_verdict_rule(self):
        self.assertEqual(ab.verdict(0.05, [0.01, 0.09]), "SURVIVE")
        self.assertEqual(ab.verdict(0.049, [0.01, 0.09]), "KILL")
        self.assertEqual(ab.verdict(0.2, [0.0, 0.4]), "KILL")
        self.assertEqual(ab.verdict(0.2, [-0.1, 0.4]), "KILL")
        self.assertEqual(ab.verdict(-0.1, [-0.2, 0.0]), "KILL")

    def test_evaluate_structure_and_pooling(self):
        graphs = {"one": random_dag(seed=1), "two": random_dag(n=30, seed=2),
                  "three": two_cliques_dag(5)}
        res = ab.evaluate(graphs, seeds=range(3), b=200)
        self.assertEqual(list(res["projects"]), ["one", "two", "three"])
        for m in ab.METHODS:
            mean = sum(res["projects"][p]["recall"][m] for p in graphs) / 3
            self.assertAlmostEqual(res["pooled"][m]["recall"], mean)
        prim = res["contrasts"]["gap_detector_minus_adamic_adar"]
        self.assertAlmostEqual(prim["delta"], res["pooled"]["gap_detector"]["recall"]
                               - res["pooled"]["adamic_adar"]["recall"])
        self.assertEqual(res["primary"]["delta"], prim["delta"])
        self.assertEqual(res["verdict"], ab.verdict(prim["delta"], prim["ci95"]))
        self.assertEqual(len(res["projects"]["one"]["per_seed"]), 3)

    def test_rejects_cyclic_graph(self):
        with self.assertRaises(ValueError):
            ab.evaluate({"cyc": nx.DiGraph([("a", "b"), ("b", "c"), ("c", "a")] * 4)},
                        seeds=range(1), b=10)


class Guards(unittest.TestCase):
    def test_prereg_sha_pinned_to_file_on_disk(self):
        with open(ab.PREREG, "rb") as fh:
            self.assertEqual(hashlib.sha256(fh.read()).hexdigest(), ab.PREREG_SHA256)

    def test_refuses_missing_or_edited_prereg(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "prereg.md")
            with self.assertRaises(SystemExit):
                ab.check_prereg(p)
            with open(p, "w") as fh:
                fh.write("edited")
            with self.assertRaises(SystemExit):
                ab.check_prereg(p)
            info = ab.check_prereg(p, hashlib.sha256(b"edited").hexdigest())
            self.assertEqual(info["sha256"], hashlib.sha256(b"edited").hexdigest())

    def test_refuses_count_mismatch_before_masking(self):
        fake = random_dag()
        with mock.patch.object(ab, "blueprint_graph", return_value=fake), \
                mock.patch.object(ab, "run_seed") as rs:
            with self.assertRaises(SystemExit):
                ab.load_blueprints("/nonexistent")
            rs.assert_not_called()

    def test_main_needs_data_dir(self):
        with mock.patch.dict(os.environ, {}, clear=True), \
                mock.patch.object(ab, "evaluate") as ev:
            with self.assertRaises(SystemExit):
                ab.main(["--out", os.devnull])
            ev.assert_not_called()


if __name__ == "__main__":
    unittest.main()

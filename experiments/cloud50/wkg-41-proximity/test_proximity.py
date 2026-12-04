"""Exact small-domain checks of run.py (mathgraph-4jn). Synthetic graphs only, except the pin
check and the committed-result check.

    uv run --locked python -m unittest discover -s experiments/cloud50/wkg-41-proximity -v
"""
import hashlib
import json
import random
import unittest
from collections import Counter
from pathlib import Path

import networkx as nx
import numpy as np

import run


def dags(n):
    pairs = [(a, b) for a in range(n) for b in range(n) if a != b]
    for mask in range(1 << len(pairs)):
        G = nx.DiGraph([p for i, p in enumerate(pairs) if mask >> i & 1])
        G.add_nodes_from(range(n))
        if nx.is_directed_acyclic_graph(G):
            yield G


def random_dag(n, p, seed, isolated=0):
    rng = random.Random(seed)
    names = [f"n{i:02d}" for i in range(n + isolated)]
    G = nx.DiGraph([(names[i], names[j]) for i in range(n) for j in range(i + 1, n) if rng.random() < p])
    G.add_nodes_from(names)
    return G


def floyd_warshall(G):
    """All-pairs distances on the symmetrized adjacency matrix."""
    nodes = sorted(G)
    ix = {x: i for i, x in enumerate(nodes)}
    D = np.full((len(nodes), len(nodes)), np.inf)
    np.fill_diagonal(D, 0.0)
    for a, b in G.edges():
        D[ix[a], ix[b]] = D[ix[b], ix[a]] = 1.0
    for k in range(len(nodes)):
        D = np.minimum(D, D[:, [k]] + D[[k], :])
    return lambda u, v: D[ix[u], ix[v]]


class Proximity(unittest.TestCase):
    def check(self, G):
        cands, _ = run.w41.candidate_pairs(G)
        d = run.undirected_distance(G, cands)
        fw = floyd_warshall(G)
        np.testing.assert_array_equal(d, [fw(u, v) for u, v in cands])
        _, aa, _ = run.w41.ab.neighbour_scores(G)
        self.assertTrue((d >= 2).all(), sorted(G.edges()))
        np.testing.assert_array_equal(np.array([aa(c) for c in cands]) > 0, d == 2,
                                      err_msg=str(sorted(G.edges())))
        return d

    def test_all_543_labelled_four_vertex_dags(self):
        self.assertEqual(sum(1 for G in dags(4) if self.check(G) is not None), 543)

    def test_random_dags_with_isolated_vertices(self):
        seen = set()
        for seed in range(12):
            seen.update(map(run.bin_of, self.check(random_dag(18, 0.15, seed, isolated=2))))
        self.assertEqual(seen, set(run.BINS))   # every histogram bin occurs


class ParentModule(unittest.TestCase):
    def test_parent_is_the_wkg41_harness_under_its_own_name(self):
        self.assertIsNot(run.w41, run)
        self.assertEqual(run.w41.__name__, "wkg41_parent")
        self.assertEqual(Path(run.w41.__file__).resolve(), run.ROOT / "experiments/cloud50/wkg-41/run.py")
        self.assertEqual(Path(run.w41.ab.__file__).resolve(), run.ROOT / run.AB_FILE)
        self.assertEqual(run.w41.PRIMARY, "directed_diffusion_residual")


class MatchedSet(unittest.TestCase):
    def test_counts_and_ap_equal_the_parent_and_strata_partition(self):
        both = 0
        for gseed, seed in ((0, 0), (1, 3), (2, 7), (3, 11)):
            G = random_dag(40, 0.12, gseed, isolated=3)
            m = run.matched_set(G, seed)
            hist = run.add_proximity(m)
            row, ref = m["row"], run.w41.score_seed(G, seed)[0]
            self.assertEqual([row[k] for k in ("masked", "evaluable", "unmatched")],
                             [ref[k] for k in ("masked", "evaluable", "unmatched")])
            fw = floyd_warshall(m["res"])   # the comparator and each pair's stratum, recomputed independently
            d = np.array([fw(u, v) for u, v in m["pairs"]])
            np.testing.assert_array_equal(m["S"][run.PROXIMITY], 1.0 / d)
            self.assertEqual(row["ap"][run.PROXIMITY], run.w41.tie_aware_ap(1.0 / d, m["labels"]))
            np.testing.assert_array_equal(m["stratum"], [nx.has_path(m["res"], u, v) for u, v in m["pairs"]])
            for x in run.PARENT_METHODS:
                self.assertEqual(row["ap"][x], ref["matched_ap"][x], (gseed, seed, x))
            self.assertEqual(sum(x["positives"] for x in row["strata"].values()), row["evaluable"])
            by = Counter()
            for (s, y, _), v in hist.items():
                by[s, y] += v
            for s in (0, 1):   # each group lies in one stratum: five controls per positive there
                self.assertEqual(by[s, 0], run.w41.M * by[s, 1])
                self.assertEqual(by[s, 1], row["strata"].get(str(s), {}).get("positives", 0))
            both += set(row["strata"]) == {"0", "1"}
        self.assertTrue(both)


class Pins(unittest.TestCase):
    def test_pinned_files_match(self):
        for name, sha in run.PINNED.items():
            self.assertEqual(hashlib.sha256((run.ROOT / name).read_bytes()).hexdigest(), sha, name)
        self.assertEqual(run.PARENT_LOADED_SHA, run.PINNED["experiments/cloud50/wkg-41/run.py"])


class CommittedResult(unittest.TestCase):
    def test_verdict_follows_the_per_seed_rows(self):
        path = run.HERE / "result.json"
        if not path.exists():
            self.skipTest("result.json not produced yet")
        r = json.loads(path.read_text())
        supporting = 0
        for p, x in r["projects"].items():
            delta = float(np.mean([s["ap"][run.PRIMARY] - s["ap"][run.PROXIMITY] for s in x["per_seed"]]))
            self.assertEqual(len(x["per_seed"]), 20, p)
            self.assertEqual(delta, x["delta_ap_vs_proximity"], p)
            self.assertEqual(x["supports"], x["status"] == "EVALUABLE" and delta >= run.MARGIN, p)
            supporting += x["supports"]
            ap = {m: np.array([s["ap"][m] for s in x["per_seed"]]) for m in (run.PRIMARY, run.PROXIMITY, run.BASELINE)}
            self.assertEqual(x["seeds_with_negative_lift"], int((ap[run.PRIMARY] < ap[run.PROXIMITY]).sum()), p)
            daa = float(np.mean(ap[run.PRIMARY] - ap[run.BASELINE]))
            self.assertEqual(x["recovery_share"],
                             float(np.mean(ap[run.PROXIMITY] - ap[run.BASELINE])) / daa if daa else None, p)
            self.assertEqual(sum(sum(h["positive"].values()) for h in x["distance_histogram"].values()),
                             sum(s["evaluable"] for s in x["per_seed"]), p)
        ok = r["error"] is None and not r["denominators"]["skipped"]
        self.assertEqual(r["verdict"], "INCONCLUSIVE" if not ok
                         else "SUPPORTED" if supporting >= run.PROJECTS_REQUIRED else "NOT SUPPORTED")


if __name__ == "__main__":
    unittest.main()

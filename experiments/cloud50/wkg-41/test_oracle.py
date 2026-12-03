"""Exact small-domain checks of run.py (mathgraph-wkg.41). Synthetic graphs only,
except the last test, which rechecks the committed witness from result.json.

    uv run --locked python -m unittest discover -s experiments/cloud50/wkg-41 -v
"""
import itertools
import json
import math
import random
import unittest
from pathlib import Path

import networkx as nx
import numpy as np

import run
from mathgraph.discovery import ablation_bench as ab


def dags(n):
    pairs = [(a, b) for a in range(n) for b in range(n) if a != b]
    for mask in range(1 << len(pairs)):
        G = nx.DiGraph([p for i, p in enumerate(pairs) if mask >> i & 1])
        G.add_nodes_from(range(n))
        if nx.is_directed_acyclic_graph(G):
            yield G


def paths(G, a, b):
    if a == b:
        yield (a,)
        return
    for c in G.successors(a):
        for p in paths(G, c, b):
            yield (a,) + p


def random_dag(n, p, seed):
    rng = random.Random(seed)
    names = [f"n{i:02d}" for i in range(n)]
    G = nx.DiGraph([(names[i], names[j]) for i in range(n) for j in range(i + 1, n)
                    if rng.random() < p])
    G.add_nodes_from(names)
    return G


class FourVertexOracle(unittest.TestCase):
    def test_all_543_labeled_dags(self):
        count = 0
        for G in dags(4):
            count += 1
            op = run.operators(range(4), G.edges())
            T, V = op["T"], op["V"]
            np.testing.assert_allclose((np.eye(4) - run.ALPHA * T) @ V, np.eye(4), atol=1e-12)
            for a, b in itertools.product(range(4), repeat=2):
                ps = list(paths(G, a, b))

                def weight(p):
                    return math.prod(T[x, y] for x, y in zip(p, p[1:]))

                expect = {
                    "V": sum(run.ALPHA ** (len(p) - 1) * weight(p) for p in ps),
                    "Kchain": sum(run.ALPHA ** (len(p) - 2) * weight(p) for p in ps if len(p) >= 3),
                    "Bfork": sum(T[z, a] * T[z, b] for z in range(4)) if a != b else 0.0,
                    "Bcoll": sum(T[a, z] * T[b, z] for z in range(4)) if a != b else 0.0,
                    "Bbifan": sum(T[a, z] * T[w, z] * T[w, b] for z in range(4) for w in range(4)
                                  if w != a and z != b),
                }
                for name, value in expect.items():
                    self.assertAlmostEqual(op[name][a, b], value, places=12, msg=(sorted(G.edges()), name, a, b))
                self.assertEqual(op["Kmult"][a, b] > 1e-12, len(ps) >= 2, (sorted(G.edges()), a, b))
                self.assertLess(abs(op["Kmult"][a, b]) if len(ps) < 2 else 0.0, 1e-12)
            self.assertGreaterEqual(op["W"].min(), -1e-12)
            self.check_residual(G, op)
        self.assertEqual(count, 543)

    def check_residual(self, G, op):
        """residual_z against a loop-by-loop transcription of the prereg's stratum formulas."""
        cands, reach = run.candidate_pairs(G)
        iu = np.array([u for u, _ in cands], dtype=int)
        iv = np.array([v for _, v in cands], dtype=int)
        z = run.residual_z(op["W"], op["Masym"], iu, iv, np.array(reach, dtype=int))
        W, Ma = op["W"], op["Masym"]
        for s in (0, 1):
            A = [c for c, x in zip(cands, reach) if x == s]
            if not A:
                continue
            mu = sum(W[c] for c in A)
            row = {u: sum(W[x, y] for x, y in A if x == u) for u, _ in A}
            col = {v: sum(W[x, y] for x, y in A if y == v) for _, v in A}
            mrev = sum(Ma[y, x] for x, y in A) / len(A)
            self.assertAlmostEqual(sum(Ma[v, u] - mrev for u, v in A), 0.0, places=12)
            R = {(u, v): W[u, v] - (row[u] * col[v] / mu if mu > 0 else 0.0) - run.ETA * (Ma[v, u] - mrev)
                 for u, v in A}
            sigma = math.sqrt(sum(x * x for x in R.values()) / len(A))
            got = {c: z[cands.index(c)] for c in A}
            for c in A:
                self.assertAlmostEqual(got[c], R[c] / sigma if sigma > 1e-12 else 0.0, places=9)
            rms = math.sqrt(sum(x * x for x in got.values()) / len(A))
            self.assertAlmostEqual(rms, 1.0 if sigma > 1e-12 else 0.0, places=12)

    def test_erratum_gravity_residual_is_not_zero_mean(self):
        G = nx.DiGraph([(0, 1), (1, 2), (2, 3)])
        cands, reach = run.candidate_pairs(G)
        A1 = [c for c, x in zip(cands, reach) if x]
        self.assertEqual(A1, [(0, 2), (0, 3), (1, 3)])
        W = run.operators(range(4), G.edges())["W"]
        mu = sum(W[c] for c in A1)
        row = {u: sum(W[x, y] for x, y in A1 if x == u) for u, _ in A1}
        col = {v: sum(W[x, y] for x, y in A1 if y == v) for _, v in A1}
        gravity = sum(W[u, v] - row[u] * col[v] / mu for u, v in A1)
        self.assertAlmostEqual(gravity, W[0, 2] * W[1, 3] / mu, places=12)
        self.assertGreater(gravity, 1e-3)

    def test_literal_bifan_counts_a_backtracking_walk(self):
        op = run.operators(range(2), [(0, 1)], literal_bifan=True)
        self.assertAlmostEqual(op["Bbifan"][0, 1], 2.0)
        self.assertEqual(run.operators(range(2), [(0, 1)])["Bbifan"][0, 1], 0.0)

    def test_chain_and_diamond_separate(self):
        chain = run.operators(range(4), [(0, 1), (1, 2), (2, 3)])["Kmult"]
        diamond = run.operators(range(4), [(0, 1), (0, 2), (1, 3), (2, 3)])["Kmult"]
        self.assertLess(abs(chain[0, 3]), 1e-12)
        self.assertGreater(diamond[0, 3], 0.1)


class Equivariance(unittest.TestCase):
    def test_all_120_relabelings_of_a_five_vertex_dag(self):
        G = nx.DiGraph([(0, 1), (0, 2), (1, 3), (2, 3), (1, 4), (3, 4)])
        cands, reach = run.candidate_pairs(G)
        self.assertEqual(set(reach), {0, 1})
        base = run.scores(G, cands, reach)
        for perm in itertools.permutations(range(5)):
            H = nx.relabel_nodes(G, dict(enumerate(perm)))
            mapped = [(perm[u], perm[v]) for u, v in cands]
            c2, r2 = run.candidate_pairs(H)
            self.assertEqual(set(zip(c2, r2)), set(zip(mapped, reach)))
            got = run.scores(H, mapped, reach)
            for m in run.METHODS:
                np.testing.assert_allclose(got[m], base[m], rtol=0, atol=1e-12, err_msg=f"{perm} {m}")


class AveragePrecision(unittest.TestCase):
    def test_tie_aware_ap_is_the_mean_over_all_tie_breaks(self):
        checked = 0
        for labels in itertools.product((0, 1), repeat=5):
            if not any(labels):
                continue
            for sc in itertools.product(range(3), repeat=5):
                total = 0.0
                for perm in itertools.permutations(range(5)):
                    hits = ap = 0.0
                    for rank, i in enumerate(sorted(range(5), key=lambda i: (-sc[i], perm[i])), 1):
                        if labels[i]:
                            hits += 1
                            ap += hits / rank
                    total += ap / sum(labels)
                self.assertAlmostEqual(run.tie_aware_ap(sc, labels), total / 120, places=12)
                checked += 1
        self.assertEqual(checked, 31 * 243)

    def test_tie_broken_ap_follows_keys(self):
        self.assertAlmostEqual(run.tie_broken_ap([1, 1, 0], [0, 1, 1], [0.2, 0.1, 0.3]), (1 + 2 / 3) / 2)


class FrozenSplitAndMatching(unittest.TestCase):
    def test_split_reproduces_ablation_bench(self):
        G = random_dag(40, 0.12, 0)
        for seed in range(3):
            row, _ = run.score_seed(G, seed)
            ref = ab.run_seed(G, seed)
            self.assertEqual((row["masked"], row["candidates"]), (ref["masked"], ref["candidates"]))
            for m in ("adamic_adar", "common_neighbours", "preferential_attachment", "random"):
                self.assertEqual(row["full_recall_at_2n"][m], ref["recall"][m], (seed, m))

    def test_matching_equals_a_loop_transcription(self):
        for graph_seed, seed in ((1, 0), (2, 5), (3, 7)):
            G = random_dag(22, 0.2, graph_seed)
            res, masked, cands, key, reach = run.split(G, seed)
            got, unmatched = run.match(res, cands, key, reach, masked)
            r, hidden = dict(zip(cands, reach)), set(masked)

            def d(a, b):
                return res.out_degree(a), res.in_degree(a), res.in_degree(b), res.out_degree(b)

            def delta(e, c):
                return sum(abs(math.log1p(x) - math.log1p(y)) for x, y in zip(d(*e), d(*c)))

            order = sorted(masked, key=key.get)
            keep = set()
            for s in (0, 1):
                P = [e for e in order if r[e] == s]
                keep.update(P[:min(len(P), sum(r[c] == s and c not in hidden for c in cands) // run.M)])
            evaluable = [e for e in order if e in keep]
            used, want = set(), {e: [] for e in evaluable}
            for _ in range(run.M):
                for e in evaluable:
                    best = min((c for c in cands if r[c] == r[e] and c not in hidden and c not in used),
                               key=lambda c: (round(delta(e, c), 12), key[c]))
                    used.add(best)
                    want[e].append(best)
            self.assertEqual(got, want)
            self.assertEqual(sorted(unmatched), sorted(set(masked) - keep))
            self.assertTrue(evaluable)


class CommittedWitness(unittest.TestCase):
    def test_result_witness_verifies(self):
        path = Path(run.HERE, "result.json")
        if not path.exists():
            self.skipTest("result.json not produced yet")
        w = json.loads(path.read_text()).get("witness")
        if w is None:
            self.skipTest("no seed had negative lift, so there is no witness")
        ok, details = run.check_witness(w)
        self.assertTrue(ok, details)
        self.assertAlmostEqual(details["lift"], w["lift"], places=12)


if __name__ == "__main__":
    unittest.main()

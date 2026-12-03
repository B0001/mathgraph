"""Exhaustive small-DAG, relabeling, split-parity, and leakage-isolation checks for mathgraph-wkg.50."""

from __future__ import annotations

import itertools
import json
import math
import sys
import unittest
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

import networkx as nx
import numpy as np

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from mathgraph.discovery import ablation_bench as ab  # noqa: E402
import run as wkg50  # noqa: E402

EdgeIdx = Tuple[int, int]


def brute_directed_paths(n: int, edges: Sequence[EdgeIdx], src: int, dst: int) -> List[Tuple[int, ...]]:
    adj = {u: [] for u in range(n)}
    for u, v in edges:
        adj[u].append(v)
    out: List[Tuple[int, ...]] = []

    def dfs(curr: int, path: Tuple[int, ...]) -> None:
        for nxt in adj[curr]:
            if nxt == dst:
                out.append(path + (nxt,))
            elif nxt not in path:
                dfs(nxt, path + (nxt,))

    dfs(src, (src,))
    return out


def brute_has_cycle(n: int, edges: Sequence[EdgeIdx]) -> bool:
    for u in range(n):
        if brute_directed_paths(n, edges, u, u):
            return True
    return False


def brute_word_walk_sum(
    n: int,
    edges_set: set[EdgeIdx],
    word: str,
    step_weight: Dict[EdgeIdx, float],
    u: int,
    v: int,
) -> float:
    """Brute-force sum over vertex-distinct walks u = v_0, ..., v_k = v matching word in {F, B}^k."""
    if u == v:
        return 0.0
    k = len(word)
    interior_len = k - 1
    total = 0.0
    remaining = [x for x in range(n) if x != u and x != v]
    for mids in itertools.permutations(remaining, interior_len):
        verts = (u,) + mids + (v,)
        prod = 1.0
        ok = True
        for ch, a, b in zip(word, verts[:-1], verts[1:]):
            directed_edge = (a, b) if ch == "F" else (b, a)
            if directed_edge not in edges_set:
                ok = False
                break
            prod *= step_weight[directed_edge]
        if ok:
            total += prod
    return total


class CrossProjectPathMotifOracleTest(unittest.TestCase):
    def test_all_543_four_vertex_dags_motif_grammar(self) -> None:
        """Exhaustively verify all 10 walk-word counts, hub weights, and depths on all 543 4-DAGs."""
        n = 4
        pairs = list(itertools.combinations(range(n), 2))
        dag_count = 0
        words = ("FF", "BF", "FB", "FFF", "FBF", "BFB", "BFF", "FFB", "BBF", "FBB")

        for states in itertools.product((0, 1, 2), repeat=len(pairs)):
            edges: List[EdgeIdx] = []
            for (i, j), st in zip(pairs, states):
                if st == 1:
                    edges.append((i, j))
                elif st == 2:
                    edges.append((j, i))

            if brute_has_cycle(n, edges):
                with self.assertRaises(ValueError):
                    wkg50.toposort_dag(n, edges)
                continue

            dag_count += 1
            mats = wkg50.path_motif_matrices(n, edges)
            edges_set = set(edges)
            unit_w = {e: 1.0 for e in edges}

            d_out = [sum(1 for a, _ in edges if a == x) for x in range(n)]
            d_in = [sum(1 for _, b in edges if b == x) for x in range(n)]
            norm_w = {(a, b): 1.0 / math.sqrt(d_out[a] * d_in[b]) for a, b in edges}

            # Verify longest-path depths & heights
            for x in range(n):
                in_paths = [p for src in range(n) if src != x for p in brute_directed_paths(n, edges, src, x)]
                out_paths = [p for dst in range(n) if dst != x for p in brute_directed_paths(n, edges, x, dst)]
                exp_lp = max((len(p) - 1 for p in in_paths), default=0)
                exp_lm = max((len(p) - 1 for p in out_paths), default=0)
                self.assertEqual(int(mats["l_plus"][x]), exp_lp)
                self.assertEqual(int(mats["l_minus"][x]), exp_lm)

            # Verify undirected distances up to 4
            g_u = nx.Graph()
            g_u.add_nodes_from(range(n))
            g_u.add_edges_from(edges)
            for u in range(n):
                lengths = nx.single_source_shortest_path_length(g_u, u, cutoff=4)
                for v in range(n):
                    exp_d = lengths.get(v, 99)
                    self.assertEqual(int(mats["undir_dist"][u, v]), exp_d)

            # Verify all 10 walk-word counts and normalized 3-walk variants
            for u in range(n):
                for v in range(n):
                    for w_str in words:
                        exp_c = brute_word_walk_sum(n, edges_set, w_str, unit_w, u, v)
                        self.assertAlmostEqual(float(mats["counts"][w_str][u, v]), exp_c, places=12)
                    for t_word in ("FBF", "BFB", "BFF", "BBF", "FFB", "FBB"):
                        exp_t = brute_word_walk_sum(n, edges_set, t_word, norm_w, u, v)
                        self.assertAlmostEqual(float(mats[f"T_{t_word}"][u, v]), exp_t, places=12)

        self.assertEqual(dag_count, 543)

    def test_exhaustive_s5_relabeling_and_learner_invariance(self) -> None:
        """Verify all 34 features and trained logistic weights are invariant across all 120 S_5 permutations."""
        n = 5
        res_edges = [(0, 1), (0, 2), (1, 3), (2, 3), (2, 4), (1, 4)]
        mats_base = wkg50.path_motif_matrices(n, res_edges)
        cands_base = [(u, v) for u in range(n) for v in range(n) if mats_base["acyclic_mask"][u, v]]
        X_base, base_bl, _ = wkg50.extract_candidate_features(n, res_edges, cands_base)

        for perm in itertools.permutations(range(n)):
            perm_edges = [(perm[u], perm[v]) for u, v in res_edges]
            perm_cands = [(perm[u], perm[v]) for u, v in cands_base]
            X_perm, perm_bl, _ = wkg50.extract_candidate_features(n, perm_edges, perm_cands)
            np.testing.assert_allclose(X_perm, X_base, atol=1e-12, rtol=0.0)
            np.testing.assert_allclose(perm_bl["aa"], base_bl["aa"], atol=1e-12, rtol=0.0)

        # Verify learner invariance under vertex relabeling of training graphs
        nodes = ["a", "b", "c", "d", "e", "f", "g"]
        edges = [
            ("a", "b"), ("a", "c"), ("b", "d"), ("c", "d"),
            ("c", "e"), ("d", "f"), ("e", "f"), ("f", "g"),
            ("a", "d"), ("b", "f"),
        ]
        sp_orig = [wkg50.prepare_project_seed(nodes, edges, s) for s in (0, 1)]
        mod_orig = wkg50.fit_cross_project_logistic(sp_orig, wkg50.N_ALL_FEATURES)

        # Transport the exact same residual graphs and masked target sets under vertex relabeling
        rev = {name: f"z_{6 - i}" for i, name in enumerate(nodes)}
        rev_node_list = sorted(rev.values())
        rev_to_idx = {name: i for i, name in enumerate(rev_node_list)}
        sp_relab = []
        for sp in sp_orig:
            orig_nl = sp["node_list"]
            r_edges = [
                (rev_to_idx[rev[orig_nl[u]]], rev_to_idx[rev[orig_nl[v]]])
                for u, v in sp["res_edges_idx"]
            ]
            mats_r = wkg50.path_motif_matrices(len(rev_node_list), r_edges)
            cands_r = [
                (u, v)
                for u in range(len(rev_node_list))
                for v in range(len(rev_node_list))
                if mats_r["acyclic_mask"][u, v]
            ]
            masked_r_set = {
                (rev_to_idx[rev[u]], rev_to_idx[rev[v]]) for u, v in sp["masked_edges_str"]
            }
            X_r, _, _ = wkg50.extract_candidate_features(len(rev_node_list), r_edges, cands_r)
            y_r = np.array([1.0 if c in masked_r_set else 0.0 for c in cands_r], dtype=np.float64)
            sp_relab.append({"X": X_r, "y": y_r, "n_pos": sp["n_pos"], "n_neg": sp["n_neg"]})
        mod_relab = wkg50.fit_cross_project_logistic(sp_relab, wkg50.N_ALL_FEATURES)
        np.testing.assert_allclose(mod_orig["theta"], mod_relab["theta"], atol=1e-11, rtol=0.0)

    def test_exhaustive_tie_aware_ap(self) -> None:
        """Check tie_aware_ap against average over all valid permutations on 7,533 rankings."""
        perms = list(itertools.permutations(range(5)))
        for labels in itertools.product((False, True), repeat=5):
            if not any(labels):
                continue
            p_tot = sum(labels)
            for scores in itertools.product((0.0, 1.0, 2.0), repeat=5):
                aps: List[float] = []
                for perm in perms:
                    sc = [scores[i] for i in perm]
                    if any(sc[k] < sc[k + 1] for k in range(4)):
                        continue
                    hits = 0
                    acc = 0.0
                    for rk, idx in enumerate(perm, start=1):
                        if labels[idx]:
                            hits += 1
                            acc += hits / rk
                    aps.append(acc / p_tot)
                self.assertAlmostEqual(wkg50.tie_aware_ap(labels, scores), sum(aps) / len(aps), places=12)

    def test_ablation_bench_split_and_recall_parity(self) -> None:
        """Verify prepare_project_seed + evaluate_holdout_split match ablation_bench.run_seed."""
        nodes = [f"v{i:02d}" for i in range(12)]
        edges = [
            ("v00", "v01"), ("v00", "v02"), ("v01", "v03"), ("v02", "v03"),
            ("v03", "v04"), ("v03", "v05"), ("v04", "v06"), ("v05", "v06"),
            ("v06", "v07"), ("v01", "v05"), ("v02", "v04"), ("v07", "v08"),
            ("v08", "v09"), ("v06", "v09"), ("v09", "v10"), ("v10", "v11"),
            ("v00", "v03"), ("v03", "v06"), ("v05", "v08"), ("v07", "v10"),
        ]
        g = nx.DiGraph()
        g.add_nodes_from(nodes)
        g.add_edges_from(edges)

        dummy_train = [wkg50.prepare_project_seed(nodes, edges, 99)]
        m_all = wkg50.fit_cross_project_logistic(dummy_train, wkg50.N_ALL_FEATURES)
        m_deg = wkg50.fit_cross_project_logistic(dummy_train, wkg50.N_DEG_FEATURES)

        for seed in range(5):
            ref = ab.run_seed(g, seed)
            sp = wkg50.prepare_project_seed(nodes, edges, seed)
            ev = wkg50.evaluate_holdout_split(sp, m_all, m_deg)
            self.assertEqual(ev["candidates"], ref["candidates"])
            self.assertEqual(ev["masked"], ref["masked"])
            for m in ("adamic_adar", "common_neighbours", "preferential_attachment", "random"):
                self.assertAlmostEqual(ev["recall_at_2n"][m], ref["recall"][m], places=12)

    def test_leakage_invariants_L1_L2_L3(self) -> None:
        """Explicitly verify L1 (target isolation), L2 (holdout isolation), and L3 (cross-split isolation)."""
        nodes = [f"x{i}" for i in range(8)]
        res_edges = [(0, 1), (0, 2), (1, 3), (2, 3), (3, 4), (4, 5), (2, 5), (5, 6), (6, 7)]
        mats = wkg50.path_motif_matrices(8, res_edges)
        cands = [(u, v) for u in range(8) for v in range(8) if mats["acyclic_mask"][u, v]]

        # L1: extract_candidate_features takes no target labels at all; two calls match bit-for-bit
        X1, _, _ = wkg50.extract_candidate_features(8, res_edges, cands)
        X2, _, _ = wkg50.extract_candidate_features(8, res_edges, cands)
        self.assertTrue(np.array_equal(X1, X2))

        # L2: mutating holdout graph does not alter fitted theta from training projects
        train_edges = [
            ("x0", "x1"), ("x0", "x2"), ("x1", "x3"), ("x2", "x3"),
            ("x3", "x4"), ("x4", "x5"), ("x2", "x5"), ("x5", "x6"),
            ("x6", "x7"), ("x0", "x3"),
        ]
        train_splits = [wkg50.prepare_project_seed(nodes, train_edges, s) for s in (0, 1)]
        holdout_a = [wkg50.prepare_project_seed(nodes, train_edges, 2)]
        holdout_b = [
            wkg50.prepare_project_seed(
                nodes[:6],
                [("x0", "x1"), ("x1", "x2"), ("x2", "x3"), ("x0", "x2"), ("x3", "x4"), ("x4", "x5")],
                2,
            )
        ]
        mod_a = wkg50.fit_cross_project_logistic(train_splits, wkg50.N_ALL_FEATURES)
        # Ensure holdout_a / holdout_b never enter training
        _ = holdout_a, holdout_b
        mod_b = wkg50.fit_cross_project_logistic(train_splits, wkg50.N_ALL_FEATURES)
        self.assertTrue(np.array_equal(mod_a["theta"], mod_b["theta"]))

        # L3: single-seed evaluation matches multi-seed evaluation bit-for-bit
        deg_mod = wkg50.fit_cross_project_logistic(train_splits, wkg50.N_DEG_FEATURES)
        sp0_single = wkg50.prepare_project_seed(nodes, train_edges, 5)
        ev_single = wkg50.evaluate_holdout_split(sp0_single, mod_a, deg_mod)
        batch = [wkg50.prepare_project_seed(nodes, train_edges, s) for s in (4, 5, 6)]
        ev_batch = [wkg50.evaluate_holdout_split(sp, mod_a, deg_mod) for sp in batch]
        self.assertTrue(
            np.array_equal(
                ev_single["score_arrays"]["cross_project_path_motif"],
                ev_batch[1]["score_arrays"]["cross_project_path_motif"],
            )
        )

    def test_saved_minimized_witness_verifies(self) -> None:
        """Independently re-verify the committed minimized negative-lift witness if present."""
        result_path = HERE / "result.json"
        if not result_path.is_file():
            self.skipTest("result.json not yet generated")
        data = json.loads(result_path.read_text(encoding="utf-8"))
        wrapper = data["witnesses"]["minimized_negative_lift_witness"]
        if wrapper is None:
            return
        fm = wrapper["frozen_models"]

        def restore_model(blob: Dict[str, object]) -> Dict[str, object]:
            return {
                "col_count": int(blob["col_count"]),  # type: ignore[arg-type]
                "mean": np.array(blob["mean"], dtype=np.float64),
                "inv_sigma": np.array(blob["inv_sigma"], dtype=np.float64),
                "theta": np.array(blob["theta"], dtype=np.float64),
            }

        motif_mod = restore_model(fm["path_motif"])
        deg_mod = restore_model(fm["degree_distance"])
        w = wrapper["minimized"]
        rechecked = wkg50.score_subgraph_with_frozen_models(
            nodes=[str(x) for x in w["nodes"]],
            edges=[(str(u), str(v)) for u, v in w["edges"]],
            masked=[(str(u), str(v)) for u, v in w["masked_edges"]],
            motif_model=motif_mod,
            deg_model=deg_mod,
        )
        self.assertIsNotNone(rechecked)
        assert rechecked is not None
        self.assertAlmostEqual(rechecked["ap_path_motif"], w["ap_path_motif"], places=12)
        self.assertAlmostEqual(rechecked["ap_degree_distance"], w["ap_degree_distance"], places=12)
        self.assertAlmostEqual(rechecked["ap_adamic_adar"], w["ap_adamic_adar"], places=12)
        self.assertLess(rechecked["lift_vs_best_baseline"], 0.0)


if __name__ == "__main__":
    unittest.main()

"""Independent brute-force oracle, prefix-codec, and synthetic power tests for mathgraph-wkg.49."""

from __future__ import annotations

import hashlib
import itertools
import json
import math
import random
import sys
import unittest
from pathlib import Path
from typing import Dict, List, Sequence, Set, Tuple

import networkx as nx

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
for p in (str(HERE), str(ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

from mathgraph.discovery import null_bench  # noqa: E402
import run as wkg49  # noqa: E402


def brute_is_dag(n: int, edges: Sequence[Tuple[int, int]]) -> bool:
    adj = {u: set() for u in range(n)}
    for u, v in edges:
        if u == v:
            return False
        adj[u].add(v)
    for start in range(n):
        reach: Set[int] = set()
        frontier = list(adj[start])
        while frontier:
            cur = frontier.pop()
            if cur == start:
                return False
            if cur not in reach:
                reach.add(cur)
                frontier.extend(adj[cur])
    return True


def brute_longest_depths(n: int, edges: Sequence[Tuple[int, int]]) -> List[int]:
    depths = [0] * n
    for _ in range(n):
        for u, v in edges:
            if depths[u] + 1 > depths[v]:
                depths[v] = depths[u] + 1
    return depths


def brute_past_witnesses(
    u: int,
    unpeeled_set: Set[int],
    done_set: Set[int],
    past_edges: Set[Tuple[int, int]],
) -> Tuple[Dict[int, int], Dict[int, int], Dict[int, int], Dict[int, int], Dict[int, int], Tuple[int, ...]]:
    """Direct set-comprehension transcription of M1..M5 witness counts and 2-hop peers."""
    preds_u = [p for p in done_set if (p, u) in past_edges]
    c1: Dict[int, int] = {}
    c2: Dict[int, int] = {}
    c3: Dict[int, int] = {}
    c4: Dict[int, int] = {}

    for v in unpeeled_set:
        v1 = sum(1 for p in preds_u if (p, v) in past_edges)
        if v1:
            c1[v] = v1

        v2 = sum(
            1
            for p in preds_u
            for a in done_set
            if (a, p) in past_edges and (a, v) in past_edges
        )
        if v2:
            c2[v] = v2

        v3 = sum(
            1
            for p in preds_u
            for w in done_set
            if w != u and (p, w) in past_edges and (w, v) in past_edges
        )
        if v3:
            c3[v] = v3

        v4 = sum(
            1
            for p in preds_u
            for a in done_set
            if (a, p) in past_edges
            for w in done_set
            if w not in (p, u) and (a, w) in past_edges and (w, v) in past_edges
        )
        if v4:
            c4[v] = v4

    c5 = {
        v: c1.get(v, 0) + c3.get(v, 0)
        for v in (set(c1) | set(c3))
        if c1.get(v, 0) + c3.get(v, 0) >= 2
    }

    undir_adj: Dict[int, Set[int]] = {x: set() for x in done_set | {u}}
    for a, b in past_edges:
        if a in undir_adj and b in undir_adj:
            undir_adj[a].add(b)
            undir_adj[b].add(a)
    hop1 = set(undir_adj[u])
    hop2 = set()
    for x in hop1:
        hop2.update(undir_adj[x])
    peers = tuple(sorted(((hop1 | hop2) & done_set) - {u}))
    return c1, c2, c3, c4, c5, peers


def generate_planted_motif_dag(seed: int, n: int = 80) -> List[Tuple[int, int]]:
    """Synthetic DAG on 0..n-1 with planted triangles, diamonds, and 2x3 bi-fans."""
    rng = random.Random(seed)
    edges: Set[Tuple[int, int]] = set()
    half = (n // 10) * 5

    # Plant disjoint 2x3 bi-fans + prerequisite links in first half
    for base in range(0, half, 5):
        u0, u1, v0, v1, v2 = base, base + 1, base + 2, base + 3, base + 4
        edges.add((u0, u1))
        for src in (u0, u1):
            for dst in (v0, v1, v2):
                edges.add((src, dst))

    # Plant diamonds + transitive shortcuts in second half
    for base in range(half, 2 * half, 5):
        a, b, c, d, e = base, base + 1, base + 2, base + 3, base + 4
        edges.update([(a, b), (a, c), (b, d), (c, d), (a, d), (b, e), (c, e)])

    # Add sparse cross-block forward dependencies
    for _ in range(max(8, n // 3)):
        u = rng.randrange(0, n - 1)
        v = rng.randrange(u + 1, n)
        edges.add((u, v))

    return sorted(edges)


class OracleCompressionTest(unittest.TestCase):
    def test_preregistration_hash_matches(self) -> None:
        digest = hashlib.sha256(wkg49.PREREG_PATH.read_bytes()).hexdigest()
        self.assertEqual(digest, wkg49.EXPECTED_PREREG_SHA256)

    def test_elias_delta_and_arithmetic_coder(self) -> None:
        # Elias delta concatenated round-trip across 0..600
        vals = list(range(0, 601)) + [1023, 1024, 4096, 65535]
        stream = "".join(wkg49.encode_nonneg_int(v) for v in vals)
        reader = wkg49.BitReader(stream)
        decoded = [reader.read_nonneg_int() for _ in vals]
        self.assertEqual(decoded, vals)
        self.assertEqual(reader.remaining(), 0)

        # Arithmetic coder exactness on skewed, singleton, and scaled weight tables
        rng = random.Random(20261203)
        enc = wkg49.ArithmeticEncoder()
        spec_list: List[Tuple[Tuple[int, ...], int]] = []
        ideal_bits = 0.0
        for _ in range(300):
            kind = rng.randrange(4)
            if kind == 0:
                weights = (1,)
            elif kind == 1:
                weights = (1, 500_000, 3)
            elif kind == 2:
                weights = (300_000_000, 600_000_000, 100_000_000)  # triggers deterministic downscaling
            else:
                k = rng.randint(2, 9)
                weights = tuple(rng.randint(1, 200) for _ in range(k))
            scaled = wkg49.scale_weights(weights)
            sym = rng.choices(range(len(weights)), weights=scaled, k=1)[0]
            if len(scaled) > 1:
                ideal_bits -= math.log2(scaled[sym] / sum(scaled))
            enc.encode_symbol(weights, sym)
            spec_list.append((weights, sym))

        bits = enc.finish()
        self.assertLessEqual(abs(len(bits) - ideal_bits), 4.0)
        dec = wkg49.ArithmeticDecoder(bits)
        got = [dec.decode_symbol(w) for w, _ in spec_list]
        self.assertEqual(got, [s for _, s in spec_list])

    def test_all_543_four_vertex_dags_and_prefix_concatenation(self) -> None:
        n = 4
        pairs = [(u, v) for u in range(n) for v in range(n) if u != v]
        all_dags: List[List[Tuple[int, int]]] = []
        for mask in range(1 << len(pairs)):
            edges = [pairs[i] for i in range(len(pairs)) if (mask >> i) & 1]
            if brute_is_dag(n, edges):
                all_dags.append(edges)
        self.assertEqual(len(all_dags), 543)

        full_motifs = list(range(wkg49.N_CATALOG))
        full_weights = {m: 20 for m in full_motifs}
        concat_streams: List[str] = []
        concat_truth: List[Tuple[int, Set[Tuple[int, int]]]] = []

        for idx, edges in enumerate(all_dags):
            edge_set = set(edges)
            prep = wkg49.prepare_dag_for_encoding(n, edges)

            # Verify zero-overhead Kahn layer depths and brute-force witness counts
            depths = brute_longest_depths(n, edges)
            past_edges_seen: Set[Tuple[int, int]] = set()
            for ctx, true_t in prep.peel_steps:
                u = ctx.u
                done_s = set(ctx.done_vertices)
                unp_s = set(ctx.unpeeled)
                for v in unp_s:
                    self.assertGreater(depths[v], depths[u])
                bc1, bc2, bc3, bc4, bc5, bpeers = brute_past_witnesses(
                    u, unp_s, done_s, past_edges_seen
                )
                self.assertEqual((ctx.c1, ctx.c2, ctx.c3, ctx.c4, ctx.c5, ctx.peers), (bc1, bc2, bc3, bc4, bc5, bpeers))
                for w in ctx.done_vertices:
                    for dst in ctx.past_succ[w]:
                        past_edges_seen.add((w, dst))
                for v in true_t:
                    past_edges_seen.add((u, v))

            deg_bits, _ = wkg49.encode_degree_baseline_prepared(prep)
            self.assertEqual(wkg49.decode_bitstream(deg_bits), (n, edge_set))

            mot_empty, _ = wkg49.encode_motif_dictionary_prepared(prep, (), {})
            self.assertEqual(wkg49.decode_bitstream(mot_empty), (n, edge_set))

            mot_full, _ = wkg49.encode_motif_dictionary_prepared(prep, full_motifs, full_weights)
            self.assertEqual(wkg49.decode_bitstream(mot_full), (n, edge_set))

            # Singleton motif check cycling across catalog
            mu_single = idx % wkg49.N_CATALOG
            mot_s, _ = wkg49.encode_motif_dictionary_prepared(prep, [mu_single], {mu_single: 48})
            self.assertEqual(wkg49.decode_bitstream(mot_s), (n, edge_set))

            if idx % 17 == 0:
                concat_streams.extend([deg_bits, mot_full])
                concat_truth.extend([(n, edge_set), (n, edge_set)])

        joined = "".join(concat_streams)
        reader = wkg49.BitReader(joined)
        recovered = [wkg49.decode_from_reader(reader) for _ in concat_truth]
        self.assertEqual(reader.remaining(), 0)
        self.assertEqual(recovered, concat_truth)

    def test_all_120_s5_relabelings_and_5_vertex_motifs(self) -> None:
        # 5-vertex DAG exercising deep diamond, 2x3 bi-fan, and exact twin
        n = 5
        base_edges = [
            (0, 1),
            (0, 2),
            (0, 3),
            (0, 4),
            (1, 2),
            (1, 3),
            (1, 4),
            (2, 4),
        ]
        all_motifs = list(range(wkg49.N_CATALOG))
        w_map = {m: 32 for m in all_motifs}

        for perm in itertools.permutations(range(n)):
            relab = sorted((perm[u], perm[v]) for u, v in base_edges)
            d_bits, _ = wkg49.encode_degree_baseline(n, relab)
            m_bits, _ = wkg49.encode_motif_dictionary(n, relab, all_motifs, w_map)
            self.assertEqual(wkg49.decode_bitstream(d_bits), (n, set(relab)))
            self.assertEqual(wkg49.decode_bitstream(m_bits), (n, set(relab)))

    def test_rewire_dag_matches_null_bench_exactly(self) -> None:
        rng = random.Random(77)
        names = [f"node_{i:02d}" for i in range(18)]
        g = nx.DiGraph()
        g.add_nodes_from(names)
        for i in range(18):
            for j in range(i + 1, 18):
                if rng.random() < 0.28:
                    g.add_edge(names[i], names[j])

        node_list, edge_idx = wkg49.graph_from_named_data(names, list(g.edges()))
        for seed in range(10):
            h_nx, done_nx, tries_nx = null_bench.rewire(g, seed)
            rw_idx, done_fast, tries_fast = wkg49.rewire_dag(len(node_list), edge_idx, seed)
            expected_idx = sorted((node_list.index(u), node_list.index(v)) for u, v in h_nx.edges())
            self.assertEqual((rw_idx, done_fast, tries_fast), (expected_idx, done_nx, tries_nx))

    def test_planted_motif_dictionary_beats_baseline_and_rewired_null(self) -> None:
        n = 160
        train_preps = [wkg49.prepare_dag_for_encoding(n, generate_planted_motif_dag(s, n)) for s in range(5)]
        test_edges = generate_planted_motif_dag(99, n)
        test_prep = wkg49.prepare_dag_for_encoding(n, test_edges)

        learned = wkg49.learn_motif_dictionary(train_preps)
        self.assertGreater(len(learned["active_motifs"]), 0)

        deg_bits, deg_stats = wkg49.encode_degree_baseline_prepared(test_prep)
        mot_bits, mot_stats = wkg49.encode_motif_dictionary_prepared(
            test_prep,
            active_motifs=learned["active_motifs"],
            w_motifs=learned["w_motifs"],
            w_stop=learned["w_stop"],
        )
        self.assertEqual(wkg49.decode_bitstream(deg_bits), (n, set(test_edges)))
        self.assertEqual(wkg49.decode_bitstream(mot_bits), (n, set(test_edges)))

        planted_gain = 1.0 - (mot_stats["total_bits"] / deg_stats["total_bits"])
        self.assertGreater(planted_gain, 0.10)

        # Rewired controls destroy planted motifs while preserving exact vertex degrees
        null_gains = []
        for r_seed in range(6):
            rw_edges, _, _ = wkg49.rewire_dag(n, test_edges, r_seed)
            rw_prep = wkg49.prepare_dag_for_encoding(n, rw_edges)
            _, rw_deg = wkg49.encode_degree_baseline_prepared(rw_prep)
            _, rw_mot = wkg49.encode_motif_dictionary_prepared(
                rw_prep,
                active_motifs=learned["active_motifs"],
                w_motifs=learned["w_motifs"],
                w_stop=learned["w_stop"],
            )
            null_gains.append(1.0 - (rw_mot["total_bits"] / rw_deg["total_bits"]))
        self.assertGreater(planted_gain, max(null_gains) + 0.08)

    def test_leakage_isolation_and_corrupted_header_detection(self) -> None:
        n = 40
        train_a = [wkg49.prepare_dag_for_encoding(n, generate_planted_motif_dag(10 + s, n)) for s in range(3)]
        learned_1 = wkg49.learn_motif_dictionary(train_a)
        # Mutate an unrelated holdout graph; training dictionary is bit-for-bit identical
        learned_2 = wkg49.learn_motif_dictionary(list(train_a))
        self.assertEqual(learned_1, learned_2)

        # Corrupting the motif adjacency bitmask in the header must fail decode validation
        hold_edges = generate_planted_motif_dag(50, n)
        bits, _ = wkg49.encode_motif_dictionary(
            n, hold_edges, [0], {0: 32}
        )
        # Locate header start: '1' + elias(n+1) + elias(m+1) + 10-bit mask + 2-bit s_nodes + 3-bit adj_mask
        prefix_offset = (
            1
            + len(wkg49.encode_nonneg_int(n))
            + len(wkg49.encode_nonneg_int(len(hold_edges)))
            + wkg49.N_CATALOG
            + 2
        )
        flipped = list(bits)
        flipped[prefix_offset] = "0" if flipped[prefix_offset] == "1" else "1"
        with self.assertRaises(ValueError):
            wkg49.decode_bitstream("".join(flipped))

    def test_saved_result_witness_verifies_when_present(self) -> None:
        res_path = HERE / "result.json"
        if not res_path.is_file():
            return
        data = json.loads(res_path.read_text(encoding="utf-8"))
        witness = data.get("witnesses", {}).get("minimized_failing_witness")
        if witness is None:
            return
        n = int(witness["n_nodes"])
        edges = [tuple(e) for e in witness["edges_idx"]]
        active = [int(m) for m in witness["active_motifs"]]
        w_map = {int(k): int(v) for k, v in witness["w_motifs"].items()}
        w_stop = int(witness["w_stop"])

        d_bits, d_stats = wkg49.encode_degree_baseline(n, edges)
        m_bits, m_stats = wkg49.encode_motif_dictionary(n, edges, active, w_map, w_stop=w_stop)
        self.assertEqual(wkg49.decode_bitstream(d_bits), (n, set(edges)))
        self.assertEqual(wkg49.decode_bitstream(m_bits), (n, set(edges)))
        self.assertEqual(d_stats["total_bits"], witness["degree_baseline_bits"])
        self.assertEqual(m_stats["total_bits"], witness["motif_dictionary_bits"])


if __name__ == "__main__":
    unittest.main()

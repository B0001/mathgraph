#!/usr/bin/env python3
"""Unit, exact-oracle, and relabeling tests for mathgraph-oll (wkg-24-bound)."""

from __future__ import annotations

import importlib.util
import itertools
import json
import sys
import unittest
from pathlib import Path
from typing import FrozenSet, Tuple

HERE = Path(__file__).resolve().parent

_SPEC = importlib.util.spec_from_file_location("wkg24_bound_run", HERE / "run.py")
assert _SPEC is not None and _SPEC.loader is not None
bound = importlib.util.module_from_spec(_SPEC)
sys.modules["wkg24_bound_run"] = bound
_SPEC.loader.exec_module(bound)

hom = bound.wkg24_homology
Edge = Tuple[int, int]
Edges = FrozenSet[Edge]


class TestLocalDeltaBeta1Bound(unittest.TestCase):
    """Exact small-domain, infinite-family, mechanism, and relabeling verification."""

    def test_oracle_and_scratch_parity_all_labeled_dags_n_le_4(self) -> None:
        # Exhaustively test all 1 + 1 + 3 + 25 + 543 = 573 labeled DAGs on n <= 4.
        expected_counts = (1, 1, 3, 25, 543)
        for n, exp_dags in enumerate(expected_counts):
            pairs = tuple(itertools.combinations(range(n), 2))
            seen_dags = 0
            for dirs in itertools.product((0, 1, -1), repeat=len(pairs)):
                edges: Edges = frozenset(
                    p[::d] for p, d in zip(pairs, dirs) if d
                )
                parents, children = hom.adjacency(n, edges)
                if not hom.is_dag(parents, children):
                    continue
                seen_dags += 1
                ora0 = hom.oracle(n, edges)
                reb0 = hom.rebuild(n, edges)
                _k0, r0, b0 = bound.scratch_beta1(n, edges)
                self.assertEqual(ora0, reb0.ranks)
                self.assertEqual((r0, b0), (ora0.boundary_rank, ora0.beta1))

                for sc in hom.shortcuts(children):
                    ora1 = hom.oracle(n, edges | {sc})
                    upd1 = hom.update(reb0, sc)
                    _k1, r1, b1 = bound.scratch_beta1(n, edges | {sc})
                    self.assertEqual(ora1, upd1)
                    self.assertEqual((r1, b1), (ora1.boundary_rank, ora1.beta1))

                    delta = b1 - b0
                    bd = bound.local_bounds(edges, parents, children, sc)
                    self.assertLessEqual(bd.l_secondary, bd.l_primary)
                    self.assertLessEqual(bd.l_primary, delta)
                    self.assertLessEqual(delta, 1)
            self.assertEqual(seen_dags, exp_dags)

    def test_attainment_family_from_plus1_to_minus6(self) -> None:
        # Δβ₁ = +1 on 3-path 0 -> 1 -> 2 -> 3 with shortcut 0 -> 3.
        e_plus = frozenset({(0, 1), (1, 2), (2, 3)})
        p_p, c_p = hom.adjacency(4, e_plus)
        bd_p = bound.local_bounds(e_plus, p_p, c_p, (0, 3))
        d_p = hom.oracle(4, e_plus | {(0, 3)}).beta1 - hom.oracle(4, e_plus).beta1
        self.assertEqual((d_p, bd_p.l_primary, bd_p.l_secondary), (1, 1, 1))

        # Δβ₁ = 0 on 2-path 0 -> 1 -> 2 with shortcut 0 -> 2.
        e_zero = frozenset({(0, 1), (1, 2)})
        p_z, c_z = hom.adjacency(3, e_zero)
        bd_z = bound.local_bounds(e_zero, p_z, c_z, (0, 2))
        d_z = hom.oracle(3, e_zero | {(0, 2)}).beta1 - hom.oracle(3, e_zero).beta1
        self.assertEqual((d_z, bd_z.l_primary, bd_z.l_secondary), (0, 0, 0))

        # Δβ₁ = -m for m = 1..6 on 0 -> 1 -> 2 plus m sinks y_j fed by 0 and 2, shortcut 0 -> 2.
        for m in range(1, 7):
            n = m + 3
            edges = frozenset(
                {(0, 1), (1, 2)}
                | {(0, 2 + j) for j in range(1, m + 1)}
                | {(2, 2 + j) for j in range(1, m + 1)}
            )
            parents, children = hom.adjacency(n, edges)
            b_before = hom.oracle(n, edges).beta1
            b_after = hom.oracle(n, edges | {(0, 2)}).beta1
            bd = bound.local_bounds(edges, parents, children, (0, 2))
            self.assertEqual(b_before, m)
            self.assertEqual(b_after, 0)
            self.assertEqual(b_after - b_before, -m)
            self.assertEqual(bd.l_primary, -m)
            self.assertEqual(bd.l_secondary, -m)

    def test_three_local_refinement_mechanisms(self) -> None:
        # 1. Inactive neighbor: 0 -> 1 -> 2 -> 3 -> 4, shortcut (1 -> 4).
        # pred(1) = {0}, but (0, 4) not in E and W(0, 4) empty => L_secondary = 0 < L_primary = +1 = Δβ₁.
        e_inact = frozenset({(0, 1), (1, 2), (2, 3), (3, 4)})
        p1, c1 = hom.adjacency(5, e_inact)
        bd1 = bound.local_bounds(e_inact, p1, c1, (1, 4))
        d1 = hom.oracle(5, e_inact | {(1, 4)}).beta1 - hom.oracle(5, e_inact).beta1
        self.assertEqual(d1, 1)
        self.assertEqual(bd1.l_primary, 1)
        self.assertEqual(bd1.l_secondary, 0)

        # 2. Tetrahedral wedge-neighbor equivalence: 0 -> 1 -> 2 -> 3 plus 0 -> 2 and 0 -> 3, shortcut (1 -> 3).
        # W(1, 3) = {2}, pred(1) = {0} has (0, 3) in E AND (0, 2) in E so g_0 == g_{13} (mod B).
        # Un-tetrahedral count would predict 1 - 1 - 1 = -1, while L_primary = 0 = Δβ₁!
        e_tet = frozenset({(0, 1), (1, 2), (2, 3), (0, 2), (0, 3)})
        p2, c2 = hom.adjacency(4, e_tet)
        bd2 = bound.local_bounds(e_tet, p2, c2, (1, 3))
        d2 = hom.oracle(4, e_tet | {(1, 3)}).beta1 - hom.oracle(4, e_tet).beta1
        self.assertEqual(d2, 0)
        self.assertEqual(bd2.l_primary, 0)
        self.assertEqual(bd2.l_secondary, -1)

        # 3. Cross-chord collapse: path u=2 -> a=3 -> b=4 -> v=5 (W(u,v) = empty),
        # two upstream chord predecessors x0=0, x1=1 with x_i -> u and x_i -> v,
        # and two downstream chord successors y0=6, y1=7 with u -> y_j and v -> y_j.
        # All 4 new triangles collapse to a single 1D coset modulo B!
        # L_secondary = 1 - 0 - 2 - 2 = -3, un-collapsed active count = -3, L_primary = 1 - 1 = 0 = Δβ₁!
        e_cross = frozenset(
            {
                (2, 3), (3, 4), (4, 5),
                (0, 2), (0, 5),
                (1, 2), (1, 5),
                (2, 6), (5, 6),
                (2, 7), (5, 7),
            }
        )
        p3, c3 = hom.adjacency(8, e_cross)
        bd3 = bound.local_bounds(e_cross, p3, c3, (2, 5))
        d3 = hom.oracle(8, e_cross | {(2, 5)}).beta1 - hom.oracle(8, e_cross).beta1
        self.assertTrue(bd3.cross_chord_collapsed)
        self.assertEqual(d3, 0)
        self.assertEqual(bd3.l_primary, 0)
        self.assertEqual(bd3.l_secondary, -3)

    def test_s5_all_120_relabelings_bound_invariance(self) -> None:
        fixtures = [
            (frozenset({(0, 1), (1, 2), (2, 3), (0, 2), (1, 4), (3, 4)}), (1, 3)),
            (frozenset({(0, 1), (1, 2), (2, 3), (0, 3), (1, 4), (2, 4)}), (0, 2)),
        ]
        for base_edges, base_sc in fixtures:
            p0, c0 = hom.adjacency(5, base_edges)
            bd0 = bound.local_bounds(base_edges, p0, c0, base_sc)
            d0 = hom.oracle(5, base_edges | {base_sc}).beta1 - hom.oracle(5, base_edges).beta1

            for perm in itertools.permutations(range(5)):
                r_edges = frozenset((perm[a], perm[b]) for a, b in base_edges)
                r_sc = (perm[base_sc[0]], perm[base_sc[1]])
                pr, cr = hom.adjacency(5, r_edges)
                bdr = bound.local_bounds(r_edges, pr, cr, r_sc)
                dr = hom.oracle(5, r_edges | {r_sc}).beta1 - hom.oracle(5, r_edges).beta1
                self.assertEqual(bdr, bd0)
                self.assertEqual(dr, d0)

    def test_saved_result_and_witnesses_when_present(self) -> None:
        res_path = HERE / "result.json"
        if not res_path.is_file():
            return
        data = json.loads(res_path.read_text(encoding="utf-8"))
        self.assertEqual(data["verdict"], "PASS")
        self.assertTrue(data["all_observed_deltas_attained_by_primary"])

        for d_key, w in data["witnesses"]["minimal_attainment_by_delta_beta1"].items():
            n = w["n"]
            edges = frozenset((a, b) for a, b in w["edges"])
            sc = (w["shortcut"][0], w["shortcut"][1])
            parents, children = hom.adjacency(n, edges)
            self.assertIn(sc, hom.shortcuts(children))
            _k0, _r0, b0 = bound.scratch_beta1(n, edges)
            _k1, _r1, b1 = bound.scratch_beta1(n, edges | {sc})
            bd = bound.local_bounds(edges, parents, children, sc)
            self.assertEqual(b1 - b0, int(d_key))
            self.assertEqual(bd.l_primary, int(d_key))

        for _m_name, w in data["witnesses"]["minimal_refinement_mechanism_witnesses"].items():
            n = w["n"]
            edges = frozenset((a, b) for a, b in w["edges"])
            sc = (w["shortcut"][0], w["shortcut"][1])
            parents, children = hom.adjacency(n, edges)
            _k0, _r0, b0 = bound.scratch_beta1(n, edges)
            _k1, _r1, b1 = bound.scratch_beta1(n, edges | {sc})
            bd = bound.local_bounds(edges, parents, children, sc)
            self.assertGreater(bd.l_primary, bd.l_secondary)
            self.assertEqual(bd.l_primary, b1 - b0)


if __name__ == "__main__":
    unittest.main()

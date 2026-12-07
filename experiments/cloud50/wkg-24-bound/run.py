#!/usr/bin/env python3
"""Verify local lower bounds on Δβ₁ of GLMY directed-path homology under shortcut insertion (mathgraph-oll)."""

from __future__ import annotations

import argparse
import collections
import dataclasses
import gzip
import hashlib
import importlib.util
import itertools
import json
import os
import platform
import random
import resource
import signal
import subprocess
import sys
import traceback
from pathlib import Path
from time import monotonic
from typing import Any, Dict, FrozenSet, Iterable, List, Optional, Sequence, Set, Tuple

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
WKG24_DIR = HERE.parent / "wkg-24"

_HOMOLOGY_SPEC = importlib.util.spec_from_file_location("wkg24_homology", WKG24_DIR / "homology.py")
assert _HOMOLOGY_SPEC is not None and _HOMOLOGY_SPEC.loader is not None
wkg24_homology = importlib.util.module_from_spec(_HOMOLOGY_SPEC)
sys.modules["wkg24_homology"] = wkg24_homology
_HOMOLOGY_SPEC.loader.exec_module(wkg24_homology)

BEAD_ID = "mathgraph-oll"
PREREG_PATH = HERE / "preregistration.md"
EXPECTED_PREREG_SHA256 = "5c9968d35f9225ceda0d21734dbda799bf5fb18d0e2f8e8c5787b2106385f2a5"
REPRODUCTION = 'MATHGRAPH_ARTIFACT_DIR="$(mktemp -d)" uv run python experiments/cloud50/wkg-24-bound/run.py'

FIXED_ORDER_TOTALS: Tuple[int, ...] = (1, 1, 2, 8, 64, 1024, 32768)
LARGE_ORDER = 25
LARGE_SEEDS = range(128)
LARGE_DENSITIES: Tuple[float, float] = (0.12, 0.55)
LARGE_SAMPLES = 8
SMALL_RELABEL_PROB = 0.01
SMALL_RELABEL_SEED = 20261207

MAX_WALL_SECONDS = 7200
MAX_MEMORY_BYTES = 4 * 1024**3

Edge = Tuple[int, int]
Edges = FrozenSet[Edge]


@dataclasses.dataclass(frozen=True)
class LocalBoundBreakdown:
    """Exact local structural decomposition for shortcut (u -> v) in DAG G."""

    w_nonempty: int
    pred_count: int
    succ_count: int
    p_star_chord: int
    p_star_diam: int
    s_star_chord: int
    s_star_diam: int
    cross_chord_collapsed: bool
    m_star: int
    l_primary: int
    l_secondary: int


def local_bounds(
    edges: Edges,
    parents: Sequence[Sequence[int]],
    children: Sequence[Sequence[int]],
    shortcut: Edge,
) -> LocalBoundBreakdown:
    """Compute frozen primary and secondary local lower bounds on Δβ₁(G, u -> v)."""
    u, v = shortcut
    pred_u = parents[u]
    succ_v = children[v]
    succ_u_set = set(children[u])
    pred_v_set = set(parents[v])

    # W_G(u, v) = {w : u -> w and w -> v}
    w_set = succ_u_set & pred_v_set
    w_nonempty = 1 if w_set else 0

    p_star_chord = 0
    p_star_diam = 0
    for x in pred_u:
        succ_x = children[x]
        # Tetrahedral check: exists w in W_G(u, v) with (x, w) in E
        if w_set and any(w in w_set for w in succ_x):
            continue
        if (x, v) in edges:
            p_star_chord += 1
        elif any(z in pred_v_set for z in succ_x):
            # W_G(x, v) nonempty
            p_star_diam += 1

    s_star_chord = 0
    s_star_diam = 0
    for y in succ_v:
        pred_y = parents[y]
        # Dual tetrahedral check: exists w in W_G(u, v) with (w, y) in E
        if w_set and any(w in w_set for w in pred_y):
            continue
        if (u, y) in edges:
            s_star_chord += 1
        elif any(z in succ_u_set for z in pred_y):
            # W_G(u, y) nonempty
            s_star_diam += 1

    cross_collapsed = p_star_chord > 0 and s_star_chord > 0
    chord_contrib = 1 if cross_collapsed else (p_star_chord + s_star_chord)
    m_star = w_nonempty + p_star_diam + s_star_diam + chord_contrib
    l_primary = 1 - m_star
    l_secondary = 1 - w_nonempty - len(pred_u) - len(succ_v)

    return LocalBoundBreakdown(
        w_nonempty=w_nonempty,
        pred_count=len(pred_u),
        succ_count=len(succ_v),
        p_star_chord=p_star_chord,
        p_star_diam=p_star_diam,
        s_star_chord=s_star_chord,
        s_star_diam=s_star_diam,
        cross_chord_collapsed=cross_collapsed,
        m_star=m_star,
        l_primary=l_primary,
        l_secondary=l_secondary,
    )


def scratch_gf2_rank(rows: Iterable[int]) -> int:
    """Independent highest-bit GF(2) Gaussian elimination for witness verification."""
    basis: Dict[int, int] = {}
    for r in rows:
        val = int(r)
        while val:
            msb = val.bit_length() - 1
            piv = basis.get(msb)
            if piv is None:
                basis[msb] = val
                break
            val ^= piv
    return len(basis)


def scratch_beta1(n: int, edges: Iterable[Edge]) -> Tuple[int, int, int]:
    """From-scratch GLMY GF(2) computation returning (ker_d1_dim, rank_d2_omega2, beta1).

    Constructs Ω₂(G) explicitly as ker(π_forbidden ∘ ∂₂) in GF(2)^{A₂(G)} by computing
    a basis of ker(F) and projecting its image under ∂₂ into GF(2)^E.
    """
    edge_list = sorted(set(edges))
    edge_idx = {e: i for i, e in enumerate(edge_list)}
    m = len(edge_list)

    # ∂₁: GF(2)^E -> GF(2)^V; ker(∂₁) has dimension m - rank(∂₁).
    d1_cols = [(1 << u) | (1 << v) for u, v in edge_list]
    rank_d1 = scratch_gf2_rank(d1_cols)
    ker_d1 = m - rank_d1

    succ: List[List[int]] = [[] for _ in range(n)]
    for u, v in edge_list:
        succ[u].append(v)

    wedges: List[Tuple[int, int, int]] = []
    for a in range(n):
        for b in succ[a]:
            for c in succ[b]:
                wedges.append((a, b, c))

    if not wedges:
        return ker_d1, 0, ker_d1

    # Explicitly build Ω₂ generators by grouping wedges on forbidden chords (a, c) not in E,
    # and directly forming ∂₂(z) in GF(2)^E (independent of rank(D) - rank(F)).
    by_chord: Dict[Edge, List[Tuple[int, int, int]]] = {}
    for a, b, c in wedges:
        by_chord.setdefault((a, c), []).append((a, b, c))

    omega2_boundaries: List[int] = []
    for (a, c), group in by_chord.items():
        if (a, c) in edge_idx:
            bit_ac = 1 << edge_idx[(a, c)]
            for _a, b, _c in group:
                row = (1 << edge_idx[(a, b)]) | (1 << edge_idx[(b, c)]) | bit_ac
                omega2_boundaries.append(row)
        elif len(group) >= 2:
            _a0, b0, _c0 = group[0]
            base_legs = (1 << edge_idx[(a, b0)]) | (1 << edge_idx[(b0, c)])
            for _a, b, _c in group[1:]:
                legs = (1 << edge_idx[(a, b)]) | (1 << edge_idx[(b, c)])
                omega2_boundaries.append(base_legs ^ legs)

    rank_d2 = scratch_gf2_rank(omega2_boundaries)
    return ker_d1, rank_d2, ker_d1 - rank_d2


def fixed_order_dags(n: int) -> Iterable[Edges]:
    """All 2^{C(n, 2)} labeled DAGs with edge set subset of {(i, j) : 0 <= i < j < n}."""
    pairs = tuple(itertools.combinations(range(n), 2))
    k = len(pairs)
    for mask in range(1 << k):
        yield frozenset(pairs[bit] for bit in range(k) if (mask >> bit) & 1)


def larger_graph(seed: int) -> Tuple[Edges, Tuple[Edge, ...]]:
    """Exact order-25 DAG and sampled shortcut generator from wkg-24/run.py."""
    rng = random.Random(seed)
    probability = LARGE_DENSITIES[seed % 2]
    pairs = tuple(itertools.combinations(range(LARGE_ORDER), 2))
    edges = frozenset((a, b) for a, b in pairs if b == a + 1 or rng.random() < probability)
    missing = sorted(set(pairs) - edges)
    return edges, tuple(rng.sample(missing, min(LARGE_SAMPLES, len(missing))))


def peak_rss_bytes() -> int:
    return int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss) * (
        1 if sys.platform == "darwin" else 1024
    )


def check_memory() -> None:
    if peak_rss_bytes() >= MAX_MEMORY_BYTES:
        raise MemoryError("Peak RSS reached 4 GiB limit")


def enforce_memory() -> Dict[str, Any]:
    try:
        soft, hard = resource.getrlimit(resource.RLIMIT_AS)
        cap = MAX_MEMORY_BYTES if soft == resource.RLIM_INFINITY else min(soft, MAX_MEMORY_BYTES)
        resource.setrlimit(resource.RLIMIT_AS, (cap, hard))
        return {"address_space_limit_bytes": cap, "peak_rss_checked": True}
    except (ValueError, OSError) as exc:
        return {"address_space_limit_bytes": None, "error": str(exc), "peak_rss_checked": True}


def _timeout_handler(_signum: int, _frame: Any) -> None:
    raise TimeoutError(f"{MAX_WALL_SECONDS}-second wall-clock budget exhausted")


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def witness_sort_key(n: int, edges: Edges, shortcut: Edge) -> Tuple[int, int, List[Edge], Edge]:
    return (n, len(edges), sorted(edges), shortcut)


def format_witness(
    n: int,
    edges: Edges,
    shortcut: Edge,
    beta1_before: int,
    beta1_after: int,
    bd: LocalBoundBreakdown,
    domain_tag: str,
) -> Dict[str, Any]:
    _k0, _r0, sb0 = scratch_beta1(n, edges)
    _k1, _r1, sb1 = scratch_beta1(n, edges | {shortcut})
    if sb0 != beta1_before or sb1 != beta1_after:
        raise RuntimeError(
            f"Scratch homology mismatch on witness n={n}, shortcut={shortcut}: "
            f"({sb0}, {sb1}) != ({beta1_before}, {beta1_after})"
        )
    return {
        "domain": domain_tag,
        "n": n,
        "edge_count": len(edges),
        "edges": [list(e) for e in sorted(edges)],
        "shortcut": list(shortcut),
        "beta1_before": beta1_before,
        "beta1_after": beta1_after,
        "delta_beta1": beta1_after - beta1_before,
        "l_primary": bd.l_primary,
        "l_secondary": bd.l_secondary,
        "m_star": bd.m_star,
        "breakdown": dataclasses.asdict(bd),
        "scratch_verified": True,
    }


def minimize_violation(n: int, edges: Edges, shortcut: Edge) -> Dict[str, Any]:
    """Greedily delete base edges while preserving reachability and primary-bound violation."""
    cur = edges
    attempts = 0
    while True:
        for cand in sorted(cur):
            check_memory()
            attempts += 1
            smaller = cur - {cand}
            parents, children = wkg24_homology.adjacency(n, smaller)
            if shortcut not in wkg24_homology.shortcuts(children):
                continue
            b_old = wkg24_homology.oracle(n, smaller).beta1
            b_new = wkg24_homology.oracle(n, smaller | {shortcut}).beta1
            delta = b_new - b_old
            bd = local_bounds(smaller, parents, children, shortcut)
            if not (bd.l_primary <= delta <= 1):
                cur = smaller
                break
        else:
            parents, children = wkg24_homology.adjacency(n, cur)
            b_old = wkg24_homology.oracle(n, cur).beta1
            b_new = wkg24_homology.oracle(n, cur | {shortcut}).beta1
            bd = local_bounds(cur, parents, children, shortcut)
            rec = format_witness(n, cur, shortcut, b_old, b_new, bd, "minimized_violation")
            rec["edge_deletion_attempts"] = attempts
            return rec


@dataclasses.dataclass
class DomainStats:
    graphs_planned: int
    graphs_checked: int = 0
    graphs_without_shortcuts: int = 0
    shortcuts_checked: int = 0
    oracle_agreements: int = 0
    relabeling_checks: int = 0
    primary_violations: int = 0
    secondary_violations: int = 0
    upper_violations: int = 0
    strict_refinements: int = 0
    delta_hist: collections.Counter = dataclasses.field(default_factory=collections.Counter)
    primary_attained_hist: collections.Counter = dataclasses.field(default_factory=collections.Counter)
    secondary_attained_hist: collections.Counter = dataclasses.field(default_factory=collections.Counter)
    primary_slack_hist: collections.Counter = dataclasses.field(default_factory=collections.Counter)
    secondary_slack_hist: collections.Counter = dataclasses.field(default_factory=collections.Counter)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "graphs_planned": self.graphs_planned,
            "graphs_checked": self.graphs_checked,
            "graphs_unchecked": self.graphs_planned - self.graphs_checked,
            "graphs_without_shortcuts": self.graphs_without_shortcuts,
            "shortcuts_checked": self.shortcuts_checked,
            "oracle_agreements": self.oracle_agreements,
            "relabeling_checks": self.relabeling_checks,
            "primary_violations": self.primary_violations,
            "secondary_violations": self.secondary_violations,
            "upper_violations": self.upper_violations,
            "strict_refinements_over_secondary": self.strict_refinements,
            "delta_beta1_hist": {str(k): self.delta_hist[k] for k in sorted(self.delta_hist)},
            "primary_equality_hist": {
                str(k): self.primary_attained_hist[k] for k in sorted(self.primary_attained_hist)
            },
            "secondary_equality_hist": {
                str(k): self.secondary_attained_hist[k] for k in sorted(self.secondary_attained_hist)
            },
            "primary_slack_hist": {
                str(k): self.primary_slack_hist[k] for k in sorted(self.primary_slack_hist)
            },
            "secondary_slack_hist": {
                str(k): self.secondary_slack_hist[k] for k in sorted(self.secondary_slack_hist)
            },
        }


def run_suite(artifact_dir: Path, output_path: Path) -> int:
    artifact_dir.mkdir(parents=True, exist_ok=True)
    cases_path = artifact_dir / "cases.jsonl.gz"
    witnesses_path = artifact_dir / "witnesses.json"

    tracked_files = {
        "preregistration.md": sha256_file(PREREG_PATH),
        "run.py": sha256_file(HERE / "run.py"),
        "test_bound.py": sha256_file(HERE / "test_bound.py"),
        "wkg24_homology.py": sha256_file(WKG24_DIR / "homology.py"),
    }

    try:
        source_rev = subprocess.check_output(
            ["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        source_rev = "unknown"

    small_stats = [DomainStats(total) for total in FIXED_ORDER_TOTALS]
    large_stats = [DomainStats(len(LARGE_SEEDS[parity::2])) for parity in range(2)]

    # Best (smallest) attainment witness per observed Δβ₁ across all tested domains.
    attainment_best: Dict[int, Tuple[Tuple[int, int, List[Edge], Edge], Dict[str, Any]]] = {}
    small_attainment_set: Set[int] = set()
    large_attainment_set: Set[int] = set()

    # Best minimal strict-refinement witnesses (L_secondary < L_primary == Δβ₁) by mechanism.
    mech_best: Dict[str, Tuple[Tuple[int, int, List[Edge], Edge], Dict[str, Any]]] = {}

    first_violation: Optional[Tuple[Tuple[int, int, List[Edge], Edge], int, Edges, Edge, int, int, LocalBoundBreakdown, str]] = None

    start_time = monotonic()
    mem_guard = enforce_memory()
    old_sig = signal.signal(signal.SIGALRM, _timeout_handler)
    signal.setitimer(signal.ITIMER_REAL, MAX_WALL_SECONDS)

    verdict = "INCONCLUSIVE"
    err_text: Optional[str] = None

    def observe_case(
        n: int,
        edges: Edges,
        shortcut: Edge,
        b_old: int,
        b_new: int,
        bd: LocalBoundBreakdown,
        stats: DomainStats,
        domain_tag: str,
        is_small: bool,
    ) -> None:
        nonlocal first_violation
        delta = b_new - b_old
        stats.shortcuts_checked += 1
        stats.delta_hist[delta] += 1

        if bd.l_primary > bd.l_secondary:
            stats.strict_refinements += 1

        if delta > 1:
            stats.upper_violations += 1
        if delta < bd.l_secondary:
            stats.secondary_violations += 1
        if delta < bd.l_primary or delta > 1:
            stats.primary_violations += 1
            key = witness_sort_key(n, edges, shortcut)
            if first_violation is None or key < first_violation[0]:
                first_violation = (key, n, edges, shortcut, b_old, b_new, bd, domain_tag)
            return

        p_slack = delta - bd.l_primary
        s_slack = delta - bd.l_secondary
        stats.primary_slack_hist[p_slack] += 1
        stats.secondary_slack_hist[s_slack] += 1

        if p_slack == 0:
            stats.primary_attained_hist[delta] += 1
            if is_small:
                small_attainment_set.add(delta)
            else:
                large_attainment_set.add(delta)
            key = witness_sort_key(n, edges, shortcut)
            prev = attainment_best.get(delta)
            if prev is None or key < prev[0]:
                attainment_best[delta] = (
                    key,
                    format_witness(n, edges, shortcut, b_old, b_new, bd, domain_tag),
                )

            if bd.l_primary > bd.l_secondary:
                u, v = shortcut
                w_set = set(wkg24_homology.adjacency(n, edges)[1][u]) & set(
                    wkg24_homology.adjacency(n, edges)[0][v]
                )
                parents, children = wkg24_homology.adjacency(n, edges)
                has_tet = bool(w_set) and (
                    any(any(w in w_set for w in children[x]) for x in parents[u])
                    or any(any(w in w_set for w in parents[y]) for y in children[v])
                )
                has_inactive = (
                    bd.pred_count + bd.succ_count
                    > bd.p_star_chord + bd.p_star_diam + bd.s_star_chord + bd.s_star_diam
                ) and not has_tet
                for m_name, cond in (
                    ("inactive_neighbor", has_inactive),
                    ("tetrahedral_wedge_neighbor", has_tet),
                    ("cross_chord_collapse", bd.cross_chord_collapsed),
                ):
                    if cond:
                        prev_m = mech_best.get(m_name)
                        if prev_m is None or key < prev_m[0]:
                            mech_best[m_name] = (
                                key,
                                format_witness(n, edges, shortcut, b_old, b_new, bd, domain_tag),
                            )

        if s_slack == 0:
            stats.secondary_attained_hist[delta] += 1

    try:
        if tracked_files["preregistration.md"] != EXPECTED_PREREG_SHA256:
            raise RuntimeError(
                f"Preregistration SHA-256 mismatch: {tracked_files['preregistration.md']} "
                f"!= {EXPECTED_PREREG_SHA256}"
            )

        relabel_rng = random.Random(SMALL_RELABEL_SEED)
        with gzip.open(cases_path, "wt", encoding="utf-8") as gz_log:
            # 1. Exhaustive fixed-topological-order scan for 0 <= n <= 6.
            for n, stats in enumerate(small_stats):
                for graph_idx, edges in enumerate(fixed_order_dags(n)):
                    if (graph_idx & 1023) == 0:
                        check_memory()
                    parents, children = wkg24_homology.adjacency(n, edges)
                    if not wkg24_homology.is_dag(parents, children):
                        raise RuntimeError(f"Non-DAG encountered in fixed-order scan at n={n}")
                    eligible = wkg24_homology.shortcuts(children)
                    state_old = wkg24_homology.rebuild(n, edges)
                    ora_old = wkg24_homology.oracle(n, edges)
                    if state_old.ranks != ora_old:
                        raise RuntimeError(f"Base oracle/rebuild mismatch at n={n}, graph={graph_idx}")

                    stats.graphs_checked += 1
                    if not eligible:
                        stats.graphs_without_shortcuts += 1

                    min_slack_g: Optional[int] = None
                    min_delta_g: Optional[int] = None
                    max_delta_g: Optional[int] = None

                    for sc in eligible:
                        ora_new = wkg24_homology.oracle(n, edges | {sc})
                        upd_new = wkg24_homology.update(state_old, sc)
                        if ora_new != upd_new:
                            raise RuntimeError(
                                f"Post-shortcut oracle/update mismatch at n={n}, graph={graph_idx}, sc={sc}"
                            )
                        stats.oracle_agreements += 1
                        bd = local_bounds(edges, parents, children, sc)
                        observe_case(
                            n,
                            edges,
                            sc,
                            ora_old.beta1,
                            ora_new.beta1,
                            bd,
                            stats,
                            f"fixed_order_n{n}",
                            is_small=True,
                        )
                        d_val = ora_new.beta1 - ora_old.beta1
                        sl_val = d_val - bd.l_primary
                        min_slack_g = sl_val if min_slack_g is None else min(min_slack_g, sl_val)
                        min_delta_g = d_val if min_delta_g is None else min(min_delta_g, d_val)
                        max_delta_g = d_val if max_delta_g is None else max(max_delta_g, d_val)

                        # Sampled 1% random vertex relabeling check on n <= 6.
                        if relabel_rng.random() < SMALL_RELABEL_PROB:
                            perm = list(range(n))
                            relabel_rng.shuffle(perm)
                            r_edges = frozenset((perm[a], perm[b]) for a, b in edges)
                            r_sc = (perm[sc[0]], perm[sc[1]])
                            r_par, r_chi = wkg24_homology.adjacency(n, r_edges)
                            r_bd = local_bounds(r_edges, r_par, r_chi, r_sc)
                            r_old = wkg24_homology.oracle(n, r_edges)
                            r_new = wkg24_homology.oracle(n, r_edges | {r_sc})
                            if (
                                r_old != ora_old
                                or r_new != ora_new
                                or r_bd.l_primary != bd.l_primary
                                or r_bd.l_secondary != bd.l_secondary
                            ):
                                raise RuntimeError(
                                    f"Relabeling mismatch at n={n}, graph={graph_idx}, sc={sc}"
                                )
                            stats.relabeling_checks += 1

                    gz_log.write(
                        json.dumps(
                            {
                                "kind": "small_graph",
                                "n": n,
                                "graph": graph_idx,
                                "edge_count": len(edges),
                                "shortcuts": len(eligible),
                                "base_beta1": ora_old.beta1,
                                "min_delta": min_delta_g,
                                "max_delta": max_delta_g,
                                "min_primary_slack": min_slack_g,
                            },
                            separators=(",", ":"),
                        )
                        + "\n"
                    )

                if stats.graphs_checked != stats.graphs_planned:
                    raise RuntimeError(
                        f"Fixed-order census mismatch at n={n}: "
                        f"{stats.graphs_checked} != {stats.graphs_planned}"
                    )
                print(
                    f"n={n}: {stats.graphs_checked} DAGs, "
                    f"{stats.shortcuts_checked} shortcuts, "
                    f"primary_violations={stats.primary_violations}",
                    flush=True,
                )

            # 2. Order-25 sampled insertions reusing wkg-24's generator across seeds 0..127.
            for seed in LARGE_SEEDS:
                check_memory()
                parity = seed % 2
                density = LARGE_DENSITIES[parity]
                stats = large_stats[parity]
                edges, sampled = larger_graph(seed)
                parents, children = wkg24_homology.adjacency(LARGE_ORDER, edges)
                state_old = wkg24_homology.rebuild(LARGE_ORDER, edges)
                ora_old = wkg24_homology.oracle(LARGE_ORDER, edges)
                if state_old.ranks != ora_old:
                    raise RuntimeError(f"Order-25 base oracle/rebuild mismatch at seed={seed}")

                rev_edges = frozenset((LARGE_ORDER - 1 - a, LARGE_ORDER - 1 - b) for a, b in edges)
                rev_par, rev_chi = wkg24_homology.adjacency(LARGE_ORDER, rev_edges)
                rev_ora_old = wkg24_homology.oracle(LARGE_ORDER, rev_edges)
                if rev_ora_old != ora_old:
                    raise RuntimeError(f"Order-25 reversed base oracle mismatch at seed={seed}")

                stats.graphs_checked += 1
                if not sampled:
                    stats.graphs_without_shortcuts += 1

                for sc in sampled:
                    ora_new = wkg24_homology.oracle(LARGE_ORDER, edges | {sc})
                    upd_new = wkg24_homology.update(state_old, sc)
                    if ora_new != upd_new:
                        raise RuntimeError(
                            f"Order-25 post-shortcut oracle/update mismatch at seed={seed}, sc={sc}"
                        )
                    stats.oracle_agreements += 1
                    bd = local_bounds(edges, parents, children, sc)
                    observe_case(
                        LARGE_ORDER,
                        edges,
                        sc,
                        ora_old.beta1,
                        ora_new.beta1,
                        bd,
                        stats,
                        f"order25_seed{seed}_p{density}",
                        is_small=False,
                    )

                    # Reversed order relabeling i -> 24 - i on every sampled insertion.
                    rev_sc = (LARGE_ORDER - 1 - sc[0], LARGE_ORDER - 1 - sc[1])
                    rev_ora_new = wkg24_homology.oracle(LARGE_ORDER, rev_edges | {rev_sc})
                    rev_bd = local_bounds(rev_edges, rev_par, rev_chi, rev_sc)
                    if (
                        rev_ora_new != ora_new
                        or rev_bd.l_primary != bd.l_primary
                        or rev_bd.l_secondary != bd.l_secondary
                    ):
                        raise RuntimeError(
                            f"Order-25 reversal relabeling mismatch at seed={seed}, sc={sc}"
                        )
                    stats.relabeling_checks += 1

                    gz_log.write(
                        json.dumps(
                            {
                                "kind": "order25_insertion",
                                "seed": seed,
                                "density": density,
                                "shortcut": list(sc),
                                "beta1_before": ora_old.beta1,
                                "beta1_after": ora_new.beta1,
                                "delta_beta1": ora_new.beta1 - ora_old.beta1,
                                "l_primary": bd.l_primary,
                                "l_secondary": bd.l_secondary,
                                "m_star": bd.m_star,
                            },
                            separators=(",", ":"),
                        )
                        + "\n"
                    )

        # Evaluate final verdict against preregistered pass rule.
        if first_violation is not None:
            verdict = "FALSIFIED"
        else:
            all_deltas: collections.Counter = collections.Counter()
            all_p_eq: collections.Counter = collections.Counter()
            all_s_eq: collections.Counter = collections.Counter()
            for st in (*small_stats, *large_stats):
                all_deltas.update(st.delta_hist)
                all_p_eq.update(st.primary_attained_hist)
                all_s_eq.update(st.secondary_attained_hist)

            observed_sorted = sorted(all_deltas)
            attained_everywhere = all(all_p_eq[d] > 0 for d in observed_sorted)
            if attained_everywhere:
                verdict = "PASS"
            else:
                verdict = "FAIL_UNATTAINED_DELTA"
                missing_d = [d for d in observed_sorted if all_p_eq[d] == 0]
                err_text = f"Primary bound held everywhere but did not attain equality at Δβ₁={missing_d}"

    except Exception as exc:
        verdict = "INCONCLUSIVE"
        err_text = f"{type(exc).__name__}: {exc}"
        traceback.print_exc()
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, old_sig)

    elapsed = monotonic() - start_time
    rss = peak_rss_bytes()

    combined_deltas: collections.Counter = collections.Counter()
    combined_p_eq: collections.Counter = collections.Counter()
    combined_s_eq: collections.Counter = collections.Counter()
    for st in (*small_stats, *large_stats):
        combined_deltas.update(st.delta_hist)
        combined_p_eq.update(st.primary_attained_hist)
        combined_s_eq.update(st.secondary_attained_hist)

    attainment_summary = {}
    for d in sorted(combined_deltas):
        attainment_summary[str(d)] = {
            "observed_cases": combined_deltas[d],
            "primary_equality_cases": combined_p_eq[d],
            "secondary_equality_cases": combined_s_eq[d],
            "primary_attained": combined_p_eq[d] > 0,
            "secondary_attained": combined_s_eq[d] > 0,
            "attained_in_fixed_order_n_le_6": d in small_attainment_set,
            "attained_in_order25_samples": d in large_attainment_set,
        }

    witness_payload: Dict[str, Any] = {
        "minimal_attainment_by_delta_beta1": {
            str(d): attainment_best[d][1] for d in sorted(attainment_best)
        },
        "minimal_refinement_mechanism_witnesses": {
            k: mech_best[k][1] for k in sorted(mech_best)
        },
        "violation": None,
    }
    if first_violation is not None:
        _k, vn, vedges, vsc, vb0, vb1, vbd, vdom = first_violation
        witness_payload["violation"] = {
            "minimal_observed": format_witness(vn, vedges, vsc, vb0, vb1, vbd, vdom),
            "edge_deletion_minimized": minimize_violation(vn, vedges, vsc),
        }

    witnesses_path.write_text(
        json.dumps(witness_payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    result = {
        "bead": BEAD_ID,
        "verdict": verdict,
        "verdict_scope": (
            "Exhaustive over all fixed-topological-order DAGs for n <= 6 (33,868 DAGs, "
            "every transitive shortcut) and empirical over 1,024 seeded insertions on "
            "128 order-25 DAGs; algebraic proof sketch recorded in preregistration.md."
        ),
        "error": err_text,
        "source_revision": source_rev,
        "command": REPRODUCTION,
        "sha256": {
            **tracked_files,
            "cases.jsonl.gz": sha256_file(cases_path) if cases_path.is_file() else None,
            "witnesses.json": sha256_file(witnesses_path),
        },
        "versions": {
            "python": sys.version.split()[0],
            "platform": platform.platform(),
            "generator": "fixed-topological-order n<=6 + wkg-24-v1 order-25 stdlib Random(0..127)",
            "third_party_packages": {},
        },
        "settings": {
            "field": "GF(2)",
            "fixed_order_max_n": len(FIXED_ORDER_TOTALS) - 1,
            "fixed_order_planned_dags": list(FIXED_ORDER_TOTALS),
            "large_order": LARGE_ORDER,
            "large_seeds": [LARGE_SEEDS.start, LARGE_SEEDS.stop - 1],
            "large_densities_by_seed_parity": list(LARGE_DENSITIES),
            "large_shortcuts_per_dag": LARGE_SAMPLES,
            "small_relabel_sample_prob": SMALL_RELABEL_PROB,
            "small_relabel_seed": SMALL_RELABEL_SEED,
            "max_wall_seconds": MAX_WALL_SECONDS,
            "max_memory_bytes": MAX_MEMORY_BYTES,
        },
        "memory_guard": mem_guard,
        "elapsed_seconds": elapsed,
        "peak_rss_bytes": rss,
        "fixed_order_domain": {
            str(n): small_stats[n].to_dict() for n in range(len(FIXED_ORDER_TOTALS))
        },
        "fixed_order_totals": {
            "dags_checked": sum(s.graphs_checked for s in small_stats),
            "dags_without_shortcuts": sum(s.graphs_without_shortcuts for s in small_stats),
            "shortcuts_checked": sum(s.shortcuts_checked for s in small_stats),
            "oracle_agreements": sum(s.oracle_agreements for s in small_stats),
            "relabeling_checks": sum(s.relabeling_checks for s in small_stats),
            "primary_violations": sum(s.primary_violations for s in small_stats),
            "secondary_violations": sum(s.secondary_violations for s in small_stats),
            "strict_refinements_over_secondary": sum(s.strict_refinements for s in small_stats),
        },
        "order25_domain": {
            str(LARGE_DENSITIES[parity]): large_stats[parity].to_dict() for parity in range(2)
        },
        "order25_totals": {
            "dags_checked": sum(s.graphs_checked for s in large_stats),
            "shortcuts_checked": sum(s.shortcuts_checked for s in large_stats),
            "oracle_agreements": sum(s.oracle_agreements for s in large_stats),
            "reversal_relabeling_checks": sum(s.relabeling_checks for s in large_stats),
            "primary_violations": sum(s.primary_violations for s in large_stats),
            "secondary_violations": sum(s.secondary_violations for s in large_stats),
            "strict_refinements_over_secondary": sum(s.strict_refinements for s in large_stats),
        },
        "attainment_by_observed_delta_beta1": attainment_summary,
        "all_observed_deltas_attained_by_primary": all(
            v["primary_attained"] for v in attainment_summary.values()
        )
        and bool(attainment_summary),
        "all_observed_deltas_attained_by_secondary": all(
            v["secondary_attained"] for v in attainment_summary.values()
        )
        and bool(attainment_summary),
        "witnesses": witness_payload,
    }

    output_path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (artifact_dir / "result.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(
        f"{BEAD_ID}: {verdict} ({elapsed:.2f}s, peak_rss={rss / (1024**2):.1f} MiB) -> {output_path}",
        flush=True,
    )
    return 2 if verdict == "INCONCLUSIVE" else 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=HERE / "result.json",
        help="Path to write JSON summary result.",
    )
    args = parser.parse_args(argv)
    if "MATHGRAPH_ARTIFACT_DIR" not in os.environ:
        raise SystemExit("Set MATHGRAPH_ARTIFACT_DIR before running wkg-24-bound/run.py")
    artifact_dir = Path(os.environ["MATHGRAPH_ARTIFACT_DIR"]).resolve()
    return run_suite(artifact_dir=artifact_dir, output_path=args.output)


if __name__ == "__main__":
    raise SystemExit(main())

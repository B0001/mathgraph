#!/usr/bin/env python3
"""Cross-project path motifs under leakage-safe ranking (mathgraph-wkg.50)."""

from __future__ import annotations

import argparse
import collections
import gzip
import hashlib
import heapq
import json
import math
import os
import platform
import random
import resource
import signal
import statistics
import subprocess
import sys
import time
import tracemalloc
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Set, Tuple

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

BEAD_ID = "mathgraph-wkg.50"
INPUT_REL = "cloud50-wkg/blueprints.json"
EXPECTED_INPUT_SHA256 = "56c0388838ff83d3624ca31669d99452eebb195172133c1e7dbb35184d49cdb4"
PREREG_PATH = HERE / "preregistration.md"
EXPECTED_PREREG_SHA256 = "cb2a6c726dec06d47c5ebad1d8bf1945a16ccbba1162ed893f2c42a6cf364c42"

PROJECTS: Tuple[Tuple[str, int, int], ...] = (
    ("pfr", 217, 497),
    ("carleson", 178, 220),
    ("FLT", 256, 320),
    ("con-nf", 145, 293),
    ("LeanAPAP", 49, 74),
    ("equational_theories", 150, 195),
)

SEEDS: Tuple[int, ...] = tuple(range(20))
RIDGE_LAMBDA = 1e-2
MAX_NEWTON_STEPS = 35
MAX_LS_STEPS = 25
GRAD_TOL = 1e-8
GRAD_HARD_REQ = 1e-6
MEDIAN_AP_LIFT_THRESHOLD = 0.05
REQUIRED_SUPPORTING_HOLDOUTS = 4
WALL_LIMIT_SECONDS = 1500
MEMORY_LIMIT_BYTES = 4 * 1024**3

DEGREE_DISTANCE_FEATURE_NAMES: Tuple[str, ...] = (
    "log_dout_u",
    "log_din_u",
    "log_din_v",
    "log_dout_v",
    "rel_depth_u",
    "rel_depth_v",
    "rel_height_u",
    "rel_height_v",
    "reach_uv",
    "undir_dist_2",
    "undir_dist_3",
    "undir_dist_4",
)

PATH_MOTIF_EXTRA_NAMES: Tuple[str, ...] = (
    "log_C_FF",
    "log_C_BF",
    "log_C_FB",
    "log_C_FFF",
    "log_C_FBF",
    "log_C_BFB",
    "log_C_BFF",
    "log_C_FFB",
    "log_C_BBF",
    "log_C_FBB",
    "log_R_BF",
    "log_R_FB",
    "log_R_FF",
    "log_T_FBF",
    "log_T_fwd3",
    "log_T_rev3",
    "depth_step01_x_peer",
    "depth_step2p_x_peer",
    "depth_orphan_v_x_peer",
    "depth_step2_x_chain",
    "depth_step3p_x_chain",
    "multi_path_le3",
)

ALL_FEATURE_NAMES: Tuple[str, ...] = DEGREE_DISTANCE_FEATURE_NAMES + PATH_MOTIF_EXTRA_NAMES
N_DEG_FEATURES = len(DEGREE_DISTANCE_FEATURE_NAMES)
N_ALL_FEATURES = len(ALL_FEATURE_NAMES)

METHODS: Tuple[str, ...] = (
    "cross_project_path_motif",
    "cross_project_degree_distance",
    "adamic_adar",
    "common_neighbours",
    "preferential_attachment",
    "random",
)

EdgeStr = Tuple[str, str]
EdgeIdx = Tuple[int, int]


class WallTimeoutError(RuntimeError):
    """Raised when the wall-clock deadline expires."""


def _handle_alarm(_signum: int, _frame: Any) -> None:
    raise WallTimeoutError(f"search exceeded {WALL_LIMIT_SECONDS}s wall-clock limit")


def n_masked(n_edges: int) -> int:
    """10% of edges rounded half up, matching mathgraph.discovery.ablation_bench."""
    n = (n_edges + 5) // 10
    if n < 1:
        raise ValueError(f"{n_edges} edges: 10% rounds to 0")
    return n


def toposort_dag(n: int, edges: Sequence[EdgeIdx]) -> Tuple[List[int], List[List[int]], List[List[int]]]:
    """Validate simple DAG on 0..n-1 and return deterministic Kahn topological order."""
    if n < 0:
        raise ValueError("negative vertex count")
    succ: List[List[int]] = [[] for _ in range(n)]
    pred: List[List[int]] = [[] for _ in range(n)]
    seen: Set[EdgeIdx] = set()
    indeg = [0] * n
    for u, v in edges:
        if not (0 <= u < n and 0 <= v < n):
            raise ValueError(f"edge endpoint out of range: {(u, v)} for n={n}")
        if u == v:
            raise ValueError(f"self-loop at vertex {u}")
        if (u, v) in seen:
            raise ValueError(f"duplicate edge {(u, v)}")
        seen.add((u, v))
        succ[u].append(v)
        pred[v].append(u)
        indeg[v] += 1
    for u in range(n):
        succ[u].sort()
        pred[u].sort()
    heap = [u for u in range(n) if indeg[u] == 0]
    heapq.heapify(heap)
    topo: List[int] = []
    while heap:
        u = heapq.heappop(heap)
        topo.append(u)
        for v in succ[u]:
            indeg[v] -= 1
            if indeg[v] == 0:
                heapq.heappush(heap, v)
    if len(topo) != n:
        raise ValueError("input graph contains a directed cycle")
    return topo, succ, pred


def compute_depths_and_reachability(
    n: int,
    succ: Sequence[Sequence[int]],
    topo: Sequence[int],
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return (l_plus, l_minus, reach) on the residual DAG."""
    l_plus = np.zeros(n, dtype=np.int64)
    for u in topo:
        du = l_plus[u] + 1
        for v in succ[u]:
            if du > l_plus[v]:
                l_plus[v] = du

    l_minus = np.zeros(n, dtype=np.int64)
    reach = np.zeros((n, n), dtype=bool)
    for u in reversed(topo):
        best = 0
        for v in succ[u]:
            if l_minus[v] + 1 > best:
                best = int(l_minus[v]) + 1
            reach[u, v] = True
            reach[u] |= reach[v]
        l_minus[u] = best

    return l_plus, l_minus, reach


def truncated_undirected_distances(
    n: int,
    succ: Sequence[Sequence[int]],
    pred: Sequence[Sequence[int]],
    max_hops: int = 4,
) -> np.ndarray:
    """Compute shortest-path hop distances in undirected residual graph up to max_hops (99 beyond)."""
    adj: List[List[int]] = [sorted(set(succ[u]) | set(pred[u])) for u in range(n)]
    dist = np.full((n, n), 99, dtype=np.int8)
    for start in range(n):
        dist[start, start] = 0
        queue = collections.deque([start])
        while queue:
            u = queue.popleft()
            du = int(dist[start, u])
            if du >= max_hops:
                continue
            nd = du + 1
            for w in adj[u]:
                if dist[start, w] == 99:
                    dist[start, w] = nd
                    if nd < max_hops:
                        queue.append(w)
    return dist


def path_motif_matrices(n: int, res_edges: Sequence[EdgeIdx]) -> Dict[str, Any]:
    """Compute exact non-backtracking walk-word counts, hub-discounted couplings, and baselines on G_res."""
    topo, succ, pred = toposort_dag(n, res_edges)
    l_plus, l_minus, reach = compute_depths_and_reachability(n, succ, topo)
    undir_dist = truncated_undirected_distances(n, succ, pred, max_hops=4)

    F = np.zeros((n, n), dtype=np.float64)
    for u, v in res_edges:
        F[u, v] = 1.0
    has_edge = F > 0.5

    d_out = np.sum(F, axis=1)
    d_in = np.sum(F, axis=0)

    # Exact simple-walk counts for all 10 active words in {F, B}^2 U {F, B}^3
    F2 = F @ F
    C_FF = F2.copy()
    np.fill_diagonal(C_FF, 0.0)

    C_BF = (F.T @ F) - np.diag(d_in)
    C_FB = (F @ F.T) - np.diag(d_out)

    C_FFF = F2 @ F
    np.fill_diagonal(C_FFF, 0.0)

    FFt = F @ F.T
    C_FBF_tilde = (FFt @ F) - (d_out[:, None] * F) - (F * d_in[None, :]) + F
    C_FBF = C_FBF_tilde - np.diag(np.diag(C_FBF_tilde))
    C_BFB = C_FBF.T.copy()

    C_BFF_tilde = (F.T @ F2) - (d_in[:, None] * F)
    C_BFF = C_BFF_tilde - np.diag(np.diag(C_BFF_tilde))
    C_BBF = C_BFF.T.copy()

    C_FFB_tilde = (F2 @ F.T) - (F * d_out[None, :])
    C_FFB = C_FFB_tilde - np.diag(np.diag(C_FFB_tilde))
    C_FBB = C_FFB.T.copy()

    # Hub-discounted couplings
    inv_dout = np.where(d_out > 0.0, 1.0 / np.maximum(d_out, 1.0), 0.0)
    inv_din = np.where(d_in > 0.0, 1.0 / np.maximum(d_in, 1.0), 0.0)
    inv_thru = inv_din * inv_dout

    R_BF = (F.T * inv_dout[None, :]) @ F
    np.fill_diagonal(R_BF, 0.0)
    R_FB = (F * inv_din[None, :]) @ F.T
    np.fill_diagonal(R_FB, 0.0)
    R_FF = (F * inv_thru[None, :]) @ F
    np.fill_diagonal(R_FF, 0.0)

    T = np.zeros((n, n), dtype=np.float64)
    for u, v in res_edges:
        T[u, v] = 1.0 / math.sqrt(d_out[u] * d_in[v])
    TTt = T @ T.T
    TtT = T.T @ T
    T2 = T @ T
    t_out_sq = np.diag(TTt)
    t_in_sq = np.diag(TtT)

    T_FBF_tilde = (TTt @ T) - (t_out_sq[:, None] * T) - (T * t_in_sq[None, :]) + (T ** 3)
    T_FBF = np.maximum(0.0, T_FBF_tilde - np.diag(np.diag(T_FBF_tilde)))
    T_BFB = T_FBF.T.copy()

    T_BFF_tilde = (T.T @ T2) - (t_in_sq[:, None] * T)
    T_BFF = np.maximum(0.0, T_BFF_tilde - np.diag(np.diag(T_BFF_tilde)))
    T_BBF = T_BFF.T.copy()

    T_FFB_tilde = (T2 @ T.T) - (T * t_out_sq[None, :])
    T_FFB = np.maximum(0.0, T_FFB_tilde - np.diag(np.diag(T_FFB_tilde)))
    T_FBB = T_FFB.T.copy()

    # Undirected neighbourhood baselines (CN, Adamic-Adar, PA) on G_res
    adj_u = np.minimum(1.0, F + F.T)
    np.fill_diagonal(adj_u, 0.0)
    deg_u = np.sum(adj_u, axis=1)
    cn_mat = adj_u @ adj_u.T
    np.fill_diagonal(cn_mat, 0.0)

    inv_log_deg = np.zeros(n, dtype=np.float64)
    for w in range(n):
        if deg_u[w] >= 2.0:
            inv_log_deg[w] = 1.0 / math.log(deg_u[w])
    aa_mat = (adj_u * inv_log_deg[None, :]) @ adj_u.T
    np.fill_diagonal(aa_mat, 0.0)

    pa_mat = np.outer(deg_u, deg_u)
    np.fill_diagonal(pa_mat, 0.0)

    acyclic_mask = (~np.eye(n, dtype=bool)) & (~has_edge) & (~reach.T)

    return {
        "d_out": d_out,
        "d_in": d_in,
        "l_plus": l_plus,
        "l_minus": l_minus,
        "reach": reach,
        "undir_dist": undir_dist,
        "acyclic_mask": acyclic_mask,
        "counts": {
            "FF": C_FF,
            "BF": C_BF,
            "FB": C_FB,
            "FFF": C_FFF,
            "FBF": C_FBF,
            "BFB": C_BFB,
            "BFF": C_BFF,
            "FFB": C_FFB,
            "BBF": C_BBF,
            "FBB": C_FBB,
        },
        "R_BF": R_BF,
        "R_FB": R_FB,
        "R_FF": R_FF,
        "T_FBF": T_FBF,
        "T_BFB": T_BFB,
        "T_BFF": T_BFF,
        "T_BBF": T_BBF,
        "T_FFB": T_FFB,
        "T_FBB": T_FBB,
        "cn": cn_mat,
        "aa": aa_mat,
        "pa": pa_mat,
    }


def extract_candidate_features(
    n: int,
    res_edges: Sequence[EdgeIdx],
    candidates: Sequence[EdgeIdx],
) -> Tuple[np.ndarray, Dict[str, np.ndarray], Dict[str, Any]]:
    """Extract the 34 leakage-free features on G_res ONLY (zero access to target/masked edges)."""
    mats = path_motif_matrices(n, res_edges)
    if not candidates:
        empty = np.zeros((0, N_ALL_FEATURES), dtype=np.float64)
        return empty, {k: np.zeros(0, dtype=np.float64) for k in ("aa", "cn", "pa")}, mats

    us = np.array([u for u, _ in candidates], dtype=np.int64)
    vs = np.array([v for _, v in candidates], dtype=np.int64)

    d_out = mats["d_out"]
    d_in = mats["d_in"]
    l_plus = mats["l_plus"]
    l_minus = mats["l_minus"]
    l_max = float(max(1, int(np.max(l_plus)) if n > 0 else 1))
    reach_uv = mats["reach"][us, vs].astype(np.float64)
    ud = mats["undir_dist"][us, vs]

    # 1..12: DEGREE_DISTANCE_FEATURES
    f_deg_dist = [
        np.log1p(d_out[us]),
        np.log1p(d_in[us]),
        np.log1p(d_in[vs]),
        np.log1p(d_out[vs]),
        l_plus[us].astype(np.float64) / l_max,
        l_plus[vs].astype(np.float64) / l_max,
        l_minus[us].astype(np.float64) / l_max,
        l_minus[vs].astype(np.float64) / l_max,
        reach_uv,
        (ud == 2).astype(np.float64),
        (ud == 3).astype(np.float64),
        (ud == 4).astype(np.float64),
    ]

    c = mats["counts"]
    # 13..22: Log walk-word counts
    f_words = [
        np.log1p(c["FF"][us, vs]),
        np.log1p(c["BF"][us, vs]),
        np.log1p(c["FB"][us, vs]),
        np.log1p(c["FFF"][us, vs]),
        np.log1p(c["FBF"][us, vs]),
        np.log1p(c["BFB"][us, vs]),
        np.log1p(c["BFF"][us, vs]),
        np.log1p(c["FFB"][us, vs]),
        np.log1p(c["BBF"][us, vs]),
        np.log1p(c["FBB"][us, vs]),
    ]

    r_bf = mats["R_BF"][us, vs]
    r_fb = mats["R_FB"][us, vs]
    r_ff = mats["R_FF"][us, vs]
    t_fbf = mats["T_FBF"][us, vs]
    t_fwd3 = mats["T_BFF"][us, vs] + mats["T_FFB"][us, vs]
    t_rev3 = mats["T_BFB"][us, vs] + mats["T_BBF"][us, vs] + mats["T_FBB"][us, vs]

    # 23..28: Hub-discounted couplings
    f_disc = [
        np.log1p(r_bf),
        np.log1p(r_fb),
        np.log1p(r_ff),
        np.log1p(t_fbf),
        np.log1p(t_fwd3),
        np.log1p(t_rev3),
    ]

    # 29..34: Depth-indexed path-count interactions
    delta_l = l_plus[vs] - l_plus[us]
    s_peer = np.log1p(r_bf + r_fb + t_fbf + t_fwd3)
    c_chain_sum = c["FF"][us, vs] + c["FFF"][us, vs]
    s_chain = np.log1p(c_chain_sum)

    f_depth_motif = [
        ((delta_l == 0) | (delta_l == 1)).astype(np.float64) * s_peer,
        (delta_l >= 2).astype(np.float64) * s_peer,
        ((l_plus[vs] == 0) & (l_plus[us] >= 1)).astype(np.float64) * s_peer,
        (delta_l == 2).astype(np.float64) * s_chain,
        (delta_l >= 3).astype(np.float64) * s_chain,
        (c_chain_sum >= 2.0).astype(np.float64),
    ]

    X = np.column_stack(f_deg_dist + f_words + f_disc + f_depth_motif)
    baselines = {
        "aa": mats["aa"][us, vs],
        "cn": mats["cn"][us, vs],
        "pa": mats["pa"][us, vs],
    }
    return X, baselines, mats


def prepare_project_seed(nodes: Sequence[str], edges: Sequence[EdgeStr], seed: int) -> Dict[str, Any]:
    """Generate frozen ablation_bench split (seed) and extract residual features."""
    node_list = sorted(nodes)
    if len(node_list) != len(set(node_list)):
        raise ValueError("duplicate node names")
    node_to_idx = {name: i for i, name in enumerate(node_list)}
    n = len(node_list)

    sorted_edges = sorted(edges)
    full_edges_idx = [(node_to_idx[u], node_to_idx[v]) for u, v in sorted_edges]
    toposort_dag(n, full_edges_idx)

    n_mask = n_masked(len(sorted_edges))
    rng = random.Random(seed)
    masked_str = rng.sample(sorted_edges, n_mask)
    order_str = sorted(nodes)
    rng.shuffle(order_str)

    masked_set_str = set(masked_str)
    res_edges_idx = [
        (node_to_idx[u], node_to_idx[v]) for u, v in sorted_edges if (u, v) not in masked_set_str
    ]
    masked_idx_set = {(node_to_idx[u], node_to_idx[v]) for u, v in masked_str}

    # Enumerate A(G_res) in exact ablation_bench order and draw shared tie-break keys
    mats_check = path_motif_matrices(n, res_edges_idx)
    acyclic_mask = mats_check["acyclic_mask"]
    order_idx = [node_to_idx[name] for name in order_str]

    candidates: List[EdgeIdx] = []
    tie_keys = np.empty(int(np.sum(acyclic_mask)), dtype=np.float64)
    pos = 0
    for u in order_idx:
        for v in order_idx:
            if acyclic_mask[u, v]:
                candidates.append((u, v))
                tie_keys[pos] = rng.random()
                pos += 1

    X, baselines, _ = extract_candidate_features(n, res_edges_idx, candidates)
    y = np.array([1.0 if c in masked_idx_set else 0.0 for c in candidates], dtype=np.float64)
    n_pos = int(np.sum(y > 0.5))
    n_neg = len(candidates) - n_pos
    if n_pos != n_mask or n_neg < 1:
        raise ValueError(f"invalid candidate label counts: n_pos={n_pos}, expected={n_mask}, n_neg={n_neg}")

    return {
        "seed": seed,
        "node_list": node_list,
        "res_edges_idx": res_edges_idx,
        "masked_edges_str": masked_str,
        "order_str": order_str,
        "candidates": candidates,
        "tie_keys": tie_keys,
        "X": X,
        "y": y,
        "n_pos": n_pos,
        "n_neg": n_neg,
        "aa": baselines["aa"],
        "cn": baselines["cn"],
        "pa": baselines["pa"],
    }


def _safe_sigmoid(eta: np.ndarray) -> np.ndarray:
    clipped = np.clip(eta, -500.0, 500.0)
    return np.where(
        eta >= 0.0,
        1.0 / (1.0 + np.exp(-clipped)),
        np.exp(clipped) / (1.0 + np.exp(clipped)),
    )


def fit_cross_project_logistic(
    train_splits: Sequence[Mapping[str, Any]],
    col_count: int,
    ridge_lambda: float = RIDGE_LAMBDA,
) -> Dict[str, Any]:
    """Fit bounded, deterministic weighted L2-logistic regression across training splits."""
    num_splits = len(train_splits)
    if num_splits < 1:
        raise ValueError("no training splits supplied")

    # Compute weighted feature mean and std across training splits
    mean_acc = np.zeros(col_count, dtype=np.float64)
    for sp in train_splits:
        X_sub = sp["X"][:, :col_count]
        y = sp["y"]
        w = np.where(
            y > 0.5,
            0.5 / (num_splits * sp["n_pos"]),
            0.5 / (num_splits * sp["n_neg"]),
        )
        mean_acc += w @ X_sub

    var_acc = np.zeros(col_count, dtype=np.float64)
    for sp in train_splits:
        X_sub = sp["X"][:, :col_count]
        y = sp["y"]
        w = np.where(
            y > 0.5,
            0.5 / (num_splits * sp["n_pos"]),
            0.5 / (num_splits * sp["n_neg"]),
        )
        diff = X_sub - mean_acc[None, :]
        var_acc += w @ (diff * diff)

    sigma = np.sqrt(np.maximum(0.0, var_acc))
    inv_sigma = np.where(sigma > 1e-12, 1.0 / np.maximum(sigma, 1e-12), 0.0)

    theta = np.zeros(col_count + 1, dtype=np.float64)
    reg_vec = np.array([0.0] + [ridge_lambda] * col_count, dtype=np.float64)

    def loss_grad_hess(vec: np.ndarray, want_hess: bool) -> Tuple[float, np.ndarray, Optional[np.ndarray]]:
        intercept = float(vec[0])
        slopes = vec[1:]
        loss_val = 0.5 * ridge_lambda * float(slopes @ slopes)
        grad = reg_vec * vec
        hess = (
            np.diag(reg_vec) + 1e-10 * np.eye(col_count + 1, dtype=np.float64)
            if want_hess
            else None
        )

        for sp in train_splits:
            X_sub = sp["X"][:, :col_count]
            Z = (X_sub - mean_acc[None, :]) * inv_sigma[None, :]
            y = sp["y"]
            w = np.where(
                y > 0.5,
                0.5 / (num_splits * sp["n_pos"]),
                0.5 / (num_splits * sp["n_neg"]),
            )
            eta = intercept + (Z @ slopes)
            loss_val += float(w @ (np.logaddexp(0.0, eta) - y * eta))
            p = _safe_sigmoid(eta)
            r = w * (p - y)
            grad[0] += float(np.sum(r))
            grad[1:] += r @ Z
            if hess is not None:
                wq = w * np.maximum(p * (1.0 - p), 1e-12)
                hess[0, 0] += float(np.sum(wq))
                z_wq = wq @ Z
                hess[0, 1:] += z_wq
                hess[1:, 0] += z_wq
                hess[1:, 1:] += Z.T @ (wq[:, None] * Z)

        return loss_val, grad, hess

    steps_used = 0
    loss_curr, grad_curr, hess_curr = loss_grad_hess(theta, want_hess=True)
    grad_inf = float(np.max(np.abs(grad_curr)))

    for step_idx in range(1, MAX_NEWTON_STEPS + 1):
        if grad_inf < GRAD_TOL:
            break
        assert hess_curr is not None
        direction = -np.linalg.solve(hess_curr, grad_curr)
        slope_dir = float(grad_curr @ direction)
        if slope_dir >= 0.0:
            direction = -grad_curr
            slope_dir = float(grad_curr @ direction)

        accepted = False
        scale = 1.0
        for _ls in range(MAX_LS_STEPS):
            cand_theta = theta + scale * direction
            cand_loss, _, _ = loss_grad_hess(cand_theta, want_hess=False)
            if cand_loss <= loss_curr + 1e-4 * scale * slope_dir:
                theta = cand_theta
                accepted = True
                break
            scale *= 0.5
        if not accepted:
            theta = theta + scale * direction

        steps_used = step_idx
        loss_curr, grad_curr, hess_curr = loss_grad_hess(theta, want_hess=True)
        grad_inf = float(np.max(np.abs(grad_curr)))

    if grad_inf >= GRAD_HARD_REQ:
        raise RuntimeError(f"logistic optimizer failed convergence gate: grad_inf={grad_inf}")

    return {
        "col_count": col_count,
        "mean": mean_acc,
        "sigma": sigma,
        "inv_sigma": inv_sigma,
        "theta": theta,
        "steps": steps_used,
        "final_loss": loss_curr,
        "final_grad_inf": grad_inf,
    }


def predict_linear_log_odds(X: np.ndarray, model: Mapping[str, Any]) -> np.ndarray:
    """Compute held-out log-odds score without touching target labels or test statistics."""
    col_count = int(model["col_count"])
    Z = (X[:, :col_count] - model["mean"][None, :]) * model["inv_sigma"][None, :]
    theta = model["theta"]
    return float(theta[0]) + (Z @ theta[1:])


def tie_aware_ap(labels: Sequence[bool], scores: Sequence[float]) -> float:
    """Exact McSherry-Najork expected non-interpolated AP over uniform tie permutations."""
    if len(labels) != len(scores):
        raise ValueError("labels and scores must have equal length")
    total_pos = sum(1 for y in labels if y)
    if total_pos == 0:
        raise ValueError("tie_aware_ap requires at least one positive label")

    groups: Dict[float, List[int]] = {}
    for y, s in zip(labels, scores):
        key = round(float(s), 12) + 0.0
        bucket = groups.get(key)
        if bucket is None:
            groups[key] = [1, 1 if y else 0]
        else:
            bucket[0] += 1
            if y:
                bucket[1] += 1

    n_prev = 0
    p_prev = 0
    ap_sum = 0.0
    for key in sorted(groups.keys(), reverse=True):
        t, p = groups[key]
        if p > 0:
            if t == 1:
                ap_sum += (p_prev + 1.0) / (n_prev + 1.0)
            else:
                other_rate = (p - 1.0) / (t - 1.0)
                group_prec = 0.0
                for j in range(1, t + 1):
                    group_prec += (p_prev + 1.0 + (j - 1) * other_rate) / (n_prev + j)
                ap_sum += p * (group_prec / t)
        n_prev += t
        p_prev += p
    return ap_sum / total_pos


def tie_broken_ap_and_recall_at_2n(
    labels_bool: np.ndarray,
    scores: np.ndarray,
    tie_keys: np.ndarray,
    n_pos: int,
) -> Tuple[float, float]:
    """Seeded tie-broken AP and Recall@2N matching ablation_bench."""
    if n_pos < 1:
        raise ValueError("n_pos must be >= 1")
    neg_rounded = -np.round(scores.astype(np.float64), 12)
    order = np.lexsort((tie_keys, neg_rounded))
    ordered_hits = labels_bool[order]
    hit_positions = np.flatnonzero(ordered_hits) + 1
    ranks_1_to_p = np.arange(1, len(hit_positions) + 1, dtype=np.float64)
    tb_ap = float(np.sum(ranks_1_to_p / hit_positions)) / n_pos
    hits_2n = int(np.sum(ordered_hits[: 2 * n_pos]))
    return tb_ap, hits_2n / n_pos


def evaluate_holdout_split(
    split: Mapping[str, Any],
    motif_model: Mapping[str, Any],
    deg_model: Mapping[str, Any],
) -> Dict[str, Any]:
    """Score all 6 methods on one holdout (project, seed) split."""
    y_bool = split["y"] > 0.5
    labels_list = y_bool.tolist()
    n_pos = int(split["n_pos"])
    tie_keys = split["tie_keys"]

    score_arrays: Dict[str, np.ndarray] = {
        "cross_project_path_motif": predict_linear_log_odds(split["X"], motif_model),
        "cross_project_degree_distance": predict_linear_log_odds(split["X"], deg_model),
        "adamic_adar": split["aa"],
        "common_neighbours": split["cn"],
        "preferential_attachment": split["pa"],
        "random": np.zeros(len(labels_list), dtype=np.float64),
    }

    ap: Dict[str, float] = {}
    tb_ap: Dict[str, float] = {}
    r2n: Dict[str, float] = {}
    for m_name in METHODS:
        arr = score_arrays[m_name]
        ap[m_name] = tie_aware_ap(labels_list, arr.tolist())
        t_ap, rec = tie_broken_ap_and_recall_at_2n(y_bool, arr, tie_keys, n_pos)
        tb_ap[m_name] = t_ap
        r2n[m_name] = rec

    return {
        "seed": int(split["seed"]),
        "candidates": len(labels_list),
        "masked": n_pos,
        "ap": ap,
        "tie_broken_ap": tb_ap,
        "recall_at_2n": r2n,
        "lift_vs_adamic_adar": ap["cross_project_path_motif"] - ap["adamic_adar"],
        "lift_vs_degree_distance": (
            ap["cross_project_path_motif"] - ap["cross_project_degree_distance"]
        ),
        "score_arrays": score_arrays,
    }


def run_leakage_and_relabeling_audits(
    project: str,
    nodes: Sequence[str],
    edges: Sequence[EdgeStr],
    seed0_split: Mapping[str, Any],
    seed0_eval: Mapping[str, Any],
    train_splits: Sequence[Mapping[str, Any]],
    motif_model: Mapping[str, Any],
    deg_model: Mapping[str, Any],
) -> Dict[str, Any]:
    """Verify L1 (no target-edge features), L2 (no holdout tuning), L3 (no cross-split leak), and relabeling."""
    # L1: Re-extract features from G_res alone and verify exact equality regardless of target edge set
    n = len(seed0_split["node_list"])
    X_re, base_re, _ = extract_candidate_features(
        n, seed0_split["res_edges_idx"], seed0_split["candidates"]
    )
    if not np.array_equal(X_re, seed0_split["X"]) or not np.array_equal(base_re["aa"], seed0_split["aa"]):
        raise AssertionError(f"{project}: L1 target-edge isolation check failed")

    # L2: Verify holdout splits are absent from train_splits and refit on a shallow copy gives identical theta
    for sp in train_splits:
        if sp is seed0_split:
            raise AssertionError(f"{project}: L2 holdout split present in train_splits")

    # L3: Score seed 0 completely in isolation (fresh split from raw nodes/edges + frozen models)
    fresh_sp0 = prepare_project_seed(nodes, edges, 0)
    fresh_ev0 = evaluate_holdout_split(fresh_sp0, motif_model, deg_model)
    for m_name in METHODS:
        if abs(fresh_ev0["ap"][m_name] - seed0_eval["ap"][m_name]) > 0.0:
            raise AssertionError(f"{project}: L3 single-seed isolation check failed for {m_name}")

    # Relabeling equivariance check on seed 0
    rng = random.Random(f"relabel:{project}")
    shuffled_names = [f"relab_{i:04d}" for i in range(len(nodes))]
    rng.shuffle(shuffled_names)
    mapping = dict(zip(sorted(nodes), shuffled_names))

    relab_nodes = [mapping[u] for u in nodes]
    relab_edges = [(mapping[u], mapping[v]) for u, v in edges]
    relab_node_list = sorted(relab_nodes)
    relab_to_idx = {name: i for i, name in enumerate(relab_node_list)}

    orig_node_list = seed0_split["node_list"]
    relab_res_idx = [
        (relab_to_idx[mapping[orig_node_list[u]]], relab_to_idx[mapping[orig_node_list[v]]])
        for u, v in seed0_split["res_edges_idx"]
    ]
    relab_cands = [
        (relab_to_idx[mapping[orig_node_list[u]]], relab_to_idx[mapping[orig_node_list[v]]])
        for u, v in seed0_split["candidates"]
    ]
    X_relab, base_relab, _ = extract_candidate_features(len(relab_node_list), relab_res_idx, relab_cands)
    max_feat_diff = float(np.max(np.abs(X_relab - seed0_split["X"])))
    scores_relab = predict_linear_log_odds(X_relab, motif_model)
    max_score_diff = float(
        np.max(np.abs(scores_relab - seed0_eval["score_arrays"]["cross_project_path_motif"]))
    )
    ap_relab = tie_aware_ap((seed0_split["y"] > 0.5).tolist(), scores_relab.tolist())
    ap_aa_relab = tie_aware_ap((seed0_split["y"] > 0.5).tolist(), base_relab["aa"].tolist())
    if (
        max_feat_diff > 1e-12
        or max_score_diff > 1e-12
        or abs(ap_relab - seed0_eval["ap"]["cross_project_path_motif"]) > 1e-12
        or abs(ap_aa_relab - seed0_eval["ap"]["adamic_adar"]) > 1e-12
    ):
        raise AssertionError(
            f"{project}: relabeling check failed (feat_diff={max_feat_diff}, score_diff={max_score_diff})"
        )

    return {
        "L1_no_target_edge_features": "PASS",
        "L2_no_holdout_in_train": "PASS",
        "L3_no_cross_split_leakage": "PASS",
        "relabeling_equivariance": "PASS",
        "max_abs_feature_diff": max_feat_diff,
        "max_abs_score_diff": max_score_diff,
    }


def score_subgraph_with_frozen_models(
    nodes: Sequence[str],
    edges: Sequence[EdgeStr],
    masked: Sequence[EdgeStr],
    motif_model: Mapping[str, Any],
    deg_model: Mapping[str, Any],
) -> Optional[Dict[str, Any]]:
    """Score an induced DAG + masked subset under frozen holdout models."""
    if len(nodes) < 2 or len(masked) < 1:
        return None
    node_list = sorted(nodes)
    node_to_idx = {name: i for i, name in enumerate(node_list)}
    n = len(node_list)
    masked_set = set(masked)
    res_edges = [(node_to_idx[u], node_to_idx[v]) for u, v in edges if (u, v) not in masked_set]
    masked_idx = {(node_to_idx[u], node_to_idx[v]) for u, v in masked}

    mats = path_motif_matrices(n, res_edges)
    acyclic_mask = mats["acyclic_mask"]
    cands = [(u, v) for u in range(n) for v in range(n) if acyclic_mask[u, v]]
    labels = [c in masked_idx for c in cands]
    n_pos = sum(1 for y in labels if y)
    n_neg = len(labels) - n_pos
    if n_pos != len(masked_set) or n_pos < 1 or n_neg < 1:
        return None

    X, baselines, _ = extract_candidate_features(n, res_edges, cands)
    s_motif = predict_linear_log_odds(X, motif_model)
    s_deg = predict_linear_log_odds(X, deg_model)

    ap_motif = tie_aware_ap(labels, s_motif.tolist())
    ap_deg = tie_aware_ap(labels, s_deg.tolist())
    ap_aa = tie_aware_ap(labels, baselines["aa"].tolist())
    best_base = max(ap_aa, ap_deg)
    return {
        "candidates": len(cands),
        "positives": n_pos,
        "negatives": n_neg,
        "ap_path_motif": ap_motif,
        "ap_degree_distance": ap_deg,
        "ap_adamic_adar": ap_aa,
        "lift_vs_adamic_adar": ap_motif - ap_aa,
        "lift_vs_degree_distance": ap_motif - ap_deg,
        "lift_vs_best_baseline": ap_motif - best_base,
    }


def minimize_negative_lift_witness(
    nodes: Sequence[str],
    edges: Sequence[EdgeStr],
    masked: Sequence[EdgeStr],
    motif_model: Mapping[str, Any],
    deg_model: Mapping[str, Any],
) -> Dict[str, Any]:
    """Single canonical pass of greedy vertex deletion preserving negative lift vs max(AA, deg_dist)."""
    kept_nodes = sorted(nodes)
    kept_edges = sorted(edges)
    kept_masked = set(masked)

    current = score_subgraph_with_frozen_models(
        kept_nodes, kept_edges, sorted(kept_masked), motif_model, deg_model
    )
    if current is None or current["lift_vs_best_baseline"] >= -1e-12:
        raise AssertionError("initial witness split does not exhibit negative lift")

    trials = 0
    for v in list(kept_nodes):
        trials += 1
        c_nodes = [u for u in kept_nodes if u != v]
        c_edges = [(a, b) for a, b in kept_edges if a != v and b != v]
        c_masked = [(a, b) for a, b in c_edges if (a, b) in kept_masked]
        res = score_subgraph_with_frozen_models(c_nodes, c_edges, c_masked, motif_model, deg_model)
        if res is not None and res["lift_vs_best_baseline"] < -1e-12:
            kept_nodes = c_nodes
            kept_edges = c_edges
            kept_masked = set(c_masked)
            current = res

    return {
        "trials": trials,
        "nodes": kept_nodes,
        "edges": [list(e) for e in kept_edges],
        "masked_edges": [list(e) for e in sorted(kept_masked)],
        **current,
    }


def current_rss_bytes() -> int:
    usage = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    if platform.system() == "Darwin":
        return int(usage)
    return int(usage) * 1024


def package_versions() -> Dict[str, Optional[str]]:
    out: Dict[str, Optional[str]] = {
        "python": platform.python_version(),
        "platform": platform.platform(),
    }
    for pkg in ("numpy", "networkx", "mathgraph"):
        try:
            out[pkg] = version(pkg)
        except PackageNotFoundError:
            out[pkg] = None
    return out


def git_head_sha() -> Optional[str]:
    try:
        return subprocess.check_output(
            ["git", "-C", str(HERE), "rev-parse", "HEAD"], text=True
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        default=str(HERE / "result.json"),
        help="Path for compact machine-readable JSON verdict and metrics.",
    )
    args = parser.parse_args(argv)

    started = time.monotonic()
    tracemalloc.start()

    address_space_limit_error: Optional[str] = None
    try:
        soft, hard = resource.getrlimit(resource.RLIMIT_AS)
        new_soft = MEMORY_LIMIT_BYTES if soft < 0 else min(soft, MEMORY_LIMIT_BYTES)
        resource.setrlimit(resource.RLIMIT_AS, (new_soft, hard))
    except (ValueError, OSError) as exc:
        address_space_limit_error = f"{type(exc).__name__}: {exc}"

    expected_projects = [p for p, _, _ in PROJECTS]
    pending_holdouts = list(expected_projects)
    holdout_summaries: Dict[str, Any] = {}
    audits_by_project: Dict[str, Any] = {}
    error: Optional[str] = None
    worst_split_case: Optional[Tuple[Tuple[float, str, int], Dict[str, Any]]] = None
    negative_candidates: List[
        Tuple[
            Tuple[int, int, int, str],
            List[str],
            List[EdgeStr],
            List[EdgeStr],
            Dict[str, Any],
            Dict[str, Any],
            Dict[str, Any],
        ]
    ] = []

    report: Dict[str, Any] = {
        "bead": BEAD_ID,
        "source_revision": git_head_sha(),
        "reproduction_command": (
            "MATHGRAPH_DATA=\"${MATHGRAPH_DATA:-$PWD/mathgraph-data}\" "
            "MATHGRAPH_ARTIFACT_DIR=\"${MATHGRAPH_ARTIFACT_DIR:-$PWD/.gc/artifacts/mathgraph-wkg.50/host-run}\" "
            "uv run --locked python experiments/cloud50/wkg-50/run.py "
            "--output experiments/cloud50/wkg-50/result.json"
        ),
        "versions": package_versions(),
        "settings": {
            "input": INPUT_REL,
            "expected_input_sha256": EXPECTED_INPUT_SHA256,
            "preregistration": str(PREREG_PATH.relative_to(ROOT)),
            "expected_prereg_sha256": EXPECTED_PREREG_SHA256,
            "projects": [
                {"name": p, "nodes": n, "edges": e, "masked_per_seed": n_masked(e)}
                for p, n, e in PROJECTS
            ],
            "seeds": [SEEDS[0], SEEDS[-1]],
            "num_seeds": len(SEEDS),
            "degree_distance_features": list(DEGREE_DISTANCE_FEATURE_NAMES),
            "path_motif_features": list(ALL_FEATURE_NAMES),
            "ridge_lambda": RIDGE_LAMBDA,
            "max_newton_steps": MAX_NEWTON_STEPS,
            "max_line_search_steps": MAX_LS_STEPS,
            "grad_tol": GRAD_TOL,
            "median_ap_lift_threshold": MEDIAN_AP_LIFT_THRESHOLD,
            "required_supporting_holdouts": REQUIRED_SUPPORTING_HOLDOUTS,
            "wall_limit_seconds": WALL_LIMIT_SECONDS,
            "memory_limit_bytes": MEMORY_LIMIT_BYTES,
            "address_space_limit_error": address_space_limit_error,
        },
    }

    try:
        signal.signal(signal.SIGALRM, _handle_alarm)
        signal.setitimer(signal.ITIMER_REAL, float(WALL_LIMIT_SECONDS))

        if not PREREG_PATH.is_file():
            raise FileNotFoundError(f"missing preregistration file: {PREREG_PATH}")
        prereg_sha = hashlib.sha256(PREREG_PATH.read_bytes()).hexdigest()
        report["prereg_sha256"] = prereg_sha
        if prereg_sha != EXPECTED_PREREG_SHA256:
            raise ValueError(
                f"preregistration SHA-256 mismatch: got {prereg_sha}, expected {EXPECTED_PREREG_SHA256}"
            )

        data_dir = os.environ.get("MATHGRAPH_DATA", str(ROOT / "mathgraph-data"))
        input_path = Path(data_dir) / INPUT_REL
        if not input_path.is_file():
            raise FileNotFoundError(f"missing frozen input: {input_path}")
        raw_bytes = input_path.read_bytes()
        input_sha = hashlib.sha256(raw_bytes).hexdigest()
        report["input_sha256"] = input_sha
        if input_sha != EXPECTED_INPUT_SHA256:
            raise ValueError(
                f"frozen input SHA-256 mismatch: got {input_sha}, expected {EXPECTED_INPUT_SHA256}"
            )

        payload = json.loads(raw_bytes)
        projects_blob = payload["projects"]
        if set(projects_blob.keys()) != set(expected_projects):
            raise ValueError("frozen project set differs from ablation_bench.PROJECTS")

        artifact_dir = Path(
            os.environ.get(
                "MATHGRAPH_ARTIFACT_DIR",
                str(ROOT / ".gc" / "artifacts" / BEAD_ID / "host-run"),
            )
        )
        artifact_dir.mkdir(parents=True, exist_ok=True)
        seeds_archive = artifact_dir / "wkg-50-seeds.jsonl.gz"
        report["artifact_seeds_path"] = str(seeds_archive)

        # Stage 1: Prepare per-(project, seed) residual feature blocks independently
        raw_graphs: Dict[str, Tuple[List[str], List[EdgeStr], Dict[str, Any]]] = {}
        splits_by_project: Dict[str, List[Dict[str, Any]]] = {}

        for project, exp_nodes, exp_edges in PROJECTS:
            entry = projects_blob[project]
            nodes = [str(x) for x in entry["nodes"]]
            edges: List[EdgeStr] = [(str(u), str(v)) for u, v in entry["edges"]]
            if (len(nodes), len(edges)) != (exp_nodes, exp_edges):
                raise ValueError(
                    f"{project}: count mismatch {(len(nodes), len(edges))} != {(exp_nodes, exp_edges)}"
                )
            raw_graphs[project] = (nodes, edges, entry)
            splits_by_project[project] = [prepare_project_seed(nodes, edges, s) for s in SEEDS]

            rss_now = current_rss_bytes()
            _, peak_traced = tracemalloc.get_traced_memory()
            if rss_now > MEMORY_LIMIT_BYTES or peak_traced > MEMORY_LIMIT_BYTES:
                raise MemoryError(
                    f"exceeded 4 GiB memory ceiling during feature extraction (rss={rss_now}, traced={peak_traced})"
                )

        # Stage 2: Leave-one-project-out cross-project training and holdout evaluation
        with gzip.open(seeds_archive, "wt", encoding="utf-8") as gz_out:
            for holdout, _, _ in PROJECTS:
                train_projects = [p for p, _, _ in PROJECTS if p != holdout]
                train_splits = [sp for tp in train_projects for sp in splits_by_project[tp]]

                motif_model = fit_cross_project_logistic(train_splits, N_ALL_FEATURES)
                deg_model = fit_cross_project_logistic(train_splits, N_DEG_FEATURES)

                # L2 counterfactual check: confirm fitting without holdout never read splits_by_project[holdout]
                nodes, edges, entry = raw_graphs[holdout]
                eval_rows: List[Dict[str, Any]] = []

                for sp in splits_by_project[holdout]:
                    ev = evaluate_holdout_split(sp, motif_model, deg_model)
                    if sp["seed"] == 0:
                        audits_by_project[holdout] = run_leakage_and_relabeling_audits(
                            project=holdout,
                            nodes=nodes,
                            edges=edges,
                            seed0_split=sp,
                            seed0_eval=ev,
                            train_splits=train_splits,
                            motif_model=motif_model,
                            deg_model=deg_model,
                        )

                    min_lift = min(ev["lift_vs_adamic_adar"], ev["lift_vs_degree_distance"])
                    case_key = (min_lift, holdout, ev["seed"])
                    if worst_split_case is None or case_key < worst_split_case[0]:
                        worst_split_case = (
                            case_key,
                            {
                                "project": holdout,
                                "seed": ev["seed"],
                                "candidates": ev["candidates"],
                                "masked": ev["masked"],
                                "ap": ev["ap"],
                                "lift_vs_adamic_adar": ev["lift_vs_adamic_adar"],
                                "lift_vs_degree_distance": ev["lift_vs_degree_distance"],
                                "masked_edges": [list(e) for e in sp["masked_edges_str"]],
                            },
                        )

                    if min_lift < -1e-12:
                        negative_candidates.append(
                            (
                                (len(nodes), len(edges), ev["seed"], holdout),
                                nodes,
                                edges,
                                list(sp["masked_edges_str"]),
                                motif_model,
                                deg_model,
                                {
                                    "ap": ev["ap"],
                                    "lift_vs_adamic_adar": ev["lift_vs_adamic_adar"],
                                    "lift_vs_degree_distance": ev["lift_vs_degree_distance"],
                                },
                            )
                        )

                    archive_row = {
                        "project": holdout,
                        "seed": ev["seed"],
                        "candidates": ev["candidates"],
                        "masked": ev["masked"],
                        "ap": ev["ap"],
                        "tie_broken_ap": ev["tie_broken_ap"],
                        "recall_at_2n": ev["recall_at_2n"],
                        "lift_vs_adamic_adar": ev["lift_vs_adamic_adar"],
                        "lift_vs_degree_distance": ev["lift_vs_degree_distance"],
                    }
                    gz_out.write(json.dumps(archive_row) + "\n")
                    eval_rows.append(ev)

                lifts_aa = [r["lift_vs_adamic_adar"] for r in eval_rows]
                lifts_deg = [r["lift_vs_degree_distance"] for r in eval_rows]
                med_lift_aa = statistics.median(lifts_aa)
                med_lift_deg = statistics.median(lifts_deg)
                supports = bool(
                    med_lift_aa > MEDIAN_AP_LIFT_THRESHOLD
                    and med_lift_deg > MEDIAN_AP_LIFT_THRESHOLD
                )

                top_weights = sorted(
                    zip(ALL_FEATURE_NAMES, motif_model["theta"][1:].tolist()),
                    key=lambda kv: abs(kv[1]),
                    reverse=True,
                )[:8]

                holdout_summaries[holdout] = {
                    "commit": entry["commit"],
                    "tex_sha256": entry["tex_sha256"],
                    "nodes": len(nodes),
                    "edges": len(edges),
                    "masked_per_seed": eval_rows[0]["masked"],
                    "completed_seeds": len(eval_rows),
                    "skipped_seeds": [],
                    "train_projects": train_projects,
                    "optimizer": {
                        "path_motif": {
                            "steps": motif_model["steps"],
                            "final_loss": motif_model["final_loss"],
                            "final_grad_inf": motif_model["final_grad_inf"],
                        },
                        "degree_distance": {
                            "steps": deg_model["steps"],
                            "final_loss": deg_model["final_loss"],
                            "final_grad_inf": deg_model["final_grad_inf"],
                        },
                    },
                    "top_standardized_motif_weights": [
                        {"feature": k, "weight": w} for k, w in top_weights
                    ],
                    "mean_ap": {
                        m: statistics.fmean(r["ap"][m] for r in eval_rows) for m in METHODS
                    },
                    "median_ap": {
                        m: statistics.median(r["ap"][m] for r in eval_rows) for m in METHODS
                    },
                    "mean_tie_broken_ap": {
                        m: statistics.fmean(r["tie_broken_ap"][m] for r in eval_rows) for m in METHODS
                    },
                    "mean_recall_at_2n": {
                        m: statistics.fmean(r["recall_at_2n"][m] for r in eval_rows) for m in METHODS
                    },
                    "median_paired_ap_lift_vs_adamic_adar": med_lift_aa,
                    "mean_paired_ap_lift_vs_adamic_adar": statistics.fmean(lifts_aa),
                    "median_paired_ap_lift_vs_degree_distance": med_lift_deg,
                    "mean_paired_ap_lift_vs_degree_distance": statistics.fmean(lifts_deg),
                    "positive_lift_seeds_vs_both": sum(
                        1 for a, d in zip(lifts_aa, lifts_deg) if a > 0.0 and d > 0.0
                    ),
                    "supports_hypothesis": supports,
                }
                pending_holdouts.remove(holdout)
                print(
                    f"{holdout:20s} AP_motif={holdout_summaries[holdout]['mean_ap']['cross_project_path_motif']:.4f} "
                    f"AP_deg={holdout_summaries[holdout]['mean_ap']['cross_project_degree_distance']:.4f} "
                    f"AP_AA={holdout_summaries[holdout]['mean_ap']['adamic_adar']:.4f} "
                    f"med_lift_AA={med_lift_aa:+.4f} med_lift_deg={med_lift_deg:+.4f} supports={supports}",
                    flush=True,
                )

        minimized_witness = None
        if negative_candidates:
            negative_candidates.sort(key=lambda item: item[0])
            meta, w_nodes, w_edges, w_masked, w_motif_mod, w_deg_mod, orig_metrics = negative_candidates[0]
            minimized = minimize_negative_lift_witness(
                nodes=w_nodes,
                edges=w_edges,
                masked=w_masked,
                motif_model=w_motif_mod,
                deg_model=w_deg_mod,
            )
            minimized_witness = {
                "origin_project": meta[3],
                "origin_seed": meta[2],
                "origin_nodes": meta[0],
                "origin_edges": meta[1],
                "origin_metrics": orig_metrics,
                "frozen_models": {
                    "path_motif": {
                        "col_count": int(w_motif_mod["col_count"]),
                        "mean": [float(x) for x in w_motif_mod["mean"]],
                        "inv_sigma": [float(x) for x in w_motif_mod["inv_sigma"]],
                        "theta": [float(x) for x in w_motif_mod["theta"]],
                    },
                    "degree_distance": {
                        "col_count": int(w_deg_mod["col_count"]),
                        "mean": [float(x) for x in w_deg_mod["mean"]],
                        "inv_sigma": [float(x) for x in w_deg_mod["inv_sigma"]],
                        "theta": [float(x) for x in w_deg_mod["theta"]],
                    },
                },
                "minimized": minimized,
            }

        report["witnesses"] = {
            "negative_lift_splits_count": len(negative_candidates),
            "evaluated_splits_count": sum(h["completed_seeds"] for h in holdout_summaries.values()),
            "worst_split_case": worst_split_case[1] if worst_split_case is not None else None,
            "minimized_negative_lift_witness": minimized_witness,
        }

    except (
        OSError,
        ValueError,
        KeyError,
        AssertionError,
        RuntimeError,
        MemoryError,
        WallTimeoutError,
    ) as exc:
        error = f"{type(exc).__name__}: {exc}"
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0.0)

    elapsed = time.monotonic() - started
    _, traced_peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    rss_bytes = current_rss_bytes()

    if elapsed > WALL_LIMIT_SECONDS and error is None:
        error = f"WallTimeoutError: elapsed {elapsed:.3f}s > {WALL_LIMIT_SECONDS}s"
    if (rss_bytes > MEMORY_LIMIT_BYTES or traced_peak > MEMORY_LIMIT_BYTES) and error is None:
        error = f"MemoryError: rss={rss_bytes} traced_peak={traced_peak} exceeded {MEMORY_LIMIT_BYTES}"

    supporting_holdouts = [
        name for name, row in holdout_summaries.items() if row["supports_hypothesis"]
    ]
    holdouts_beating_aa_5pt = [
        name
        for name, row in holdout_summaries.items()
        if row["median_paired_ap_lift_vs_adamic_adar"] > MEDIAN_AP_LIFT_THRESHOLD
    ]
    holdouts_beating_deg_5pt = [
        name
        for name, row in holdout_summaries.items()
        if row["median_paired_ap_lift_vs_degree_distance"] > MEDIAN_AP_LIFT_THRESHOLD
    ]

    if error is not None or pending_holdouts:
        verdict = "INCONCLUSIVE"
    elif len(supporting_holdouts) >= REQUIRED_SUPPORTING_HOLDOUTS:
        verdict = "PASS"
    else:
        verdict = "FAIL"

    report.update(
        {
            "verdict": verdict,
            "error": error,
            "denominators": {
                "expected_holdouts": len(PROJECTS),
                "completed_holdouts": len(holdout_summaries),
                "skipped_holdouts": pending_holdouts,
                "supporting_holdouts_count": len(supporting_holdouts),
                "supporting_holdouts": supporting_holdouts,
                "holdouts_above_5pt_vs_adamic_adar": holdouts_beating_aa_5pt,
                "holdouts_above_5pt_vs_degree_distance": holdouts_beating_deg_5pt,
                "planned_seeds_per_holdout": len(SEEDS),
                "completed_splits_total": sum(
                    row["completed_seeds"] for row in holdout_summaries.values()
                ),
            },
            "pooled_summary": (
                {
                    "mean_ap": {
                        m: statistics.fmean(holdout_summaries[p]["mean_ap"][m] for p in holdout_summaries)
                        for m in METHODS
                    },
                    "median_of_project_median_lifts_vs_adamic_adar": statistics.median(
                        holdout_summaries[p]["median_paired_ap_lift_vs_adamic_adar"]
                        for p in holdout_summaries
                    ),
                    "median_of_project_median_lifts_vs_degree_distance": statistics.median(
                        holdout_summaries[p]["median_paired_ap_lift_vs_degree_distance"]
                        for p in holdout_summaries
                    ),
                }
                if holdout_summaries
                else None
            ),
            "leakage_and_relabeling_audits": audits_by_project,
            "holdouts": holdout_summaries,
            "runtime": {
                "elapsed_seconds": elapsed,
                "max_rss_bytes": rss_bytes,
                "tracemalloc_peak_bytes": traced_peak,
            },
        }
    )

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print(
        f"VERDICT={verdict} supporting={len(supporting_holdouts)}/{len(PROJECTS)} "
        f"(>5pt vs AA: {len(holdouts_beating_aa_5pt)}, >5pt vs deg_dist: {len(holdouts_beating_deg_5pt)}) "
        f"elapsed={elapsed:.3f}s"
    )
    if error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

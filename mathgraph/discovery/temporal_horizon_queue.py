"""Preregistered horizon review queue on full candidate sets: juw.15."""
import argparse
from collections import defaultdict
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import subprocess
from tempfile import TemporaryDirectory
import time

import numpy as np

from ..replay import Encoder, Repo
from .temporal_audit import parse_mentions
from .temporal_cohort import histories
from .temporal_horizon import (
    CACHE, DAY, DIGESTS, HORIZON, check_deadline, evaluation_projects,
    horizon_lag, replay_index,
)
from .temporal_queue import (
    CUTOFFS, digest, embeddings, jsonl, mention_flags, queue_metrics, require,
)
from .temporal_score import LAMBDA, RATIO, ROOT, S, SEED, T, Origin, cluster_ci, fit

PREREG = "sandbox-handoffs/mathgraph-juw.15-prereg.md"
PREREG_SHA256 = "b5218179792891bee65ceb229d1ce5e63b485a9722f9be683c3176efd4a711fb"
HORIZON_ROWS = "results/mathgraph-juw.14-rows.jsonl"
HORIZON_ROWS_SHA256 = "625315957539dced98e2f1df11237b623bd1a4a2241da8394c06b884d498633a"
BUDGET = 3600
ARMS = ("M0", "MT")
MODELS = {"M0": S, "MT": S + T}
FEATURES = MODELS["MT"]


def pair_features_text(origin, nodes, vectors, i, j):
    """Vectorized S + text_cos features over candidate index pairs (i, j)."""
    n_nodes = len(nodes)
    index = {node: k for k, node in enumerate(nodes)}
    adjacency = np.zeros((n_nodes, n_nodes), dtype=np.int32)
    for a, b in origin.graph.edges:
        adjacency[index[a], index[b]] = 1
    undirected = np.maximum(adjacency, adjacency.T)
    outgoing, incoming = adjacency, adjacency.T
    degree = np.array([origin.graph.degree(n) for n in nodes], dtype=float)
    degree_u = np.array([origin.undirected.degree(n) for n in nodes], dtype=float)
    weights = np.zeros(n_nodes, dtype=float)
    weights[degree_u > 1] = 1.0 / np.log(degree_u[degree_u > 1])

    dist_mat = np.full((n_nodes, n_nodes), 4, dtype=np.int32)
    for src, dists in origin.dist.items():
        si = index[src]
        for dst, d in dists.items():
            dist_mat[si, index[dst]] = min(d, 4)

    anc_mat = np.zeros((n_nodes, n_nodes), dtype=bool)
    for node, ancs in origin.anc.items():
        ni = index[node]
        for anc in ancs:
            anc_mat[index[anc], ni] = True

    paths = outgoing @ incoming.T
    distances = dist_mat[i, j]
    comparable = anc_mat[i, j] | anc_mat[j, i]
    common = (undirected @ undirected.T)[i, j]
    adamic_adar = ((undirected * weights) @ undirected.T)[i, j]
    shared_parents = (incoming @ incoming.T)[i, j]
    shared_children = (outgoing @ outgoing.T)[i, j]

    text = np.array([vectors[n] for n in nodes])
    cosine = np.empty(len(i), dtype=float)
    for start in range(0, len(i), 4096):
        batch = slice(start, start + 4096)
        cosine[batch] = np.einsum("ij,ij->i", text[i[batch]], text[j[batch]])

    return np.column_stack((
        np.log1p(np.minimum(degree[i], degree[j])),
        np.log1p(np.maximum(degree[i], degree[j])),
        distances == 2,
        distances == 3,
        distances == 4,
        comparable,
        np.log1p(common),
        adamic_adar,
        np.log1p(paths[i, j] + paths[j, i]),
        np.log1p(shared_parents),
        np.log1p(shared_children),
        cosine,
    ))


def train_folds(rows, eval_projects):
    """Fit LOPO M0 and MT on frozen juw.14 rows for each evaluation project."""
    labels = np.array([r["label"] for r in rows], float)
    projects = np.array([r["project"] for r in rows])
    models = {}
    for arm in ARMS:
        columns = [FEATURES.index(f) for f in MODELS[arm]]
        X = np.array([[r[f] for f in MODELS[arm]] for r in rows], float)
        for project in eval_projects:
            train = projects != project
            mu, sd = X[train].mean(0), X[train].std(0)
            sd[sd == 0] = 1.0
            models[project, arm] = columns, mu, sd, fit((X[train] - mu) / sd, labels[train])
    return models


def compare_features(expected_vals, observed_vals, feature_names, commit, parent, pair_val, audit, check):
    for name, expected, value in zip(feature_names, expected_vals, observed_vals):
        atol, rtol = (2e-6, 0.0) if name == "text_cos" else (1e-12, 1e-12)
        if math.isclose(expected, value, abs_tol=atol, rel_tol=rtol):
            continue
        audit["failure_counts"][check] += 1
        if len(audit["examples"]) < 24:
            audit["examples"].append({
                "check": check, "commit": commit, "parent": parent,
                "pair": list(pair_val), "feature": name, "reference": expected, "recomputed": value,
            })


def aggregate_project(records):
    counts = [r["candidates"] for r in records]
    summary = {
        "origins": len(records),
        "positives": sum(r["positives"] for r in records),
        "median_candidates": float(np.median(counts)),
        "max_candidates": int(max(counts)),
        "random_k_over_candidates": {f"@{k}": float(np.mean([k / n for n in counts])) for k in CUTOFFS},
        "random_recall": {f"@{k}": float(np.mean([min(k, n) / n for n in counts])) for k in CUTOFFS},
    }
    for arm in ARMS:
        metrics = [r[arm] for r in records]
        summary[arm] = {
            m: float(np.mean([r[m] for r in metrics]))
            for m in metrics[0] if m != "reviews_per_true_edge@50"
        }
        hits = sum(r["expected_hits@50"] for r in metrics)
        summary[arm]["reviews_per_true_edge@50"] = sum(min(50, n) for n in counts) / hits if hits else None
    return summary


def summarize(commits, projects):
    by_project = {p: aggregate_project(commits[p]) for p in projects}
    deltas = {p: by_project[p]["MT"]["recall@50"] - by_project[p]["M0"]["recall@50"] for p in projects}
    all_records = [r for p in projects for r in commits[p]]
    return {
        "by_project": by_project,
        "pooled": aggregate_project(all_records),
        "delta_recall@50_by_project": deltas,
        "delta_recall@50": float(np.mean(list(deltas.values()))),
        "project_cluster_ci95": cluster_ci(deltas.values(), 10000),
    }


def summarize_lag(lag_commits, projects):
    by_project = {}
    for p in projects:
        if lag_commits[p]:
            by_project[p] = aggregate_project(lag_commits[p])
    deltas = {p: by_project[p]["MT"]["recall@50"] - by_project[p]["M0"]["recall@50"] for p in by_project}
    all_records = [r for p in projects for r in lag_commits[p]]
    return {
        "by_project": by_project,
        "pooled": aggregate_project(all_records) if all_records else None,
        "delta_recall@50_by_project": deltas,
        "delta_recall@50": float(np.mean(list(deltas.values()))) if deltas else None,
    }


def study(data, result, deadline):
    pins = {
        PREREG: PREREG_SHA256,
        **DIGESTS,
        HORIZON_ROWS: HORIZON_ROWS_SHA256,
    }
    for name, expected in pins.items():
        path = (ROOT if name.startswith(("results/", "sandbox-handoffs/")) else data) / name
        result["sha256"][name] = digest(path)
        require(result["sha256"][name] == expected, f"digest mismatch: {name}")

    juw14_rows = jsonl("mathgraph-juw.14-rows.jsonl")
    eval_projects = evaluation_projects(juw14_rows)
    require(len(eval_projects) == 7, f"expected 7 evaluation projects, got {len(eval_projects)}: {eval_projects}")
    result["evaluation_projects"] = eval_projects
    result["training_rows_total"] = len(juw14_rows)
    result["training_positives_total"] = sum(r["label"] for r in juw14_rows)

    models = train_folds(juw14_rows, eval_projects)

    frozen_events = defaultdict(lambda: defaultdict(list))
    for event in jsonl("juw6-events.jsonl"):
        frozen_events[event["project"]][event["commit"]].append(event)

    rows_at = defaultdict(list)
    for row in juw14_rows:
        if row["project"] in eval_projects:
            rows_at[row["project"], row["commit"]].append(row)

    encoder = Encoder(cache=str(data / CACHE))
    inputs = {name: (path, tip) for name, path, tip in histories(data)}
    commits = {p: [] for p in eval_projects}
    lag_commits = {"0_30d": {p: [] for p in eval_projects}, "30_180d": {p: [] for p in eval_projects}}
    audit = result["frozen_audit"]

    with TemporaryDirectory() as temporary:
        for project in eval_projects:
            check_deadline(deadline)
            path, tip = inputs[project]
            repo = Repo(str(path))
            first, origins, positions, times, _ = replay_index(
                path, tip, repo, frozen_events[project], deadline, text=True
            )
            result["history_tips"][project] = tip
            assigned = set()

            from .temporal_score import replay as score_replay
            for commit, parent, graph, blocks, seen, _ in score_replay(path, tip, deadline):
                if commit not in origins:
                    continue
                index = positions[commit]
                if times[index] + HORIZON > times[-1]:
                    continue

                nodes = sorted(graph)
                node_idx = {n: k for k, n in enumerate(nodes)}
                origin = Origin(graph)
                labeled, stmt, proof = parse_mentions(repo, parent, Path(temporary))
                require(labeled == set(graph), f"mention parser labels differ: {project}/{commit}")
                vectors = embeddings(encoder, blocks, nodes)

                frozen_here = rows_at.pop((project, commit), [])
                for row in frozen_here:
                    require(row["parent"] == parent, f"frozen row origin mismatch: {project}/{commit}")
                    a, b = pair_val = tuple(row["pair"])
                    audit["rows_checked"]["frozen_juw14"] += 1
                    struct = origin.features(a, b)
                    observed = {**struct, "text_cos": float(vectors[a] @ vectors[b])}
                    compare_features(
                        [row[f] for f in FEATURES], [observed[f] for f in FEATURES],
                        FEATURES, commit, parent, pair_val, audit, "frozen_juw14",
                    )

                if len(nodes) < 2:
                    continue

                # Build candidate mask in numpy over upper-triangle pairs
                n_nodes = len(nodes)
                ii, jj = np.triu_indices(n_nodes, k=1)
                excluded = np.zeros((n_nodes, n_nodes), dtype=bool)
                for a, b in origin.undirected.edges:
                    ia, ib = node_idx[a], node_idx[b]
                    excluded[ia, ib] = excluded[ib, ia] = True
                for a, b in seen:
                    if a in node_idx and b in node_idx:
                        ia, ib = node_idx[a], node_idx[b]
                        excluded[ia, ib] = excluded[ib, ia] = True
                for a, b in assigned:
                    if a in node_idx and b in node_idx:
                        ia, ib = node_idx[a], node_idx[b]
                        excluded[ia, ib] = excluded[ib, ia] = True
                for a in nodes:
                    ia = node_idx[a]
                    for b in stmt[a] | proof[a]:
                        if b in node_idx:
                            ib = node_idx[b]
                            excluded[ia, ib] = excluded[ib, ia] = True

                pos_mask = np.zeros((n_nodes, n_nodes), dtype=bool)
                pos_lag = {}
                for (a, b), first_idx in first.items():
                    if a not in node_idx or b not in node_idx:
                        continue
                    ia, ib = node_idx[a], node_idx[b]
                    if first_idx <= index:
                        excluded[ia, ib] = excluded[ib, ia] = True
                    elif not excluded[ia, ib]:
                        lag, _ = horizon_lag(index, first_idx, times)
                        if lag is not None:
                            pos_mask[ia, ib] = True
                            pos_lag[ia, ib] = lag

                keep = ~excluded[ii, jj]
                ci, cj = ii[keep], jj[keep]
                labels = pos_mask[ci, cj].astype(int)
                n_pos = int(labels.sum())
                if n_pos == 0:
                    continue

                for ia, ib in zip(*np.where(pos_mask)):
                    assigned.add((nodes[ia], nodes[ib]))

                features = pair_features_text(origin, nodes, vectors, ci, cj)
                cand_lookup = {(nodes[int(a)], nodes[int(b)]): k for k, (a, b) in enumerate(zip(ci, cj))}
                for row in frozen_here:
                    pair_val = tuple(row["pair"])
                    if pair_val in cand_lookup:
                        audit["rows_checked"]["vectorized"] += 1
                        compare_features(
                            [row[f] for f in FEATURES], features[cand_lookup[pair_val]],
                            FEATURES, commit, parent, pair_val, audit, "vectorized",
                        )

                record = {
                    "commit": commit, "parent": parent,
                    "statements": n_nodes, "positives": n_pos, "candidates": len(labels),
                    "random_k_over_candidates": {f"@{k}": k / len(labels) for k in CUTOFFS},
                    "random_recall": {f"@{k}": min(k, len(labels)) / len(labels) for k in CUTOFFS},
                }
                arm_scores = {}
                for arm in ARMS:
                    columns, mu, sd, w = models[project, arm]
                    X = (features[:, columns] - mu) / sd
                    scores = np.column_stack((np.ones(len(X)), X)) @ w
                    require(np.isfinite(scores).all(), f"nonfinite scores: {project}/{commit}, {arm}")
                    arm_scores[arm] = scores
                    record[arm] = queue_metrics(scores, labels)
                commits[project].append(record)

                lags = np.array([pos_lag.get((int(a), int(b)), -1) for a, b in zip(ci, cj)])
                for lag_name, pred in (("0_30d", lambda v: 0 <= v <= 30 * DAY),
                                       ("30_180d", lambda v: v > 30 * DAY)):
                    is_this_pos = np.array([pred(v) for v in lags])
                    keep_lag = (labels == 0) | is_this_pos
                    lag_labels = is_this_pos[keep_lag].astype(int)
                    if lag_labels.sum() > 0:
                        lag_rec = {"positives": int(lag_labels.sum()), "candidates": int(keep_lag.sum())}
                        for arm in ARMS:
                            lag_rec[arm] = queue_metrics(arm_scores[arm][keep_lag], lag_labels)
                        lag_commits[lag_name][project].append(lag_rec)

            print(project, len(commits[project]), sum(r["positives"] for r in commits[project]), flush=True)

    require(not rows_at, f"unreplayed frozen juw.14 rows: {len(rows_at)} origins remaining")
    require(not audit["failure_counts"], f"frozen or vectorized feature audit failed: {dict(audit['failure_counts'])}")
    result["metrics_passed_audit"] = True
    result.update(summarize(commits, eval_projects))
    result["commits"] = commits
    result["lag"] = {k: summarize_lag(v, eval_projects) for k, v in lag_commits.items()}

    pos_by_proj = {p: result["by_project"][p]["positives"] for p in eval_projects}
    result["positives_by_project"] = pos_by_proj
    result["total_positives_scored"] = sum(pos_by_proj.values())
    result["projects_ge_10_positives"] = sum(v >= 10 for v in pos_by_proj.values())
    if result["total_positives_scored"] < 150 or result["projects_ge_10_positives"] < 5:
        return "INCONCLUSIVE"
    check_deadline(deadline)
    return ("SURVIVE" if result["delta_recall@50"] >= 0.05
            and result["project_cluster_ci95"][0] > 0 else "KILL")


def timeout(_signum, _frame):
    raise TimeoutError("registered scoring budget exhausted")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path(os.environ.get("MATHGRAPH_DATA", ROOT / "mathgraph-data")))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    revision = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
    start = time.monotonic()
    result = {
        "source_revision": revision, "prereg": PREREG, "sha256": {}, "history_tips": {},
        "parameters": {"seed": SEED, "matched_training_ratio": RATIO, "lambda": LAMBDA,
                       "horizon_days": 180, "bootstrap_draws": 10000, "cutoffs": CUTOFFS,
                       "wall_budget_seconds": BUDGET},
        "frozen_audit": {"rows_checked": defaultdict(int), "failure_counts": defaultdict(int), "examples": []},
    }
    signal.signal(signal.SIGALRM, timeout)
    signal.alarm(BUDGET)
    try:
        result["verdict"] = study(args.data.resolve(), result, start + BUDGET)
    except (OSError, subprocess.CalledProcessError, ValueError, KeyError, AssertionError,
            MemoryError, TimeoutError, np.linalg.LinAlgError) as exc:
        result.update(verdict="INCONCLUSIVE", error=f"{type(exc).__name__}: {exc}")
    finally:
        signal.alarm(0)
    result["elapsed_seconds"] = time.monotonic() - start
    result["peak_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(result["verdict"], result.get("error", ""), flush=True)


if __name__ == "__main__":
    main()

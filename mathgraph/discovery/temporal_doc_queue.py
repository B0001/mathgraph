"""Preregistered document-locality horizon review queue on full candidate sets: juw.21."""
import argparse
from collections import defaultdict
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
from .temporal_horizon_queue import (
    HORIZON_ROWS, HORIZON_ROWS_SHA256, compare_features, pair_features_text,
)
from .temporal_queue import CUTOFFS, digest, embeddings, jsonl, queue_metrics, require
from .temporal_score import LAMBDA, RATIO, ROOT, S, SEED, T, Origin, cluster_ci, fit, replay

PREREG = "sandbox-handoffs/mathgraph-juw.21-prereg.md"
PREREG_SHA256 = "f94177559e6e5bd22b6e677ffdbc3fbf239ee474852bfc7fa73a81cf1409f701"
BUDGET = 3600
D = ["same_file", "same_section", "log_doc_gap", "norm_doc_gap"]
ARMS = ("MT", "MD", "MTD")
MODELS = {"MT": S + T, "MD": S + D, "MTD": S + T + D}
FEATURES = S + T + D


def origin_doc_arrays(nodes, statements):
    """Per-node arrays (file_id, section_id, doc_pos, denom) matching snapshot doc order."""
    require(set(statements) == set(nodes), "statement labels differ from graph nodes")
    pos_map = {label: idx for idx, label in enumerate(statements)}
    files = {blk.file: idx for idx, blk in enumerate(statements.values())}
    # Map non-empty sections consistently
    sec_vocab = {}
    sec_ids = np.full(len(nodes), -1, dtype=np.int32)
    file_ids = np.empty(len(nodes), dtype=np.int32)
    doc_pos = np.empty(len(nodes), dtype=np.int32)
    for k, label in enumerate(nodes):
        blk = statements[label]
        file_ids[k] = files[blk.file]
        if blk.section:
            sec_ids[k] = sec_vocab.setdefault(blk.section, len(sec_vocab))
        doc_pos[k] = pos_map[label]
    denom = float(max(1, len(statements) - 1))
    return file_ids, sec_ids, doc_pos, denom, pos_map


def doc_pair_features(file_ids, sec_ids, doc_pos, denom, ci, cj):
    """Vectorized [same_file, same_section, log_doc_gap, norm_doc_gap] over (ci, cj)."""
    same_file = (file_ids[ci] == file_ids[cj]).astype(float)
    same_section = ((sec_ids[ci] >= 0) & (sec_ids[ci] == sec_ids[cj])).astype(float)
    gap = np.abs(doc_pos[ci] - doc_pos[cj]).astype(float)
    return np.column_stack((same_file, same_section, np.log1p(gap), gap / denom))


def scalar_doc_features(statements, pos_map, pair_val):
    a, b = pair_val
    ba, bb = statements[a], statements[b]
    gap = abs(pos_map[a] - pos_map[b])
    denom = max(1, len(statements) - 1)
    return {
        "same_file": float(ba.file == bb.file),
        "same_section": float(bool(ba.section) and ba.section == bb.section),
        "log_doc_gap": math.log1p(gap),
        "norm_doc_gap": gap / denom,
    }


def populate_juw14_doc_features(juw14_rows, data, encoder, eval_projects, deadline, audit):
    """Replay juw.14 row origins once to attach D features and audit frozen S + text_cos + D."""
    by_proj_commit = defaultdict(list)
    for row in juw14_rows:
        by_proj_commit[row["project"], row["commit"]].append(row)

    projects_needed = sorted({row["project"] for row in juw14_rows})
    inputs = {name: (path, tip) for name, path, tip in histories(data)}
    eval_set = set(eval_projects)
    replayed = set()

    for project in projects_needed:
        check_deadline(deadline)
        path, tip = inputs[project]
        repo = Repo(str(path))
        targets = {c for p, c in by_proj_commit if p == project}
        for commit, parent, graph, statements, _, _ in replay(path, tip, deadline):
            if commit not in targets:
                continue
            replayed.add((project, commit))
            nodes = sorted(graph)
            node_idx = {n: k for k, n in enumerate(nodes)}
            file_ids, sec_ids, doc_pos, denom, pos_map = origin_doc_arrays(nodes, statements)
            origin = Origin(graph) if project in eval_set else None
            vectors = embeddings(encoder, statements, nodes) if project in eval_set else None

            rows_here = by_proj_commit[project, commit]
            ci = np.array([node_idx[r["pair"][0]] for r in rows_here], dtype=np.int32)
            cj = np.array([node_idx[r["pair"][1]] for r in rows_here], dtype=np.int32)
            d_mat = doc_pair_features(file_ids, sec_ids, doc_pos, denom, ci, cj)

            for row, d_vals in zip(rows_here, d_mat):
                require(row["parent"] == parent, f"juw14 origin mismatch: {project}/{commit}")
                for fname, val in zip(D, d_vals):
                    row[fname] = float(val)
                if project in eval_set:
                    a, b = pair_val = tuple(row["pair"])
                    audit["rows_checked"]["frozen_juw14"] += 1
                    struct = origin.features(a, b)
                    observed = {
                        **struct,
                        "text_cos": float(vectors[a] @ vectors[b]),
                        **scalar_doc_features(statements, pos_map, pair_val),
                    }
                    compare_features(
                        [row[f] for f in FEATURES], [observed[f] for f in FEATURES],
                        FEATURES, commit, parent, pair_val, audit, "frozen_juw14",
                    )
    require(replayed == set(by_proj_commit), f"unreplayed juw14 commits: {len(set(by_proj_commit) - replayed)}")


def train_folds(rows, eval_projects):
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


def aggregate_arms(records):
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
    by_project = {p: aggregate_arms(commits[p]) for p in projects}
    contrasts = {}
    for name, a, b in (("MTD_minus_MT", "MTD", "MT"), ("MTD_minus_MD", "MTD", "MD"), ("MD_minus_MT", "MD", "MT")):
        deltas = {p: by_project[p][a]["recall@50"] - by_project[p][b]["recall@50"] for p in projects}
        contrasts[name] = {
            "delta_recall@50_by_project": deltas,
            "delta_recall@50": float(np.mean(list(deltas.values()))),
            "project_cluster_ci95": cluster_ci(deltas.values(), 10000),
        }
    all_records = [r for p in projects for r in commits[p]]
    return {
        "by_project": by_project,
        "pooled": aggregate_arms(all_records),
        "contrasts": contrasts,
        "delta_recall@50_by_project": contrasts["MTD_minus_MT"]["delta_recall@50_by_project"],
        "delta_recall@50": contrasts["MTD_minus_MT"]["delta_recall@50"],
        "project_cluster_ci95": contrasts["MTD_minus_MT"]["project_cluster_ci95"],
    }


def summarize_subset(sub_commits, projects):
    by_project = {p: aggregate_arms(sub_commits[p]) for p in projects if sub_commits[p]}
    deltas = {p: by_project[p]["MTD"]["recall@50"] - by_project[p]["MT"]["recall@50"] for p in by_project}
    sem_over_doc = {p: by_project[p]["MTD"]["recall@50"] - by_project[p]["MD"]["recall@50"] for p in by_project}
    all_records = [r for p in projects for r in sub_commits[p]]
    return {
        "by_project": by_project,
        "pooled": aggregate_arms(all_records) if all_records else None,
        "delta_recall@50_MTD_minus_MT_by_project": deltas,
        "delta_recall@50_MTD_minus_MT": float(np.mean(list(deltas.values()))) if deltas else None,
        "delta_recall@50_MTD_minus_MD_by_project": sem_over_doc,
        "delta_recall@50_MTD_minus_MD": float(np.mean(list(sem_over_doc.values()))) if sem_over_doc else None,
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

    encoder = Encoder(cache=str(data / CACHE))
    audit = result["frozen_audit"]
    populate_juw14_doc_features(juw14_rows, data, encoder, eval_projects, deadline, audit)
    models = train_folds(juw14_rows, eval_projects)

    frozen_events = defaultdict(lambda: defaultdict(list))
    for event in jsonl("juw6-events.jsonl"):
        frozen_events[event["project"]][event["commit"]].append(event)
    rows_at = defaultdict(list)
    for row in juw14_rows:
        if row["project"] in eval_projects:
            rows_at[row["project"], row["commit"]].append(row)

    inputs = {name: (path, tip) for name, path, tip in histories(data)}
    commits = {p: [] for p in eval_projects}
    lag_commits = {"0_30d": {p: [] for p in eval_projects}, "30_180d": {p: [] for p in eval_projects}}
    file_commits = {"same_file": {p: [] for p in eval_projects}, "cross_file": {p: [] for p in eval_projects}}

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

            for commit, parent, graph, statements, seen, _ in replay(path, tip, deadline):
                if commit not in origins:
                    continue
                index = positions[commit]
                if times[index] + HORIZON > times[-1]:
                    continue
                nodes = sorted(graph)
                if len(nodes) < 2:
                    continue
                node_idx = {n: k for k, n in enumerate(nodes)}
                origin = Origin(graph)
                labeled, stmt_refs, proof_refs = parse_mentions(repo, parent, Path(temporary))
                require(labeled == set(graph), f"mention parser labels differ: {project}/{commit}")
                vectors = embeddings(encoder, statements, nodes)
                file_ids, sec_ids, doc_pos, denom, _ = origin_doc_arrays(nodes, statements)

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
                    for b in stmt_refs[a] | proof_refs[a]:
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

                base_feats = pair_features_text(origin, nodes, vectors, ci, cj)
                d_feats = doc_pair_features(file_ids, sec_ids, doc_pos, denom, ci, cj)
                features = np.hstack((base_feats, d_feats))

                cand_lookup = {(nodes[int(a)], nodes[int(b)]): k for k, (a, b) in enumerate(zip(ci, cj))}
                for row in rows_at.get((project, commit), []):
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

                same_file_mask = d_feats[:, 0] == 1.0
                for split_name, mask in (("same_file", same_file_mask), ("cross_file", ~same_file_mask)):
                    sub_labels = labels[mask]
                    if sub_labels.sum() > 0:
                        sub_rec = {"positives": int(sub_labels.sum()), "candidates": int(mask.sum())}
                        for arm in ARMS:
                            sub_rec[arm] = queue_metrics(arm_scores[arm][mask], sub_labels)
                        file_commits[split_name][project].append(sub_rec)

            print(project, len(commits[project]), sum(r["positives"] for r in commits[project]), flush=True)

    require(not audit["failure_counts"], f"frozen or vectorized feature audit failed: {dict(audit['failure_counts'])}")
    result["metrics_passed_audit"] = True
    result.update(summarize(commits, eval_projects))
    result["commits"] = commits
    result["lag"] = {k: summarize_subset(v, eval_projects) for k, v in lag_commits.items()}
    result["file_split"] = {k: summarize_subset(v, eval_projects) for k, v in file_commits.items()}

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

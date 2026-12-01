"""Preregistered lexical vs semantic horizon review queue on full candidate sets: juw.20."""
import argparse
from collections import Counter, defaultdict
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
from .temporal_lexical import TOKENS, cosine, tfidf
from .temporal_queue import CUTOFFS, digest, embeddings, jsonl, queue_metrics, require
from .temporal_score import LAMBDA, RATIO, ROOT, S, SEED, T, Origin, cluster_ci, fit, replay

PREREG = "sandbox-handoffs/mathgraph-juw.20-prereg.md"
PREREG_SHA256 = "c5092a9896df2529a1544db07e493e4250f9ba6d4bafd4ef953bd5278e0415f8"
BUDGET = 3600
ARMS = ("M0", "MX", "MT")
MODELS = {"M0": S, "MX": S + ["tfidf_cos"], "MT": S + T}
FEATURES = S + T + ["tfidf_cos"]


def origin_tfidf_matrix(nodes, statements):
    """Build dense unit-normalized TF-IDF matrix and pairwise cosine matrix matching juw.16."""
    texts = {label: f"{statements[label].title} {statements[label].text}" for label in nodes}
    counts = {
        label: Counter(tok.lower() for tok in TOKENS.findall(texts[label]) if tok != "REF")
        for label in nodes
    }
    df = Counter(tok for cnt in counts.values() for tok in cnt)
    terms = sorted(df)
    vocab = {tok: i for i, tok in enumerate(terms)}
    n_docs = len(nodes)
    idf = np.array([math.log((1 + n_docs) / (1 + df[tok])) + 1.0 for tok in terms], dtype=float)
    mat = np.zeros((n_docs, len(terms)), dtype=float)
    for idx, label in enumerate(nodes):
        cnt = counts[label]
        if not cnt:
            continue
        for tok, freq in cnt.items():
            mat[idx, vocab[tok]] = freq * idf[vocab[tok]]
        norm = float(np.linalg.norm(mat[idx]))
        if norm > 0.0:
            mat[idx] /= norm
    return mat @ mat.T, texts


def populate_juw14_lexical_features(juw14_rows, data, encoder, eval_projects, deadline, audit):
    """Replay juw.14 row origins once to attach tfidf_cos and audit frozen S + text_cos."""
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
            tfidf_mat, texts = origin_tfidf_matrix(nodes, statements)
            scalar_vecs = tfidf(texts) if project in eval_set else None
            origin = Origin(graph) if project in eval_set else None
            vectors = embeddings(encoder, statements, nodes) if project in eval_set else None

            for row in by_proj_commit[project, commit]:
                require(row["parent"] == parent, f"juw14 origin mismatch: {project}/{commit}")
                a, b = pair_val = tuple(row["pair"])
                row["tfidf_cos"] = float(tfidf_mat[node_idx[a], node_idx[b]])
                if project in eval_set:
                    audit["rows_checked"]["frozen_juw14"] += 1
                    struct = origin.features(a, b)
                    observed = {
                        **struct,
                        "text_cos": float(vectors[a] @ vectors[b]),
                        "tfidf_cos": cosine(scalar_vecs[a], scalar_vecs[b]),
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
    for name, a, b in (("MX_minus_M0", "MX", "M0"), ("MT_minus_MX", "MT", "MX"), ("MT_minus_M0", "MT", "M0")):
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
        "delta_recall@50_lex": contrasts["MX_minus_M0"]["delta_recall@50"],
        "ci95_lex": contrasts["MX_minus_M0"]["project_cluster_ci95"],
        "delta_recall@50_sem": contrasts["MT_minus_MX"]["delta_recall@50"],
        "ci95_sem": contrasts["MT_minus_MX"]["project_cluster_ci95"],
    }


def summarize_lag(lag_commits, projects):
    by_project = {p: aggregate_arms(lag_commits[p]) for p in projects if lag_commits[p]}
    lex = {p: by_project[p]["MX"]["recall@50"] - by_project[p]["M0"]["recall@50"] for p in by_project}
    sem = {p: by_project[p]["MT"]["recall@50"] - by_project[p]["MX"]["recall@50"] for p in by_project}
    all_records = [r for p in projects for r in lag_commits[p]]
    return {
        "by_project": by_project,
        "pooled": aggregate_arms(all_records) if all_records else None,
        "delta_recall@50_lex_by_project": lex,
        "delta_recall@50_lex": float(np.mean(list(lex.values()))) if lex else None,
        "delta_recall@50_sem_by_project": sem,
        "delta_recall@50_sem": float(np.mean(list(sem.values()))) if sem else None,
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
    populate_juw14_lexical_features(juw14_rows, data, encoder, eval_projects, deadline, audit)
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
                tfidf_mat, _ = origin_tfidf_matrix(nodes, statements)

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
                features = np.column_stack((base_feats, tfidf_mat[ci, cj]))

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

            print(project, len(commits[project]), sum(r["positives"] for r in commits[project]), flush=True)

    require(not audit["failure_counts"], f"frozen or vectorized feature audit failed: {dict(audit['failure_counts'])}")
    result["metrics_passed_audit"] = True
    result.update(summarize(commits, eval_projects))
    result["commits"] = commits
    result["lag"] = {k: summarize_lag(v, eval_projects) for k, v in lag_commits.items()}

    pos_by_proj = {p: result["by_project"][p]["positives"] for p in eval_projects}
    result["positives_by_project"] = pos_by_proj
    result["total_positives_scored"] = sum(pos_by_proj.values())
    result["projects_ge_10_positives"] = sum(v >= 10 for v in pos_by_proj.values())
    result["semantic_beats_lexical_03"] = bool(
        result["delta_recall@50_sem"] >= 0.03 and result["ci95_sem"][0] > 0
    )

    if result["total_positives_scored"] < 150 or result["projects_ge_10_positives"] < 5:
        return "INCONCLUSIVE"
    check_deadline(deadline)
    return ("SURVIVE" if result["delta_recall@50_lex"] >= 0.05
            and result["ci95_lex"][0] > 0 else "KILL")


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

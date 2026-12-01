"""Preregistered full-candidate review queues: juw.10 (--parent git) and juw.13 (--parent snapshot)."""
import argparse
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import resource
import signal
import subprocess
from tempfile import TemporaryDirectory
import time

import numpy as np

from ..replay import Encoder, Repo
from .temporal_audit import ROWS_SHA, parse_mentions
from .temporal_cohort import histories
from .temporal_score import (
    BUDGET, IDENT, LAMBDA, MODELS, PRIMARY, RATIO, ROOT, SEED,
    Origin, cluster_ci, fit, lean_features, lean_index, replay, sig_tokens, signature,
)

PREREGS = {
    "git": ("sandbox-handoffs/mathgraph-juw.10-prereg.md",
            "282c853924ea2393cb8199c96f6b80bfe0f09daed7c958b874b83347d1f27bb7"),
    "snapshot": ("sandbox-handoffs/mathgraph-juw.13-prereg.md",
                 "22ec27976c6581fc04319c56ccb5601dde3a714530f0400d3bee5a1448d5cb9a"),
}
DIGESTS = {
    "results/juw6-events.jsonl": "be2454826a5efb41a664cb5d6307eecd1442552c368d878693a5945533901f43",
    "results/juw6-rows.jsonl": ROWS_SHA,
    "results/juw7-mentions.jsonl": "a47331739e1fe8043ddd9568cbcf40569a6ff8c2cd20a80fc7732aba9d73b0a5",
}
CACHE = "emb/bge-small-statements.npz"
CACHE_SHA = "5eb466b402bb248e4d9160c4a39a43a07ce9b59fb57eb69899699985182476a1"
ARMS = ("M0", "M1")
CUTOFFS = (10, 50, 200)
FEATURES = MODELS["M1"]


def require(condition, details):
    if not condition:
        raise ValueError(details)


def digest(path):
    with path.open("rb") as handle:
        sha = hashlib.sha256()
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            sha.update(chunk)
        return sha.hexdigest()


def jsonl(name):
    with (ROOT / "results" / name).open() as handle:
        return [json.loads(line) for line in handle]


def row_key(row):
    return row["cohort"], row["commit"], tuple(row["pair"])


def mention_flags(a, b, stmt, proof):
    return b in stmt[a] or a in stmt[b], b in proof[a] or a in proof[b]


def embeddings(encoder, blocks, nodes):
    texts = [f"{blocks[n].title} {blocks[n].text}" for n in nodes]
    keys = [hashlib.sha1(text.encode()).hexdigest() for text in texts]
    for node, key in zip(nodes, keys):
        require(key in encoder.vec, f"embedding cache miss: {node}, SHA-1 {key}")
    return dict(zip(nodes, encoder(texts)))


def signatures(repo, parent, blocks):
    decls = repo.decls(parent)
    resolve = lean_index(decls)
    return {n: sig for n, block in blocks.items() if (sig := signature(block, decls, resolve))}


def incidence(sets, vocabulary):
    array = np.zeros((len(sets), len(vocabulary)), dtype=np.int32)
    for index, tokens in enumerate(sets):
        array[index, [vocabulary[token] for token in tokens if token in vocabulary]] = 1
    return array


def intersections(left, right):
    vocabulary = {token: i for i, token in enumerate(sorted(set.union(set(), *right)))}
    return incidence(left, vocabulary) @ incidence(right, vocabulary).T


def pair_features(origin, nodes, sigs, vectors, i, j):
    """Evaluate eligible pairs from integer incidence products and batched text dots."""
    graph_nodes = list(origin.graph)
    index = {node: k for k, node in enumerate(graph_nodes)}
    endpoints = np.array([index[node] for node in nodes])
    adjacency = np.zeros((len(graph_nodes), len(graph_nodes)), dtype=np.int32)
    for a, b in origin.graph.edges:
        adjacency[index[a], index[b]] = 1
    undirected = np.maximum(adjacency, adjacency.T)
    outgoing, incoming, neighbors = adjacency[endpoints], adjacency.T[endpoints], undirected[endpoints]
    degree = np.array([origin.graph.degree(n) for n in nodes])
    degree_u = np.array([origin.undirected.degree(n) for n in graph_nodes])
    weights = np.zeros(len(graph_nodes))
    weights[degree_u > 1] = 1 / np.log(degree_u[degree_u > 1])
    paths = outgoing @ incoming.T
    distances = np.array([origin.dist[nodes[a]].get(nodes[b], 4) for a, b in zip(i, j)])
    comparable = np.array([nodes[a] in origin.anc[nodes[b]] or nodes[b] in origin.anc[nodes[a]]
                           for a, b in zip(i, j)])

    names, heads, modules = zip(*(sigs[n] for n in nodes))
    tokens = [sig_tokens(head) for head in heads]
    sizes = np.array(list(map(len, tokens)))
    shared = intersections(tokens, tokens)[i, j]
    union = sizes[i] + sizes[j] - shared
    lasts = [{name.rsplit(".", 1)[-1] for name in group} for group in names]
    references = [{token.rsplit(".", 1)[-1] for token in IDENT.findall(head)} for head in heads]
    xref = intersections(references, lasts)
    text = np.array([vectors[n] for n in nodes])
    cosine = np.empty(len(i))
    for start in range(0, len(i), 4096):
        batch = slice(start, start + 4096)
        cosine[batch] = np.einsum("ij,ij->i", text[i[batch]], text[j[batch]])

    return np.column_stack((
        np.log1p(np.minimum(degree[i], degree[j])), np.log1p(np.maximum(degree[i], degree[j])),
        distances == 2, distances == 3, distances == 4, comparable,
        np.log1p((neighbors @ neighbors.T)[i, j]),
        ((neighbors * weights) @ neighbors.T)[i, j],
        np.log1p(paths[i, j] + paths[j, i]),
        np.log1p((incoming @ incoming.T)[i, j]), np.log1p((outgoing @ outgoing.T)[i, j]),
        cosine, np.divide(shared, union, out=np.zeros(len(i)), where=union > 0),
        (xref[i, j] > 0) | (xref[j, i] > 0),
        intersections(list(modules), list(modules))[i, j] > 0,
    ))


def queue_metrics(scores, labels):
    """Expected top-k counts and AP under uniform permutations within each tie."""
    order = np.argsort(-scores, kind="stable")
    ordered, labels = scores[order], labels[order]
    starts = np.r_[0, np.flatnonzero(np.diff(ordered)) + 1]
    sizes = np.diff(np.r_[starts, len(scores)])
    positives = np.add.reduceat(labels, starts)
    total = int(positives.sum())
    above = np.cumsum(positives) - positives
    ap = 0.0
    for start, size, pos, prior in zip(starts, sizes, positives, above):
        if pos:
            offsets = np.arange(size)
            # At each position, condition on its label being positive. Each
            # earlier offset in this tie then has probability (pos-1)/(size-1).
            before = offsets * ((pos - 1) / (size - 1)) if size > 1 else 0
            ap += pos / size * np.sum((prior + 1 + before) / (start + offsets + 1))
    result = {"ap_star": float(ap / total)}
    for k in CUTOFFS:
        slots = min(k, len(scores))
        hits = float(np.sum(positives * np.clip(slots - starts, 0, sizes) / sizes))
        result[f"precision@{k}"] = hits / slots
        result[f"recall@{k}"] = hits / total
        result[f"expected_hits@{k}"] = hits
    result["reviews_per_true_edge@50"] = (
        min(50, len(scores)) / result["expected_hits@50"] if result["expected_hits@50"] else None
    )
    return result


def train_folds(rows):
    labels = np.array([r["label"] for r in rows], float)
    projects = np.array([r["project"] for r in rows])
    models = {}
    for arm in ARMS:
        columns = [FEATURES.index(f) for f in MODELS[arm]]
        X = np.array([[r[f] for f in MODELS[arm]] for r in rows])
        for project in PRIMARY:
            train = projects != project
            mu, sd = X[train].mean(0), X[train].std(0)
            sd[sd == 0] = 1.0
            models[project, arm] = columns, mu, sd, fit((X[train] - mu) / sd, labels[train])
    return models


def compare(frozen, observed, features, commit, parent, pair, audit, check):
    for name, expected, value in zip(features, frozen, observed):
        atol, rtol = (2e-6, 0) if name == "text_cos" else (1e-12, 1e-12)
        if math.isclose(expected, value, abs_tol=atol, rel_tol=rtol):
            continue
        audit["failure_counts"][check] += 1
        if len(audit["examples"]) < 24:
            audit["examples"].append({
                "check": check, "commit": commit, "parent": parent,
                "pair": list(pair), "feature": name, "reference": expected, "recomputed": value,
            })


def audit_rows(rows, origin, sigs, vectors, stmt, proof, flags, audit, parent, check):
    for row in rows:
        a, b = row["pair"]
        audit["rows_checked"][check] += 1
        if a not in sigs or b not in sigs:
            compare([1], [0], ["lean_resolved"], row["commit"], parent, (a, b), audit, check)
            continue
        struct = origin.features(a, b)
        lean = lean_features(sigs[a], sigs[b])
        observed = {**struct, **lean, "text_cos": float(vectors[a] @ vectors[b])}
        compare([row[f] for f in FEATURES], [observed[f] for f in FEATURES],
                FEATURES, row["commit"], parent, (a, b), audit, check)
        flag = flags[row_key(row)]
        compare([flag["statement"], flag["proof"]], mention_flags(a, b, stmt, proof),
                ["statement_mention", "proof_mention"], row["commit"], parent, (a, b), audit, check)


def summarize(commits):
    def aggregate(rows):
        counts = [row["candidates"] for row in rows]
        summary = {"commits": len(rows), "positives": sum(r["positives"] for r in rows),
                   "median_candidates": float(np.median(counts))}
        summary["random_k_over_candidates"] = {f"@{k}": float(np.mean([k / n for n in counts]))
                                                for k in CUTOFFS}
        summary["random_recall"] = {f"@{k}": float(np.mean([min(k, n) / n for n in counts]))
                                    for k in CUTOFFS}
        for arm in ARMS:
            metrics = [row[arm] for row in rows]
            summary[arm] = {m: float(np.mean([r[m] for r in metrics])) for m in metrics[0]
                            if m != "reviews_per_true_edge@50"}
            hits = sum(r["expected_hits@50"] for r in metrics)
            summary[arm]["reviews_per_true_edge@50"] = sum(min(50, n) for n in counts) / hits if hits else None
        return summary

    by_project = {p: aggregate(rows) for p, rows in commits.items()}
    deltas = {p: r["M1"]["recall@50"] - r["M0"]["recall@50"] for p, r in by_project.items()}
    return {
        "by_project": by_project,
        "pooled": aggregate([r for rows in commits.values() for r in rows]),
        "delta_recall@50_by_project": deltas,
        "delta_recall@50": float(np.mean(list(deltas.values()))),
        "project_cluster_ci95": cluster_ci(deltas.values(), 10000),
    }


def scoring_parent(mode, origin_commit, git_parent):
    """juw.13 scores at the frozen blueprint snapshot; juw.10 scored at the Git first parent."""
    return {"snapshot": origin_commit, "git": git_parent}[mode]


def study(data, result, deadline, mode="git"):
    for name, expected in {**DIGESTS, PREREGS[mode][0]: PREREGS[mode][1], CACHE: CACHE_SHA}.items():
        path = (data if name == CACHE else ROOT) / name
        result["sha256"][name] = digest(path)
        require(result["sha256"][name] == expected, f"digest mismatch: {name}")
    census = "r3/fresh-census.json"
    result["sha256"][census] = digest(data / census)
    encoder = Encoder(cache=str(data / CACHE))
    flags = {row_key(r): r for r in jsonl("juw7-mentions.jsonl")}
    primary = [r for r in jsonl("juw6-rows.jsonl") if r["cohort"] == "primary"]
    training = [r for r in primary if flags[row_key(r)]["mention"] is False]
    result["training_rows"] = len(training)
    result["training_positives"] = sum(r["label"] for r in training)
    models = train_folds(training)
    rows_at = defaultdict(list)
    events_at = defaultdict(list)
    for r in primary:
        rows_at[r["project"], r["commit"]].append(r)
    for e in jsonl("juw6-events.jsonl"):
        if e["project"] in PRIMARY:
            events_at[e["project"], e["commit"]].append(e)
    commits = result["commits"]
    audit = result["frozen_audit"]
    with TemporaryDirectory() as temporary:
        for project, path, tip in histories(data):
            if project not in PRIMARY:
                continue
            if project in ("pfr", "FLT"):
                path = data / "r2/bare" / f"{project}.git"
            repo = Repo(str(path))
            require(repo.git("rev-parse", "--is-shallow-repository").strip() == b"false",
                    f"shallow repository: {project}")
            result["history_tips"][project] = tip
            commits[project] = []
            for commit, origin_commit, graph, blocks, seen, new in replay(path, tip, deadline):
                key = project, commit
                events = events_at.pop(key, [])
                frozen = rows_at.pop(key, [])
                require({tuple(e["pair"]) for e in events} == new, f"event replay mismatch: {key}")
                if not events:
                    require(not frozen, f"orphan matched rows: {key}")
                    continue
                require({e["parent"] for e in events} == {origin_commit}, f"origin mismatch: {key}")
                git_parent = repo.git("rev-parse", f"{commit}^1").decode().strip()
                require(repo.blobs(git_parent, ".tex", ("blueprint/src",)) ==
                        repo.blobs(origin_commit, ".tex", ("blueprint/src",)), f"parent blueprint differs: {key}")
                if git_parent != origin_commit and repo.git("diff", "--name-only", origin_commit, git_parent,
                                                            "--", "*.lean").strip():
                    result["lean_differs_commits"][project] += 1
                parent = scoring_parent(mode, origin_commit, git_parent)
                labeled, stmt, proof = parse_mentions(repo, parent, Path(temporary))
                require(labeled == set(graph), f"mention parser labels differ: {key}")
                origin = Origin(graph)
                sigs = signatures(repo, parent, blocks)
                frozen_sigs = sigs if parent == origin_commit else signatures(repo, origin_commit, blocks)
                vectors = embeddings(encoder, blocks, sorted(set(sigs) | {n for r in frozen for n in r["pair"]}))
                audit_rows(frozen, origin, frozen_sigs, vectors, stmt, proof, flags, audit,
                           origin_commit, "frozen_blueprint_origin")
                if mode == "git":
                    audit_rows(frozen, origin, sigs, vectors, stmt, proof, flags, audit,
                               parent, "git_first_parent")
                frozen_eligible, eligible = set(), set()
                for event in events:
                    a, b = p = tuple(event["pair"])
                    resolved = a in frozen_sigs and b in frozen_sigs
                    require(resolved == event["lean_resolved"], f"frozen Lean resolution differs: {key}, {p}")
                    if not any(mention_flags(a, b, stmt, proof)):
                        if resolved:
                            frozen_eligible.add(p)
                        if a in sigs and b in sigs:
                            eligible.add(p)
                result["frozen_eligible_positives"][project] += len(frozen_eligible)
                if eligible != frozen_eligible:
                    audit["failure_counts"]["event_parent_eligibility"] += 1
                    audit["eligibility_differences"].append({
                        "project": project, "commit": commit, "parent": parent, "frozen_parent": origin_commit,
                        "only_frozen_parent": sorted(frozen_eligible - eligible),
                        "only_git_parent": sorted(eligible - frozen_eligible),
                    })
                if not eligible:
                    continue
                nodes = sorted(sigs)
                i, j = np.triu_indices(len(nodes), k=1)
                pairs = list(zip((nodes[a] for a in i), (nodes[b] for b in j)))
                keep = np.array([p not in seen and not origin.undirected.has_edge(*p)
                                 and not any(mention_flags(*p, stmt, proof)) for p in pairs])
                candidates = {p: index for index, p in enumerate(p for p, use in zip(pairs, keep) if use)}
                require(eligible <= candidates.keys(), f"eligible event missing from candidates: {key}")
                features = pair_features(origin, nodes, sigs, vectors, i[keep], j[keep])
                for row in frozen:
                    a, b = p = tuple(row["pair"])
                    if p in candidates:
                        struct = origin.features(a, b)
                        lean = lean_features(sigs[a], sigs[b])
                        scalar = {**struct, **lean, "text_cos": float(vectors[a] @ vectors[b])}
                        compare([scalar[f] for f in FEATURES], features[candidates[p]], FEATURES,
                                commit, parent, p, audit, "vectorized_features")
                labels = np.zeros(len(features), dtype=int)
                labels[[candidates[p] for p in eligible]] = 1
                record = {
                    "commit": commit, "parent": parent, "frozen_parent": origin_commit,
                    "resolved_statements": len(nodes), "positives": len(eligible), "candidates": len(labels),
                    "random_k_over_candidates": {f"@{k}": k / len(labels) for k in CUTOFFS},
                    "random_recall": {f"@{k}": min(k, len(labels)) / len(labels) for k in CUTOFFS},
                }
                for arm in ARMS:
                    columns, mu, sd, w = models[project, arm]
                    X = (features[:, columns] - mu) / sd
                    scores = np.column_stack((np.ones(len(X)), X)) @ w
                    require(np.isfinite(scores).all(), f"nonfinite scores: {key}, {arm}")
                    record[arm] = queue_metrics(scores, labels)
                commits[project].append(record)
            print(project, len(commits[project]), flush=True)
            repo.decls.cache_clear()
    require(not events_at and not rows_at and set(commits) == set(PRIMARY), "incomplete replay")
    require(all(commits.values()), "at least one project has no scored commits")
    result.update(summarize(commits))
    result["metrics_passed_audit"] = not bool(audit["failure_counts"])
    require(not audit["failure_counts"], "frozen replay or vectorized feature audit failed")
    require(result["pooled"]["positives"] >= 100, "fewer than 100 positives scored")
    require(time.monotonic() < deadline, "registered scoring budget exhausted")
    return ("SURVIVE" if result["delta_recall@50"] >= 0.05
            and result["project_cluster_ci95"][0] > 0 else "KILL")


def timeout(_signum, _frame):
    raise TimeoutError("registered scoring budget exhausted")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--parent", choices=PREREGS, default="git",
                        help="git: juw.10 (Git first parent); snapshot: juw.13 (frozen blueprint snapshot)")
    args = parser.parse_args()
    revision = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
    start = time.monotonic()
    result = {
        "source_revision": revision, "parent_mode": args.parent, "prereg": PREREGS[args.parent][0],
        "sha256": {}, "history_tips": {}, "commits": {}, "lean_differs_commits": defaultdict(int),
        "frozen_eligible_positives": defaultdict(int),
        "parameters": {"seed": SEED, "matched_training_ratio": RATIO, "lambda": LAMBDA,
                       "bootstrap_draws": 10000, "cutoffs": CUTOFFS, "wall_budget_seconds": BUDGET},
        "frozen_audit": {"rows_checked": defaultdict(int), "failure_counts": defaultdict(int),
                         "examples": [], "eligibility_differences": []},
    }
    signal.signal(signal.SIGALRM, timeout)
    signal.alarm(BUDGET)
    try:
        result["verdict"] = study(args.data.resolve(), result, start + BUDGET, args.parent)
    except (OSError, subprocess.CalledProcessError, ValueError, KeyError, AssertionError,
            MemoryError, np.linalg.LinAlgError) as exc:
        result.update(verdict="INCONCLUSIVE", error=f"{type(exc).__name__}: {exc}")
    finally:
        signal.alarm(0)
    result["elapsed_seconds"] = time.monotonic() - start
    result["peak_rss_kib_linux"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    args.out.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(result["verdict"], result.get("error", ""), flush=True)


if __name__ == "__main__":
    main()

"""Preregistered juw.9 replication of text features on untouched blueprint histories."""
import argparse
from collections import Counter, defaultdict
from itertools import combinations, groupby
import hashlib
import json
from pathlib import Path
import random
import signal
from subprocess import CalledProcessError, check_output
from tempfile import TemporaryDirectory
import time

import numpy as np

from ..replay import Encoder, Repo
from .temporal_audit import expected_ap, parse_mentions
from .temporal_cohort import histories
from .temporal_score import MODELS, ROOT, SECONDARY, SEED, Origin, cluster_ci, fit, match, replay

PROJECTS = {
    "emilyriehl/infinity-cosmos": 61,
    "james18lpc/GibbsMeasure": 14,
    "b-mehta/unit-fractions": 10,
    "fpvandoorn/BonnAnalysis": 8,
}
PREREG = "sandbox-handoffs/mathgraph-juw.9-prereg.md"
EVENTS = "results/juw6-events.jsonl"
ROWS = "results/juw6-rows.jsonl"
MENTIONS = "results/juw7-mentions.jsonl"
CACHE = "emb/bge-small-statements.npz"
CENSUS = "r3/fresh-census.json"
PINNED = {
    PREREG: "f6c638da8f06c8b5d3514a997e6eeeb9703d0081a38a953fa77a76e75bb402b8",
    EVENTS: "be2454826a5efb41a664cb5d6307eecd1442552c368d878693a5945533901f43",
    ROWS: "2bc1c4555a1b5fb3d472e4890775a0f401c7ce375325e79c5b9a3fd146095bcc",
    MENTIONS: "a47331739e1fe8043ddd9568cbcf40569a6ff8c2cd20a80fc7732aba9d73b0a5",
    CACHE: "5eb466b402bb248e4d9160c4a39a43a07ce9b59fb57eb69899699985182476a1",
    CENSUS: "8a855ed647be4ae16aa2c08a5ed018478dd40947735baa2b8debe57a6688fc34",
}
BUDGET = 1800


def read_jsonl(path):
    with path.open() as stream:
        return [json.loads(line) for line in stream]


def row_key(row):
    return row["cohort"], row["commit"], tuple(row["pair"])


def training_rows():
    mentions = {row_key(r): r["mention"] for r in read_jsonl(ROOT / MENTIONS)}
    return [
        r for r in read_jsonl(ROOT / ROWS)
        if r["cohort"] == "secondary" and r["project"] in SECONDARY
        and mentions[row_key(r)] is False
    ]


def commit_key(row):
    return row["project"], row["commit"]


def replay_rows(data, deadline, counts, heads):
    events = [r for r in read_jsonl(ROOT / EVENTS) if r["project"] in PROJECTS]
    if Counter(r["project"] for r in events) != PROJECTS:
        raise ValueError("replay mismatch: frozen event counts differ from the preregistration")
    groups = {k: list(g) for k, g in groupby(events, commit_key)}
    if sum(map(len, groups.values())) != len(events):
        raise ValueError("frozen events are not contiguous by commit")

    contexts, repos = {}, {}
    for project, path, tip in histories(data):
        if project not in PROJECTS:
            continue
        heads[project] = tip
        repos[project] = Repo(str(path))
        for commit, parent, graph, blocks, seen, new in replay(path, tip, deadline):
            key = project, commit
            frozen = groups.get(key, [])
            expected = {(r["parent"], tuple(r["pair"])) for r in frozen}
            if expected != {(parent, p) for p in new} or len(expected) != len(frozen):
                raise ValueError(f"replay mismatch at {project}/{commit}: frozen {sorted(expected)!r}, "
                                 f"replayed {sorted((parent, p) for p in new)!r}")
            if frozen:
                contexts[key] = parent, graph, blocks, seen, new
    if contexts.keys() != groups.keys():
        raise ValueError(f"replay mismatch: missing frozen commits {sorted(groups.keys() - contexts.keys())!r}")

    rows = []
    rng = random.Random(SEED)
    with TemporaryDirectory() as temporary:
        for (project, commit), frozen in groups.items():
            parent, graph, blocks, seen, new = contexts.pop((project, commit))
            origin = Origin(graph)
            pool = [p for p in combinations(sorted(graph), 2)
                    if p not in seen and p not in new and not origin.undirected.has_edge(*p)]
            picked, dropped = match(origin, [tuple(r["pair"]) for r in frozen], pool, rng)
            count = counts[project]
            count["positives_without_drawn_control"] += dropped
            labeled, stmt, proof = parse_mentions(repos[project], parent, Path(temporary))
            for (a, b), label in picked:
                if a not in labeled or b not in labeled:
                    raise ValueError(f"replay mismatch: unlabeled pair {(a, b)!r} at {parent}")
                kind = "positives" if label else "controls"
                count[f"{kind}_matched"] += 1
                mention = b in stmt[a] or a in stmt[b] or b in proof[a] or a in proof[b]
                count[f"{kind}_dropped_mention"] += int(mention)
                count[f"{kind}_mention_free"] += int(not mention)
                rows.append({
                    "project": project, "commit": commit, "label": label, "mention": mention,
                    "texts": [f"{blocks[x].title} {blocks[x].text}" for x in (a, b)],
                    **origin.features(a, b),
                })
    return rows


def add_text_features(rows, path):
    encoder = Encoder(cache=str(path))
    # Encoder's normal call can fall back to inference. Access only cached vectors.
    texts = sorted({t for row in rows for t in row["texts"]})
    keys = {t: hashlib.sha1(t.encode()).hexdigest() for t in texts}
    missing = [key for key in keys.values() if key not in encoder.vec]
    if missing:
        raise ValueError(f"embedding cache miss: {len(missing)} texts, first SHA-1 {missing[0]}")
    vectors = {t: encoder.vec[k] for t, k in keys.items()}
    for row in rows:
        a, b = row.pop("texts")
        row["text_cos"] = float(vectors[a] @ vectors[b])
    return len(texts)


def score(training, test, features):
    train_x = np.array([[r[f] for f in features] for r in training], float)
    test_x = np.array([[r[f] for f in features] for r in test], float)
    y = np.array([r["label"] for r in training], float)
    mu, sd = train_x.mean(0), train_x.std(0)
    sd[sd == 0] = 1.0
    w = fit((train_x - mu) / sd, y)
    return np.column_stack((np.ones(len(test)), (test_x - mu) / sd)) @ w


def mean(values):
    values = list(values)
    return float(np.mean(values)) if values else None


def decision(delta, ci, positives, commits):
    if positives < 60 or commits < 15:
        return "INCONCLUSIVE"
    return "SURVIVE" if delta >= 0.05 and ci[0] > 0 else "KILL"


def measure(training, test, scored_groups):
    labels = np.array([r["label"] for r in test])
    m0, mt = (score(training, test, MODELS[m]) for m in ("M0", "MT"))
    fixed_scores = [(m0[idx], mt[idx], labels[idx]) for idx in scored_groups.values()]
    per_commit = []
    for (project, commit), (s0, st, y) in zip(scored_groups, fixed_scores):
        ap0, apt = expected_ap(s0, y), expected_ap(st, y)
        per_commit.append({
            "project": project, "commit": commit, "M0": ap0, "MT": apt,
            "random_order": expected_ap(np.zeros(len(y)), y), "delta": apt - ap0,
        })
    observed = mean(r["delta"] for r in per_commit)
    ci = cluster_ci(r["delta"] for r in per_commit)
    rng = random.Random(SEED)
    null = []
    for _ in range(1000):
        diffs = []
        for s0, st, y in fixed_scores:
            shuffled = y.copy()
            rng.shuffle(shuffled)
            diffs.append(expected_ap(st, shuffled) - expected_ap(s0, shuffled))
        null.append(mean(diffs))
    return {
        "delta": observed,
        "ci_95": ci,
        "per_project_delta": {p: mean(r["delta"] for r in per_commit if r["project"] == p)
                              for p in PROJECTS},
        "delta_without_infinity_cosmos": mean(r["delta"] for r in per_commit
                                              if r["project"] != "emilyriehl/infinity-cosmos"),
        "ap_star": {k: mean(r[k] for r in per_commit) for k in ("M0", "MT", "random_order")},
        "permutation_null": {
            "n": len(null),
            "percentiles_2.5_50_97.5": np.percentile(null, [2.5, 50, 97.5]).tolist(),
            "p_ge_observed": sum(v >= observed for v in null) / len(null),
        },
        "per_commit": per_commit,
    }


def run(data, result, deadline):
    for name, expected in PINNED.items():
        base = data if name in (CACHE, CENSUS) else ROOT
        actual = hashlib.sha256((base / name).read_bytes()).hexdigest()
        result["sha256"][name] = actual
        if actual != expected:
            raise ValueError(f"digest mismatch for {name}: expected {expected}, observed {actual}")

    counts = result["projects"]
    matched = replay_rows(data, deadline, counts, result["heads"])
    test = [row for row in matched if not row["mention"]]
    groups = defaultdict(list)
    for i, row in enumerate(test):
        groups[commit_key(row)].append(i)
    scored = {}
    for key, idx in groups.items():
        positives = sum(test[i]["label"] for i in idx)
        if 0 < positives < len(idx):
            scored[key] = idx
            counts[key[0]]["positives_scored"] += positives
            counts[key[0]]["commits_scored"] += 1
    positives = sum(c["positives_scored"] for c in counts.values())
    result.update(positives_scored=positives, commits_scored=len(scored))
    for amount, minimum, label in ((positives, 60, "positives with controls"),
                                    (len(scored), 15, "scored commits")):
        if amount < minimum:
            result["reasons"].append(f"fewer than {minimum} {label}: {amount}")
    result["cached_test_texts"] = add_text_features(matched, data / CACHE)
    training = training_rows()
    result["training_counts"] = {
        p: dict(Counter("positives" if r["label"] else "controls" for r in training if r["project"] == p))
        for p in SECONDARY
    }
    if scored:
        result["metrics"] = measure(training, test, scored)
        result["verdict"] = decision(result["metrics"]["delta"], result["metrics"]["ci_95"],
                                     positives, len(scored))


def budget_exhausted(*_):
    raise TimeoutError("registered replication wall-time budget exhausted")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    start = time.monotonic()
    result = {
        "source_revision": check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "verdict": "INCONCLUSIVE", "reasons": [], "sha256": {}, "heads": {}, "metrics": None,
        "projects": {p: Counter(events=n, positives_without_drawn_control=0, positives_matched=0,
                               controls_matched=0, positives_dropped_mention=0,
                               controls_dropped_mention=0, positives_mention_free=0,
                               controls_mention_free=0, positives_scored=0, commits_scored=0)
                     for p, n in PROJECTS.items()},
    }
    signal.signal(signal.SIGALRM, budget_exhausted)
    signal.setitimer(signal.ITIMER_REAL, max(0.001, start + BUDGET - time.monotonic()))
    try:
        run(args.data.resolve(), result, start + BUDGET)
    except (OSError, CalledProcessError, ValueError, KeyError, MemoryError) as exc:
        result["verdict"] = "INCONCLUSIVE"
        result["reasons"].append(f"{type(exc).__name__}: {exc}")
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
    result["elapsed_seconds"] = round(time.monotonic() - start, 3)
    args.out.write_text(json.dumps(result, indent=2) + "\n")
    print(result["verdict"], *result["reasons"], sep="\n")


if __name__ == "__main__":
    main()

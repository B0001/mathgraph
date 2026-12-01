"""Preregistered juw.6 scoring: do snapshot text and Lean-signature features rank first authored edges?"""
import argparse
from collections import Counter, defaultdict
from functools import lru_cache
import hashlib
from itertools import combinations
import json
import math
from pathlib import Path
import random
import re
from subprocess import CalledProcessError
from tempfile import TemporaryDirectory
import time

import networkx as nx
import numpy as np

from ..graph import build_graph
from ..latex import read_project
from ..replay import Encoder, Repo
from .publish_hypotheses import graph_from_json
from .temporal_cohort import histories
from .temporal_voids import degrees, pair

ROOT = Path(__file__).resolve().parents[2]
PREREG = ROOT / "sandbox-handoffs/mathgraph-juw.6-scoring-prereg.md"
PROTOCOL = "67ea1ddf75b7fbf1d7c0121694c8daa537ea2f1a08b7607f841244ab0cb1684f"
SEED, RATIO, LAMBDA, BUDGET = 20261130, 10, 1.0, 3600
PRIMARY = ("pfr", "FLT", "RemyDegenne/brownian-motion", "leanprover-community/sphere-eversion")
SECONDARY = ("pfr", "carleson", "FLT", "con-nf", "equational_theories")
S = ["deg_min", "deg_max", "dist2", "dist3", "dist4", "comparable", "common", "adamic_adar",
     "two_paths", "shared_parents", "shared_children"]
T, L = ["text_cos"], ["sig_jaccard", "sig_xref", "same_module"]
MODELS = {"M0": S, "MT": S + T, "ML": S + L, "M1": S + T + L}
IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_.']*")
KEYWORDS = {"theorem", "lemma", "def", "by", "fun", "Type", "Prop", "Sort", "where", "instance",
            "structure", "class", "abbrev"}


# ---------- replay ----------

def snapshot(texts, directory):
    """(graph over uniquely labeled statements, {label: block}) -- same rule as the cohort audit."""
    paths = []
    for source, text in texts:
        target = directory / source
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)
        paths.append(str(target))
    parsed = read_project(paths)
    blocks = [b for b in parsed if b.kind != "proof" and b.label]
    counts = Counter(b.label for b in blocks)
    labeled = {label for label, n in counts.items() if n == 1}
    graph = graph_from_json(build_graph(parsed), {"uses"}).subgraph(labeled).copy()
    graph.add_nodes_from(sorted(labeled))
    return graph, {b.label: b for b in blocks if b.label in labeled}


def replay(path, tip, deadline):
    """Yield (commit, origin commit, origin graph, origin blocks, pairs ever adjacent before commit, new pairs)."""
    repo = Repo(str(path))
    timeline = repo.git("log", "--first-parent", "--reverse", "--format=%ct %H",
                        tip, "--", "blueprint/src").decode().splitlines()
    cache, previous_blobs, seen = {}, None, set()
    previous = (None, nx.DiGraph(), {})
    with TemporaryDirectory() as temporary:
        for line in timeline:
            if time.monotonic() >= deadline:
                raise TimeoutError("registered scoring budget exhausted")
            commit = line.split()[1]
            blobs = tuple(repo.blobs(commit, ".tex", ("blueprint/src",)))
            if blobs == previous_blobs:
                continue
            cache.update(repo.read(sorted({sha for sha, _ in blobs if sha not in cache})))
            graph, blocks = snapshot([(source, cache[sha]) for sha, source in blobs], Path(temporary) / commit)
            edges = {pair(a, b) for a, b in graph.edges()}
            new = {p for p in edges - seen if p[0] in previous[1] and p[1] in previous[1]}
            yield commit, *previous, frozenset(seen), new
            seen |= edges
            previous = (commit, graph, blocks)
            previous_blobs = blobs


# ---------- Lean signatures ----------

def lean_index(decls):
    last = defaultdict(list)
    for name in decls:
        last[name.rsplit(".", 1)[-1]].append(name)

    def resolve(name):
        if name in decls:
            return name
        hits = last.get(name.rsplit(".", 1)[-1], [])
        return hits[0] if len(hits) == 1 else None
    return resolve


def signature(block, decls, resolve):
    """(resolved declaration names, concatenated heads, modules) or None if nothing resolves."""
    names = sorted({r for r in map(resolve, block.declared_lean) if r})
    if not names:
        return None
    return names, " ".join(decls[n][3] for n in names), {decls[n][0] for n in names}


def sig_tokens(head):
    return {part for token in IDENT.findall(head) for part in token.split(".")
            if len(part) > 2 and part not in KEYWORDS}


def lean_features(x, y):
    (nx_, hx, mx), (ny, hy, my) = x, y
    tx, ty = sig_tokens(hx), sig_tokens(hy)
    jaccard = len(tx & ty) / len(tx | ty) if tx | ty else 0.0

    def refers(head, names):
        raw = set(IDENT.findall(head))
        lasts = {t.rsplit(".", 1)[-1] for t in raw}
        return any(n in raw or n.rsplit(".", 1)[-1] in lasts for n in names)
    return {"sig_jaccard": jaccard, "sig_xref": float(refers(hx, ny) or refers(hy, nx_)),
            "same_module": float(bool(mx & my))}


# ---------- structure ----------

class Origin:
    def __init__(self, graph):
        self.graph, self.undirected = graph, graph.to_undirected()
        self.dist = dict(nx.all_pairs_shortest_path_length(self.undirected, cutoff=3))
        self.bins = degrees(graph)
        self.anc = {n: nx.ancestors(graph, n) for n in graph}

    def stratum(self, a, b):
        return (min(self.dist[a].get(b, 4), 4), *sorted((self.bins[a], self.bins[b])),
                a in self.anc[b] or b in self.anc[a])

    def features(self, a, b):
        g, u = self.graph, self.undirected
        d = min(self.dist[a].get(b, 4), 4)
        common = set(u[a]) & set(u[b])
        ds = sorted((g.degree(a), g.degree(b)))
        sa, sb, pa, pb = set(g.successors(a)), set(g.successors(b)), set(g.predecessors(a)), set(g.predecessors(b))
        return {"deg_min": math.log1p(ds[0]), "deg_max": math.log1p(ds[1]),
                "dist2": float(d == 2), "dist3": float(d == 3), "dist4": float(d == 4),
                "comparable": float(a in self.anc[b] or b in self.anc[a]),
                "common": math.log1p(len(common)),
                "adamic_adar": sum(1 / math.log(u.degree(x)) for x in common),
                "two_paths": math.log1p(len(sa & pb) + len(sb & pa)),
                "shared_parents": math.log1p(len(pa & pb)), "shared_children": math.log1p(len(sa & sb))}


def match(origin, positives, pool, rng):
    """Positives in file order; draw RATIO unused same-stratum controls each. Returns [(pair, label)], dropped."""
    by_stratum = defaultdict(list)
    for p in sorted(pool):
        by_stratum[origin.stratum(*p)].append(p)
    rows, dropped = [], 0
    for p in positives:
        bucket = by_stratum[origin.stratum(*p)]
        drawn = rng.sample(bucket, min(RATIO, len(bucket)))
        if not drawn:
            dropped += 1
            continue
        for c in drawn:
            bucket.remove(c)
        rows += [(p, 1)] + [(c, 0) for c in drawn]
    return rows, dropped


def build_rows(data, deadline):
    """Replay each needed project once; emit primary and secondary rows. Leak audit is asserted inline."""
    frozen = defaultdict(list)
    with open(ROOT / "results/juw6-events.jsonl") as fh:
        for line in fh:
            e = json.loads(line)
            frozen[e["project"]].append((e["commit"], e["parent"], tuple(e["pair"])))  # leak audit 3
    cohort_counts = json.loads((ROOT / "results/juw6-cohort.json").read_text())["projects"]
    rngs = {"primary": random.Random(SEED), "secondary": random.Random(SEED)}
    rows, dropped, errors = [], Counter(), {}
    needed = set(PRIMARY) | set(SECONDARY)
    for name, path, tip in histories(data):
        if name not in needed:
            continue
        try:
            by_commit = defaultdict(list)
            for commit, parent, p in frozen[name]:
                by_commit[commit].append((parent, p))
            repo, matched, resolved = Repo(str(path)), set(), 0
            for commit, parent, graph, blocks, seen, new in replay(path, tip, deadline):
                events = by_commit.get(commit)
                if not events:
                    assert not new, (name, commit, "replay found events the frozen file lacks")
                    continue
                assert {p for _, p in events} == new and {q for q, _ in events} == {parent}, (name, commit)
                matched.add(commit)
                origin = Origin(graph)
                nonadjacent = [p for p in combinations(sorted(graph), 2)
                               if p not in seen and p not in new and not origin.undirected.has_edge(*p)]
                sigs, decls = {}, None
                if name in PRIMARY:
                    decls = repo.decls(parent)
                    resolve = lean_index(decls)
                    sigs = {n: s for n in graph if (s := signature(blocks[n], decls, resolve))}
                for cohort, members in (("primary", PRIMARY), ("secondary", SECONDARY)):
                    if name not in members:
                        continue
                    if cohort == "primary":
                        positives = [p for _, p in events if p[0] in sigs and p[1] in sigs]
                        resolved += len(positives)
                        pool = [p for p in nonadjacent if p[0] in sigs and p[1] in sigs]
                    else:
                        positives, pool = [p for _, p in events], nonadjacent
                    picked, lost = match(origin, positives, pool, rngs[cohort])
                    dropped[cohort, name] += lost
                    for (a, b), label in picked:
                        assert not origin.undirected.has_edge(a, b) and (a, b) not in seen  # leak audit 2
                        f = origin.features(a, b)
                        if cohort == "primary":
                            f.update(lean_features(sigs[a], sigs[b]))
                        rows.append({"cohort": cohort, "project": name, "commit": commit, "parent": parent,
                                     "pair": [a, b], "label": label, "stratum": list(origin.stratum(a, b)),
                                     "texts": [f"{blocks[x].title} {blocks[x].text}" for x in (a, b)], **f})
            assert matched == set(by_commit), (name, "frozen events not replayed", set(by_commit) - matched)
            if name in PRIMARY:
                assert resolved == cohort_counts[name]["lean_resolved"], (name, resolved)
        except (OSError, ValueError, CalledProcessError, TimeoutError, AssertionError) as exc:
            errors[name] = f"{type(exc).__name__}: {exc}"
    return rows, dropped, errors


# ---------- model and metric ----------

def fit(X, y, *, intercept=True):
    """L2 logistic regression (optional unpenalized intercept), Newton's method."""
    X1 = np.hstack([np.ones((len(X), 1)), X]) if intercept else X
    w = np.zeros(X1.shape[1])
    penalty = np.full(X1.shape[1], LAMBDA)
    if intercept:
        penalty[0] = 0.0
    for _ in range(100):
        p = 1 / (1 + np.exp(-X1 @ w))
        grad = X1.T @ (p - y) + penalty * w
        hess = X1.T @ (X1 * (p * (1 - p))[:, None]) + np.diag(penalty)
        step = np.linalg.solve(hess, grad)
        w -= step
        if np.max(np.abs(step)) < 1e-8:
            break
    return w


def average_precision(scores, labels):
    """Tie-aware AP: sum over distinct thresholds of (recall gain) x precision."""
    order = np.argsort(-scores, kind="stable")
    s, y = scores[order], labels[order]
    total, ap, tp, k = y.sum(), 0.0, 0, 0
    while k < len(s):
        j = k
        while j < len(s) and s[j] == s[k]:
            j += 1
        gained = y[k:j].sum()
        tp += gained
        ap += gained / total * tp / j
        k = j
    return ap


def evaluate(rows, projects, models, labels=None, metric=None, sets=None, test_rows=None):
    """LOPO: {model: {project: {commit: metric}}}; juw.6 defaults are AP over MODELS."""
    metric, sets = metric or average_precision, sets or MODELS
    y_all = np.array([r["label"] for r in rows], float) if labels is None else labels
    proj = np.array([r["project"] for r in rows])
    commits = np.array([r["commit"] for r in rows])
    out = {}
    for model in models:
        X = np.array([[r[f] for f in sets[model]] for r in rows], float)
        out[model] = {}
        for held in projects:
            train, test = proj != held, proj == held
            if test_rows is not None:
                test &= test_rows
            mu, sd = X[train].mean(0), X[train].std(0)
            sd[sd == 0] = 1.0
            w = fit((X[train] - mu) / sd, y_all[train])
            scores = np.hstack([np.ones((test.sum(), 1)), (X[test] - mu) / sd]) @ w
            ys, cs = y_all[test], commits[test]
            per = {}
            for c in dict.fromkeys(cs):
                m = cs == c
                if 0 < ys[m].sum() < m.sum():
                    per[c] = metric(scores[m], ys[m])
            out[model][held] = per
    return out


def mean_ap(per_commit):
    return float(np.mean(list(per_commit.values()))) if per_commit else None


def delta(aps, a, b, projects):
    return {p: mean_ap(aps[a][p]) - mean_ap(aps[b][p]) for p in projects}


def cluster_ci(values, n=10000):
    rng, values = random.Random(SEED), list(values)
    draws = [float(np.mean(rng.choices(values, k=len(values)))) for _ in range(n)]
    return np.percentile(draws, [2.5, 97.5]).tolist()


def commit_ci(aps, a, b, project, n=10000):
    commits = sorted(aps[a][project])
    diffs = [aps[a][project][c] - aps[b][project][c] for c in commits]
    return cluster_ci(diffs, n) if diffs else None


def arm(rows, projects, models, primary_pair):
    aps = evaluate(rows, projects, models)
    a, b = primary_pair
    per_project = delta(aps, a, b, projects)
    return aps, {
        "per_project_ap": {m: {p: mean_ap(aps[m][p]) for p in projects} for m in models},
        "commits_scored": {p: len(aps[models[0]][p]) for p in projects},
        "delta": {f"{m}-M0": delta(aps, m, "M0", projects) for m in models if m != "M0"},
        "primary_delta": float(np.mean(list(per_project.values()))),
        "primary_ci": cluster_ci(per_project.values()),
        "commit_ci": {p: commit_ci(aps, a, b, p) for p in projects},
        "random_baseline_ap": {p: float(np.mean([sum(r["label"] for r in rows if r["commit"] == c) /
                                                 sum(1 for r in rows if r["commit"] == c)
                                                 for c in aps[models[0]][p]])) for p in projects},
    }


def permutation_null(rows, projects, n=1000, metric=None, sets=None, pair=("M1", "M0"), check_budget=None):
    rng = random.Random(SEED)
    by_commit = defaultdict(list)
    for i, r in enumerate(rows):
        by_commit[r["commit"]].append(i)
    labels = np.array([r["label"] for r in rows], float)
    null = []
    for _ in range(n):
        if check_budget is not None:
            check_budget()
        shuffled = labels.copy()
        for idx in by_commit.values():
            vals = [labels[i] for i in idx]
            rng.shuffle(vals)
            shuffled[idx] = vals
        aps = evaluate(rows, projects, pair, shuffled, metric, sets)
        null.append(float(np.mean(list(delta(aps, *pair, projects).values()))))
    return null


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "mathgraph-data")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--embed-cache", action="store_true",
                        help="instead of scoring, write a bge-small cache (npz at --out) of every labeled "
                             "statement at every replayed origin of all cohort histories")
    args = parser.parse_args()
    if args.embed_cache:
        texts = set()
        for name, path, tip in histories(args.data.resolve()):
            if not any(True for _ in Repo(str(path)).blobs(tip, ".tex", ("blueprint/src",))):
                continue
            for _, _, _, blocks, _, _ in replay(path, tip, time.monotonic() + BUDGET):
                texts |= {f"{b.title} {b.text}" for b in blocks.values()}
            print(name, len(texts), flush=True)
        encoder = Encoder(str(args.out))
        encoder(sorted(texts))
        encoder.save()
        return
    if hashlib.sha256(PREREG.read_bytes()).hexdigest() != PROTOCOL:
        parser.error("registered protocol digest mismatch")
    deadline = time.monotonic() + BUDGET
    rows, dropped, errors = build_rows(args.data.resolve(), deadline)

    encoder = Encoder()
    texts = sorted({t for r in rows for t in r["texts"]})
    vectors = dict(zip(texts, encoder(texts)))
    for r in rows:
        r["text_cos"] = float(vectors[r["texts"][0]] @ vectors[r["texts"][1]])
        del r["texts"]
    rows_path = args.out.with_name("juw6-rows.jsonl")
    with open(rows_path, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    rows_sha = hashlib.sha256(rows_path.read_bytes()).hexdigest()
    print("rows", len(rows), rows_sha, flush=True)

    primary = [r for r in rows if r["cohort"] == "primary"]
    kept = Counter(r["project"] for r in primary if r["label"])
    qualifying = [p for p in PRIMARY if kept[p] >= 10]
    result = {"protocol_sha256": PROTOCOL, "rows_sha256": rows_sha, "errors": errors,
              "positives_kept": {c: dict(Counter(r["project"] for r in rows if r["cohort"] == c and r["label"]))
                                 for c in ("primary", "secondary")},
              "controls": {c: dict(Counter(r["project"] for r in rows if r["cohort"] == c and not r["label"]))
                           for c in ("primary", "secondary")},
              "positives_dropped_no_control": {f"{c}/{p}": n for (c, p), n in dropped.items()}}
    if errors or time.monotonic() >= deadline or len(qualifying) < 4 or sum(kept[p] for p in qualifying) < 100:
        result["verdict"] = "INCONCLUSIVE"
    else:
        _, result["primary"] = arm(primary, PRIMARY, ("M0", "MT", "ML", "M1"), ("M1", "M0"))
        secondary = [r for r in rows if r["cohort"] == "secondary"]
        _, result["secondary"] = arm(secondary, SECONDARY, ("M0", "MT"), ("MT", "M0"))
        null = permutation_null(primary, PRIMARY)
        result["permutation_null"] = {"n": len(null), "percentiles_2.5_50_97.5": np.percentile(null, [2.5, 50, 97.5]).tolist(),
                                      "p_ge_observed": sum(v >= result["primary"]["primary_delta"] for v in null) / len(null)}
        d, ci = result["primary"]["primary_delta"], result["primary"]["primary_ci"]
        result["verdict"] = "SURVIVE" if d >= 0.05 and ci[0] > 0 else "KILL"
        result["elapsed_within_budget"] = time.monotonic() < deadline
    args.out.write_text(json.dumps(result, indent=2) + "\n")
    print(result["verdict"], json.dumps({k: result.get(k) for k in ("errors", "positives_kept")}), flush=True)


if __name__ == "__main__":
    main()

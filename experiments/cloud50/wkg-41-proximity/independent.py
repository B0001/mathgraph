#!/usr/bin/env python3
"""Blind gate-8 cross-check for mathgraph-4jn: does undirected residual proximity account for
the wkg.41 matched-set gain of the directed diffusion residual?

Written from preregistration.md (frozen in 9afe2b0) without reading this directory's run.py,
test_proximity.py, result.json or README.md. From the parent harness
experiments/cloud50/wkg-41/run.py it uses only load, split, match, scores and constants. The
matched-set assembly, d_U, the tie-aware AP, the strata, the histogram, the reproduction check
and the verdict are written here. From the checkout root:

    PYTHONHASHSEED=0 MATHGRAPH_DATA=$PWD/mathgraph-data \\
      uv run --locked python experiments/cloud50/wkg-41-proximity/independent.py OUT.json
"""
import os

for _var in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ.setdefault(_var, "1")

import hashlib
import importlib.util
import itertools
import json
import random
import sys
import time
from collections import Counter, deque
from pathlib import Path

import networkx as nx
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
PARENT = ROOT / "experiments" / "cloud50" / "wkg-41"
PINS = {  # preregistration.md "Pinned files": logged here, enforced by run.py's gate 1
    "experiments/cloud50/wkg-41/run.py": "e89fef7165329322fba82f442eea5332d4fbb685dada554b8f9296c60850263c",
    "experiments/cloud50/wkg-41/result.json": "37f9fa79d3b7f7a10aeba04ce9c1ce5dcbc7ed7ca81f3e034826737cb255747a",
    "mathgraph/discovery/ablation_bench.py": "3552739012515822ed1b82df95a73b498c481de3b9296f235e582100abf00d8b",
}
PROX, MARGIN, REQUIRED, TOL = "undirected_proximity", 0.05, 4, 1e-12
BINS = ("2", "3", "4", ">=5", "disconnected")


def expected_ap(score, label):
    """Exact expected AP over uniformly random orders inside ties of numpy.round(score, 12),
    higher scores first.

    Linearity of expectation: a tied block of n items holding p positives comes after `seen`
    items holding `hits` positives. Its j-th slot is a positive with probability p/n; given
    that, each of the j - 1 slots before it in the block is a positive with probability
    (p - 1)/(n - 1). So the slot adds (p/n)(hits + 1 + (j - 1)(p - 1)/(n - 1)) / (seen + j) to
    the expected sum of precisions at positives, which AP divides by the number of positives."""
    s = np.round(np.asarray(score, dtype=float), 12)
    y = np.asarray(label, dtype=int)
    total, seen, hits = 0.0, 0, 0
    for v in sorted(set(s.tolist()), reverse=True):
        block = s == v
        n, p = int(block.sum()), int(y[block].sum())
        if p:
            c = (p - 1) / (n - 1) if n > 1 else 0.0
            total += p / n * sum((hits + 1 + (j - 1) * c) / (seen + j) for j in range(1, n + 1))
        seen, hits = seen + n, hits + p
    assert hits, "AP is undefined without a positive"
    return total / hits


def brute_ap(score, label):
    """Mean AP over every ordering that never ranks a lower rounded score above a higher one."""
    s = np.round(np.asarray(score, dtype=float), 12)
    aps = []
    for o in itertools.permutations(range(len(s))):
        if all(s[a] >= s[b] for a, b in zip(o, o[1:])):
            hits = list(itertools.accumulate(label[i] for i in o))
            aps.append(sum(h / k for k, (h, i) in enumerate(zip(hits, o), 1) if label[i]) / hits[-1])
    return sum(aps) / len(aps)


def undirected_distances(res, sources):
    """Breadth-first hop counts from each source in U, the residual graph without directions."""
    adj = {x: set() for x in res}
    for a, b in res.edges():
        adj[a].add(b)
        adj[b].add(a)
    out = {}
    for src in sources:
        dist, queue = {src: 0}, deque([src])
        while queue:
            x = queue.popleft()
            for y in adj[x]:
                if y not in dist:
                    dist[y] = dist[x] + 1
                    queue.append(y)
        out[src] = dist
    return out


def self_check():
    """Expected AP against brute force on 400 small vectors with heavy ties, and BFS against
    Floyd-Warshall on 100 small random DAGs with isolated vertices."""
    assert expected_ap([1, 0], [0, 1]) == 0.5 and expected_ap([0, 0], [1, 0]) == 0.75
    rng = random.Random(20261204)
    pool = (0.0, 0.3, 0.1 + 0.2, 1.0, 1.0 + 1e-13, 2.0)  # 0.1 + 0.2 and 1 + 1e-13 tie after rounding
    for _ in range(400):
        n = rng.randint(1, 6)
        y = [rng.randint(0, 1) for _ in range(n)]
        y[rng.randrange(n)] = 1
        x = [rng.choice(pool) for _ in range(n)]
        assert abs(expected_ap(x, y) - brute_ap(x, y)) <= 1e-12, (x, y)
    for _ in range(100):
        n = rng.randint(1, 8)
        G = nx.DiGraph()
        G.add_nodes_from(range(n))
        G.add_edges_from((a, b) for a in range(n) for b in range(a + 1, n) if rng.random() < 0.25)
        D = np.full((n, n), np.inf)
        np.fill_diagonal(D, 0)
        for a, b in G.edges():
            D[a, b] = D[b, a] = 1
        for k in range(n):
            D = np.minimum(D, D[:, [k]] + D[[k], :])
        dist = undirected_distances(G, range(n))
        assert all(dist[a].get(b, np.inf) == D[a, b] for a in range(n) for b in range(n))


def seed_row(par, G, seed):
    """One project-seed: C_matched, its four score vectors, APs and strata, and d_U bins."""
    res, masked, cands, key, reach = par.split(G, seed)
    groups, unmatched = par.match(res, cands, key, reach, masked)
    at = {c: i for i, c in enumerate(cands)}
    hidden = set(masked)
    pairs, label, stratum = [], [], []
    for e, ctl in groups.items():
        assert e in hidden and len(ctl) == par.M and not hidden & set(ctl)
        assert {reach[at[c]] for c in ctl} == {reach[at[e]]}, "a control left its positive's stratum"
        pairs += [e, *ctl]
        label += [1] + [0] * len(ctl)
        stratum += [reach[at[e]]] * (1 + len(ctl))
    idx = np.array([at[c] for c in pairs], dtype=int)
    S = par.scores(res, cands, reach, (par.PRIMARY, par.BASELINE, "random"))
    dist = undirected_distances(res, {u for u, _ in pairs})
    d = [dist[u].get(v) for u, v in pairs]  # None: disconnected in U
    assert all(x is None or x >= 2 for x in d), "a candidate pair is adjacent in U"
    sc = {par.PRIMARY: S[par.PRIMARY][idx], PROX: np.array([0.0 if x is None else 1.0 / x for x in d]),
          par.BASELINE: S[par.BASELINE][idx], "random": S["random"][idx]}
    y, r = np.array(label), np.array(stratum)

    def aps(keep):
        return {m: expected_ap(v[keep], y[keep]) for m, v in sc.items()}

    row = {"seed": seed, "masked": len(masked), "evaluable": len(groups), "unmatched": len(unmatched),
           "ap": aps(np.ones(len(y), dtype=bool)),
           "strata": {str(k): {"positives": int(y[r == k].sum()), "ap": aps(r == k)}
                      for k in (0, 1) if (r == k).any()}}
    bins = ["disconnected" if x is None else str(x) if x <= 4 else ">=5" for x in d]
    identity_bad = int(sum((a > 0) != (x == 2) for a, x in zip(sc[par.BASELINE], d)))
    return row, Counter(zip(stratum, label, bins)), identity_bad


def evaluate(par, graphs, parent):
    """Score every project-seed, check it against the parent's per-seed rows, apply the decision rule."""
    projects, mismatches, worst_gap, identity_bad, t0 = {}, [], 0.0, 0, time.monotonic()
    for name, G in graphs.items():
        rows, hist = [], Counter()
        for s in par.SEEDS:
            row, h, bad = seed_row(par, G, s)
            rows.append(row)
            hist.update(h)
            identity_bad += bad
        least = min(r["evaluable"] for r in rows)
        status = "EVALUABLE" if least >= par.MIN_POSITIVES else "INCONCLUSIVE"
        delta = float(np.mean([r["ap"][par.PRIMARY] - r["ap"][PROX] for r in rows]))
        projects[name] = {
            "status": status, "delta_ap_vs_proximity": delta,
            "supports": status == "EVALUABLE" and delta >= MARGIN, "per_seed": rows,
            "distance_histogram": {str(k): {kind: {b: hist[k, lab, b] for b in BINS}
                                            for kind, lab in (("positive", 1), ("control", 0))}
                                   for k in (0, 1) if any(t[0] == k for t in hist)}}
        for row, old in zip(rows, parent[name]["per_seed"], strict=True):
            gap = max(abs(row["ap"][m] - old["ap_" + m]) for m in (par.PRIMARY, par.BASELINE))
            worst_gap = max(worst_gap, gap)
            if gap > TOL or any(row[k] != old[k] for k in ("seed", "masked", "evaluable", "unmatched")):
                mismatches.append([name, row["seed"]])
        print(f"{name}: {status} min_evaluable={least} delta_ap_vs_proximity={delta:+.6f} "
              f"supports={projects[name]['supports']} t={time.monotonic() - t0:.0f}s", flush=True)
    evaluable = [p for p, x in projects.items() if x["status"] == "EVALUABLE"]
    supporting = sum(x["supports"] for x in projects.values())
    same_set = set(evaluable) == {p for p, x in parent.items() if x["status"] == "EVALUABLE"}
    verdict = ("INCONCLUSIVE" if mismatches or not same_set
               else "SUPPORTED" if supporting >= REQUIRED else "NOT SUPPORTED")
    print(f"reproduction: {len(mismatches)} mismatched project-seeds, largest diffusion/Adamic-Adar AP gap "
          f"{worst_gap:.3g}; evaluable set {'matches' if same_set else 'DIFFERS FROM'} the parent's; "
          f"identity (AA > 0 iff d_U = 2) violations on matched pairs: {identity_bad}", flush=True)
    return {"projects": projects, "reproduction_mismatches": mismatches, "evaluable": evaluable,
            "supporting_projects": supporting, "verdict": verdict}


def main():
    self_check()
    print("self-check: expected AP equals the brute-force mean on 400 tied vectors; "
          "BFS equals Floyd-Warshall on 100 DAGs", flush=True)
    for rel, pin in PINS.items():
        got = hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()
        print(f"{rel}: sha256 {got} {'matches' if got == pin else 'DIFFERS FROM'} the preregistered pin")
    spec = importlib.util.spec_from_file_location("wkg41_parent_independent", PARENT / "run.py")
    par = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(par)
    assert (par.PRIMARY, par.BASELINE) == ("directed_diffusion_residual", "adamic_adar")
    print(f"parent harness loaded as {par.__name__}; ablation_bench imported from {par.ab.__file__}")
    raw = (Path(os.environ["MATHGRAPH_DATA"]) / par.INPUT).read_bytes()
    if hashlib.sha256(raw).hexdigest() != par.INPUT_SHA:
        raise SystemExit(f"{par.INPUT}: SHA-256 differs from the frozen input's")
    graphs = par.load(json.loads(raw)["projects"])
    parent = json.loads((PARENT / "result.json").read_text())["projects"]
    report = evaluate(par, graphs, parent)
    Path(sys.argv[1]).write_text(json.dumps(report, indent=1) + "\n")
    print(f"{report['verdict']}: {report['supporting_projects']} supporting / "
          f"{len(report['evaluable'])} evaluable projects -> {sys.argv[1]}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Diamond cycle quotient vs raw cycle rank under shortcut augmentation (mathgraph-wkg.29)."""

import hashlib
import json
import os
import platform
import random
import resource
import subprocess
import sys
import time
from collections import Counter
from itertools import combinations
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROTOCOL_SHA = "ac6654bb5e7fe2c802f4bf1c8c8c2dee9ba6b8871c8875b2856981700e9dc139"
REPRODUCTION = 'MATHGRAPH_ARTIFACT_DIR="$(mktemp -d)" uv run python experiments/cloud50/wkg-29/run.py'
SEEDS = range(128)
SAMPLES = 16
SMALL_N = 5
SECONDS = 1500
MEMORY = 4 * 1024**3


# --- GF(2) invariants ------------------------------------------------------

def insert(basis, row):
    while row:
        pivot = row.bit_length() - 1
        if pivot not in basis:
            basis[pivot] = row
            return
        row ^= basis[pivot]


def rank(rows):
    basis = {}
    for row in rows:
        insert(basis, row)
    return len(basis)


def components(n, edges):
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, b in edges:
        parent[find(a)] = find(b)
    return sum(find(x) == x for x in range(n))


def children_of(n, edges):
    children = [[] for _ in range(n)]
    for a, b in sorted(edges):
        children[a].append(b)
    return children


def raw(n, edges):
    """Undirected cycle rank |E| - |V| + c."""
    return len(edges) - n + components(n, edges)


def quotient(n, edges):
    """dim Z1 modulo the span of triangle and square (commutative diamond) boundaries."""
    index = {e: 1 << i for i, e in enumerate(sorted(edges))}
    children = children_of(n, edges)
    basis, reps = {}, {}
    for a, b in sorted(edges):
        for c in children[b]:
            path = index[a, b] | index[b, c]
            if (a, c) in index:
                insert(basis, path | index[a, c])
            else:
                insert(basis, path ^ reps.setdefault((a, c), path))
    return raw(n, edges) - len(basis)


def oracle(n, edges):
    """Path-homology beta1 via dim d(Omega2) = rank D - rank F over all ordered pairs."""
    children = children_of(n, edges)
    rows, column = {}, 1
    for a, b in sorted(edges):
        for c in children[b]:
            for pair in ((a, b), (b, c), (a, c)):
                rows[pair] = rows.get(pair, 0) | column
            column <<= 1
    boundary = rank(rows.values()) - rank(r for p, r in rows.items() if p not in edges)
    return raw(n, edges) - boundary


def reach(n, edges):
    children = children_of(n, edges)
    out = []
    for u in range(n):
        seen, stack = set(), list(children[u])
        while stack:
            v = stack.pop()
            if v not in seen:
                seen.add(v)
                stack.extend(children[v])
        out.append(seen)
    return out


def closure(n, edges):
    return frozenset((u, v) for u, vs in enumerate(reach(n, edges)) for v in vs)


def order_h1(n, edges):
    """beta1 of the order complex of the reachability poset = quotient of the closure."""
    return quotient(n, closure(n, edges))


def shortcuts(n, edges):
    return sorted((u, v) for u, vs in enumerate(reach(n, edges)) for v in vs
                  if (u, v) not in edges)


def distance(n, edges, u, v):
    children, frontier, d = children_of(n, edges), {u}, 0
    while frontier:
        if v in frontier:
            return d
        frontier, d = {c for x in frontier for c in children[x]}, d + 1
    return None


# --- Families --------------------------------------------------------------

def grid(seed):
    rng = random.Random(seed)
    w, h, k = rng.randint(5, 8), rng.randint(5, 8), rng.randint(1, 3)
    holes = []
    for _ in range(200):
        if len(holes) == k:
            break
        p = (rng.randint(1, w - 2), rng.randint(1, h - 2))
        if all(max(abs(p[0] - q[0]), abs(p[1] - q[1])) > 1 for q in holes):
            holes.append(p)
    cells = [(i, j) for i in range(w) for j in range(h) if (i, j) not in holes]
    label = {c: x for x, c in enumerate(cells)}
    edges = frozenset((label[i, j], label[t]) for i, j in cells
                      for t in ((i + 1, j), (i, j + 1)) if t in label)
    params = {"W": w, "H": h, "k_drawn": k, "holes": holes}
    return rng, len(cells), edges, len(holes), params


def layered(seed):
    rng = random.Random(1000 + seed)
    p = 0.35 if seed % 2 == 0 else 0.6
    widths = [rng.randint(2, 4) for _ in range(rng.randint(4, 6))]
    starts = [sum(widths[:i]) for i in range(len(widths))]
    edges = frozenset((starts[l] + a, starts[l + 1] + b)
                      for l in range(len(widths) - 1)
                      for a in range(widths[l]) for b in range(widths[l + 1])
                      if rng.random() < p)
    n = sum(widths)
    return rng, n, edges, order_h1(n, edges), {"widths": widths, "p": p}


FAMILIES = {"punctured_grid": grid, "layered_dag": layered}


# --- Witness minimisation and small exhaustive domain ----------------------

def changes(n, edges, e):
    return quotient(n, edges | {e}) != quotient(n, edges)


def minimise(n, edges, e):
    u, v = e
    current = set(edges)
    for f in sorted(edges):
        trial = frozenset(current - {f})
        if v in reach(n, trial)[u] and changes(n, trial, e):
            current = set(trial)
    used = sorted({x for f in current | {e} for x in f})
    relabel = {x: i for i, x in enumerate(used)}
    base = sorted((relabel[a], relabel[b]) for a, b in current)
    added = (relabel[u], relabel[v])
    m = len(used)
    return {"n": m, "base_edges": base, "shortcut": list(added),
            "q_before": quotient(m, frozenset(base)),
            "q_after": quotient(m, frozenset(base) | {added}),
            "r_before": raw(m, frozenset(base)), "r_after": raw(m, frozenset(base) | {added})}


def small_domain(n_max=SMALL_N):
    out = {}
    for n in range(n_max + 1):
        pairs = list(combinations(range(n), 2))
        stats = Counter()
        for mask in range(1 << len(pairs)):
            edges = frozenset(p for i, p in enumerate(pairs) if mask >> i & 1)
            stats["graphs"] += 1
            q0 = quotient(n, edges)
            stats["oracle_mismatch"] += q0 != oracle(n, edges)
            for e in shortcuts(n, edges):
                stats["shortcuts"] += 1
                stats["raw_changes"] += raw(n, edges | {e}) != raw(n, edges)
                stats["q_changes"] += quotient(n, edges | {e}) != q0
        out[n] = dict(stats)
    return out


# --- Scoring ---------------------------------------------------------------

def peak_rss():
    scale = 1 if sys.platform == "darwin" else 1024
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * scale


def git_sha():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=HERE, text=True).strip()
    except Exception as error:  # noqa: BLE001
        return f"unavailable: {error}"


def score_family(name, make, log, deadline, errors):
    t = Counter()
    by_distance = Counter()
    first = None
    for seed in SEEDS:
        if time.monotonic() > deadline:
            errors.append(f"{name}: wall budget reached at seed {seed}")
            break
        rng, n, edges, truth, params = make(seed)
        cuts = shortcuts(n, edges)
        sample = rng.sample(cuts, min(SAMPLES, len(cuts)))
        q0, r0, h0 = quotient(n, edges), raw(n, edges), order_h1(n, edges)
        t["instances"] += 1
        t["instances_with_shortcuts"] += bool(sample)
        t["base_q_equals_truth"] += q0 == truth
        t["base_r_equals_truth"] += r0 == truth
        t["closure_q_equals_truth"] += h0 == truth  # h is computed as q(T)
        t["oracle_mismatch"] += q0 != oracle(n, edges)
        t["closure_oracle_mismatch"] += h0 != oracle(n, closure(n, edges))
        # relabeling: base invariants and the first sampled shortcut
        perm = list(range(n))
        random.Random(2000 + seed).shuffle(perm)
        pe = frozenset((perm[a], perm[b]) for a, b in edges)
        checks = [(raw, edges, pe), (quotient, edges, pe), (order_h1, edges, pe)]
        if sample:
            u, v = sample[0]
            checks += [(f, edges | {(u, v)}, pe | {(perm[u], perm[v])}) for f in (raw, quotient)]
        t["relabel_mismatch"] += any(f(n, a) != f(n, b) for f, a, b in checks)
        for index, e in enumerate(sample):
            aug = edges | {e}
            q1, r1 = quotient(n, aug), raw(n, aug)
            o1 = oracle(n, aug)
            d = distance(n, edges, *e)
            row = {"family": name, "seed": seed, "sample": index, "n": n, "m": len(edges),
                   "shortcut": e, "distance": d, "truth": truth, "q0": q0, "q1": q1,
                   "r0": r0, "r1": r1, "h": h0, "oracle1": o1, **params}
            log.write(json.dumps(row) + "\n")
            t["shortcuts"] += 1
            t["raw_changes"] += r1 != r0
            t["q_changes"] += q1 != q0
            t["q_increases"] += q1 > q0
            t["q_decreases"] += q1 < q0
            t["oracle_mismatch"] += q1 != o1
            t["after_q_equals_truth"] += q1 == truth
            t["after_r_equals_truth"] += r1 == truth
            t["after_h_equals_truth"] += h0 == truth
            by_distance[d, q1 != q0] += 1
            if q1 != q0 and first is None:
                first = {"family": name, "seed": seed, "sample": index, "n": n,
                         "base_edges": sorted(edges), "shortcut": list(e),
                         "q_before": q0, "q_after": q1, "truth": truth, **params}
    t["peak_rss_bytes"] = peak_rss()
    dist = {f"{d}": {"unchanged": by_distance[d, False], "changed": by_distance[d, True]}
            for d in sorted({d for d, _ in by_distance})}
    return dict(t), dist, first


def main():
    started = time.monotonic()
    deadline = started + SECONDS
    errors = []
    try:
        resource.setrlimit(resource.RLIMIT_AS, (MEMORY, MEMORY))
        memory_cap = "RLIMIT_AS set"
    except (ValueError, OSError) as error:
        memory_cap = f"not enforced: {error}"
    protocol = hashlib.sha256((HERE / "preregistration.md").read_bytes()).hexdigest()
    if protocol != PROTOCOL_SHA:
        sys.exit(f"preregistration hash {protocol} != frozen {PROTOCOL_SHA}")
    artifacts = Path(os.environ.get("MATHGRAPH_ARTIFACT_DIR") or HERE / "artifacts")
    artifacts.mkdir(parents=True, exist_ok=True)

    small = small_domain()
    families, firsts = {}, {}
    with open(artifacts / "cases.jsonl", "w") as log:
        for name, make in FAMILIES.items():
            totals, dist, first = score_family(name, make, log, deadline, errors)
            families[name] = {"totals": totals, "post_hoc_by_shortest_path_length": dist}
            firsts[name] = first

    first = next((f for f in firsts.values() if f), None)
    witness = None
    if first:
        witness = minimise(first["n"], frozenset(map(tuple, first["base_edges"])),
                           tuple(first["shortcut"]))
        verified = changes(witness["n"], frozenset(map(tuple, witness["base_edges"])),
                           tuple(witness["shortcut"]))
        witness["verified_q_changes"] = verified
        if not verified:
            errors.append("minimised witness does not reproduce")

    checks_ok = all(f["totals"]["oracle_mismatch"] == 0 and f["totals"]["closure_oracle_mismatch"] == 0
                    and f["totals"]["relabel_mismatch"] == 0 for f in families.values())
    checks_ok &= all(s["oracle_mismatch"] == 0 for s in small.values())
    complete = all(f["totals"]["instances"] == len(SEEDS) for f in families.values())
    has_cuts = all(f["totals"].get("shortcuts", 0) > 0 for f in families.values())
    passes = [f["totals"].get("q_changes", 0) < f["totals"].get("raw_changes", 0)
              for f in families.values()]
    if errors or not checks_ok or not complete or not has_cuts:
        verdict = "INCONCLUSIVE"
    elif all(passes):
        verdict = "PASS"
    else:
        verdict = "FAIL"

    result = {
        "bead": "mathgraph-wkg.29",
        "verdict": verdict,
        "verdict_scope": "empirical on 128 seeded instances per family; small domain exhaustive for n<=5",
        "strict_reachability_invariance": first is None,
        "first_false_invariance_witness": first,
        "minimised_witness": witness,
        "families": families,
        "small_domain_exhaustive": small,
        "settings": {"seeds": [SEEDS.start, SEEDS.stop - 1], "samples_per_instance": SAMPLES,
                     "small_n_max": SMALL_N, "wall_seconds": SECONDS, "memory_bytes": MEMORY,
                     "memory_cap": memory_cap},
        "errors": errors,
        "provenance": {"checkout": git_sha(), "protocol_sha256": protocol,
                       "run_py_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                       "python": sys.version, "platform": platform.platform(),
                       "packages": "stdlib only", "reproduction": REPRODUCTION,
                       "artifacts": str(artifacts),
                       "elapsed_seconds": round(time.monotonic() - started, 2),
                       "peak_rss_bytes": peak_rss()},
    }
    text = json.dumps(result, indent=2, default=list) + "\n"
    (HERE / "result.json").write_text(text)
    (artifacts / "result.json").write_text(text)
    print(json.dumps({"verdict": verdict,
                      **{k: {x: v["totals"].get(x) for x in ("shortcuts", "raw_changes", "q_changes")}
                         for k, v in families.items()}}, indent=2))


if __name__ == "__main__":
    main()

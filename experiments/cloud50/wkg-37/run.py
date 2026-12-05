#!/usr/bin/env python3
"""Directed edit distance: degree-histogram vs condensation-poset lower bounds.

Protocol: preregistration.md in this directory. Standard library only.
A digraph is (n, arcs) with vertices 0..n-1 and arcs a frozenset of (u, v), u != v.
"""
from fractions import Fraction
import hashlib
from itertools import combinations, permutations
import json
import os
from pathlib import Path
import platform
from random import Random
import resource
import signal
from statistics import median
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
WALL_SECONDS = 1_500
MEMORY_BYTES = 4 * 1024**3
MAX_N = 7
FAMILIES = ("planted_general", "planted_dag", "random_control")
SEEDS = range(128)
MIN_ELIGIBLE = 40
THRESHOLD = Fraction(1, 10)
COMMAND = 'MATHGRAPH_ARTIFACT_DIR="$(mktemp -d)" uv run python experiments/cloud50/wkg-37/run.py'


class Budget(Exception):
    pass


def bit(u, v):
    return 1 << (u * 8 + v)  # ponytail: stride 8 caps n at 8; exact search caps at 7 anyway


def mask(arcs):
    return sum(bit(u, v) for u, v in arcs)


def exact(g, h):
    """Lemma 1: |dn| + min over bijections of padded arc symmetric difference."""
    (ng, ag), (nh, ah) = g, h
    n = max(ng, nh)
    if n > MAX_N:
        raise ValueError(f"n={n} exceeds exact-search cap {MAX_N}")
    target, arcs = mask(ah), tuple(ag)
    best = len(ag) + len(ah)
    for p in permutations(range(n)):
        m = 0
        for u, v in arcs:
            m |= bit(p[u], p[v])
        best = min(best, (m ^ target).bit_count())
    return abs(ng - nh) + best


def degrees(g, n):
    out, inn = [0] * n, [0] * n
    for u, v in g[1]:
        out[u] += 1
        inn[v] += 1
    return sorted(out), sorted(inn)


def motif(g, n):
    """(weak components, source SCCs, sink SCCs) of g padded to n vertices."""
    succ = [0] * n
    for u, v in g[1]:
        succ[u] |= 1 << v
    reach = [succ[i] | 1 << i for i in range(n)]
    for k in range(n):
        for i in range(n):
            if reach[i] >> k & 1:
                reach[i] |= reach[k]
    pred = [sum(1 << j for j in range(n) if reach[j] >> i & 1) for i in range(n)]
    sccs = {reach[i] & pred[i] for i in range(n)}
    # A source SCC is reached only from itself; a sink SCC reaches only itself.
    sources = sum(1 for c in sccs if pred[(c & -c).bit_length() - 1] == c)
    sinks = sum(1 for c in sccs if reach[(c & -c).bit_length() - 1] == c)
    weak = list(range(n))

    def find(x):
        while weak[x] != x:
            weak[x] = weak[weak[x]]
            x = weak[x]
        return x

    for u, v in g[1]:
        weak[find(u)] = find(v)
    return len({find(i) for i in range(n)}), sources, sinks


def bounds(g, h):
    """Return (B, C, R, active R components) per preregistration."""
    n = max(g[0], h[0])
    dn = abs(g[0] - h[0])
    (og, ig), (oh, ih) = degrees(g, n), degrees(h, n)
    d_out = sum(abs(a - b) for a, b in zip(og, oh))
    d_in = sum(abs(a - b) for a, b in zip(ig, ih))
    parts = [abs(a - b) for a, b in zip(motif(g, n), motif(h, n))]
    r = max(parts)
    active = [name for name, x in zip("wst", parts) if x == r and r > 0]
    return dn + max(d_out, d_in), dn + max(d_out, d_in, r), r, active


def relabel(g, perm):
    return g[0], frozenset((perm[u], perm[v]) for u, v in g[1])


def all_labeled(n):
    pairs = [(u, v) for u in range(n) for v in range(n) if u != v]
    for bits in range(1 << len(pairs)):
        yield n, frozenset(p for i, p in enumerate(pairs) if bits >> i & 1)


def canonical(g):
    return min(mask(relabel(g, p)[1]) for p in permutations(range(g[0])))


def classes(max_n):
    """One representative per isomorphism class on 0..max_n vertices."""
    reps = []
    for n in range(max_n + 1):
        seen = {}
        for g in all_labeled(n):
            seen.setdefault(canonical(g), g)
        reps += [seen[k] for k in sorted(seen)]
    return reps


def lemma2_check(max_n):
    """Every arc toggle of every labeled digraph moves w, s, t by <= 1."""
    checked, violations = 0, []
    for n in range(2, max_n + 1):
        for g in all_labeled(n):
            base = motif(g, n)
            for u, v in permutations(range(n), 2):
                toggled = (n, g[1] ^ {(u, v)})
                checked += 1
                if any(abs(a - b) > 1 for a, b in zip(base, motif(toggled, n))):
                    violations.append({"n": n, "arcs": sorted(g[1]), "toggle": [u, v]})
    return checked, violations


def generate(family, seed):
    """Return (G, H, planted k or None)."""
    rng = Random(f"{family}:{seed}")

    def random_graph(dag):
        n, p = rng.randint(4, MAX_N), rng.uniform(0.15, 0.5)
        pairs = combinations(range(n), 2) if dag else permutations(range(n), 2)
        return n, frozenset(e for e in pairs if rng.random() < p)

    if family == "random_control":
        return random_graph(False), random_graph(False), None
    dag = family == "planted_dag"
    g = random_graph(dag)
    verts, arcs, k = list(range(g[0])), set(g[1]), rng.randint(1, 8)
    for _ in range(k):
        r = rng.random()
        isolated = sorted(v for v in verts if all(v not in a for a in arcs))
        if r < 0.1 and len(verts) < MAX_N:
            verts.append(max(verts) + 1)
        elif r < 0.2 and len(verts) > 4 and isolated:
            verts.remove(rng.choice(isolated))
        else:
            pair = rng.sample(verts, 2)
            arc = tuple(sorted(pair)) if dag else tuple(pair)  # ids grow in creation order
            arcs ^= {arc}
    perm = list(range(len(verts)))
    rng.shuffle(perm)
    index = {v: perm[i] for i, v in enumerate(verts)}
    return g, (len(verts), frozenset((index[u], index[v]) for u, v in arcs)), k


def edges(g):
    return {"n": g[0], "arcs": sorted(map(list, g[1]))}


def score_pair(g, h):
    d = exact(g, h)
    b, c, r, active = bounds(g, h)
    return {"d": d, "B": b, "C": c, "R": r, "active": active}


def check_memory():
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    rss *= 1 if sys.platform == "darwin" else 1024
    if rss > MEMORY_BYTES:
        raise Budget(f"peak RSS {rss} exceeds {MEMORY_BYTES}")
    return rss


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def frac(x):
    return {"value": float(x), "exact": str(x)}


def summarize(rows):
    eligible = [r for r in rows if r["d"] - r["B"] > 0]
    out = {"pairs": len(rows), "eligible": len(eligible)}
    if not eligible:
        return out
    gb = [r["d"] - r["B"] for r in eligible]
    gc = [r["d"] - r["C"] for r in eligible]
    mb, mc = Fraction(median(gb)), Fraction(median(gc))
    out.update(
        median_gap_baseline=float(mb),
        median_gap_candidate=float(mc),
        median_gap_reduction=frac(1 - mc / mb),
        per_pair_median_relative_reduction=float(
            median(Fraction(b - c, b) for b, c in zip(gb, gc))),
        fraction_candidate_above_baseline=frac(
            Fraction(sum(r["C"] > r["B"] for r in eligible), len(eligible))),
        mean_gap_baseline=float(Fraction(sum(gb), len(gb))),
        mean_gap_candidate=float(Fraction(sum(gc), len(gc))),
        active_components={k: sum(k in r["active"] and r["C"] > r["B"] for r in eligible)
                           for k in "wst"},
    )
    return out


def main():
    started = time.monotonic()
    artifact_dir = Path(os.environ["MATHGRAPH_ARTIFACT_DIR"])
    artifact_dir.mkdir(parents=True, exist_ok=True)
    try:
        resource.setrlimit(resource.RLIMIT_AS, (MEMORY_BYTES, MEMORY_BYTES))
        rlimit = "set"
    except (ValueError, OSError) as exc:
        rlimit = f"unavailable: {type(exc).__name__}: {exc}"

    def alarm(*_):
        raise Budget(f"wall limit {WALL_SECONDS}s")

    signal.signal(signal.SIGALRM, alarm)
    signal.alarm(WALL_SECONDS)

    result = {
        "bead": "mathgraph-wkg.37",
        "checkout": subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True,
                                   text=True, cwd=HERE).stdout.strip(),
        "dirty_paths": subprocess.run(["git", "status", "--porcelain"], capture_output=True,
                                      text=True, cwd=HERE).stdout.splitlines(),
        "protocol_sha256": sha256(HERE / "preregistration.md"),
        "code_sha256": sha256(__file__),
        "python": sys.version,
        "platform": platform.platform(),
        "packages": "standard library only",
        "command": COMMAND,
        "settings": {"families": FAMILIES, "seeds": [0, 127], "max_n": MAX_N,
                     "planted_ops": [1, 8], "density": [0.15, 0.5], "n_range": [4, 7],
                     "exhaustive_max_n": 4, "lemma2_max_n": 4,
                     "wall_seconds": WALL_SECONDS, "memory_bytes": MEMORY_BYTES,
                     "min_eligible": MIN_ELIGIBLE, "threshold": str(THRESHOLD)},
        "rlimit_as": rlimit,
        "errors": [],
        "kills": [],
    }
    rows, unprocessed = [], len(FAMILIES) * len(SEEDS)
    log = (artifact_dir / "pairs.jsonl").open("w")
    try:
        checked, violations = lemma2_check(4)
        result["lemma2"] = {"toggles_checked": checked, "violations": violations[:5],
                            "violation_count": len(violations)}
        result["kills"] += [{"kind": "lemma2", **v} for v in violations[:5]]
        check_memory()

        reps = classes(4)
        ex_rows, over = [], []
        for g in reps:
            for h in reps:
                row = score_pair(g, h)
                ex_rows.append(row)
                if row["C"] > row["d"] or row["B"] > row["d"]:
                    over.append((g[0] + h[0], len(g[1]) + len(h[1]), edges(g), edges(h), row))
        over.sort(key=lambda x: (x[0], x[1]))
        result["exhaustive"] = {"classes": len(reps), "class_counts_by_n":
                                [sum(g[0] == n for g in reps) for n in range(5)],
                                "overbounds": len(over), **summarize(ex_rows)}
        result["kills"] += [{"kind": "exhaustive_overbound", "G": g, "H": h, **row}
                            for _, _, g, h, row in over[:1]]
        check_memory()

        for family in FAMILIES:
            for seed in SEEDS:
                g, h, k = generate(family, seed)
                row = score_pair(g, h)
                rev = relabel(h, [h[0] - 1 - v for v in range(h[0])])
                checks = {"reversed": score_pair(g, rev), "swapped": score_pair(h, g)}
                for name, other in checks.items():
                    if [other[x] for x in "dBC"] != [row[x] for x in "dBC"]:
                        raise ValueError(f"{family}:{seed} {name} mismatch {other} vs {row}")
                row.update(family=family, seed=seed, k=k, G=edges(g), H=edges(h))
                log.write(json.dumps(row) + "\n")
                if row["C"] > row["d"] or row["B"] > row["d"]:
                    result["kills"].append({"kind": "generated_overbound", **row})
                if k is not None and row["d"] > k:
                    result["kills"].append({"kind": "planted_exceeds_k", **row})
                rows.append(row)
                unprocessed -= 1
                check_memory()
    except Exception as exc:  # budget or validation: stop, keep completed evidence
        result["errors"].append(f"{type(exc).__name__}: {exc}")
    finally:
        signal.alarm(0)
        log.close()

    pooled = summarize(rows)
    result["generated"] = {"pooled": pooled, "unprocessed": unprocessed,
                           "by_family": {f: summarize([r for r in rows if r["family"] == f])
                                         for f in FAMILIES}}
    wins = sorted((r for r in rows if r["C"] > r["B"]), key=lambda r: (r["d"] - r["C"], r["seed"]))
    result["candidate_wins_examples"] = wins[:5]
    worst = max((r for r in rows if r["d"] - r["B"] > 0),
                key=lambda r: (r["d"] - r["C"], -r["seed"]), default=None)
    result["largest_candidate_gap_example"] = worst

    if result["kills"]:
        verdict = "FAIL"
        reason = "admissibility kill: " + result["kills"][0]["kind"]
    elif result["errors"] or unprocessed or pooled["eligible"] < MIN_ELIGIBLE:
        verdict = "INCONCLUSIVE"
        reason = (f"errors={len(result['errors'])}, unprocessed={unprocessed}, "
                  f"eligible={pooled['eligible']}")
    else:
        reduction = Fraction(pooled["median_gap_reduction"]["exact"])
        verdict = "PASS" if reduction >= THRESHOLD else "FAIL"
        reason = f"median gap reduction {reduction} vs threshold {THRESHOLD}"
    result.update(verdict=verdict, reason=reason, peak_rss_bytes=check_memory(),
                  wall_seconds=round(time.monotonic() - started, 2),
                  evidence_kind="empirical on generated families; exhaustive n<=4 admissibility")
    text = json.dumps(result, indent=2, default=list) + "\n"
    (HERE / "result.json").write_text(text)
    (artifact_dir / "result.json").write_text(text)
    print(verdict, reason)
    return 0 if verdict != "INCONCLUSIVE" else 1


if __name__ == "__main__":
    sys.exit(main())

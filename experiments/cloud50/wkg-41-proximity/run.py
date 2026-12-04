#!/usr/bin/env python3
"""mathgraph-4jn: does undirected residual path length explain the wkg.41 matched-set gain?

Scores the pinned wkg.41 diffusion residual against 1 / (undirected residual distance) on the
parent's own matched sets. Protocol: preregistration.md, hash-pinned together with the parent
harness, the parent result and ablation_bench.py. From the checkout root:

    PYTHONHASHSEED=0 MATHGRAPH_DATA=$PWD/mathgraph-data \\
      uv run --locked python experiments/cloud50/wkg-41-proximity/run.py
"""
import os

THREAD_VARS = ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS")
for _var in THREAD_VARS:
    os.environ[_var] = "1"  # preregistration: set before numpy loads, so wkg-41's scores reproduce

import hashlib
import json
import platform
import resource
import signal
import subprocess
import sys
import time
import traceback
import tracemalloc
import types
from collections import Counter
from importlib.metadata import version
from pathlib import Path

import networkx as nx
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PARENT_RUN = ROOT / "experiments/cloud50/wkg-41/run.py"
AB_FILE = "mathgraph/discovery/ablation_bench.py"

# Execute exactly the bytes that are hashed, under a name that cannot collide with this run.py.
_parent_src = PARENT_RUN.read_bytes()
PARENT_LOADED_SHA = hashlib.sha256(_parent_src).hexdigest()
w41 = types.ModuleType("wkg41_parent")
w41.__file__ = str(PARENT_RUN)
exec(compile(_parent_src, str(PARENT_RUN), "exec"), w41.__dict__)

PINNED = {
    "experiments/cloud50/wkg-41-proximity/preregistration.md": "4d3d8a2f1691c7ea58e4cd7d552ab94ebf00803ad1604b2ffc3a6a357b36dd7d",
    "experiments/cloud50/wkg-41/run.py": "e89fef7165329322fba82f442eea5332d4fbb685dada554b8f9296c60850263c",
    "experiments/cloud50/wkg-41/result.json": "37f9fa79d3b7f7a10aeba04ce9c1ce5dcbc7ed7ca81f3e034826737cb255747a",
    AB_FILE: "3552739012515822ed1b82df95a73b498c481de3b9296f235e582100abf00d8b",
}
COMMAND = ("PYTHONHASHSEED=0 MATHGRAPH_DATA=$PWD/mathgraph-data "
           "uv run --locked python experiments/cloud50/wkg-41-proximity/run.py")
PRIMARY, BASELINE, CONSTANT, PROXIMITY = w41.PRIMARY, w41.BASELINE, "random", "undirected_proximity"
PARENT_METHODS = (PRIMARY, BASELINE, CONSTANT)
METHODS = (PRIMARY, PROXIMITY, BASELINE, CONSTANT)
MARGIN, PROJECTS_REQUIRED, REPRO_TOL = 0.05, 4, 1e-12
WALL_SECONDS, MEMORY_BYTES = 1500, 4 * 1024 ** 3
BINS = ("2", "3", "4", ">=5", "disconnected")


def undirected_distance(res, pairs):
    """d_U: shortest-path length between each pair in the undirected residual graph, inf if none."""
    dist = dict(nx.all_pairs_shortest_path_length(res.to_undirected()))
    return np.array([dist[u].get(v, np.inf) for u, v in pairs], dtype=float)


def bin_of(d):
    return "disconnected" if np.isinf(d) else ">=5" if d >= 5 else str(int(d))


def matched_set(G, seed):
    """Pass 1: the parent's split, matching and scores on C_matched(p, s), and their AP."""
    res, masked, cands, key, reach = w41.split(G, seed)
    groups, unmatched = w41.match(res, cands, key, reach, masked)
    r, hidden = dict(zip(cands, reach)), set(masked)
    pairs = [c for e, ctl in groups.items() for c in (e, *ctl)]
    labels = np.array([c in hidden for c in pairs], dtype=float)
    at = {c: i for i, c in enumerate(cands)}
    sel = np.array([at[c] for c in pairs], dtype=int)
    S = {m: s[sel] for m, s in w41.scores(res, cands, reach, PARENT_METHODS).items()}
    row = dict(seed=seed, masked=len(masked), evaluable=len(groups), unmatched=len(unmatched),
               ap={m: w41.tie_aware_ap(S[m], labels) for m in PARENT_METHODS})
    return dict(res=res, masked=masked, pairs=pairs, labels=labels, S=S, row=row,
                stratum=np.array([r[c] for c in pairs], dtype=int))


def add_proximity(m):
    """Pass 2: the comparator, the identity check and the per-stratum AP. Fills m["row"] and
    returns the distance histogram keyed by (stratum, label, bin)."""
    S, labels, stratum, row = m["S"], m["labels"], m["stratum"], m["row"]
    d = undirected_distance(m["res"], m["pairs"])
    if (d < 2).any() or not np.array_equal(S[BASELINE] > 0, d == 2):
        raise AssertionError(f"seed {row['seed']}: the identity AA > 0 <=> d_U = 2 fails")
    S[PROXIMITY] = 1.0 / d
    row["ap"][PROXIMITY] = w41.tie_aware_ap(S[PROXIMITY], labels)
    row["strata"] = {}
    for s in (0, 1):
        k = stratum == s
        if k.any():
            row["strata"][str(s)] = dict(positives=int(labels[k].sum()),
                                         ap={x: w41.tie_aware_ap(S[x][k], labels[k]) for x in METHODS})
    return Counter((int(s), int(y), bin_of(x)) for s, y, x in zip(stratum, labels, d))


def mean(xs):
    return float(np.mean(xs)) if len(xs) else None


def summarize(rows, hist):
    status = "EVALUABLE" if min(r["evaluable"] for r in rows) >= w41.MIN_POSITIVES else "INCONCLUSIVE"
    delta = mean([r["ap"][PRIMARY] - r["ap"][PROXIMITY] for r in rows])
    delta_aa = mean([r["ap"][PRIMARY] - r["ap"][BASELINE] for r in rows])
    strata = {}
    for s in ("0", "1"):
        xs = [r["strata"][s] for r in rows if s in r["strata"]]
        strata[s] = dict(
            seeds=len(xs), positives=sum(x["positives"] for x in xs),
            mean_ap={m: mean([x["ap"][m] for x in xs]) for m in METHODS},
            mean_lift_vs_adamic_adar=mean([x["ap"][PRIMARY] - x["ap"][BASELINE] for x in xs]),
            mean_lift_vs_proximity=mean([x["ap"][PRIMARY] - x["ap"][PROXIMITY] for x in xs]))
    return dict(
        status=status, min_evaluable_positives=min(r["evaluable"] for r in rows),
        delta_ap_vs_proximity=delta, supports=status == "EVALUABLE" and delta >= MARGIN,
        seeds_with_negative_lift=sum(r["ap"][PRIMARY] < r["ap"][PROXIMITY] for r in rows),
        delta_ap_vs_adamic_adar=delta_aa,
        recovery_share=(mean([r["ap"][PROXIMITY] - r["ap"][BASELINE] for r in rows]) / delta_aa
                        if delta_aa else None),
        mean_matched_ap={m: mean([r["ap"][m] for r in rows]) for m in METHODS},
        strata=strata,
        distance_histogram={s: {name: {b: hist[(int(s), y, b)] for b in BINS}
                                for y, name in ((1, "positive"), (0, "control"))} for s in ("0", "1")},
        per_seed=rows)


def reproduction_mismatches(rows, parent):
    """Project-seeds whose counts or diffusion/Adamic-Adar AP differ from the parent result."""
    bad = []
    for p, rs in rows.items():
        ref = parent[p]["per_seed"]
        if len(ref) != len(rs):
            bad.append([p, None])
        for mine, theirs in zip(rs, ref):
            if (any(mine[k] != theirs[k] for k in ("seed", "masked", "evaluable", "unmatched"))
                    or any(not abs(mine["ap"][m] - theirs["ap_" + m]) <= REPRO_TOL for m in (PRIMARY, BASELINE))):
                bad.append([p, mine["seed"]])
    return bad


def main():
    def git(*a):
        return subprocess.run(["git", "-C", str(HERE), *a], capture_output=True, text=True, check=True).stdout

    if (HERE / "result.json").exists() and git("status", "--porcelain", "--", "result.json").strip():
        print("refusing to start: result.json is uncommitted. Archive it under "
              ".gc/artifacts/mathgraph-4jn/attempt-N/ first (preregistration: repeat rule).", file=sys.stderr)
        return 2
    started = time.monotonic()
    tracemalloc.start()
    report = dict(
        bead="mathgraph-4jn", verdict="INCONCLUSIVE", error=None, command=COMMAND,
        checkout=git("rev-parse", "HEAD").strip(),
        git_status=git("status", "--porcelain", "--", ".", "../wkg-41").splitlines(),
        input=w41.INPUT, input_sha256_expected=w41.INPUT_SHA, pinned_sha256=PINNED,
        versions=dict(python=platform.python_version(), numpy=np.__version__,
                      networkx=nx.__version__, mathgraph=version("mathgraph"),
                      platform=platform.platform()),
        settings=dict(primary=PRIMARY, comparator=PROXIMITY, methods=list(METHODS), margin=MARGIN,
                      projects_required=PROJECTS_REQUIRED, reproduction_tolerance=REPRO_TOL,
                      seeds=list(w41.SEEDS), min_evaluable_positives=w41.MIN_POSITIVES,
                      controls_per_positive=w41.M, alpha=w41.ALPHA, lambda_chain=w41.LAMBDA_CHAIN,
                      eta=w41.ETA, tau_ridge=w41.TAU_RIDGE, tie_rounding_decimals=12,
                      distance_bins=list(BINS), wall_seconds=WALL_SECONDS, memory_bytes=MEMORY_BYTES,
                      blas_threads={v: os.environ.get(v) for v in THREAD_VARS}),
        gates={}, projects={}, worst_instance=None)
    rows = {}

    def deadline(_signum, _frame):
        raise TimeoutError(f"wall-clock cap of {WALL_SECONDS} s reached")

    try:
        _, hard = resource.getrlimit(resource.RLIMIT_AS)
        try:
            resource.setrlimit(resource.RLIMIT_AS, (MEMORY_BYTES if hard == resource.RLIM_INFINITY
                                                    else min(MEMORY_BYTES, hard), hard))
        except ValueError as exc:  # ponytail: macOS rejects RLIMIT_AS; the RSS/tracemalloc check below still applies
            report["address_space_limit_error"] = f"{type(exc).__name__}: {exc}"
        signal.signal(signal.SIGALRM, deadline)
        signal.setitimer(signal.ITIMER_REAL, WALL_SECONDS)

        # Pass 1, gates 1-5: nothing below computes a distance until they all pass.
        seen = {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in PINNED}
        seen["experiments/cloud50/wkg-41/run.py (executed bytes)"] = PARENT_LOADED_SHA
        raw = (Path(os.environ.get("MATHGRAPH_DATA", "")) / w41.INPUT).read_bytes()
        report["input_sha256"] = seen["input"] = hashlib.sha256(raw).hexdigest()
        report["sha256"] = seen
        bad = [n for n, sha in PINNED.items() if seen[n] != sha]
        bad += [] if PARENT_LOADED_SHA == PINNED["experiments/cloud50/wkg-41/run.py"] else ["executed parent"]
        bad += [] if seen["input"] == w41.INPUT_SHA else ["input"]
        bad += [] if Path(w41.ab.__file__).resolve() == ROOT / AB_FILE else ["ablation_bench import path"]
        if bad:
            raise ValueError(f"SHA-256 or path mismatch for {bad}; refusing to score")
        report["gates"]["pins"] = True
        if git("status", "--porcelain", "--", "../wkg-41").strip():
            raise ValueError("experiments/cloud50/wkg-41 has uncommitted changes")
        report["gates"]["parent_directory_clean"] = True
        frozen = json.loads(raw)["projects"]
        graphs = w41.load(frozen)
        report["gates"]["graphs"] = True
        report["sources"] = {p: {k: frozen[p][k] for k in ("commit", "tex_sha256")} for p in graphs}
        parent = json.loads((PARENT_RUN.parent / "result.json").read_text())["projects"]
        matched = {(p, s): matched_set(G, s) for p, G in graphs.items() for s in w41.SEEDS}
        rows = {p: [matched[p, s]["row"] for s in w41.SEEDS] for p in graphs}
        bad = reproduction_mismatches(rows, parent)
        report["gates"].update(reproduction_checked=sum(map(len, rows.values())),
                               reproduction_mismatches=bad)
        if bad:
            raise AssertionError(f"{len(bad)} project-seeds do not reproduce wkg.41, first {bad[0]}")
        expected = [p for p, x in parent.items() if x["status"] == "EVALUABLE"]
        evaluable = [p for p in graphs if min(r["evaluable"] for r in rows[p]) >= w41.MIN_POSITIVES]
        report["gates"].update(evaluable_expected=expected, evaluable=evaluable)
        if evaluable != expected:
            raise AssertionError(f"evaluable projects {evaluable} differ from wkg.41's {expected}")
        print(f"pass 1: gates 1-5 hold on {len(matched)} project-seeds "
              f"t={time.monotonic() - started:.0f}s", flush=True)

        # Pass 2: the comparator, gate 6 and the descriptive outputs.
        for p in graphs:
            hist = Counter()
            for s in w41.SEEDS:
                hist += add_proximity(matched[p, s])
            report["projects"][p] = x = summarize(rows[p], hist)
            print(f"{p}: {x['status']} delta_vs_proximity={x['delta_ap_vs_proximity']:+.4f} "
                  f"t={time.monotonic() - started:.0f}s", flush=True)
        report["gates"]["identity"] = True
        pos = {p: i for i, p in enumerate(graphs)}
        lift, _, s, p = min((r["ap"][PRIMARY] - r["ap"][PROXIMITY], pos[p], r["seed"], p)
                            for p in rows for r in rows[p])
        report["worst_instance"] = dict(project=p, seed=s, lift_vs_proximity=lift, ap=rows[p][s]["ap"],
                                        masked_edges=sorted(map(list, matched[p, s]["masked"])))
    except Exception as exc:
        report["error"] = f"{type(exc).__name__}: {exc}"
        traceback.print_exc()
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)

    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == "darwin" else 1024)
    report["resources"] = dict(elapsed_seconds=time.monotonic() - started, peak_rss_bytes=rss,
                               tracemalloc_peak_bytes=tracemalloc.get_traced_memory()[1])
    if report["error"] is None and max(rss, report["resources"]["tracemalloc_peak_bytes"]) > MEMORY_BYTES:
        report["error"] = "memory budget exceeded"
    done = {p: sum("strata" in r for r in rs) for p, rs in rows.items()}
    report["denominators"] = dict(
        projects_expected=len(w41.ab.PROJECTS), seeds_per_project=len(w41.SEEDS), completed_seeds=done,
        skipped=[[p, s] for p, _, _ in w41.ab.PROJECTS for s in w41.SEEDS if s >= done.get(p, 0)])
    supporting = sum(x["supports"] for x in report["projects"].values())
    complete = report["error"] is None and not report["denominators"]["skipped"]
    report.update(supporting_projects=supporting,
                  verdict="INCONCLUSIVE" if not complete
                  else "SUPPORTED" if supporting >= PROJECTS_REQUIRED else "NOT SUPPORTED")
    (HERE / "result.json").write_text(json.dumps(report, indent=1) + "\n")
    print(f"{report['verdict']}: {supporting} of {len(report['gates'].get('evaluable', []))} evaluable "
          f"projects with diffusion - proximity >= {MARGIN}"
          + (f"; error: {report['error']}" if report["error"] else ""))
    return 0 if complete else 1


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""mathgraph-wkg.41: does a directed diffusion residual beat Adamic-Adar at
retrieving masked blueprint dependencies against reachability- and
degree-matched controls?

Protocol: preregistration.md, amended before any outcome by
preregistration-erratum.md. Both are hash-pinned, and scoring refuses to start
if either changes. From the checkout root:

    PYTHONHASHSEED=0 MATHGRAPH_DATA=$PWD/mathgraph-data \\
      uv run --locked python experiments/cloud50/wkg-41/run.py
"""
import os

for _var in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ.setdefault(_var, "1")  # one serial process (prereg), fixed BLAS summation order

import hashlib
import json
import platform
import random
import resource
import signal
import subprocess
import sys
import time
import traceback
import tracemalloc
from importlib.metadata import version
from pathlib import Path

import networkx as nx
import numpy as np

from mathgraph.discovery import ablation_bench as ab
from mathgraph.discovery.ablation_harness import compute_recall_at_k

HERE = Path(__file__).resolve().parent
INPUT = "cloud50-wkg/blueprints.json"
INPUT_SHA = "56c0388838ff83d3624ca31669d99452eebb195172133c1e7dbb35184d49cdb4"
PINNED = {
    "preregistration.md": "b7738eef840343b8ed7002fed8243536da8a66e5ba2009e2501b6685a5d5e658",
    "preregistration-erratum.md": "5a85948a5d67975e84cff0985b0e4d09d4c53079f87de424836f9669b99abae0",
}
COMMAND = ("PYTHONHASHSEED=0 MATHGRAPH_DATA=$PWD/mathgraph-data "
           "uv run --locked python experiments/cloud50/wkg-41/run.py")
ALPHA, LAMBDA_CHAIN, ETA, M = 0.5, 0.25, 0.5, 5
SEEDS = range(20)
MARGIN, MIN_POSITIVES, PROJECTS_REQUIRED = 0.05, 20, 4
WALL_SECONDS, MEMORY_BYTES, RELABEL_TOL = 1500, 4 * 1024 ** 3, 1e-9
PRIMARY, BASELINE, LITERAL = "directed_diffusion_residual", "adamic_adar", \
    "directed_diffusion_residual_literal_bifan"
METHODS = (PRIMARY, BASELINE, "common_neighbours", "preferential_attachment",
           "raw_diffusion", "random", LITERAL)


def split(G, seed):
    """ablation_bench.run_seed's frozen mask, candidate enumeration and tie keys."""
    edges = sorted(G.edges())
    rng = random.Random(seed)
    masked = rng.sample(edges, ab.n_masked(len(edges)))
    order = sorted(G.nodes())
    rng.shuffle(order)
    hidden = set(masked)
    res = nx.DiGraph()
    res.add_nodes_from(order)
    res.add_edges_from(e for e in edges if e not in hidden)
    desc = {x: nx.descendants(res, x) for x in order}
    cands, key = [], {}
    for u in order:
        for v in order:
            if u != v and not res.has_edge(u, v) and u not in desc[v]:
                cands.append((u, v))
                key[(u, v)] = rng.random()
    return res, masked, cands, key, [int(v in desc[u]) for u, v in cands]


def candidate_pairs(res):
    """The acyclic candidate universe A of a residual DAG, with r(u, v) = [u reaches v]."""
    desc = {x: nx.descendants(res, x) for x in res}
    nodes = sorted(res)
    cands = [(u, v) for u in nodes for v in nodes
             if u != v and not res.has_edge(u, v) and u not in desc[v]]
    return cands, [int(v in desc[u]) for u, v in cands]


def operators(nodes, edges, literal_bifan=False):
    """Diffusion matrices on the residual DAG, rows and columns in `nodes` order."""
    n = len(nodes)
    ix = {x: i for i, x in enumerate(nodes)}
    E = [(ix[a], ix[b]) for a, b in edges]
    dout, din = np.zeros(n), np.zeros(n)
    for a, b in E:
        dout[a] += 1
        din[b] += 1
    T = np.zeros((n, n))
    for a, b in E:
        T[a, b] = 1.0 / np.sqrt(dout[a] * din[b])
    dag = nx.DiGraph(E)
    dag.add_nodes_from(range(n))
    V = np.zeros((n, n))                       # (I - alpha T)^-1 by reverse-topological DP
    for a in reversed(list(nx.topological_sort(dag))):
        V[a] = ALPHA * (T[a] @ V)
        V[a, a] += 1.0
    H = V - np.eye(n)
    TtT, TTt = T.T @ T, T @ T.T
    dfork, dcoll = np.diag(TtT).copy(), np.diag(TTt).copy()
    Bfork, Bcoll = TtT - np.diag(dfork), TTt - np.diag(dcoll)
    # Erratum E1: non-backtracking bi-fans subtract D_coll T and T D_fork. The prereg prints them swapped.
    left, right = (dfork, dcoll) if literal_bifan else (dcoll, dfork)
    Bbifan = TTt @ T - left[:, None] * T - T * right[None, :] + T ** 3
    Masym = Bfork @ H + H @ Bcoll + V @ Bbifan @ V
    TV, VT, T2, V2 = T @ V, V @ T, T ** 2, V ** 2
    Kmult = 0.5 * (V @ (TV ** 2 - T2 @ V2) + (VT ** 2 - V2 @ T2) @ V)
    Kchain = (H - ALPHA * T) / ALPHA
    W = Bfork + Bcoll + Masym + Kmult + LAMBDA_CHAIN * Kchain
    return dict(T=T, V=V, H=H, Bfork=Bfork, Bcoll=Bcoll, Bbifan=Bbifan,
                Masym=Masym, Kmult=Kmult, Kchain=Kchain, W=W)


def residual_z(W, Masym, iu, iv, r):
    """Z_diff: gravity residual minus centred reverse asymmetry, RMS-standardized per stratum."""
    w, rev = W[iu, iv], Masym[iv, iu]
    z = np.zeros(len(w))
    for s in (0, 1):
        m = r == s
        if not m.any():
            continue
        ws, us, vs = w[m], iu[m], iv[m]
        mu = ws.sum()
        fit = (np.bincount(us, ws, len(W))[us] * np.bincount(vs, ws, len(W))[vs] / mu
               if mu > 0 else 0.0)
        R = ws - fit - ETA * (rev[m] - rev[m].mean())
        sigma = np.sqrt(np.mean(R ** 2))
        z[m] = R / sigma if sigma > 1e-12 else 0.0
    return z


def scores(res, cands, reach, methods=METHODS):
    """Each method's score for each candidate pair. Reads only the residual graph."""
    nodes = sorted(res)
    ix = {x: i for i, x in enumerate(nodes)}
    iu = np.array([ix[u] for u, _ in cands], dtype=int)
    iv = np.array([ix[v] for _, v in cands], dtype=int)
    r = np.asarray(reach, dtype=int)
    ops = {}

    def op(literal):
        if literal not in ops:
            ops[literal] = operators(nodes, res.edges(), literal)
        return ops[literal]

    cn, aa, pa = ab.neighbour_scores(res)
    make = {
        PRIMARY: lambda: residual_z(op(False)["W"], op(False)["Masym"], iu, iv, r),
        LITERAL: lambda: residual_z(op(True)["W"], op(True)["Masym"], iu, iv, r),
        "raw_diffusion": lambda: op(False)["W"][iu, iv] - ETA * op(False)["Masym"][iv, iu],
        BASELINE: lambda: np.array([aa(c) for c in cands], dtype=float),
        "common_neighbours": lambda: np.array([cn(c) for c in cands], dtype=float),
        "preferential_attachment": lambda: np.array([pa(c) for c in cands], dtype=float),
        "random": lambda: np.zeros(len(cands)),
    }
    return {m: make[m]() for m in methods}


def tie_aware_ap(scores_, labels):
    """Expected AP over uniform orders within 12-decimal score ties (McSherry & Najork 2008)."""
    y = np.asarray(labels, dtype=float)
    _, g = np.unique(-np.round(np.asarray(scores_, dtype=float), 12), return_inverse=True)
    n, p = np.bincount(g).astype(float), np.bincount(g, y)
    seen, hits = np.cumsum(n) - n, np.cumsum(p) - p
    total = 0.0
    for k in np.flatnonzero(p):
        j = np.arange(1.0, n[k] + 1)
        c = (p[k] - 1) / (n[k] - 1) if n[k] > 1 else 0.0
        total += p[k] / n[k] * np.sum((hits[k] + 1 + (j - 1) * c) / (seen[k] + j))
    return float(total / y.sum())


def tie_broken_ap(scores_, labels, keys):
    """AP of the ranking by (-round(score, 12), key)."""
    y = np.asarray(labels, dtype=float)
    o = np.lexsort((np.asarray(keys), -np.round(np.asarray(scores_, dtype=float), 12)))
    hit = y[o] == 1
    return float(np.sum((np.cumsum(y[o]) / np.arange(1, len(y) + 1))[hit]) / y.sum())


def match(res, cands, key, reach, masked):
    """Give each evaluable positive M same-stratum true nonedges, nearest in log-L1
    residual degree, tie-broken by key, without replacement over M rounds."""
    r = dict(zip(cands, reach))
    hidden = set(masked)

    dout, din = dict(res.out_degree()), dict(res.in_degree())

    def dvec(a, b):
        return dout[a], din[a], din[b], dout[b]

    order = sorted(masked, key=key.__getitem__)
    keep, unmatched, pools = set(), [], {}
    for s in (0, 1):
        neg = [c for c in cands if r[c] == s and c not in hidden]
        P = [e for e in order if r[e] == s]
        k = min(len(P), len(neg) // M)
        keep.update(P[:k])
        unmatched += P[k:]
        logd = np.log1p(np.array([dvec(*c) for c in neg], dtype=float).reshape(-1, 4))
        pools[s] = neg, logd, np.array([key[c] for c in neg]), np.zeros(len(neg), dtype=bool)
    evaluable = [e for e in order if e in keep]
    ranked, ptr = {}, dict.fromkeys(evaluable, 0)
    for e in evaluable:
        _, logd, keys, _ = pools[r[e]]
        delta = np.abs(logd - np.log1p(np.array(dvec(*e), dtype=float))).sum(axis=1)
        ranked[e] = np.lexsort((keys, np.round(delta, 12)))
    groups = {e: [] for e in evaluable}
    for _ in range(M):
        for e in evaluable:
            neg, _, _, used = pools[r[e]]
            while used[ranked[e][ptr[e]]]:
                ptr[e] += 1
            j = ranked[e][ptr[e]]
            used[j] = True
            groups[e].append(neg[j])
    return groups, unmatched


def score_seed(G, seed):
    """Every method on the matched set C_matched and on the full candidate set A."""
    res, masked, cands, key, reach = split(G, seed)
    hidden = set(masked)
    at = {c: i for i, c in enumerate(cands)}
    if not hidden <= at.keys():
        raise AssertionError(f"seed {seed}: a masked edge is outside the candidate set")
    labels = np.array([c in hidden for c in cands], dtype=float)
    keys = np.array([key[c] for c in cands])
    S = scores(res, cands, reach)
    groups, unmatched = match(res, cands, key, reach, masked)
    sel = np.array([at[c] for e, ctl in groups.items() for c in (e, *ctl)], dtype=int)
    k = 2 * len(masked)
    row = dict(seed=seed, masked=len(masked), candidates=len(cands),
               stratum_sizes=[len(reach) - sum(reach), sum(reach)],
               masked_by_stratum=[sum(1 - reach[at[e]] for e in masked), sum(reach[at[e]] for e in masked)],
               evaluable=len(groups), unmatched=len(unmatched),
               matched_ap={}, matched_tie_broken_ap={}, full_ap={}, full_recall_at_2n={})
    for m, s in S.items():
        if len(sel):
            row["matched_ap"][m] = tie_aware_ap(s[sel], labels[sel])
            row["matched_tie_broken_ap"][m] = tie_broken_ap(s[sel], labels[sel], keys[sel])
        row["full_ap"][m] = tie_aware_ap(s, labels)
        top = np.lexsort((keys, -s))[:k]       # ablation_bench._rank order
        row["full_recall_at_2n"][m] = compute_recall_at_k(masked, [cands[i] for i in top], k)
    row["lift"] = (row["matched_ap"][PRIMARY] - row["matched_ap"][BASELINE]) if len(sel) else None
    return row, dict(res=res, masked=masked, groups=groups)


def relabel_gap(res):
    """Largest pairwise score change when the residual graph's vertices are renamed."""
    names = sorted(res)
    shuffled = names[:]
    random.Random(0).shuffle(shuffled)
    new = {x: f"r{i:03d}" for i, x in enumerate(shuffled)}
    cands, reach = candidate_pairs(res)
    res2 = nx.relabel_nodes(res, new)
    cands2, reach2 = candidate_pairs(res2)
    if set(zip(cands2, reach2)) != {((new[u], new[v]), x) for (u, v), x in zip(cands, reach)}:
        return {"candidate_set": float("inf")}
    a = scores(res, cands, reach, (PRIMARY, BASELINE))
    b = scores(res2, [(new[u], new[v]) for u, v in cands], reach, (PRIMARY, BASELINE))
    return {m: float(np.max(np.abs(a[m] - b[m]), initial=0.0)) for m in a}


def check_witness(w):
    """Recheck a saved witness from its own data. Returns (negative lift and valid, details)."""
    res = nx.DiGraph()
    res.add_nodes_from(w["nodes"])
    res.add_edges_from(map(tuple, w["residual_edges"]))
    if res.number_of_nodes() != len(w["nodes"]) or not nx.is_directed_acyclic_graph(res):
        return False, {"reason": "residual graph is not a DAG on the listed nodes"}
    masked = {tuple(e) for e in w["masked_edges"]}
    if masked & set(res.edges()):
        return False, {"reason": "a masked edge is also a residual edge"}
    cands, reach = candidate_pairs(res)
    r = dict(zip(cands, reach))
    pairs, labels, seen = [], [], set()
    for pos, ctl in w["groups"]:
        group = [tuple(pos), *map(tuple, ctl)]
        if (group[0] not in masked or len(ctl) != M or masked & set(group[1:])
                or len(set(group)) != M + 1 or seen & set(group)):
            return False, {"reason": f"group {group[0]} is malformed"}
        if any(c not in r or r[c] != r.get(group[0]) for c in group):
            return False, {"reason": f"group {group[0]} leaves its reachability stratum"}
        seen.update(group)
        pairs += group
        labels += [1] + [0] * M
    if not pairs:
        return False, {"reason": "no groups"}
    s = scores(res, cands, reach, (PRIMARY, BASELINE))
    at = {c: i for i, c in enumerate(cands)}
    sel = [at[c] for c in pairs]
    ap = {m: tie_aware_ap(v[sel], labels) for m, v in s.items()}
    lift = ap[PRIMARY] - ap[BASELINE]
    return lift < 0, {"ap": ap, "lift": lift, "groups_kept": len(w["groups"])}


def minimize(res, masked, groups):
    """Erratum E3: one pass of vertex deletions in sorted order, kept while the witness stays valid."""
    def instance(keep):
        def inside(pairs):
            return sorted(list(p) for p in pairs if p[0] in keep and p[1] in keep)
        return {"nodes": sorted(keep), "residual_edges": inside(res.edges()),
                "masked_edges": inside(masked),
                "groups": [[list(e), [list(c) for c in ctl]] for e, ctl in sorted(groups.items())
                           if all(x in keep for pair in (e, *ctl) for x in pair)]}

    keep = set(res)
    ok, details = check_witness(instance(keep))
    if not ok:
        raise AssertionError(f"witness start instance is not a valid negative-lift instance: {details}")
    for x in sorted(res):
        if check_witness(instance(keep - {x}))[0]:
            keep.discard(x)
    w = instance(keep)
    w.update(check_witness(w)[1])
    return w


def load(data):
    graphs = {}
    for name, n, e in ab.PROJECTS:
        d = data[name]
        G = nx.DiGraph()
        G.add_nodes_from(d["nodes"])
        G.add_edges_from(map(tuple, d["edges"]))
        if (len(d["nodes"]), len(d["edges"]), G.number_of_nodes(), G.number_of_edges()) != (n, e, n, e):
            raise ValueError(f"{name}: expected {n} nodes and {e} edges, without duplicates")
        if nx.number_of_selfloops(G) or not nx.is_directed_acyclic_graph(G):
            raise ValueError(f"{name}: self-loop or cycle")
        graphs[name] = G
    return graphs


def summarize(G, rows):
    lifts = [r["lift"] for r in rows]
    ev = min(r["evaluable"] for r in rows)
    status = "EVALUABLE" if ev >= MIN_POSITIVES else "INCONCLUSIVE"
    delta = None if None in lifts else float(np.mean(lifts))
    mean = {f: {m: float(np.mean([r[f][m] for r in rows])) for m in METHODS}
            for f in ("matched_ap", "matched_tie_broken_ap", "full_ap", "full_recall_at_2n")
            if all(r[f] for r in rows)}
    return dict(nodes=G.number_of_nodes(), edges=G.number_of_edges(), status=status,
                min_evaluable_positives=ev, delta_ap=delta,
                supports=status == "EVALUABLE" and delta is not None and delta >= MARGIN,
                seeds_with_negative_lift=sum(x is not None and x < 0 for x in lifts),
                mean=mean, per_seed=[{k: r[k] for k in ("seed", "masked", "evaluable", "unmatched", "lift")}
                                     | {"ap_" + PRIMARY: r["matched_ap"].get(PRIMARY),
                                        "ap_" + BASELINE: r["matched_ap"].get(BASELINE)}
                                     for r in rows])


def main():
    started = time.monotonic()
    tracemalloc.start()
    data_dir = os.environ.get("MATHGRAPH_DATA", "")
    report = dict(
        bead="mathgraph-wkg.41", verdict="INCONCLUSIVE", error=None, command=COMMAND,
        checkout=subprocess.run(["git", "-C", str(HERE), "rev-parse", "HEAD"],
                                capture_output=True, text=True).stdout.strip(),
        experiment_dir_git_status=subprocess.run(
            ["git", "-C", str(HERE), "status", "--porcelain", "--", "."],
            capture_output=True, text=True).stdout.splitlines(),
        input=INPUT, input_sha256_expected=INPUT_SHA, pinned_sha256=PINNED,
        versions=dict(python=platform.python_version(), numpy=np.__version__,
                      networkx=nx.__version__, mathgraph=version("mathgraph"),
                      platform=platform.platform()),
        settings=dict(alpha=ALPHA, lambda_chain=LAMBDA_CHAIN, eta=ETA, controls_per_positive=M,
                      seeds=list(SEEDS), margin=MARGIN, min_evaluable_positives=MIN_POSITIVES,
                      projects_required=PROJECTS_REQUIRED, wall_seconds=WALL_SECONDS,
                      memory_bytes=MEMORY_BYTES, relabel_tolerance=RELABEL_TOL,
                      primary=PRIMARY, baseline=BASELINE, methods=list(METHODS),
                      tie_rounding_decimals=12),
        projects={}, relabeling={}, worst_instance=None, witness=None)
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
        for name, sha in PINNED.items():
            if hashlib.sha256((HERE / name).read_bytes()).hexdigest() != sha:
                raise ValueError(f"{name} does not match its pinned SHA-256; refusing to score")
        raw = (Path(data_dir) / INPUT).read_bytes()
        report["input_sha256"] = hashlib.sha256(raw).hexdigest()
        if report["input_sha256"] != INPUT_SHA:
            raise ValueError("frozen input SHA-256 mismatch")
        frozen = json.loads(raw)["projects"]
        graphs = load(frozen)
        report["sources"] = {p: {k: frozen[p][k] for k in ("commit", "tex_sha256")} for p in graphs}
        for p, G in graphs.items():
            res, _, _, _, _ = split(G, 0)
            report["relabeling"][p] = relabel_gap(res)
            if max(report["relabeling"][p].values()) > RELABEL_TOL:
                raise AssertionError(f"{p}: relabeling changed scores: {report['relabeling'][p]}")
        for p, G in graphs.items():
            rows[p] = []
            for s in SEEDS:
                rows[p].append(score_seed(G, s)[0])
            report["projects"][p] = summarize(G, rows[p])
            pr = report["projects"][p]
            print(f"{p}: {pr['status']} min_evaluable={pr['min_evaluable_positives']} "
                  f"delta_ap={pr['delta_ap']} t={time.monotonic() - started:.0f}s", flush=True)
        scored = [(r["lift"], p, r["seed"]) for p in rows for r in rows[p] if r["lift"] is not None]
        lift, p, s = min(scored)
        worst = next(r for r in rows[p] if r["seed"] == s)
        _, masked, _, _, _ = split(graphs[p], s)
        report["worst_instance"] = dict(project=p, seed=s, lift=lift, evaluable=worst["evaluable"],
                                        matched_ap={m: worst["matched_ap"][m] for m in (PRIMARY, BASELINE)},
                                        masked_edges=sorted(map(list, masked)))
        negative = [(graphs[p].number_of_nodes(), graphs[p].number_of_edges(), s, p)
                    for lift, p, s in scored if lift < 0]
        if negative:
            *_, s, p = min(negative)
            _, inst = score_seed(graphs[p], s)
            report["witness"] = dict(project=p, seed=s, original_nodes=graphs[p].number_of_nodes(),
                                     **minimize(inst["res"], inst["masked"], inst["groups"]))
            print(f"witness: {p} seed {s} -> {len(report['witness']['nodes'])} nodes, "
                  f"lift {report['witness']['lift']:.4f}", flush=True)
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
    done = {p: len(r) for p, r in rows.items()}
    report["denominators"] = dict(
        projects_expected=len(ab.PROJECTS), seeds_per_project=len(SEEDS), completed_seeds=done,
        skipped=[[p, s] for p, _, _ in ab.PROJECTS for s in SEEDS if s >= done.get(p, 0)],
        relabeling_checks=len(report["relabeling"]))
    projects = report["projects"].values()
    evaluable = sum(x["status"] == "EVALUABLE" for x in projects)
    supporting = sum(x["supports"] for x in projects)
    complete = report["error"] is None and not report["denominators"]["skipped"]
    report.update(evaluable_projects=evaluable, supporting_projects=supporting,
                  verdict="INCONCLUSIVE" if not complete or evaluable < PROJECTS_REQUIRED
                  else "PASS" if supporting >= PROJECTS_REQUIRED else "FAIL")
    artifacts = os.environ.get("MATHGRAPH_ARTIFACT_DIR")
    if artifacts:
        Path(artifacts).mkdir(parents=True, exist_ok=True)
        (Path(artifacts) / "wkg-41-seeds.json").write_text(json.dumps(rows, indent=1) + "\n")
    (HERE / "result.json").write_text(json.dumps(report, indent=1) + "\n")
    print(f"{report['verdict']}: {supporting} supporting / {evaluable} evaluable projects"
          + (f"; error: {report['error']}" if report["error"] else ""))
    return 0 if complete else 1


if __name__ == "__main__":
    sys.exit(main())

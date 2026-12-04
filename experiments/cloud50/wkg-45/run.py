#!/usr/bin/env python3
"""mathgraph-wkg.45: sampled-dominator reachability influence vs edge betweenness
at a 5% review budget, scored against exact one-edge lost reachability.
Protocol: prereg.md (SHA-256 pinned below)."""
import hashlib
import json
import os
import platform
import random
import resource
import signal
import subprocess
import sys
import time
import traceback
from collections import defaultdict
from fractions import Fraction
from pathlib import Path

import networkx as nx

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from mathgraph.discovery.ablation_bench import PROJECTS, n_masked  # noqa: E402

INPUT_HASH = "56c0388838ff83d3624ca31669d99452eebb195172133c1e7dbb35184d49cdb4"
PREREG_HASH = "f226fef7975e63e5d3e3cd486b7b3936d00c243f5ebaef47d121f568802fac00"
SEEDS = range(20)
SOURCES = 16
MARGIN = Fraction(11, 10)
LIMIT_SECONDS = 1500
LIMIT_BYTES = 4 * 1024**3
COMMAND = ('OPENBLAS_NUM_THREADS=1 MATHGRAPH_DATA="${MATHGRAPH_DATA:-$PWD/mathgraph-data}" '
           'MATHGRAPH_ARTIFACT_DIR="${MATHGRAPH_ARTIFACT_DIR:-$PWD/.gc/artifacts/mathgraph-wkg.45/host}" '
           'uv run --locked python experiments/cloud50/wkg-45/run.py')


def closure(n, succ, order, skip=None, base=None, only=None):
    """Descendant bitsets (excluding self). With `skip` an edge is ignored; with
    `base`/`only` just the vertices in `only` are recomputed, the rest copied."""
    reach = list(base) if base else [0] * n
    for u in reversed(order):
        if only is not None and u not in only:
            continue
        r = 0
        for v in succ[u]:
            if (u, v) != skip:
                r |= reach[v] | (1 << v)
        reach[u] = r
    return reach


def exact_loss(n, edges):
    """Oracle: per edge, {x: bitset of y no longer reachable from x after deleting e}."""
    succ = defaultdict(list)
    for u, v in edges:
        succ[u].append(v)
    D = nx.DiGraph()
    D.add_nodes_from(range(n))
    D.add_edges_from(edges)
    order = list(nx.topological_sort(D))
    reach = closure(n, succ, order)
    lost = {}
    for u, v in edges:
        anc = {x for x in range(n) if x == u or reach[x] >> u & 1}
        after = closure(n, succ, order, skip=(u, v), base=reach, only=anc)
        lost[(u, v)] = {x: reach[x] & ~after[x] for x in anc if reach[x] & ~after[x]}
    return lost


def dominator_loss(n, edges, sources):
    """Sum over sources x of L_x(e) = #original y != x dominated by the subdivision vertex of e."""
    H = nx.DiGraph()
    H.add_nodes_from(range(n))
    for u, v in edges:
        H.add_edge(u, ("e", u, v))
        H.add_edge(("e", u, v), v)
    score = dict.fromkeys(edges, 0)
    for x in sources:
        idom = nx.immediate_dominators(H, x)
        for y in idom:
            if isinstance(y, tuple) or y == x:
                continue
            w = idom[y]
            while w != x:
                if isinstance(w, tuple):
                    score[(w[1], w[2])] += 1
                w = idom[w]
    return score


def inclusion(scores, k):
    """Exact expected inclusion weights of the top k under uniform tie-breaking."""
    ranked = sorted(scores.values(), reverse=True)
    t = ranked[k - 1]
    above = [e for e, s in scores.items() if s > t]
    tied = [e for e, s in scores.items() if s == t]
    share = Fraction(k - len(above), len(tied))
    return {**dict.fromkeys(above, Fraction(1)), **dict.fromkeys(tied, share)}


def depth_of(n, edges):
    D = nx.DiGraph()
    D.add_nodes_from(range(n))
    D.add_edges_from(edges)
    depth = {}
    for v in nx.topological_sort(D):
        depth[v] = max((depth[p] + 1 for p in D.predecessors(v)), default=0)
    return depth


def evaluate(n, edges, sources, check_all_sources=False):
    """One residual DAG: captures of candidate, betweenness, depth controls and optimum."""
    edges = sorted(edges)
    lost = exact_loss(n, edges)
    L = {e: sum(bin(b).count("1") for b in lost[e].values()) for e in edges}
    k = (5 * len(edges) + 99) // 100
    D = nx.DiGraph()
    D.add_nodes_from(range(n))
    D.add_edges_from(edges)
    scores = {
        "candidate": dominator_loss(n, edges, sources),
        "betweenness": {e: round(b, 9) for e, b in
                        nx.edge_betweenness_centrality(D, normalized=False).items()},
    }
    depth = depth_of(n, edges)
    strata = defaultdict(list)
    for e in edges:
        strata[depth[e[0]]].append(L[e])
    out = dict(residual_edges=len(edges), k=k, total_loss=sum(L.values()),
               optimum=sum(sorted(L.values(), reverse=True)[:k]))
    weights = {}
    for name, s in scores.items():
        w = inclusion(s, k)
        weights[name] = w
        by_depth = defaultdict(Fraction)
        for e, x in w.items():
            by_depth[depth[e[0]]] += x
        union = defaultdict(int)
        for e, x in w.items():
            if x == 1:
                for src, b in lost[e].items():
                    union[src] |= b
        out[name] = dict(
            capture=sum(x * L[e] for e, x in w.items()),
            depth_control=sum(c * Fraction(sum(strata[d]), len(strata[d])) for d, c in by_depth.items()),
            union_capture=sum(bin(b).count("1") for b in union.values()),
            split_weight=sum(x for x in w.values() if x < 1))
    if check_all_sources:
        out["all_source_matches_oracle"] = dominator_loss(n, edges, range(n)) == L
    return out, L, weights


def peak_rss():
    size = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return size if sys.platform == "darwin" else size * 1024


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(path):
    records = json.loads(Path(path).read_bytes())["projects"]
    graphs = {}
    for name, n, m in PROJECTS:
        rec = records[name]
        nodes, edges = rec["nodes"], [tuple(e) for e in rec["edges"]]
        idx = {x: i for i, x in enumerate(sorted(nodes))}
        if (len(nodes) != n or len(idx) != n or len(edges) != m or len(set(edges)) != m
                or any(u not in idx or v not in idx or u == v for u, v in edges)):
            raise ValueError(f"{name}: invalid counts, endpoints, loops or duplicates")
        G = nx.DiGraph(edges)
        if not nx.is_directed_acyclic_graph(G):
            raise ValueError(f"{name}: not acyclic")
        graphs[name] = dict(labels=sorted(nodes), edges=edges, idx=idx,
                            commit=rec["commit"], tex_sha256=rec["tex_sha256"])
    return graphs


def jfrac(x):
    return dict(value=float(x), exact=str(x))


def score(result, out):
    if digest(HERE / "prereg.md") != PREREG_HASH:
        raise ValueError("prereg checksum mismatch")
    data = Path(os.environ.get("MATHGRAPH_DATA", ROOT / "mathgraph-data")) / "cloud50-wkg/blueprints.json"
    result["input_sha256"] = digest(data)
    if result["input_sha256"] != INPUT_HASH:
        raise ValueError("frozen input checksum mismatch")
    graphs = load(data)
    met, eligible = [], []
    for name, n, _ in PROJECTS:
        g = graphs[name]
        labels, idx = g["labels"], g["idx"]
        rows, worst = [], None
        for seed in SEEDS:
            edges = sorted(g["edges"])
            masked = set(random.Random(seed).sample(edges, n_masked(len(edges))))
            resid = [(idx[u], idx[v]) for u, v in edges if (u, v) not in masked]
            S = min(SOURCES, n)
            src = random.Random(f"wkg45/sources/{name}/{seed}").sample(range(n), S)
            row, L, w = evaluate(n, resid, src, check_all_sources=seed == 0)
            if seed == 0 and not row["all_source_matches_oracle"]:
                raise AssertionError(f"{name}: all-source dominator sum disagrees with oracle")
            row["seed"] = seed
            row["sources"] = [labels[s] for s in sorted(src)]
            ratio = (row["candidate"]["capture"] / row["betweenness"]["capture"]
                     if row["betweenness"]["capture"] else None)
            if ratio is not None and (worst is None or ratio < worst[0]):
                sel = {m: [[labels[u], labels[v], str(x), L[(u, v)]] for (u, v), x in sorted(w[m].items())]
                       for m in w}
                worst = (ratio, dict(seed=seed, k=row["k"], ratio=jfrac(ratio),
                                     residual_edges=[[labels[u], labels[v]] for u, v in resid],
                                     selections=sel))
            rows.append(row)
            if peak_rss() > LIMIT_BYTES:
                raise MemoryError("4 GiB RSS budget exceeded")
        mean = {m: sum(r[m]["capture"] for r in rows) / len(rows) for m in ("candidate", "betweenness")}
        p = result["projects"][name]
        p.update(nodes=n, arcs=len(g["edges"]), commit=g["commit"], tex_sha256=g["tex_sha256"],
                 replicates=len(rows),
                 mean_capture={m: jfrac(v) for m, v in mean.items()},
                 mean_optimum=jfrac(Fraction(sum(r["optimum"] for r in rows), len(rows))),
                 mean_depth_control={m: jfrac(sum(r[m]["depth_control"] for r in rows) / len(rows))
                                     for m in ("candidate", "betweenness")},
                 mean_union_capture={m: jfrac(Fraction(sum(r[m]["union_capture"] for r in rows), len(rows)))
                                     for m in ("candidate", "betweenness")})
        p["eligible"] = mean["betweenness"] > 0
        if p["eligible"]:
            eligible.append(name)
            p["ratio"] = jfrac(mean["candidate"] / mean["betweenness"])
            p["meets_margin"] = mean["candidate"] >= MARGIN * mean["betweenness"]
            if p["meets_margin"]:
                met.append(name)
            elif worst:
                result["witnesses"][name] = worst[1]
        p["complete"] = True
        with (out / f"{name}.jsonl").open("w") as fh:
            for r in rows:
                fh.write(json.dumps(r, default=str) + "\n")
        p["records_sha256"] = digest(out / f"{name}.jsonl")
    result.update(eligible_projects=eligible, projects_meeting_margin=met)
    if len(eligible) < 4:
        raise ValueError(f"only {len(eligible)} eligible projects")
    result["verdict"] = "PASS" if len(met) >= 4 else "FAIL"


def main():
    started = time.monotonic()
    out = Path(os.environ.get("MATHGRAPH_ARTIFACT_DIR", ROOT / ".gc/artifacts/mathgraph-wkg.45/host"))
    out.mkdir(parents=True, exist_ok=True)
    result = dict(
        bead="mathgraph-wkg.45", verdict="INCONCLUSIVE", command=COMMAND, prereg_sha256=PREREG_HASH,
        claims="Reachability only: no claim that any edge is semantically required or any proof valid.",
        settings=dict(seeds=list(SEEDS), sources=SOURCES, budget_percent=5, margin="11/10",
                      required_projects=4, betweenness_rounding=9,
                      wall_seconds=LIMIT_SECONDS, memory_bytes=LIMIT_BYTES),
        versions=dict(python=platform.python_version(), networkx=nx.__version__,
                      platform=platform.platform()),
        projects={name: dict(complete=False) for name, _, _ in PROJECTS}, witnesses={})

    def timeout(*_):
        raise TimeoutError("25-minute budget exhausted")

    signal.signal(signal.SIGALRM, timeout)
    signal.alarm(LIMIT_SECONDS)
    try:
        _, hard = resource.getrlimit(resource.RLIMIT_AS)
        try:
            resource.setrlimit(resource.RLIMIT_AS, (LIMIT_BYTES, hard))
            result["address_space_limit"] = LIMIT_BYTES
        except (OSError, ValueError) as exc:
            result["address_space_limit"] = f"unavailable ({exc!r}); peak RSS checked"
        result["checkout"] = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"],
                                            check=True, capture_output=True, text=True).stdout.strip()
        score(result, out)
    except Exception as exc:
        result.update(verdict="INCONCLUSIVE", error=f"{type(exc).__name__}: {exc}")
        (out / "error.log").write_text(traceback.format_exc())
    finally:
        signal.alarm(0)
    result.update(seconds=round(time.monotonic() - started, 2), peak_rss_bytes=peak_rss())
    text = json.dumps(result, indent=2, allow_nan=False) + "\n"
    (out / "result.json").write_text(text)
    (HERE / "result.json").write_text(text)
    print(result["verdict"], result.get("error", ""), result.get("projects_meeting_margin"))
    return int(result["verdict"] == "INCONCLUSIVE")


if __name__ == "__main__":
    sys.exit(main())

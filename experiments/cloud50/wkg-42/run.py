#!/usr/bin/env python3
"""Exact edge-deletion widths and depth-matched downstream loads."""
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import signal
from statistics import median
import subprocess
import sys
import time

import networkx as nx

from mathgraph.discovery.ablation_bench import PROJECTS

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PREREG = "d337a4a6fc42f17cfb3bf6e7ae7dcd89d1584c71bae28a2a8180b8594e314942"
INPUT = "56c0388838ff83d3624ca31669d99452eebb195172133c1e7dbb35184d49cdb4"
COMMAND = ('MATHGRAPH_DATA="$PWD/mathgraph-data" '
           'MATHGRAPH_ARTIFACT_DIR="$PWD/.gc/artifacts/mathgraph-wkg.42/local" '
           'uv run python experiments/cloud50/wkg-42/run.py')
MEMORY = 4 * 1024**3
SECONDS = 25 * 60


def peak_bytes():
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return rss if sys.platform == "darwin" else rss * 1024


def load_graph(snapshot, n, m):
    nodes, edges = snapshot["nodes"], snapshot["edges"]
    graph = nx.DiGraph()
    graph.add_nodes_from(sorted(nodes))
    graph.add_edges_from(sorted(edges))
    if (len(nodes), len(edges)) != (n, m) or len(set(nodes)) != n:
        raise ValueError("frozen input counts differ")
    if (len(graph), graph.number_of_edges()) != (n, m) or not nx.is_directed_acyclic_graph(graph):
        raise ValueError("invalid frozen DAG or duplicate edges")
    return graph


def width(graph):
    """Dilworth via matching on the strict order, including non-cover pairs."""
    order = list(nx.topological_sort(graph))
    index = {v: i for i, v in enumerate(order)}
    descendants = {}
    sides = nx.Graph()
    n = len(order)
    sides.add_nodes_from(range(2 * n))
    for u in reversed(order):
        reachable = set(graph[u])
        for v in graph[u]:
            reachable.update(descendants[v])
        descendants[u] = reachable
        sides.add_edges_from((index[u], n + index[v]) for v in reachable)
    matching = nx.bipartite.hopcroft_karp_matching(sides, top_nodes=range(n))
    return n - len(matching) // 2


def double_midranks(values):
    groups = {}
    for node, value in values.items():
        groups.setdefault(value, []).append(node)
    ranks = {}
    offset = 0
    for value in sorted(groups):
        group = groups[value]
        for node in group:
            ranks[node] = 2 * offset + 1 + len(group)
        offset += len(group)
    return ranks


def features(graph):
    depth = {}
    for u in nx.topological_sort(graph):
        depth[u] = max((depth[p] + 1 for p in graph.predecessors(u)), default=0)
    degree = double_midranks(dict(graph.degree()))
    centrality = nx.betweenness_centrality(graph)
    between = double_midranks({v: round(x, 12) for v, x in centrality.items()})
    load = {v: 1 + len(nx.descendants(graph, v)) for v in graph}
    return depth, degree, between, load


def match(covariates, changed, unchanged):
    depth, degree, between, load = covariates
    strata = {}
    for u, v in unchanged:
        strata.setdefault((depth[u], depth[v]), []).append((u, v))

    rows = []
    for u, v in sorted(changed):
        candidates = strata.get((depth[u], depth[v]), [])
        row = {"edge": (u, v), "load": load[v], "depths": (depth[u], depth[v]), "controls": []}
        if candidates:
            distances = {(a, b): abs(degree[u] - degree[a]) + abs(degree[v] - degree[b])
                         + abs(between[u] - between[a]) + abs(between[v] - between[b])
                         for a, b in candidates}
            nearest = min(distances.values())
            controls = sorted(c for c in candidates if distances[c] == nearest)
            baseline = median(load[b] for _, b in controls)
            row.update(controls=controls, distance=nearest / (2 * len(depth)),
                       baseline=baseline, ratio=load[v] / baseline)
        rows.append(row)
    return rows


def evaluate(graph, evidence, progress):
    original = width(graph)
    changed, unchanged = [], []
    covariates = features(graph)
    depth, _, _, load = covariates
    for u, v in sorted(graph.edges()):
        graph.remove_edge(u, v)
        try:
            after = width(graph)
        finally:
            graph.add_edge(u, v)
        if after < original:
            raise ValueError(f"width decreased at {(u, v)}: {original} -> {after}")
        (changed if after > original else unchanged).append((u, v))
        evidence.write(json.dumps(dict(project=graph.name, edge=[u, v], width=original,
                                       after=after, depths=[depth[u], depth[v]], load=load[v])) + "\n")
        progress["deletions_scored"] += 1
        if peak_bytes() > MEMORY:
            raise MemoryError("peak RSS exceeded 4 GiB")
    rows = match(covariates, changed, unchanged)
    for row in rows:
        evidence.write(json.dumps(dict(project=graph.name, treatment=row)) + "\n")
    matched = [r for r in rows if r["controls"]]
    uses = [c for row in matched for c in row["controls"]]
    ratios = [r["ratio"] for r in matched]
    distances = [r["distance"] for r in matched]
    return dict(nodes=len(graph), edges=graph.number_of_edges(), width=original,
                changed=len(changed), unchanged=len(unchanged), matched=len(matched),
                unmatched_no_depth_control=len(rows)-len(matched),
                distinct_controls=len(set(uses)), control_uses=len(uses),
                median_distance=median(distances) if distances else None,
                max_distance=max(distances, default=None),
                median_ratio=median(ratios) if ratios else None,
                example=next((r for r in matched if r["ratio"] < 1.25), None))


def decision(projects):
    n = sum(p["matched"] for p in projects)
    estimable = [p["median_ratio"] for p in projects if p["median_ratio"] is not None]
    passing = sum(r >= 1.25 for r in estimable)
    if len(estimable) != 6 or n < 20:
        verdict = "INCONCLUSIVE"
    else:
        verdict = "SUPPORT" if passing >= 4 else "KILL"
    return dict(matched=n, estimable_projects=len(estimable), passing_projects=passing, verdict=verdict)


def timeout(*_):
    raise TimeoutError("25-minute search budget exhausted")


def main():
    started = time.monotonic()
    signal.signal(signal.SIGALRM, timeout)
    signal.setitimer(signal.ITIMER_REAL, SECONDS)
    artifacts = Path(os.environ["MATHGRAPH_ARTIFACT_DIR"])
    artifacts.mkdir(parents=True, exist_ok=True)
    result = dict(revision=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
                  command=COMMAND, python=platform.python_version(), networkx=nx.__version__,
                  platform=platform.platform(), projects={}, progress={}, verdict="INCONCLUSIVE",
                  settings=dict(seconds=SECONDS, memory_bytes=MEMORY, edge_sampling="census",
                                match="exact endpoint depths, nearest degree and betweenness midranks",
                                load="target plus strict descendants", minimum_pairs=20,
                                minimum_projects=4, minimum_ratio=1.25))
    try:
        soft, hard = resource.getrlimit(resource.RLIMIT_AS)
        try:
            cap = min(v for v in (soft, hard, MEMORY) if v != resource.RLIM_INFINITY)
            resource.setrlimit(resource.RLIMIT_AS, (cap, hard))
            result["address_space_limit"] = cap
        except (OSError, ValueError) as error:
            result["address_space_limit"] = f"{error}; monitoring peak RSS"
        protocol = (HERE / "preregistration.md").read_bytes()
        result["prereg_sha256"] = hashlib.sha256(protocol).hexdigest()
        if result["prereg_sha256"] != PREREG:
            raise ValueError("preregistration digest mismatch")
        data = (Path(os.environ["MATHGRAPH_DATA"]) / "cloud50-wkg/blueprints.json").read_bytes()
        result["input_sha256"] = hashlib.sha256(data).hexdigest()
        if result["input_sha256"] != INPUT:
            raise ValueError("frozen input digest mismatch")
        snapshots = json.loads(data)["projects"]
        if set(snapshots) != {p for p, _, _ in PROJECTS}:
            raise ValueError("project set differs")
        from test_oracle import check_oracles
        result["oracle"] = check_oracles(sys.modules[__name__])
        with (artifacts / "edges.jsonl").open("w") as evidence:
            for project, n, m in PROJECTS:
                progress = result["progress"][project] = dict(deletions_scored=0, expected=m)
                snapshot = snapshots[project]
                graph = load_graph(snapshot, n, m)
                graph.name = project
                summary = evaluate(graph, evidence, progress)
                summary.update(commit=snapshot["commit"], tex_sha256=snapshot["tex_sha256"])
                result["projects"][project] = summary
        result.update(decision(result["projects"].values()))
        if result["verdict"] == "INCONCLUSIVE":
            result["error"] = "insufficient estimable projects or matched treatments"
    except Exception as error:
        result["error"] = f"{type(error).__name__}: {error}"
        result.update(decision(result["projects"].values()), verdict="INCONCLUSIVE")
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        result.update(elapsed_seconds=time.monotonic()-started, peak_rss_bytes=peak_bytes(),
                      unscored_edges=sum(m for _, _, m in PROJECTS) -
                      sum(p["deletions_scored"] for p in result["progress"].values()))
        if result["peak_rss_bytes"] > MEMORY or result["elapsed_seconds"] > SECONDS:
            result.update(verdict="INCONCLUSIVE", error="resource budget exceeded")
        payload = json.dumps(result, indent=2, allow_nan=False) + "\n"
        (HERE / "result.json").write_text(payload)
        (artifacts / "run.log").write_text(payload)
    print(result["verdict"], result.get("error", ""), flush=True)
    return int("error" in result)


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Evaluate keyword-free retrieval on frozen, blinded blueprint graphs."""
import hashlib
import json
import math
import os
import platform
import random
import resource
import signal
import subprocess
import sys
import time
from collections import Counter
from itertools import combinations, product
from pathlib import Path

import networkx as nx

from mathgraph.discovery.ablation_bench import PROJECTS

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
INPUT = "56c0388838ff83d3624ca31669d99452eebb195172133c1e7dbb35184d49cdb4"
PROTOCOL = "20ae398ff0a4c1defd083861c33b14786a745757686bd8495d5f119376d52671"
COMMAND = ('MATHGRAPH_DATA="$PWD/mathgraph-data" '
           'MATHGRAPH_ARTIFACT_DIR="$PWD/.gc/artifacts/mathgraph-wkg.43/local" '
           'uv run python experiments/cloud50/wkg-43/run.py')
NAMES = [p for p, _, _ in PROJECTS]
SEEDS = range(16)
METHODS = ("degree", "role")
MEMORY = 4 * 1024**3
SECONDS = 1500


def digest(data):
    return hashlib.sha256(data).hexdigest()


def save(path, obj):
    data = (json.dumps(obj, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    path.write_bytes(data)
    return digest(data)


def rss():
    value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return value if sys.platform == "darwin" else value * 1024


def check_memory():
    if rss() > MEMORY:
        raise MemoryError("peak RSS exceeded four GiB")


def load_blinded(path, result):
    raw = path.read_bytes()
    result["input_sha256"] = digest(raw)
    if result["input_sha256"] != INPUT:
        raise ValueError("frozen input digest mismatch")
    projects = json.loads(raw)["projects"]
    if set(projects) != set(NAMES):
        raise ValueError("frozen project set mismatch")
    graphs, labels = [], []
    for name, n, m in PROJECTS:
        record = projects[name]
        nodes, edges = sorted(record["nodes"]), record["edges"]
        if len(nodes) != n or len(set(nodes)) != n or len(edges) != m:
            raise ValueError(f"{name} export counts differ")
        ids = list(range(n))
        random.Random("wkg43/ids/" + name).shuffle(ids)
        encode = dict(zip(nodes, ids))
        graph = nx.DiGraph()
        graph.add_nodes_from(range(n))
        graph.add_edges_from((encode[u], encode[v]) for u, v in edges)
        if graph.number_of_edges() != m or not nx.is_directed_acyclic_graph(graph):
            raise ValueError(f"{name} invalid DAG or duplicate edge")
        graphs.append(graph)
        labels.append(dict(zip(ids, nodes)))
        result["inputs"][name] = {k: record[k] for k in ("commit", "tex_sha256")}
        result["inputs"][name].update(nodes=n, edges=m)
    return graphs, labels


def signature(graph, root):
    """Degree vector and normalized distributions of directed neighbor roles."""
    def histogram(neighbors):
        counts = Counter((min(3, graph.in_degree(v)), min(3, graph.out_degree(v)))
                         for v in neighbors)
        n = sum(counts.values())
        return {k: v / n for k, v in counts.items()} if n else {None: 1.0}

    degrees = (math.log1p(graph.in_degree(root)), math.log1p(graph.out_degree(root)))
    return degrees, histogram(graph.predecessors(root)), histogram(graph.successors(root))


def distances(left, right):
    degree = sum(abs(a - b) for a, b in zip(left[0], right[0]))
    role = degree
    for a, b in zip(left[1:], right[1:]):
        role += 0.5 * math.fsum(abs(a.get(k, 0) - b.get(k, 0)) for k in a.keys() | b.keys())
    return round(degree, 12), round(role, 12)


def implant(base, branches, rng):
    graph = base.copy()
    root = len(base)
    parents = list(range(root + 1, root + 1 + len(branches)))
    sink = parents[-1] + 1
    graph.add_edge(root, sink)
    leaf = sink + 1
    for p, count in zip(parents, branches):
        graph.add_edge(p, root)
        for _ in range(count):
            graph.add_edge(leaf, p)
            leaf += 1
    host, parent = rng.randrange(len(base)), rng.choice(parents)
    graph.add_edge(host, parent)
    return graph, root, (host, parent)


def trial(graphs, index, seed):
    target = NAMES[index]
    query_index = (index + 1) % len(graphs)
    rng = random.Random(f"wkg43/{target}/{seed}")
    branches = [rng.randrange(3) for _ in range(rng.randint(1, 3))]
    query, q, qa = implant(graphs[query_index], branches, rng)
    graph, positive, ta = implant(graphs[index], branches, rng)
    order = sorted(graph)
    rng.shuffle(order)
    sig = signature(query, q)
    scores = {v: distances(sig, signature(graph, v)) for v in order}
    row = dict(target=target, query_project=NAMES[query_index], seed=seed, branches=branches,
               query_root=q, positive=positive, query_attachment=qa, target_attachment=ta,
               candidates=len(order))
    for i, method in enumerate(METHODS):
        winner = min(order, key=lambda v: scores[v][i])
        best = scores[winner][i]
        row[method] = dict(winner=winner, hit=winner == positive, distance=best,
                           positive_distance=scores[positive][i],
                           ties=sum(s[i] == best for s in scores.values()))
    return row


def planted(graphs, result, out):
    with (out / "trials.jsonl").open("w") as log:
        for i, name in enumerate(NAMES):
            hits = Counter()
            paired = Counter()
            tied = Counter()
            for seed in SEEDS:
                row = trial(graphs, i, seed)
                for method in METHODS:
                    hits[method] += row[method]["hit"]
                    tied[method] += row[method]["ties"] > 1
                key = tuple(int(row[m]["hit"]) for m in METHODS)
                paired[key] += 1
                if not row["role"]["hit"] and "first_role_miss" not in result:
                    result["first_role_miss"] = row
                log.write(json.dumps(row) + "\n")
                result["progress"]["trials"][name] += 1
                check_memory()
            result["planted"][name] = dict(
                trials=len(SEEDS), hits=dict(hits), top_tied_trials=dict(tied),
                precision_at_1={m: hits[m] / len(SEEDS) for m in METHODS},
                delta=(hits["role"] - hits["degree"]) / len(SEEDS),
                paired_degree_role={f"{a}{b}": paired[a, b] for a, b in product(range(2), repeat=2)})


def diamond(graph, root):
    tested = 0
    for b, c in combinations(sorted(graph.predecessors(root)), 2):
        tested += 1
        for a in sorted(set(graph.predecessors(b)).intersection(graph.predecessors(c))):
            edges = [(a, b), (a, c), (b, root), (c, root)]
            if set(graph.subgraph([a, b, c, root]).edges) == set(edges):
                return edges, tested
    return [], tested


def freeze_nominees(graphs, roster, result, out):
    sigs = [{v: signature(g, v) for v in vs} for g, vs in zip(graphs, roster)]
    leaders = {m: [] for m in METHODS}
    incident = {}
    counts = Counter()
    for i, j in combinations(range(len(graphs)), 2):
        for u, v in product(roster[i], roster[j]):
            pair = (i, u, j, v)
            tie = digest(f"{i}/{u}/{j}/{v}".encode("ascii"))
            for method, d in zip(METHODS, distances(sigs[i][u], sigs[j][v])):
                rank = (d, tie, pair)
                leaders[method] = sorted(leaders[method] + [rank])[:2]
                if method == "role":
                    for k in (i, j):
                        if k not in incident or rank < incident[k]:
                            incident[k] = rank
            counts[i] += 1
            counts[j] += 1
            result["progress"]["real_pairs_scored"] += 1
        check_memory()
    if len(incident) != len(NAMES) or any(len(x) < 2 for x in leaders.values()):
        raise ValueError("missing real candidates")
    def entry(rank):
        return dict(distance=rank[0], tie_sha256=rank[1], opaque_pair=rank[2])
    frozen = {m: [entry(rank) for rank in leaders[m]] for m in METHODS}
    result["incident"] = {NAMES[i]: dict(pairs=counts[i], best_role=entry(incident[i]))
                          for i in range(len(graphs))}
    result["nominations_sha256"] = save(out / "nominations.json", frozen)
    return frozen


def certify(graphs, labels, pair):
    i, u, j, v = pair
    sides = []
    for k, root in ((i, u), (j, v)):
        edges, tested = diamond(graphs[k], root)
        name = labels[k]
        sides.append(dict(project=NAMES[k], root=name[root], parent_pairs_examined=tested,
                          edges=[[name[a], name[b]] for a, b in edges]))
    return dict(sides=sides, shared_diamond=all(s["edges"] for s in sides))


def verdict(projects, witnesses):
    if set(projects) != set(NAMES) or len(witnesses) != 2:
        raise ValueError("incomplete decision denominators")
    cleared = sum(row["delta"] >= 0.10 for row in projects.values())
    certified = sum(w["shared_diamond"] for w in witnesses)
    return dict(verdict="PASS" if cleared >= 4 and certified == 2 else "KILL",
                projects_clearing_margin=cleared, certified_role_pairs=certified)


def evaluate(result, out):
    from test_oracle import run_checks

    result["protocol_sha256"] = digest((HERE / "preregistration.md").read_bytes())
    if result["protocol_sha256"] != PROTOCOL:
        raise ValueError("preregistration digest mismatch")
    result["oracles"] = run_checks()
    path = Path(os.environ.get("MATHGRAPH_DATA", ROOT / "mathgraph-data"))
    graphs, labels = load_blinded(path / "cloud50-wkg/blueprints.json", result)
    roster = [[v for v in sorted(g) if g.in_degree(v) >= 2] for g in graphs]
    result["roster_sha256"] = save(out / "roster.json", dict(zip(NAMES, roster)))
    result["eligible_roots"] = dict(zip(NAMES, map(len, roster)))
    result["real_pairs_planned"] = sum(len(a) * len(b) for a, b in combinations(roster, 2))
    planted(graphs, result, out)
    nominees = freeze_nominees(graphs, roster, result, out)
    result["nominees"] = {}
    for method, pairs in nominees.items():
        evidence = []
        result["nominees"][method] = evidence
        for pair in pairs:
            evidence.append({**pair, **certify(graphs, labels, pair["opaque_pair"])})
    result.update(verdict(result["planted"], result["nominees"]["role"]))


def main():
    start = time.monotonic()
    out = Path(os.environ.get("MATHGRAPH_ARTIFACT_DIR", ROOT / ".gc/artifacts/mathgraph-wkg.43/local"))
    out.mkdir(parents=True, exist_ok=True)
    result = dict(verdict="INCONCLUSIVE", command=COMMAND, inputs={}, planted={},
                  progress=dict(trials=dict.fromkeys(NAMES, 0), real_pairs_scored=0),
                  settings=dict(seeds=list(SEEDS), planned_trials=96, top_k_planted=1,
                                real_top_k=2, degree_bin_cap=3, margin=0.1, projects_required=4,
                                real_witness="induced directed diamond on both sides",
                                wall_seconds_limit=SECONDS, memory_limit_bytes=MEMORY),
                  versions=dict(python=platform.python_version(), networkx=nx.__version__,
                                platform=platform.platform()))
    def timeout(*_):
        raise TimeoutError("25-minute search budget exhausted")

    signal.signal(signal.SIGALRM, timeout)
    signal.alarm(SECONDS)
    try:
        _, hard = resource.getrlimit(resource.RLIMIT_AS)
        try:
            cap = MEMORY if hard == resource.RLIM_INFINITY else min(MEMORY, hard)
            resource.setrlimit(resource.RLIMIT_AS, (cap, hard))
            result["address_space_limit"] = cap
        except (ValueError, OSError) as exc:
            result["address_space_limit"] = f"peak RSS monitored: {exc}"
        result["checkout"] = subprocess.check_output(
            ["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
        evaluate(result, out)
        check_memory()
    except Exception as exc:
        result.update(verdict="INCONCLUSIVE", error=f"{type(exc).__name__}: {exc}")
    finally:
        signal.alarm(0)
    result.update(seconds=round(time.monotonic() - start, 4), peak_rss_bytes=rss())
    result["trials_skipped"] = 96 - sum(result["progress"]["trials"].values())
    save(HERE / "result.json", result)
    save(out / "run.log", result)
    print(result["verdict"], result.get("error", ""), result["progress"], flush=True)
    return int(result["verdict"] == "INCONCLUSIVE")


if __name__ == "__main__":
    sys.exit(main())

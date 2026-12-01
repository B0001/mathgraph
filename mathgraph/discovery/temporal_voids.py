"""Preregistered first-parent replay of authored dependency edges."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
from itertools import combinations
import json
from pathlib import Path
import random
from subprocess import CalledProcessError
from tempfile import TemporaryDirectory
import time

import networkx as nx
import numpy as np

from ..graph import build_graph
from ..latex import read_project
from ..replay import Repo
from .homology_holes import detect_topological_voids
from .publish_hypotheses import graph_from_json

SEED = 20261130
WINDOW = 90 * 86400
PREREG = Path(__file__).resolve().parents[2] / "sandbox-handoffs/mathgraph-juw.5-prereg.md"
TIPS = {
    "pfr": "1ef23c3c5a83db690fe3b3b5c2e8299fae17b81a",
    "carleson": "f7487cc9da4d1e73f009dc0280cd5b958f3e2c78",
    "FLT": "019805815d7da565ed1e9f427b6fbd0cbc9d00d3",
    "con-nf": "edbce7eb98351870f553cfab6ccb7cab327e4259",
    "LeanAPAP": "fb5cb9c4f594cbeeb160c715618d13640984c521",
    "equational_theories": "dbc9a2bf0c939e7c646841e679f0f7fb6cfe4e15",
}
PROTOCOL = "3fabb37e8bff2aac105cf73a3c35318920012a2da1665ab7db1e0f0faabeb54b"


def pair(a, b):
    return tuple(sorted((a, b)))


def degrees(graph):
    cuts = (0, 1, 3, 7)
    return {node: sum(degree > cut for cut in cuts) for node, degree in graph.degree()}


def match_snapshot(graph, first, cutoff, rng):
    undirected = graph.to_undirected()
    distances = dict(nx.all_pairs_shortest_path_length(undirected, cutoff=3))
    bins = degrees(graph)
    ancestors = {node: nx.ancestors(graph, node) for node in graph}
    voids = {pair(v.source_node, v.target_node) for v in detect_topological_voids(graph)}
    strata = defaultdict(lambda: ([], []))
    at_risk_events = set()
    for a, b in combinations(sorted(graph), 2):
        candidate = (a, b)
        when = first.get(candidate)
        if when is not None and when <= cutoff:
            continue
        event = when is not None and when <= cutoff + WINDOW
        if event:
            at_risk_events.add(candidate)
        key = (distances[a].get(b, 4), *sorted((bins[a], bins[b])),
               a in ancestors[b] or b in ancestors[a])
        strata[key][candidate not in voids].append(event)
    counts = Counter()
    for key in sorted(strata):
        cases, controls = strata[key]
        size = min(len(cases), len(controls))
        counts["eligible_voids"] += len(cases)
        counts["matched"] += size
        counts["void_events"] += sum(rng.sample(cases, size))
        counts["control_events"] += sum(rng.sample(controls, size))
    return dict(counts), at_risk_events


def read_graph(repo, blobs, directory):
    paths = []
    for sha, source in blobs:
        target = directory / source
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(repo[sha])
        paths.append(str(target))
    blocks = read_project(paths)
    labels = Counter(block.label for block in blocks if block.kind != "proof" and block.label)
    graph = graph_from_json(build_graph(blocks), {"uses"})
    labeled = {node for node, count in labels.items() if count == 1}
    graph = graph.subgraph(labeled).copy()
    graph.add_nodes_from(sorted(labeled))
    return graph


def month_starts(start, end):
    first = datetime.fromtimestamp(start, timezone.utc)
    year, month = first.year, first.month
    while True:
        moment = datetime(year, month, 1, tzinfo=timezone.utc)
        timestamp = int(moment.timestamp())
        if timestamp + WINDOW > end:
            return
        if timestamp >= start:
            yield timestamp, moment.strftime("%Y-%m")
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)


def study(path, tip, deadline):
    repo = Repo(str(path))
    if repo.git("rev-parse", "--is-shallow-repository").strip() != b"false":
        raise ValueError("shallow history cannot establish first appearance")
    tip_time = int(repo.git("show", "-s", "--format=%ct", tip))
    timeline = repo.git("log", "--first-parent", "--reverse", "--format=%ct %H",
                        tip, "--", "blueprint/src").decode().splitlines()
    if not timeline:
        return {"tip": tip, "months": [], "missing": "no blueprint/src history"}
    first_time = int(timeline[0].split()[0])
    pending = iter(month_starts(first_time, tip_time))
    month = next(pending, None)
    snapshots, first = [], {}
    previous_graph, previous_blobs = nx.DiGraph(), ()
    previous_time = first_time
    cache = {}
    with TemporaryDirectory() as temporary:
        for line in timeline:
            if time.monotonic() >= deadline:
                raise TimeoutError("registered replay budget exhausted")
            historical_time, commit = line.split()
            historical_time = max(int(historical_time), previous_time)
            while month is not None and month[0] < historical_time:
                snapshots.append((*month, previous_graph))
                month = next(pending, None)
            blobs = tuple(repo.blobs(commit, ".tex", ("blueprint/src",)))
            if blobs != previous_blobs:
                cache.update(repo.read(sorted({sha for sha, _ in blobs if sha not in cache})))
                previous_graph = read_graph(cache, blobs, Path(temporary))
                previous_blobs = blobs
                for a, b in previous_graph.edges():
                    first.setdefault(pair(a, b), historical_time)
            previous_time = historical_time
        while month is not None:
            snapshots.append((*month, previous_graph))
            month = next(pending, None)
    rng = random.Random(SEED)
    rows, events = [], set()
    for timestamp, name, graph in snapshots:
        if time.monotonic() >= deadline:
            raise TimeoutError("registered matching budget exhausted")
        if not graph or not nx.is_directed_acyclic_graph(graph):
            rows.append({"month": name, "skipped": "empty or cyclic graph"})
            continue
        counts, observed = match_snapshot(graph, first, timestamp, rng)
        events.update(observed)
        rows.append({"month": name, "at_risk_events": len(observed), **counts})
    result = {key: sum(row.get(key, 0) for row in rows)
              for key in ("matched", "void_events", "control_events", "eligible_voids")}
    return {"tip": tip, "months": rows, "distinct_at_risk_events": len(events), **result}


def decide(projects, errors):
    eligible = [p for p in projects.values() if p.get("matched")]
    events = sum(p.get("distinct_at_risk_events", 0) for p in projects.values())
    pooled = sum(p["matched"] for p in eligible)
    case_events = sum(p["void_events"] for p in eligible)
    control_events = sum(p["control_events"] for p in eligible)
    case_rate = case_events / pooled if pooled else None
    control_rate = control_events / pooled if pooled else None
    diff = (case_events - control_events) / pooled if pooled else None
    ci = None
    if eligible:
        rng = random.Random(SEED)
        values = []
        for _ in range(10000):
            sample = rng.choices(eligible, k=len(eligible))
            values.append(sum(p["void_events"] - p["control_events"] for p in sample)
                          / sum(p["matched"] for p in sample))
        ci = np.percentile(values, [2.5, 97.5]).tolist()
    if errors or events < 100 or len(eligible) < 3:
        verdict = "INCONCLUSIVE"
    else:
        verdict = "SURVIVE" if diff >= 0.01 and ci[0] > 0 else "KILL"
    return {"verdict": verdict, "distinct_at_risk_events": events, "eligible_projects": len(eligible),
            "matched_pairs_per_arm": pooled, "void_events": case_events, "control_events": control_events,
            "void_rate": case_rate, "control_rate": control_rate, "difference": diff, "cluster_ci": ci}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--clones", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if hashlib.sha256(PREREG.read_bytes()).hexdigest() != PROTOCOL:
        parser.error("registered protocol digest mismatch")
    deadline = time.monotonic() + 1200
    projects, errors = {}, {}
    for name, tip in TIPS.items():
        path = args.clones.resolve() / name
        try:
            if not path.is_dir() or Path(Repo(str(path)).git("rev-parse", "--show-toplevel")
                                           .decode().strip()) != path:
                raise ValueError("missing project clone")
            projects[name] = study(path, tip, deadline)
            print(name, projects[name].get("matched", 0), flush=True)
        except (OSError, ValueError, CalledProcessError) as exc:
            errors[name] = str(exc)
    result = {"protocol_sha256": PROTOCOL, "projects": projects, "errors": errors, **decide(projects, errors)}
    args.out.write_text(json.dumps(result, indent=2) + "\n")
    print(result["verdict"], flush=True)


if __name__ == "__main__":
    main()

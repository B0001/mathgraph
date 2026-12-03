#!/usr/bin/env python3
"""Bounded width-sensitivity experiment, using only the Python standard library."""

import hashlib
import json
import os
from pathlib import Path
import platform
import random
import resource
import signal
import subprocess
import sys
import traceback
from collections import defaultdict
from itertools import combinations, pairwise
from fractions import Fraction

ROOT = Path(__file__).resolve().parent
PROTOCOL = "936cddf0a62a96dab5e20515f8c817f1cf6637d8ed83f00e044bac96e70336d2"
REPRO = "timeout 1500s python3 -B experiments/cloud50/wkg-03/run.py"


def possible_edges(layers):
    return [(u, v) for left, right in pairwise(layers) for u in left for v in right]


def generate(seed):
    rng = random.Random(seed)
    layers = []
    start = 0
    for _ in range(rng.randint(3, 6)):
        end = start + rng.randint(2, 5)
        layers.append(tuple(range(start, end)))
        start = end
    return layers, {edge for edge in possible_edges(layers) if rng.random() < 0.30}


def adjacency(vertices, edges):
    outgoing = {u: set() for u in vertices}
    for u, v in edges:
        outgoing[u].add(v)
    return outgoing


def match_size(rows):
    owners = {}

    def augment(u, seen):
        for v in sorted(rows[u]):
            if v in seen:
                continue
            seen.add(v)
            if v not in owners or augment(owners[v], seen):
                owners[v] = u
                return True
        return False

    return sum(augment(u, set()) for u in rows)


def width(vertices, edges):
    outgoing = adjacency(vertices, edges)
    closure = {}
    for u in reversed(vertices):
        closure[u] = outgoing[u].union(*(closure[v] for v in outgoing[u]))
    return len(vertices) - match_size(closure)


def detour_count(outgoing, edge):
    u, v = edge
    return match_size({x: outgoing[x] & outgoing[v] for x in outgoing[u] - {v}})


def assess(layers, edges):
    vertices = tuple(u for layer in layers for u in layer)
    outgoing = adjacency(vertices, edges)
    indegrees = dict.fromkeys(vertices, 0)
    for _, v in edges:
        indegrees[v] += 1
    before = width(vertices, edges)
    return {
        (u, v): (before, width(vertices, edges - {(u, v)}),
                 detour_count(outgoing, (u, v)), len(outgoing[u]) * indegrees[v])
        for u, v in sorted(edges)
    }


def average_precision(scored):
    groups = defaultdict(list)
    for score, label in scored:
        groups[score].append(label)
    positives = sum(map(sum, groups.values()))
    seen = hits = 0
    ap = Fraction()
    for score in sorted(groups, reverse=True):
        labels = groups[score]
        new_hits = sum(labels)
        seen += len(labels)
        hits += new_hits
        ap += Fraction(new_hits * hits, positives * seen)
    return ap


def minimize(layers, edges, edge):
    def preserves(candidate_layers, candidate_edges):
        before, after, count, _ = assess_edge(candidate_layers, candidate_edges, edge)
        return after > before and count >= 2

    while True:
        vertices = sorted(u for layer in layers for u in layer if u not in edge)
        for u in vertices:
            new_layers = [tuple(v for v in layer if v != u) for layer in layers]
            new_edges = {pair for pair in edges if u not in pair}
            if preserves(new_layers, new_edges):
                layers, edges = new_layers, new_edges
                break
        else:
            for pair in sorted(edges - {edge}):
                if preserves(layers, edges - {pair}):
                    edges = edges - {pair}
                    break
            else:
                return layers, edges


def assess_edge(layers, edges, edge):
    vertices = tuple(u for layer in layers for u in layer)
    u, v = edge
    outgoing = adjacency(vertices, edges)
    return (width(vertices, edges), width(vertices, edges - {edge}),
            detour_count(outgoing, edge),
            len(outgoing[u]) * sum(target == v for _, target in edges))


def witness(layers, edges, seed, edge):
    before, after, count, degree = assess_edge(layers, edges, edge)
    return dict(seed=seed, layers=layers, edges=sorted(edges), edge=edge,
                width_before=before, width_after=after, detour_count=count,
                degree_product=degree)


def oracle_checks():
    layers = [(0, 1), (2, 3), (4, 5)]
    vertices = tuple(range(6))
    options = possible_edges(layers)
    counts = dict(graphs=0, edge_deletions=0, detour_scores=0)

    def brute_width(edges):
        comparable = edges | {(u, w) for u, v in edges for x, w in edges if v == x}
        return max(
            size for size in range(7)
            for subset in combinations(vertices, size)
            if all(pair not in comparable for pair in combinations(subset, 2))
        )

    for mask in range(1 << len(options)):
        edges = {edge for i, edge in enumerate(options) if mask & (1 << i)}
        before = brute_width(edges)
        if before != width(vertices, edges):
            raise AssertionError(("base width", mask))
        counts["graphs"] += 1
        for (u, v), (base, after, count, _) in assess(layers, edges).items():
            if base != before or after != brute_width(edges - {(u, v)}):
                raise AssertionError(("deleted width", mask, u, v))
            counts["edge_deletions"] += 1
            paths = [(x, y) for x, y in edges if x != v and
                     (u, x) in edges and (v, y) in edges]
            expected = max(
                size for size in range(len(paths) + 1)
                for subset in combinations(paths, size)
                if len({x for x, _ in subset}) == len({y for _, y in subset}) == size
            )
            if count != expected:
                raise AssertionError(("detour count", mask, u, v))
            counts["detour_scores"] += 1
    if average_precision([(0, True), (1, True), (1, False)]) != Fraction(7, 12):
        raise AssertionError("tied AP")
    return counts


def search(report, rows):
    if hashlib.sha256((ROOT / "prereg.md").read_bytes()).hexdigest() != PROTOCOL:
        raise ValueError("Preregistration hash mismatch")
    report["oracle"] = oracle_checks()
    smallest = None
    for seed in range(80):
        layers, edges = generate(seed)
        n = sum(map(len, layers))
        scores = assess(layers, edges)

        def reverse(u):
            return n - 1 - u

        relabeled = assess(
            [tuple(map(reverse, layer)) for layer in layers],
            {(reverse(u), reverse(v)) for u, v in edges},
        )
        if scores != {(reverse(u), reverse(v)): score for (u, v), score in relabeled.items()}:
            raise AssertionError(("relabeling", seed))
        for edge, (before, after, count, degree) in scores.items():
            if after < before:
                raise AssertionError(("width decreased", seed, edge))
            if after > before and count >= 2:
                key = (n, len(edges), seed, edge)
                if smallest is None or key < smallest[0]:
                    smallest = (key, layers, edges)
        rows.append(dict(seed=seed, layers=layers, edges=[
            dict(edge=edge, width_before=before, width_after=after,
                 detour_count=count, degree_product=degree)
            for edge, (before, after, count, degree) in scores.items()
        ]))

    if smallest:
        (_, _, seed, edge), layers, edges = smallest
        report["smallest_sampled_witness"] = witness(layers, edges, seed, edge)
        layers, edges = minimize(layers, edges, edge)
        report["deletion_minimal_witness"] = witness(layers, edges, seed, edge)

    all_edges = [row for graph in rows for row in graph["edges"]]
    labels = [row["width_after"] > row["width_before"] for row in all_edges]
    if not any(labels) or all(labels):
        raise ValueError("Width-change labels have only one class")
    detour = average_precision([(-row["detour_count"], label)
                                for row, label in zip(all_edges, labels)])
    degree = average_precision([(-row["degree_product"], label)
                                for row, label in zip(all_edges, labels)])
    report["metrics"] = dict(detour_ap=float(detour), degree_ap=float(degree),
                             lift=float(detour - degree), required_lift=0.05)
    report["verdict"] = "PASS" if detour - degree >= Fraction(1, 20) else "FAIL"


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def main():
    def stop(_signal, _frame):
        raise TimeoutError("Worker reached the wall-clock limit")

    signal.signal(signal.SIGTERM, stop)
    rows = []
    report = dict(
        verdict="INCONCLUSIVE", error=None, smallest_sampled_witness=None,
        deletion_minimal_witness=None, reproduction=REPRO,
        checkout_sha=subprocess.check_output(["git", "rev-parse", "HEAD"],
                                             cwd=ROOT, text=True).strip(),
        preregistration_sha256=PROTOCOL,
        versions=dict(python=platform.python_version(),
                      implementation=platform.python_implementation(),
                      external_packages={}),
        settings=dict(generator="v1", seeds=list(range(80)), layers=[3, 6],
                      layer_size=[2, 5], edge_probability=0.30, high_detour=2,
                      degree_score="-outdegree(u)*indegree(v)", wall_seconds=1500,
                      address_space_bytes=4 * 1024**3),
    )
    try:
        cap = report["settings"]["address_space_bytes"]
        _, hard = resource.getrlimit(resource.RLIMIT_AS)
        limit = cap if hard == resource.RLIM_INFINITY else min(cap, hard)
        try:
            resource.setrlimit(resource.RLIMIT_AS, (limit, hard))
        except ValueError as exc:  # ponytail: macOS rejects RLIMIT_AS; measure peak RSS outside instead
            report["address_space_limit_error"] = str(exc)
        search(report, rows)
    except Exception as exc:
        report["error"] = f"{type(exc).__name__}: {exc}"
        traceback.print_exc()
    all_edges = [row for graph in rows for row in graph["edges"]]
    high = [row for row in all_edges if row["detour_count"] >= 2]

    def positive_count(edges):
        return sum(row["width_after"] > row["width_before"] for row in edges)

    report["denominators"] = dict(
        graphs_expected=80, graphs_completed=len(rows), relabeling_checks=len(rows),
        skipped_seeds=list(range(len(rows), 80)), edges=len(all_edges),
        empty_graphs=sum(not graph["edges"] for graph in rows),
        positives=positive_count(all_edges), high_detour_edges=len(high),
        high_detour_positives=positive_count(high),
    )
    artifact_dir = os.environ.get("MATHGRAPH_ARTIFACT_DIR")
    if artifact_dir:
        artifact = Path(artifact_dir)
        artifact.mkdir(parents=True, exist_ok=True)
        write_json(artifact / "wkg-03-edges.json", rows)
    write_json(ROOT / "result.json", report)
    print(json.dumps(report, sort_keys=True))
    return int(report["verdict"] == "INCONCLUSIVE")


if __name__ == "__main__":
    sys.exit(main())

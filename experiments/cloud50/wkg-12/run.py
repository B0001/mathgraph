#!/usr/bin/env python3
"""Exact finite experiment for mathgraph-wkg.12."""
import argparse
from collections import deque
from hashlib import sha256
from itertools import combinations, product
import json
from pathlib import Path
import platform
import random
import resource
import signal
import subprocess

CYCLES = (4, 5, 6)
LENGTHS = (1, 2, 3)
SECONDS = 25 * 60
BYTES = 4 * 1024**3
REPRODUCE = "python3 experiments/cloud50/wkg-12/run.py > experiments/cloud50/wkg-12/results.json"


def edges_of(edges):
    return tuple(sorted(tuple(sorted(edge)) for edge in edges))


def instances(c):
    for distance, a, b in product(range(1, c // 2 + 1), LENGTHS, LENGTHS):
        edges = [(i, (i + 1) % c) for i in range(c)]
        next_vertex = c
        for site, length in ((0, a), (distance, b)):
            for _ in range(length):
                edges.append((site, next_vertex))
                site = next_vertex
                next_vertex += 1
        yield edges_of(edges)


def relabel(edges, permutation):
    return edges_of((permutation[u], permutation[v]) for u, v in edges)


def features(edges):
    neighbors = [set() for _ in range(len(edges))]
    for u, v in edges:
        neighbors[u].add(v)
        neighbors[v].add(u)

    core = set(range(len(neighbors)))
    degrees = list(map(len, neighbors))
    leaves = deque(i for i, degree in enumerate(degrees) if degree == 1)
    leaf_count = len(leaves)
    sizes = [0] * len(neighbors)
    while leaves:
        u = leaves.popleft()
        core.remove(u)
        v, = neighbors[u] & core
        sizes[v] += sizes[u] + 1
        degrees[v] -= 1
        if degrees[v] == 1:
            leaves.append(v)

    cycle = [min(core)]
    cycle.append(min(neighbors[cycle[0]] & core))
    while len(cycle) < len(core):
        v, = (neighbors[cycle[-1]] & core) - {cycle[-2]}
        cycle.append(v)
    profile = tuple(sizes[u] for u in cycle)
    c = len(profile)
    i, j = (i for i, size in enumerate(profile) if size)
    distance = min(j - i, c - (j - i))
    size_marginal = tuple(sorted((profile[i], profile[j])))
    candidate = min(
        order[k:] + order[:k]
        for order in (profile, profile[::-1])
        for k in range(c)
    )
    label = (c, distance, *size_marginal)
    return label, size_marginal, distance, candidate, leaf_count


def verify_spectrum(edges, c):
    arcs = edges + tuple((v, u) for u, v in edges)
    transitions = [
        [j for j, (x, y) in enumerate(arcs) if v == x and u != y]
        for u, v in arcs
    ]
    dimension = len(arcs)
    traces = [0] * dimension
    for start in range(dimension):
        paths = {start: 1}
        for k in range(dimension):
            extended = {}
            for end, count in paths.items():
                for successor in transitions[end]:
                    extended[successor] = extended.get(successor, 0) + count
            paths = extended
            traces[k] += paths.get(start, 0)
            if not paths:
                break
    for k, observed in enumerate(traces, 1):
        expected = 2 * c if k % c == 0 else 0
        if observed != expected:
            raise ValueError(f"trace at power {k}: {observed} != {expected}; {edges}")


def compare(representatives):
    strata = {}
    for label, (edges, signatures) in sorted(representatives.items()):
        key = (label[0], sum(label[2:]))
        strata.setdefault(key, []).append((label, edges, signatures))
    rows = []
    collisions = []
    baseline_witnesses = []
    for (c, size), group in strata.items():
        counts = dict(pairs=0, size=0, distance=0, candidate=0)
        for left, right in combinations(group, 2):
            counts["pairs"] += 1
            separates = [x != y for x, y in zip(left[2], right[2])]
            for key, separated in zip(("size", "distance", "candidate"), separates):
                counts[key] += separated
            if not separates[2] or not separates[0]:
                witness = {
                    "vertices": c + size,
                    "labels": [left[0], right[0]],
                    "edges": [left[1], right[1]],
                }
                if not separates[2]:
                    collisions.append(witness)
                if separates[2] and not separates[0]:
                    baseline_witnesses.append(witness)
        rows.append(dict(cycle=c, total_path_length=size, classes=len(group), **counts))
    pooled = {key: sum(row[key] for row in rows)
              for key in ("pairs", "size", "distance", "candidate")}
    return rows, pooled, collisions, min(
        baseline_witnesses, key=lambda w: (w["vertices"], w["labels"]), default=None
    )


def deadline(_signal, _frame):
    raise TimeoutError("25-minute experiment budget expired")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    directory = Path(__file__).resolve().parent
    signal.signal(signal.SIGALRM, deadline)
    signal.alarm(SECONDS)
    _, hard_limit = resource.getrlimit(resource.RLIMIT_AS)
    soft_limit = BYTES if hard_limit == resource.RLIM_INFINITY else min(BYTES, hard_limit)
    result = {
        "bead": "mathgraph-wkg.12",
        "checkout_sha": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=directory, text=True
        ).strip(),
        "reproduce": REPRODUCE,
        "generator": "two-pendant-paths-v1",
        "preregistration_sha256": sha256((directory / "preregistration.md").read_bytes()).hexdigest(),
        "versions": {"python": platform.python_version(), "third_party": {}},
        "settings": {
            "cycle_lengths": CYCLES, "path_lengths": LENGTHS, "leaves": 2,
            "max_seconds": SECONDS, "max_address_space_bytes": soft_limit,
            "threshold": 0.15, "seed": "zero-based generation index within family",
        },
        "expected_instances": {c: (c // 2) * len(LENGTHS)**2 for c in CYCLES},
        "processed_instances": {c: 0 for c in CYCLES},
        "spectrum_checks": 0,
        "relabel_checks": 0,
        "relabel_failures": [],
        "error": None,
    }
    representatives = {}
    try:
        resource.setrlimit(resource.RLIMIT_AS, (soft_limit, hard_limit))
    except ValueError as exc:
        if platform.system() != "Darwin":
            raise
        result["address_space_limit_error"] = str(exc)
    try:
        for c in CYCLES:
            for seed, edges in enumerate(instances(c)):
                original = features(edges)
                if original[0][0] != c or original[4] != 2:
                    raise ValueError(f"unexpected core or leaf count: {edges}")
                permutation = list(range(len(edges)))
                random.Random(seed).shuffle(permutation)
                permuted = relabel(edges, permutation)
                for case in (edges, permuted):
                    verify_spectrum(case, c)
                    result["spectrum_checks"] += 1
                result["relabel_checks"] += 1
                if features(permuted) != original:
                    result["relabel_failures"].append(dict(edges=edges, permuted=permuted))
                representatives.setdefault(original[0], (edges, original[1:4]))
                result["processed_instances"][c] += 1
    except (ValueError, MemoryError, TimeoutError) as error:
        result["error"] = f"{type(error).__name__}: {error}"
    finally:
        signal.alarm(0)

    rows, pooled, collisions, witness = compare(representatives)
    pairs = pooled["pairs"]
    delta = pooled["candidate"] - pooled["size"]
    rates = {k: pooled[k] / pairs for k in ("size", "distance", "candidate")} if pairs else {}
    skipped = sum(result["expected_instances"].values()) - sum(result["processed_instances"].values())
    verdict = "INCONCLUSIVE"
    if pairs and not skipped and result["error"] is None:
        verdict = "PASS" if 20 * delta >= 3 * pairs and not result["relabel_failures"] else "FAIL"
    result.update(
        verdict=verdict, skipped_instances=skipped, strata=rows, pooled=pooled,
        separation_rates=rates, lift=delta / pairs if pairs else None,
        candidate_collisions=collisions, smallest_separated_baseline_collision=witness,
    )
    print(json.dumps(result, indent=2))
    return int(verdict == "INCONCLUSIVE")


if __name__ == "__main__":
    raise SystemExit(main())

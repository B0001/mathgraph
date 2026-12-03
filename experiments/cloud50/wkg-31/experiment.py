#!/usr/bin/env python3
"""Bounded transitive-reduction experiment; see preregistration.md."""

import argparse
from collections import Counter
import gc
import hashlib
import json
from pathlib import Path
import platform
from random import Random
import resource
import signal
from statistics import median
import subprocess
from time import monotonic, perf_counter_ns
import tracemalloc

import networkx as nx


SIZES = {"wide": (512, 1024, 2048, 4096), "chain": (64, 512),
         "preferential": (64, 512)}
SEEDS = range(8)
REPEATS = 7
LIMIT_SECONDS = 24 * 60
LIMIT_BYTES = 4 * 1024**3


def bitset_reduction(adj):
    reach = [0] * len(adj)
    reduced = [()] * len(adj)
    for source in reversed(range(len(adj))):
        covered = 0
        keep = []
        for target in adj[source]:
            bit = 1 << target
            if not covered & bit:
                keep.append(target)
                covered |= bit | reach[target]
        reach[source] = covered
        reduced[source] = tuple(keep)
    return tuple(reduced)


def layered_reduction(adj):
    layers = [0] * len(adj)
    for source, children in enumerate(adj):
        next_layer = layers[source] + 1
        for target in children:
            if layers[target] < next_layer:
                layers[target] = next_layer

    reduced = list(adj)
    for source, children in enumerate(adj):
        if len(children) < 2:
            continue
        low = high = layers[children[0]]
        for child in children[1:]:
            layer = layers[child]
            if layer < low:
                low = layer
            if layer > high:
                high = layer
        if low == high:
            continue

        # Every alternate path starts at a direct child on an earlier layer.
        # Seed the traversal one step beyond those children so every hit has
        # path length at least two.
        target_bits = {child: 1 << i for i, child in enumerate(children)
                       if layers[child] > low}
        pending = [target for child in children if layers[child] < high
                   for target in adj[child] if layers[target] <= high]
        seen = set()
        hits = 0
        while pending:
            target = pending.pop()
            if target in seen:
                continue
            seen.add(target)
            hits |= target_bits.get(target, 0)
            if layers[target] < high:
                pending.extend(child for child in adj[target]
                               if layers[child] <= high)
        if hits:
            reduced[source] = tuple(child for child in children
                                    if not hits & target_bits.get(child, 0))
    return tuple(reduced)


def edges(adj):
    return {(source, target) for source, children in enumerate(adj)
            for target in children}


def adjacency(n, pairs):
    rows = [[] for _ in range(n)]
    for source, target in pairs:
        rows[source].append(target)
    return tuple(tuple(sorted(row)) for row in rows)


def generate(family, n, seed):
    rng = Random(seed)
    pairs = []
    if family == "wide":
        width = n // 8
        for source in range(n - width):
            start = (source // width + 1) * width
            pairs.extend((source, target) for target in
                         rng.sample(range(start, start + width), 3))
            if start + width < n and rng.randrange(8) == 0:
                pairs.append((source, rng.randrange(start + width, start + 2 * width)))
    elif family == "chain":
        pairs = [(source, source + 1) for source in range(n - 1)]
        for source in range(n - 2):
            if rng.randrange(4) == 0:
                pairs.append((source, source + rng.randint(2, min(8, n - 1 - source))))
    else:
        population = []
        for target in range(n):
            parents = set()
            # Successive weighted draws without replacement. This bounds the
            # sampler even if one vertex has most of the weight.
            for _ in range(min(3, target)):
                parent = rng.choice([node for node in population if node not in parents])
                parents.add(parent)
                pairs.append((parent, target))
            population.extend(sorted(parents))
            population.append(target)
    return adjacency(n, pairs)


def exact_cases():
    for n in range(6):
        possible = [(u, v) for u in range(n) for v in range(u + 1, n)]
        for mask in range(1 << len(possible)):
            yield adjacency(n, (edge for i, edge in enumerate(possible) if mask >> i & 1))


def path_exists(rows, source, target):
    pending = [v for v in rows[source] if v < target]
    seen = set(pending)
    while pending:
        node = pending.pop()
        for child in rows[node]:
            if child == target:
                return True
            if child < target and child not in seen:
                seen.add(child)
                pending.append(child)
    return False


def certify(adj, reduced):
    original_edges = edges(adj)
    reduction_edges = edges(reduced)
    if not reduction_edges <= original_edges:
        return "new edge"
    for source, target in sorted(original_edges):
        retained = (source, target) in reduction_edges
        alternate = path_exists(reduced, source, target)
        if retained and alternate:
            return f"dispensable edge {(source, target)}"
        if not retained and not alternate:
            return f"lost reachability {(source, target)}"
    return None


def relabel(graph, seed):
    labels = list(graph)
    Random(seed).shuffle(labels)
    mapping = dict(zip(graph, labels))
    # Insert in a new order, even for graph classes with many valid orders.
    renamed = nx.DiGraph()
    renamed.add_nodes_from(sorted(labels))
    renamed.add_edges_from((mapping[u], mapping[v]) for u, v in graph.edges)
    inverse = {label: node for node, label in mapping.items()}
    order = [inverse[label] for label in nx.topological_sort(renamed)]
    index = {node: i for i, node in enumerate(order)}
    rows = adjacency(len(order), ((index[u], index[v]) for u, v in graph.edges))
    return rows, order


def verify(adj, relabel_seed=None):
    graph = nx.DiGraph()
    graph.add_nodes_from(range(len(adj)))
    graph.add_edges_from(edges(adj))
    oracle = set(nx.transitive_reduction(graph).edges)
    candidate = layered_reduction(adj)
    if edges(candidate) != oracle:
        return "candidate disagrees with NetworkX"
    if edges(bitset_reduction(adj)) != oracle:
        return "baseline disagrees with NetworkX"
    failure = certify(adj, candidate)
    if failure or relabel_seed is None:
        return failure

    rows, order = relabel(graph, relabel_seed)
    for method in (layered_reduction, bitset_reduction):
        mapped = {(order[u], order[v]) for u, v in edges(method(rows))}
        if mapped != oracle:
            return f"{method.__name__} disagrees after relabeling"
    return None


def minimize(adj, seed, failure):
    pairs = sorted(edges(adj))
    deadline = monotonic() + 5
    calls = 0
    # Inspect at most 64 original edges. Retain only deletions reproducing
    # the same failure.
    for edge in pairs[:64]:
        if monotonic() >= deadline:
            break
        trial = adjacency(len(adj), (other for other in pairs if other != edge))
        calls += 1
        if verify(trial, seed) == failure:
            pairs.remove(edge)
    return {"edges": pairs, "oracle_calls": calls}


def benchmark(adj):
    methods = (bitset_reduction, layered_reduction)
    times = [[], []]
    for repeat in range(REPEATS):
        for i in (repeat % 2, 1 - repeat % 2):
            start = perf_counter_ns()
            result = methods[i](adj)
            times[i].append(perf_counter_ns() - start)
            del result

    peaks = []
    for method in methods:
        gc.collect()
        tracemalloc.start()
        try:
            result = method(adj)
            peaks.append(tracemalloc.get_traced_memory()[1])
            del result
        finally:
            tracemalloc.stop()
    return {
        "baseline_ns": times[0], "candidate_ns": times[1],
        "speedup": median(times[0]) / median(times[1]),
        "baseline_peak_bytes": peaks[0], "candidate_peak_bytes": peaks[1],
    }


def deadline_handler(_signal, _frame):
    raise TimeoutError("24-minute experiment deadline reached")


def write_json(path, report):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    temporary.replace(path)


def run(output):
    start = monotonic()
    report = {
        "source_sha": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "python": platform.python_version(), "networkx": nx.__version__,
        "platform": platform.platform(),
        "generator_version": 1, "settings": {
            "sizes": SIZES, "seeds": list(SEEDS), "repeats": REPEATS,
            "address_space_limit_bytes": LIMIT_BYTES, "timeout_seconds": LIMIT_SECONDS,
            "exact_vertex_range": [0, 5], "required_speedup": 2,
            "max_minimizer_calls": 64, "minimizer_seconds_between_calls": 5,
        },
        "expected": {"exact": sum(1 << (n * (n - 1) // 2) for n in range(6)),
                     **{family: len(sizes) * len(SEEDS) for family, sizes in SIZES.items()},
                     "benchmark": len(SIZES["wide"]) * len(SEEDS)},
        "benchmarks": [], "witness": None, "error": None, "verdict": "INCONCLUSIVE",
    }
    completed = Counter()
    active = None
    macos = platform.system() == "Darwin"
    report["error"] = "run interrupted before completion"

    def checkpoint():
        report["completed"] = {key: completed[key] for key in report["expected"]}
        report["skipped"] = {key: value - completed[key] for key, value in report["expected"].items()}
        report["elapsed_seconds"] = monotonic() - start
        rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        report["peak_rss_kib"] = rss // 1024 if macos else rss
        report["active_case"] = active
        write_json(output, report)

    def check(adj, case, seed=None):
        failure = verify(adj, seed)
        if failure:
            report["verdict"] = "REJECT"
            report["witness"] = {**case, "vertices": len(adj), "edges": sorted(edges(adj)),
                                 "error": failure}
            checkpoint()
            report["witness"]["minimized"] = minimize(adj, seed, failure)
            raise AssertionError(failure)
        completed[case["family"]] += 1

    signal.signal(signal.SIGALRM, deadline_handler)
    signal.alarm(LIMIT_SECONDS)
    try:
        try:
            resource.setrlimit(resource.RLIMIT_AS, (LIMIT_BYTES, LIMIT_BYTES))
        except ValueError as exc:
            if not macos:
                raise
            report["address_space_limit_error"] = str(exc)
        checkpoint()
        for ordinal, adj in enumerate(exact_cases()):
            active = {"family": "exact", "ordinal": ordinal}
            check(adj, active)
            if completed["exact"] % 128 == 0:
                checkpoint()
        checkpoint()
        print(f"verified {completed['exact']} exact cases", flush=True)
        for family, sizes in SIZES.items():
            for n in sizes:
                for seed in SEEDS:
                    active = {"family": family, "vertices": n, "seed": seed}
                    adj = generate(family, n, seed)
                    check(adj, active, seed)
                    if family == "wide":
                        report["benchmarks"].append(
                            {**active, "edges": sum(map(len, adj)), **benchmark(adj)})
                        completed["benchmark"] += 1
                    checkpoint()
                print(f"verified {family} n={n}, seeds 0 through 7", flush=True)

        rows = report["benchmarks"]
        speedup = median(row["speedup"] for row in rows)
        memory_failures = sum(row["candidate_peak_bytes"] > row["baseline_peak_bytes"]
                              for row in rows)
        report["summary"] = {
            "median_speedup": speedup,
            "median_speedup_by_n": {n: median(row["speedup"] for row in rows if row["vertices"] == n)
                                    for n in SIZES["wide"]},
            "memory_failures": memory_failures,
        }
        report["verdict"] = "PASS" if speedup >= 2 and not memory_failures else "FAIL"
        report["error"] = None
        active = None
    except Exception as exc:
        report["error"] = f"{type(exc).__name__}: {exc}"
    finally:
        signal.alarm(0)
        checkpoint()
    print(f"{report['verdict']} {report['summary'] if 'summary' in report else report['error']}")
    return 1 if report["verdict"] in {"INCONCLUSIVE", "REJECT"} else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    return run(args.output)


if __name__ == "__main__":
    raise SystemExit(main())

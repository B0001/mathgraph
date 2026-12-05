#!/usr/bin/env python3
"""Preregistered shortcut locality and timing comparison for mathgraph-wkg.24."""

import hashlib
import json
import os
import platform
import random
import resource
import signal
import subprocess
import sys
import traceback
from collections import Counter
from dataclasses import asdict, dataclass
from itertools import combinations, product
from pathlib import Path
from statistics import median
from time import perf_counter_ns, monotonic

from homology import (
    Edge, Edges, Ranks, adjacency, is_dag, oracle, rebuild, shortcuts, update,
)

HERE = Path(__file__).resolve().parent
PROTOCOL_SHA = "5bf833721e02eb6bce0d2ba6f3405bb200bacd71c9fab19ee2c54af0d4b9cca7"
REPRODUCTION = 'MATHGRAPH_ARTIFACT_DIR="$(mktemp -d)" uv run python experiments/cloud50/wkg-24/run.py'
SMALL_TOTALS = (1, 1, 3, 25, 543, 29281)
ORDER = 25
SEEDS = range(128)
DENSITIES = (0.12, 0.55)
SAMPLES = 8
REPETITIONS = 3
SPEED_GATE = 2
SECONDS = 1500
MEMORY = 4 * 1024**3


def small_graphs(n: int):
    """Each unordered pair is absent, forward, or backward. Keep only DAGs."""
    pairs = tuple(combinations(range(n), 2))
    for directions in product((0, 1, -1), repeat=len(pairs)):
        edges = frozenset(pair[::direction] for pair, direction in zip(pairs, directions)
                          if direction)
        if is_dag(*adjacency(n, edges)):
            yield edges


def larger_graph(seed: int) -> tuple[Edges, tuple[Edge, ...]]:
    rng = random.Random(seed)
    probability = DENSITIES[seed % 2]
    pairs = tuple(combinations(range(ORDER), 2))
    edges = frozenset((a, b) for a, b in pairs if b == a + 1 or rng.random() < probability)
    missing = sorted(set(pairs) - edges)
    return edges, tuple(rng.sample(missing, min(SAMPLES, len(missing))))


def peak_rss() -> int:
    # ru_maxrss is in bytes on macOS and KiB on Linux.
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (
        1 if sys.platform == "darwin" else 1024
    )


def check_memory() -> None:
    if peak_rss() >= MEMORY:
        raise MemoryError("Peak RSS reached four GiB")


def enforce_memory() -> dict:
    try:
        soft, hard = resource.getrlimit(resource.RLIMIT_AS)
        cap = MEMORY if soft == resource.RLIM_INFINITY else min(soft, MEMORY)
        resource.setrlimit(resource.RLIMIT_AS, (cap, hard))
        return {"address_space_limit_bytes": cap, "peak_rss_checked": True}
    except (ValueError, OSError) as error:
        return {"address_space_limit_bytes": None, "error": str(error),
                "peak_rss_checked": True}


def timeout(_signal, _frame):
    raise TimeoutError("1500-second wall-clock budget exhausted")


@dataclass
class Coverage:
    graphs_planned: int
    graphs_checked: int = 0
    graphs_without_shortcut: int = 0
    insertions_planned: int | None = None
    insertions_attempted: int = 0
    insertions_agreed: int = 0
    relabelings_agreed: int = 0

    def summary(self):
        skipped = None
        if self.insertions_planned is not None:
            skipped = self.insertions_planned - self.insertions_attempted
        return {**asdict(self), "insertions_skipped": skipped,
                "graphs_unchecked": self.graphs_planned - self.graphs_checked}


class Disagreement(Exception):
    def __init__(self, n, edges, edge, base, local, expected, context):
        self.n, self.edges, self.edge = n, edges, edge
        self.base, self.local, self.expected = base, local, expected
        self.context = context

    def witness(self):
        return {"n": self.n, "edges": sorted(self.edges), "shortcut": self.edge,
                "base": asdict(self.base), "local": asdict(self.local),
                "oracle": asdict(self.expected), "context": self.context}


def minimize(failure: Disagreement) -> dict:
    """Greedily delete edges to reach an edge-deletion-minimal witness."""
    n, edges, shortcut = failure.n, failure.edges, failure.edge
    attempts = 0
    while True:
        for edge in sorted(edges):
            check_memory()
            attempts += 1
            smaller = edges - {edge}
            if shortcut not in shortcuts(adjacency(n, smaller)[1]):
                continue
            old = rebuild(n, smaller)
            if old.ranks != oracle(n, smaller):
                continue
            expected = oracle(n, smaller | {shortcut})
            local = update(old, shortcut)
            if local != expected:
                failure = Disagreement(n, smaller, shortcut, old.ranks, local, expected,
                                       failure.context)
                edges = smaller
                break
        else:
            return {**failure.witness(), "edge_deletion_attempts": attempts}


def record(log, kind, **data):
    log.write(json.dumps({"kind": kind, **data}, separators=(",", ":")) + "\n")


def verify_base(state, expected: Ranks, context: str):
    if state.ranks != expected:
        raise RuntimeError(f"Base rebuild and oracle differ at {context}: "
                           f"rebuild={state.ranks}, oracle={expected}")


def verify_update(state, edge, expected, actual, context):
    if actual != expected:
        raise Disagreement(state.n, state.edges, edge, state.ranks, actual, expected, context)


def scan_small(coverage, deltas, log):
    for n, counts in enumerate(coverage):
        # A census before scoring supplies the insertion denominator even on an early stop.
        schedule = []
        for edges in small_graphs(n):
            check_memory()
            schedule.append((edges, shortcuts(adjacency(n, edges)[1])))
        counts.insertions_planned = sum(len(eligible) for _, eligible in schedule)
        if len(schedule) != counts.graphs_planned:
            raise RuntimeError(f"Incorrect DAG census at order {n}: {len(schedule)}")
        for graph, (edges, eligible) in enumerate(schedule):
            check_memory()
            old = rebuild(n, edges)
            expected = oracle(n, edges)
            verify_base(old, expected, f"n={n}, graph={graph}, edges={sorted(edges)}")
            counts.graphs_checked += 1
            counts.graphs_without_shortcut += not eligible
            record(log, "small_graph", n=n, graph=graph, edges=sorted(edges),
                   shortcuts=len(eligible), base=asdict(expected))
            for edge in eligible:
                counts.insertions_attempted += 1
                post = oracle(n, edges | {edge})
                local = update(old, edge)
                verify_update(old, edge, post, local, f"n={n}, graph={graph}")
                counts.insertions_agreed += 1
                deltas[n][post.beta1 - expected.beta1] += 1
                record(log, "small_insertion", n=n, graph=graph, shortcut=edge,
                       oracle=asdict(post), local=asdict(local))
        del schedule
        print(f"Order {n}: {counts.graphs_checked} graphs, "
              f"{counts.insertions_agreed} agreed insertions", flush=True)


def measure_call(fn, *args):
    start = perf_counter_ns()
    result = fn(*args)
    return perf_counter_ns() - start, result


def rebuild_with_shortcut(state, edge):
    return rebuild(state.n, state.edges | {edge}).ranks


def timings(old, edge, seed, index):
    elapsed = {"rebuild": [], "update": []}
    results = {"rebuild": [], "update": []}
    methods = {"rebuild": rebuild_with_shortcut, "update": update}
    for rep in range(REPETITIONS):
        order = ("rebuild", "update")
        if (seed + index + rep) % 2:
            order = tuple(reversed(order))
        for name in order:
            duration, result = measure_call(methods[name], old, edge)
            elapsed[name].append(duration)
            results[name].append(result)
    return elapsed, results


def reverse_edge(edge: Edge) -> Edge:
    return ORDER - 1 - edge[0], ORDER - 1 - edge[1]


def scan_larger(coverage, deltas, per_graph, log):
    schedule = [(seed, *larger_graph(seed)) for seed in SEEDS]
    for parity, counts in enumerate(coverage):
        counts.insertions_planned = sum(len(sample) for seed, _, sample in schedule
                                        if seed % 2 == parity)

    for seed, edges, sampled in schedule:
        check_memory()
        counts = coverage[seed % 2]
        density = DENSITIES[seed % 2]
        context = f"seed={seed}"
        setup_ns, old = measure_call(rebuild, ORDER, edges)
        expected_old = oracle(ORDER, edges)
        verify_base(old, expected_old, context)

        renamed_edges = frozenset(map(reverse_edge, edges))
        renamed = rebuild(ORDER, renamed_edges)
        expected_renamed = oracle(ORDER, renamed_edges)
        verify_base(renamed, expected_renamed, f"{context}, relabeled")
        if expected_renamed != expected_old:
            raise RuntimeError(f"Base oracle disagrees under relabeling at {context}")
        if len(shortcuts(old.children)) != ORDER * (ORDER - 1) // 2 - len(edges):
            raise RuntimeError(f"Expected complete forward reachability at {context}")

        counts.graphs_checked += 1
        counts.graphs_without_shortcut += not sampled
        record(log, "large_graph", seed=seed, probability=density, setup_ns=setup_ns,
               edges=sorted(edges), sampled_shortcuts=sampled, base=asdict(expected_old),
               relabeled_base=asdict(expected_renamed))

        speedups, rebuild_ns, update_ns = [], [], []
        for index, edge in enumerate(sampled):
            counts.insertions_attempted += 1
            elapsed, results = timings(old, edge, seed, index)
            post = oracle(ORDER, edges | {edge})
            for actual in results["update"]:
                verify_update(old, edge, post, actual, context)
            if any(fresh != post for fresh in results["rebuild"]):
                raise RuntimeError(f"Timed rebuild and oracle differ at {context}, edge={edge}: "
                                   f"rebuild={results['rebuild']}, oracle={post}")
            counts.insertions_agreed += 1
            deltas[seed % 2][post.beta1 - expected_old.beta1] += 1

            renamed_edge = reverse_edge(edge)
            post_renamed = oracle(ORDER, renamed_edges | {renamed_edge})
            local_renamed = update(renamed, renamed_edge)
            verify_update(renamed, renamed_edge, post_renamed, local_renamed,
                          f"{context}, relabeled")
            if post_renamed != post:
                raise RuntimeError(f"Post-insertion oracle disagrees under relabeling at "
                                   f"{context}, edge={edge}")
            counts.relabelings_agreed += 1

            fresh_ns = median(elapsed["rebuild"])
            local_ns = median(elapsed["update"])
            rebuild_ns.append(fresh_ns)
            update_ns.append(local_ns)
            speedups.append(fresh_ns / local_ns)
            record(log, "large_insertion", seed=seed, shortcut=edge, relabeled=renamed_edge,
                   oracle=asdict(post), local=asdict(results["update"][0]),
                   rebuild=asdict(results["rebuild"][0]), oracle_relabeled=asdict(post_renamed),
                   local_relabeled=asdict(local_renamed), times_ns=elapsed)

        if speedups:
            per_graph.append({
                "seed": seed, "probability": density, "setup_ns": setup_ns,
                "median_paired_speedup": median(speedups),
                "setup_inclusive_batch_speedup": sum(rebuild_ns) / (setup_ns + sum(update_ns)),
            })
            record(log, "large_graph_timing", **per_graph[-1])
        if (seed + 1) % 32 == 0:
            print(f"Larger graphs: {seed + 1}/{len(SEEDS)}", flush=True)


def timing_summary(graphs):
    result = {"graphs_timed": len(graphs)}
    for field in ("median_paired_speedup", "setup_inclusive_batch_speedup"):
        ratios = [graph[field] for graph in graphs]
        result[field] = median(ratios) if ratios else None
    return result


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    artifact_dir = Path(os.environ["MATHGRAPH_ARTIFACT_DIR"]).resolve()
    artifact_dir.mkdir(parents=True, exist_ok=True)
    log_path = artifact_dir / "cases.jsonl"
    result_path = HERE / "result.json"
    hashes = {name: sha256(HERE / name) for name in
              ("preregistration.md", "run.py", "homology.py", "test_homology.py")}
    result = {
        "bead": "mathgraph-wkg.24",
        "source_revision": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=HERE, text=True).strip(),
        "sha256": hashes,
        "versions": {"python": sys.version, "platform": platform.platform(),
                     "generator": "wkg-24-v1 (run.py, Python stdlib Random)",
                     "third_party_packages": {}},
        "command": REPRODUCTION,
        "evidence_file": log_path.name,
        "settings": {
            "field": "GF(2)", "small_orders": list(range(len(SMALL_TOTALS))),
            "large_order": ORDER, "seeds": [SEEDS.start, SEEDS.stop - 1],
            "extra_edge_probability_by_seed_parity": DENSITIES,
            "shortcuts_per_large_graph_at_most": SAMPLES,
            "timing_repetitions": REPETITIONS, "speed_gate": SPEED_GATE,
            "max_wall_seconds": SECONDS, "max_memory_bytes": MEMORY,
        },
        "witnesses": {},
        "error": None,
    }
    small = [Coverage(total) for total in SMALL_TOTALS]
    large = [Coverage(len(SEEDS[parity::2])) for parity in range(2)]
    small_deltas = [Counter() for _ in small]
    large_deltas = [Counter() for _ in large]
    per_graph = []

    start = monotonic()
    result["memory_guard"] = enforce_memory()
    signal.signal(signal.SIGALRM, timeout)
    signal.setitimer(signal.ITIMER_REAL, SECONDS)
    try:
        if hashes["preregistration.md"] != PROTOCOL_SHA:
            raise RuntimeError("Preregistration SHA-256 mismatch")
        print(f"Protocol SHA-256 {PROTOCOL_SHA}\nRaw evidence {log_path}", flush=True)
        with log_path.open("x", encoding="utf-8") as log:
            scan_small(small, small_deltas, log)
            scan_larger(large, large_deltas, per_graph, log)
        ratio = timing_summary(per_graph)["median_paired_speedup"]
        if ratio is None:
            raise RuntimeError("No graphs supplied a timing sample")
        result["verdict"] = "PASS" if ratio >= SPEED_GATE else "CORRECT_ON_DOMAIN_SPEED_GATE_FAILED"
    except Disagreement as failure:
        result["verdict"] = "FALSIFIED"
        result["witnesses"]["original"] = failure.witness()
        try:
            result["witnesses"]["minimized"] = minimize(failure)
        except (TimeoutError, MemoryError) as error:
            result["minimization_error"] = str(error)
    except Exception as error:
        result["verdict"] = "INCONCLUSIVE"
        result["error"] = f"{type(error).__name__}: {error}"
        traceback.print_exc()
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)

    result["elapsed_seconds"] = monotonic() - start
    result["peak_rss_bytes"] = peak_rss()
    result["small_domain"] = {
        str(n): {**counts.summary(), "beta1_delta": dict(small_deltas[n])}
        for n, counts in enumerate(small)
    }
    result["large_domain"] = {
        str(p): {**large[parity].summary(), "beta1_delta": dict(large_deltas[parity]),
                 **timing_summary([graph for graph in per_graph if graph["probability"] == p])}
        for parity, p in enumerate(DENSITIES)
    }
    result["timing"] = timing_summary(per_graph)
    result_path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"{result['verdict']} ({result['elapsed_seconds']:.2f}s)\n"
          f"Summary {result_path}", flush=True)
    return 2 if result["verdict"] == "INCONCLUSIVE" else 0


if __name__ == "__main__":
    raise SystemExit(main())

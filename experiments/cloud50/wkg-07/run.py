#!/usr/bin/env python3
"""Measure the preregistered local interval score on synthetic DAGs."""

import argparse
from collections import Counter
from fractions import Fraction
from graphlib import TopologicalSorter
import hashlib
import json
from pathlib import Path
import platform
import random
import resource
import signal
import subprocess
import sys
import time


HERE = Path(__file__).resolve().parent
PREREG_SHA256 = "eccdf52fc481b8bacac9dc4954e17afe5e5c5479b781689e3669440f360e8741"
FAMILIES = ("small_world", "random_recursive")
SIZES = (40, 80, 120, 160)
SEEDS = range(128)
RADIUS = 3
THRESHOLD = Fraction(1, 10)
BASELINES = ("outdegree", "endpoint_depth", "betweenness")
REPRODUCTION = "bash experiments/cloud50/wkg-07/reproduce.sh"


def generate(family, n, seed):
    rng = random.Random(seed)
    if family == "random_recursive":
        return sorted((u, v) for v in range(1, n)
                      for u in rng.sample(range(v), min(3, v)))
    if family != "small_world":
        raise ValueError(family)
    original = [(u, (u + offset) % n) for u in range(n)
                for offset in (1, 2, 3)]
    neighbors = [set() for _ in range(n)]
    for u, v in original:
        neighbors[u].add(v)
        neighbors[v].add(u)
    for u, v in original:
        if rng.random() < 0.15:
            choices = [w for w in range(n) if w != u and w not in neighbors[u]]
            if choices:
                w = rng.choice(choices)
                neighbors[u].remove(v)
                neighbors[v].remove(u)
                neighbors[u].add(w)
                neighbors[w].add(u)
    return [(u, v) for u in range(n) for v in sorted(neighbors[u]) if u < v]


class DAG:
    def __init__(self, n, edges):
        self.n = n
        self.edges = edges
        self.out = [[] for _ in range(n)]
        parents = {v: [] for v in range(n)}
        for i, (u, v) in enumerate(edges):
            self.out[u].append((v, i))
            parents[v].append(u)
        self.order = list(TopologicalSorter(parents).static_order())
        self.vertex_bits = [1 << v for v in range(n)]
        self.edge_bits = [1 << i for i in range(len(edges))]

    def reachable_count(self, omit=-1):
        descendants = [0] * self.n
        for u in reversed(self.order):
            for v, i in self.out[u]:
                if i != omit:
                    descendants[u] |= self.vertex_bits[v] | descendants[v]
        return sum(bits.bit_count() for bits in descendants)

    def losses(self):
        total = self.reachable_count()
        return [total - self.reachable_count(i) for i in range(len(self.edges))]

    def interval(self):
        counts = [0] * len(self.edges)
        for source in self.order:
            mandatory = {}
            stack = [(source, 0, 0)]
            while stack:
                u, length, used = stack.pop()
                for v, i in self.out[u]:
                    path = used | self.edge_bits[i]
                    mandatory[v] = mandatory.get(v, path) & path
                    if length + 1 < RADIUS:
                        stack.append((v, length + 1, path))
            for bits in mandatory.values():
                while bits:
                    edge_bit = bits & -bits
                    counts[edge_bit.bit_length() - 1] += 1
                    bits ^= edge_bit
        return counts

    def betweenness(self):
        # Brandes accumulation using topological order in place of BFS order.
        counts = [Fraction(0)] * len(self.edges)
        for start, source in enumerate(self.order):
            distance = [self.n] * self.n
            paths = [0] * self.n
            predecessors = [[] for _ in range(self.n)]
            distance[source] = 0
            paths[source] = 1
            for u in self.order[start:]:
                if not paths[u]:
                    continue
                length = distance[u] + 1
                for v, i in self.out[u]:
                    if length < distance[v]:
                        distance[v] = length
                        paths[v] = 0
                        predecessors[v].clear()
                    if length == distance[v]:
                        paths[v] += paths[u]
                        predecessors[v].append((u, i))
            dependency = [Fraction(0)] * self.n
            for v in reversed(self.order[start + 1:]):
                if predecessors[v]:
                    share = (1 + dependency[v]) / paths[v]
                    for u, i in predecessors[v]:
                        credit = paths[u] * share
                        dependency[u] += credit
                        counts[i] += credit
        return counts

    def scores(self):
        depth = [0] * self.n
        for u in self.order:
            for v, _ in self.out[u]:
                depth[v] = max(depth[v], depth[u] + 1)
        return {
            "interval": self.interval(),
            "outdegree": [len(self.out[u]) for u, _ in self.edges],
            "endpoint_depth": [depth[u] + depth[v] for u, v in self.edges],
            "betweenness": self.betweenness(),
        }


def inclusion(scores, k):
    boundary = sorted(scores, reverse=True)[k - 1]
    above = sum(score > boundary for score in scores)
    tied = Fraction(k - above, scores.count(boundary))
    return [1 if score > boundary else tied if score == boundary else 0
            for score in scores]


def cutoff(m):
    return (m + 9) // 10


def measure(graph):
    k = cutoff(len(graph.edges))
    losses = graph.losses()
    truth = inclusion(losses, k)
    scores = graph.scores()
    selected = {name: inclusion(values, k) for name, values in scores.items()}
    metrics = {
        name: sum((Fraction(a * b) for a, b in zip(truth, weights)), Fraction(0)) / k
        for name, weights in selected.items()
    }
    misses = [(loss, edge) for loss, edge, a, b in
              zip(losses, graph.edges, truth, selected["interval"])
              if loss >= 2 and a == 1 and b == 0]
    return metrics, misses


def witness(graph, target):
    i = graph.edges.index(target)
    loss = graph.reachable_count() - graph.reachable_count(i)
    if loss < 2:
        return None
    k = cutoff(len(graph.edges))
    if inclusion(graph.losses(), k)[i] != 1:
        return None
    local = graph.interval()
    if inclusion(local, k)[i] != 0:
        return None
    return {"n": graph.n, "edges": graph.edges, "target": target,
            "loss": loss, "interval_score": local[i], "k": k}


def minimize(graph, target):
    while True:
        changed = False
        for edge in graph.edges:
            if edge == target:
                continue
            candidate = DAG(graph.n, [e for e in graph.edges if e != edge])
            if witness(candidate, target) is not None:
                graph = candidate
                changed = True
        if not changed:
            break
    vertices = sorted({v for edge in graph.edges for v in edge})
    labels = {v: i for i, v in enumerate(vertices)}
    edges = [(labels[u], labels[v]) for u, v in graph.edges]
    compact = DAG(len(vertices), edges)
    result = witness(compact, (labels[target[0]], labels[target[1]]))
    if result is None:
        raise RuntimeError("minimized witness failed after removing isolated vertices")
    return result


def number(value):
    return {"exact": str(value), "decimal": float(value)}


def timeout_handler(_signum, _frame):
    raise TimeoutError("wall-clock budget exhausted")


def main():
    started = time.monotonic()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact-dir", required=True, type=Path)
    args = parser.parse_args()
    signal.signal(signal.SIGTERM, timeout_handler)
    masks = {family: [] for family in FAMILIES}
    totals = {family: Counter() for family in FAMILIES}
    rows = {family: [] for family in FAMILIES}
    evidence = {family: {} for family in FAMILIES}
    prereg_hash = hashlib.sha256((HERE / "prereg.md").read_bytes()).hexdigest()
    result = {
        "bead": "mathgraph-wkg.7",
        "checkout_sha": subprocess.check_output(
            ["git", "-C", str(HERE), "rev-parse", "HEAD"], text=True).strip(),
        "preregistration_sha256": prereg_hash,
        "source_sha256": {
            name: hashlib.sha256((HERE / name).read_bytes()).hexdigest()
            for name in ("run.py", "test_oracle.py", "reproduce.sh")
        },
        "reproduction": REPRODUCTION,
        "versions": {"python": platform.python_version(),
                     "implementation": platform.python_implementation(),
                     "third_party_packages": {}, "generator": 1},
        "settings": {"sizes_by_seed_residue": SIZES, "seed_start": SEEDS.start,
                     "seed_stop_exclusive": SEEDS.stop, "radius": RADIUS,
                     "ring_offsets": [1, 2, 3], "rewire_probability": 0.15,
                     "recursive_max_parents": 3, "threshold": str(THRESHOLD),
                     "wall_seconds": 1500, "address_space_kib": 4194304},
        "oracle": "not run",
        "verdict": "INCONCLUSIVE",
        "error": None,
        "families": evidence,
    }
    try:
        if prereg_hash != PREREG_SHA256:
            raise RuntimeError("preregistration hash mismatch")
        subprocess.run([sys.executable, "-B", "-m", "unittest", "-v", "test_oracle"],
                       cwd=HERE, check=True)
        result["oracle"] = "passed"
        args.artifact_dir.mkdir(parents=True, exist_ok=True)
        with (args.artifact_dir / "wkg-07-instances.jsonl").open("w", buffering=1) as log:
            for family in FAMILIES:
                for seed in SEEDS:
                    n = SIZES[seed % len(SIZES)]
                    graph = DAG(n, generate(family, n, seed))
                    metrics, misses = measure(graph)
                    row = {"family": family, "seed": seed, "n": n, "m": len(graph.edges),
                           "k": cutoff(len(graph.edges)), "severe_misses": len(misses),
                           "recall": {name: number(value) for name, value in metrics.items()}}
                    print(json.dumps(row), file=log)
                    rows[family].append(row)
                    totals[family].update(metrics)
                    masks[family].extend((-loss, seed, edge) for loss, edge in misses)
                    masks[family] = sorted(masks[family])[:3]
                print(f"{family}: {len(rows[family])}/{len(SEEDS)} instances scored",
                      flush=True)

        gains = []
        for family in FAMILIES:
            data = evidence[family]
            means = {name: total / len(rows[family]) for name, total in totals[family].items()}
            baseline = max(BASELINES, key=means.__getitem__)
            gain = means["interval"] - means[baseline]
            gains.append(gain)
            data.update(recall={name: number(value) for name, value in means.items()},
                        strongest_baseline=baseline, gain=number(gain),
                        severe_witnesses=[])
            for index, (_, seed, edge) in enumerate(masks[family]):
                n = SIZES[seed % len(SIZES)]
                graph = DAG(n, generate(family, n, seed))
                original = witness(graph, edge)
                if original is None:
                    raise RuntimeError("severe witness failed verification")
                entry = {"seed": seed, "original": original}
                if index == 0:
                    entry["minimized"] = minimize(graph, edge)
                data["severe_witnesses"].append(entry)
        result["verdict"] = "EMPIRICAL_PASS" if min(gains) >= THRESHOLD else "EMPIRICAL_FAIL"
    except (Exception, KeyboardInterrupt) as error:
        result["error"] = f"{type(error).__name__}: {error}"
        print(result["error"], file=sys.stderr)
    finally:
        for family in FAMILIES:
            scored = rows[family]
            evidence.setdefault(family, {}).update(
                expected_instances=len(SEEDS), completed_instances=len(scored),
                skipped_seeds=sorted(set(SEEDS) - {row["seed"] for row in scored}),
                edges_scored=sum(row["m"] for row in scored),
                top_decile_slots=sum(row["k"] for row in scored),
                severe_misses=sum(row["severe_misses"] for row in scored),
            )
        (HERE / "result.json").write_text(json.dumps(result, indent=2) + "\n")
        print(result["verdict"])
        print(f"elapsed_seconds={time.monotonic() - started:.3f} "
              f"max_rss_kib={resource.getrusage(resource.RUSAGE_SELF).ru_maxrss} "
              f"oracle_max_rss_kib={resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss}")
    return int(result["verdict"] == "INCONCLUSIVE")


if __name__ == "__main__":
    raise SystemExit(main())

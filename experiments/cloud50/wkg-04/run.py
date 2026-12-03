#!/usr/bin/env python3
"""Bounded comparison of DAG schedules. Uses only the Python standard library."""

import argparse
from collections import deque
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import random
import resource
import signal
import statistics
import subprocess
import sys
import time


REGIMES = ("small_sp", "small_layered", "large_layered")
SEEDS = dict(zip(REGIMES, (range(128), range(64), range(64, 128))))
MEMORY = 4 * 1024**3
METHODS = ("separator", "reverse_chain", "min_degree")


def generate(regime, seed):
    rng = random.Random(seed)
    if regime == "small_sp":
        vertices = tuple(range(5 + seed % 5))
        edges = [(0, 1)]
        for vertex in vertices[2:]:
            edge = rng.choice(edges)
            if rng.random() < 0.5:
                edges.remove(edge)
            u, v = edge
            edges.extend(((u, vertex), (vertex, v)))
        return vertices, edges, None

    sizes = ([rng.randint(1, 2) for _ in range(3)] if regime == "small_layered"
             else [6 + seed % 3] * (4 + seed % 3))
    layers = tuple(level for level, size in enumerate(sizes) for _ in range(size))
    vertices = tuple(range(len(layers)))
    edges = []
    for level in range(len(sizes) - 1):
        left = [v for v in vertices if layers[v] == level]
        right = [v for v in vertices if layers[v] == level + 1]
        edges.extend((u, v) for u in left for v in right if rng.randrange(3) == 0)
        for u in left:
            if all(a != u for a, _ in edges):
                edges.append((u, rng.choice(right)))
        for v in right:
            if all(b != v for _, b in edges):
                edges.append((rng.choice(left), v))
    return vertices, edges, dict(zip(vertices, layers))


def adjacency(vertices, edges):
    pred = {v: set() for v in vertices}
    succ = {v: set() for v in vertices}
    for u, v in edges:
        pred[v].add(u)
        succ[u].add(v)
    return pred, succ


def priority_order(vertices, dependencies, priority):
    done = set()
    order = []
    for _ in vertices:
        vertex = min((v for v in vertices if v not in done and dependencies[v] <= done),
                     key=priority)
        done.add(vertex)
        order.append(vertex)
    return order


class Flow:
    def __init__(self, size):
        self.residual = [{} for _ in range(size)]

    def arc(self, u, v, capacity):
        self.residual[u][v] = self.residual[u].get(v, 0) + capacity
        self.residual[v].setdefault(u, 0)

    def solve(self, source, sink):
        total = 0
        while True:
            parent = {source: source}
            queue = deque([source])
            while queue and sink not in parent:
                u = queue.popleft()
                for v, capacity in self.residual[u].items():
                    if capacity and v not in parent:
                        parent[v] = u
                        queue.append(v)
            if sink not in parent:
                return total, set(parent)
            path = []
            v = sink
            while v != source:
                u = parent[v]
                path.append((u, v))
                v = u
            amount = min(self.residual[u][v] for u, v in path)
            for u, v in path:
                self.residual[u][v] -= amount
                self.residual[v][u] += amount
            total += amount


def weighted_width(vertices, ancestors, weights):
    # Integer weights represent incomparable copies of each vertex.
    n = len(vertices)
    total = sum(weights[v] for v in vertices)
    flow = Flow(2 * n + 2)
    source, sink = 2 * n, 2 * n + 1
    for i, u in enumerate(vertices):
        flow.arc(source, i, weights[u])
        flow.arc(n + i, sink, weights[u])
        for j, v in enumerate(vertices):
            if u in ancestors[v]:
                flow.arc(i, n + j, total + 1)
    return total - flow.solve(source, sink)[0]


def minimum_separator(vertices, pred, succ, weights):
    """Return the three parts before, at, and after a min-weight separator."""
    n = len(vertices)
    source, sink = 2 * n, 2 * n + 1
    flow = Flow(2 * n + 2)
    total = sum(weights[v] for v in vertices)
    infinite = 2 * total + 1
    # Source-side membership encodes b=(at or after), a=(after).
    # Each edge u->v imposes b(u)=a(v). This forbids both skipping
    # the separator and having a path between two separator vertices.
    for i, u in enumerate(vertices):
        b, a = 2 * i, 2 * i + 1
        flow.arc(a, b, infinite)
        flow.arc(b, sink, weights[u])
        flow.arc(source, a, weights[u])
        if pred[u].isdisjoint(vertices):
            flow.arc(a, sink, infinite)
        if succ[u].isdisjoint(vertices):
            flow.arc(source, b, infinite)
        for j, v in enumerate(vertices):
            if v in succ[u]:
                next_a = 2 * j + 1
                flow.arc(b, next_a, infinite)
                flow.arc(next_a, b, infinite)
    cost, reachable = flow.solve(source, sink)
    parts = ([], [], [])
    for i, v in enumerate(vertices):
        parts[int(2 * i in reachable) + int(2 * i + 1 in reachable)].append(v)
    # Unary cost equals w*b + w*(1-a), including a constant total.
    if not parts[1] or cost != total + sum(weights[v] for v in parts[1]):
        raise RuntimeError("infeasible separator cut")
    return parts


def schedules(vertices, edges):
    pred, succ = adjacency(vertices, edges)
    topological = priority_order(vertices, pred, vertices.index)
    ancestors, up, down = {}, {}, {}
    for v in topological:
        ancestors[v] = pred[v].union(*(ancestors[u] for u in pred[v]))
        up[v] = 1 + max((up[u] for u in pred[v]), default=0)
    for v in reversed(topological):
        down[v] = 1 + max((down[u] for u in succ[v]), default=0)
    degree = {v: len(succ[v]) for v in vertices}
    width = {v: weighted_width([u for u in vertices if u in ancestors[v]],
                               ancestors, {u: 1 + degree[u] for u in vertices})
             for v in vertices}
    weights = {v: 1 + width[v] for v in vertices}

    def split(active):
        if not active:
            return []
        before, at, after = minimum_separator(active, pred, succ, weights)
        return split(before) + sorted(at, key=lambda v: -width[v]) + split(after)

    return {
        "separator": split(vertices),
        "reverse_chain": priority_order(vertices, succ, lambda v: -up[v])[::-1],
        "min_degree": priority_order(vertices, pred, lambda v: (-down[v], degree[v])),
    }


class InvalidSchedule(ValueError):
    pass


def peak(vertices, edges, order):
    if len(order) != len(vertices) or set(order) != set(vertices):
        raise InvalidSchedule("schedule is not a permutation")
    pred, succ = adjacency(vertices, edges)
    done = set()
    maximum = 0
    for v in order:
        if not pred[v] <= done:
            raise InvalidSchedule(f"vertex {v} evaluated before prerequisites")
        done.add(v)
        maximum = max(maximum, sum(bool(succ[u] - done) for u in done))
    return maximum


def exact_peak(vertices, edges):
    pred, succ = adjacency(vertices, edges)
    bits = {v: 1 << i for i, v in enumerate(vertices)}
    before = [sum(bits[u] for u in pred[v]) for v in vertices]
    after = [sum(bits[u] for u in succ[v]) for v in vertices]
    full = (1 << len(vertices)) - 1
    best = [len(vertices) + 1] * (full + 1)
    best[0] = 0
    for done in range(full):
        if best[done] > len(vertices):
            continue
        for i, bit in enumerate(bits.values()):
            if done & bit or before[i] & ~done:
                continue
            next_done = done | bit
            live = sum(bool(next_done & b and successors & ~next_done)
                       for b, successors in zip(bits.values(), after))
            best[next_done] = min(best[next_done], max(best[done], live))
    return best[full]


def evaluate(regime, vertices, edges, orders):
    values = {name: peak(vertices, edges, order) for name, order in orders.items()}
    if regime != "large_layered":
        values["optimum"] = exact_peak(vertices, edges)
    return values


def best_baseline(row):
    return min(row["reverse_chain"], row["min_degree"])


def savings(row):
    return Fraction(best_baseline(row) - row["separator"], best_baseline(row))


def misses(regime, row):
    if regime == "large_layered":
        return savings(row) < Fraction(1, 10)
    return row["separator"] > best_baseline(row)


def is_two_terminal_sp(vertices, edges):
    # Reduce parallel edges and suppress vertices with one input and output.
    edges = set(edges)
    active = list(vertices)
    while len(active) > 2:
        pred, succ = adjacency(active, edges)
        for v in active:
            if len(pred[v]) == len(succ[v]) == 1:
                u, w = next(iter(pred[v])), next(iter(succ[v]))
                edges.difference_update(((u, v), (v, w)))
                edges.add((u, w))
                active.remove(v)
                break
        else:
            return False
    return len(active) == 2 and len(edges) == 1


def witness(regime, seed, vertices, edges, layers, values):
    original = {
        "vertices": vertices, "edges": edges,
        "layers": [layers[v] for v in vertices] if layers else None, "peaks": values,
    }
    trials = 0
    bound = len(vertices)**2
    while trials < bound:
        for v in vertices:
            trials += 1
            rest = tuple(u for u in vertices if u != v)
            remaining = [(u, w) for u, w in edges if v not in (u, w)]
            if not remaining:
                continue
            if regime == "small_sp" and not is_two_terminal_sp(rest, remaining):
                continue
            orders = schedules(rest, remaining)
            candidate = evaluate(regime, rest, remaining, orders)
            if misses(regime, candidate):
                vertices, edges, values = rest, remaining, candidate
                break
        else:
            break
    return {
        "seed": seed, "original": original, "vertices": vertices, "edges": edges,
        "layers": [layers[v] for v in vertices] if layers else None,
        "peaks": values, "orders": schedules(vertices, edges), "trials": trials,
    }


def summarize(regime, rows):
    planned = len(SEEDS[regime])
    result = {"planned": planned, "evaluated": len(rows), "skipped": planned - len(rows)}
    if rows and regime == "large_layered":
        result["median_peak"] = {
            name: statistics.median(row[name] for row in rows) for name in METHODS
        }
        result["median_paired_savings"] = str(statistics.median(map(savings, rows)))
    elif rows:
        result["median_excess"] = {
            name: statistics.median(row[name] - row["optimum"] for row in rows)
            for name in METHODS
        }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--cases", required=True, type=Path)
    args = parser.parse_args()
    address_space_error = None
    try:
        resource.setrlimit(resource.RLIMIT_AS, (MEMORY, MEMORY))
    except ValueError as exc:
        if sys.platform != "darwin":
            raise
        # Darwin can reject RLIMIT_AS. Record the observed peak RSS for this replay.
        address_space_error = str(exc)
    def time_limit(_signal, _frame):
        raise RuntimeError("search wall-clock budget exhausted")

    signal.signal(signal.SIGALRM, time_limit)
    started = time.monotonic()
    signal.alarm(1490)  # Reserve time to write the report before the outer deadline.
    rows = {regime: [] for regime in REGIMES}
    witnesses, errors, invalid = {}, [], []
    with args.cases.open("w", buffering=1) as cases:
        for regime in REGIMES:
            for seed in SEEDS[regime]:
                try:
                    vertices, edges, layers = generate(regime, seed)
                    orders = schedules(vertices, edges)
                    values = evaluate(regime, vertices, edges, orders)
                    labels = list(range(len(vertices)))
                    random.Random(seed + 128).shuffle(labels)
                    relabel = dict(zip(vertices, labels))
                    mapped = schedules(tuple(labels), [(relabel[u], relabel[v]) for u, v in edges])
                    if any(mapped[name] != [relabel[v] for v in order]
                           for name, order in orders.items()):
                        raise RuntimeError("relabeling check failed")
                    row = {"regime": regime, "seed": seed, "vertices": len(vertices),
                           "edges": len(edges), **values}
                    rows[regime].append(row)
                    print(json.dumps(row), file=cases)
                    print(row, flush=True)
                    if regime not in witnesses and misses(regime, row):
                        witnesses[regime] = witness(regime, seed, vertices, edges, layers, values)
                except InvalidSchedule as exc:
                    invalid.append({"regime": regime, "seed": seed, "error": str(exc),
                                    "vertices": vertices, "edges": edges, "orders": orders})
                except (MemoryError, RuntimeError) as exc:
                    errors.append({"regime": regime, "seed": seed,
                                   "error": f"{type(exc).__name__}: {exc}"})
                    break
            if errors:
                break

    signal.alarm(0)
    metrics = {regime: summarize(regime, rows[regime]) for regime in REGIMES}
    failures = []
    if invalid:
        failures.append("invalid schedule")
    for regime in REGIMES[:2]:
        if metrics[regime]["skipped"] == 0:
            excess = metrics[regime]["median_excess"]
            if excess["separator"] > min(excess["reverse_chain"], excess["min_degree"]):
                failures.append(f"{regime}: worse median excess")
    if metrics["large_layered"]["skipped"] == 0:
        if Fraction(metrics["large_layered"]["median_paired_savings"]) < Fraction(1, 10):
            failures.append("large_layered: median savings below 10%")
    memory_check = {"address_space_limit_enforced": address_space_error is None}
    if address_space_error is not None:
        peak_rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss  # Bytes on Darwin.
        memory_check.update(setrlimit_error=address_space_error, peak_rss_bytes=peak_rss)
        if peak_rss > MEMORY:
            errors.append({"error": "observed peak RSS exceeded memory budget"})
    report = {
        "verdict": "INCONCLUSIVE" if errors else "REJECT" if failures else "PASS",
        "failed_rules": failures, "errors": errors, "invalid_schedules": invalid,
        "bead": "mathgraph-wkg.4",
        "source_revision": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "memory_check": memory_check,
        "versions": {"python": sys.version.split()[0], "generator": "wkg04-v1",
                     "external_packages": {}},
        "settings": {
            "preregistration": "PREREGISTRATION.md", "seeds": {name: [seeds.start, seeds.stop - 1] for name, seeds in SEEDS.items()},
            "relabel_seed_offset": 128, "outer_wall_seconds": 1500, "address_space_bytes": MEMORY,
            "large_median_savings_threshold": "1/10",
        },
        "elapsed_seconds": time.monotonic() - started,
        "metrics": metrics, "witnesses": witnesses,
    }
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(report["verdict"], flush=True)


if __name__ == "__main__":
    main()

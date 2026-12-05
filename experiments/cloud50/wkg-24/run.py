#!/usr/bin/env python3
"""Run the preregistered shortcut experiment from the repository root."""

import gzip
import hashlib
import itertools
import json
import os
import platform
import random
import resource
import signal
import statistics
import subprocess
import sys
import time
from collections import Counter
from dataclasses import astuple
from pathlib import Path

from homology import State, oracle

HERE = Path(__file__).resolve().parent
PROTOCOL = "5bf833721e02eb6bce0d2ba6f3405bb200bacd71c9fab19ee2c54af0d4b9cca7"
MEDIAN = statistics.median
REPRO = 'MATHGRAPH_ARTIFACT_DIR="$(mktemp -d)" uv run python experiments/cloud50/wkg-24/run.py'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def peak_bytes():
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return rss if sys.platform == "darwin" else rss * 1024


def closure(n, edges):
    """Warshall bitsets, including a diagonal entry iff a vertex is cyclic."""
    rows = [0] * n
    for a, b in edges:
        rows[a] |= 1 << b
    for k in range(n):
        for a, reach in enumerate(rows):
            if reach & (1 << k):
                rows[a] |= rows[k]
    return rows


def labeled_dags(n):
    pairs = list(itertools.combinations(range(n), 2))
    for directions in itertools.product(range(3), repeat=len(pairs)):
        edges = {pair if d == 1 else pair[::-1] for pair, d in zip(pairs, directions) if d}
        reach = closure(n, edges)
        if any(row & (1 << a) for a, row in enumerate(reach)):
            continue
        yield edges, [(a, b) for a, row in enumerate(reach) for b in range(n)
                      if row & (1 << b) and (a, b) not in edges]


def generated(seed):
    rng = random.Random(seed)
    p = 0.12 if seed % 2 == 0 else 0.55
    edges = {(i, i + 1) for i in range(24)}
    pairs = list(itertools.combinations(range(25), 2))
    edges.update((a, b) for a, b in pairs if b > a + 1 and rng.random() < p)
    missing = [pair for pair in pairs if pair not in edges]
    return edges, rng.sample(missing, min(8, len(missing)))


def timed(call, *args):
    start = time.perf_counter_ns()
    value = call(*args)
    elapsed = time.perf_counter_ns() - start
    return elapsed, value


def rebuild(n, edges, shortcut):
    return State(n, edges | {shortcut}).ranks


class Disagreement(Exception):
    def __init__(self, n, edges, shortcut):
        super().__init__("Local update disagrees with direct boundary oracle")
        self.n, self.edges, self.shortcut = n, edges, shortcut

    def witness(self):
        n, shortcut = self.n, self.shortcut
        def measure(edges):
            return (State(n, edges).after(*shortcut), oracle(n, edges | {shortcut}))
        def describe(edges):
            local, exact = measure(edges)
            return dict(edges=sorted(edges), local=astuple(local), oracle=astuple(exact))
        edges = set(self.edges)
        for _ in range(len(edges) + 1):
            for edge in sorted(edges):
                reduced = edges - {edge}
                u, v = shortcut
                if closure(n, reduced)[u] & (1 << v):
                    local, exact = measure(reduced)
                    if local != exact:
                        edges = reduced
                        break
            else:
                break
        return dict(n=n, shortcut=shortcut, original=describe(self.edges),
                    edge_minimal=describe(edges))


def checked_base(n, edges):
    elapsed, base = timed(State, n, edges)
    if base.ranks != oracle(n, edges):
        raise ValueError(f"base validation failed: n={n}, edges={sorted(edges)}")
    return elapsed, base


def checked_after(n, edges, base, shortcut):
    exact = oracle(n, edges | {shortcut})
    if base.after(*shortcut) != exact:
        raise Disagreement(n, edges, shortcut)
    return exact


def check_memory():
    if peak_bytes() >= 4 * 1024**3:
        raise MemoryError("4 GiB RSS limit")


def log_row(log, row):
    log.write(json.dumps(row, separators=(",", ":")) + "\n")


def small(result, log):
    for n, expected in enumerate((1, 1, 3, 25, 543, 29281)):
        counts = dict(graphs=0, without_shortcuts=0, insertions=0, delta_betti=Counter())
        result["small"][n] = counts
        for edges, shortcuts in labeled_dags(n):
            check_memory()
            _, base = checked_base(n, edges)
            counts["graphs"] += 1
            counts["without_shortcuts"] += not shortcuts
            cases = []
            for e in shortcuts:
                after = checked_after(n, edges, base, e)
                counts["insertions"] += 1
                counts["delta_betti"][after.betti - base.ranks.betti] += 1
                cases.append([e, astuple(after)])
            log_row(log, [n, sorted(edges), astuple(base.ranks), cases])
        if counts["graphs"] != expected:
            raise ValueError(f"DAG enumeration failed at order {n}")


def compare_times(n, edges, base, e, exact, parity):
    rebuild_ns, update_ns = [], []
    for rep in range(3):
        methods = [(rebuild, (n, edges, e), rebuild_ns), (base.after, e, update_ns)]
        if (parity + rep) % 2:
            methods.reverse()
        for method, args, samples in methods:
            ns, value = timed(method, *args)
            if value != exact:
                raise ValueError(f"timed {method.__name__} failed for {sorted(edges)}, {e}")
            samples.append(ns)
    return rebuild_ns, update_ns


def larger(result, log):
    counts = result["large"]
    graph_stats = []
    for seed in range(128):
        check_memory()
        n = 25
        edges, shortcuts = generated(seed)
        reverse = lambda e: (n - 1 - e[0], n - 1 - e[1])
        flipped = {reverse(e) for e in edges}
        setup_ns, base = checked_base(n, edges)
        _, other = checked_base(n, flipped)
        if not shortcuts or base.ranks != other.ranks:
            raise ValueError(f"missing timings or invalid relabeling at seed {seed}")
        rows, rebuilds, updates = [], [], []
        for i, e in enumerate(shortcuts):
            exact = checked_after(n, edges, base, e)
            relabeled = checked_after(n, flipped, other, reverse(e))
            if relabeled != exact:
                raise ValueError(f"relabeled ranks differ at seed {seed}, shortcut {e}")
            rs, us = compare_times(n, edges, base, e, exact, seed + i)
            rebuilds.append(MEDIAN(rs))
            updates.append(MEDIAN(us))
            rows.append([e, astuple(exact), rs, us])
            counts["insertions"] += 1
            counts["relabeled_insertions"] += 1
            counts["delta_betti"][exact.betti - base.ranks.betti] += 1
        graph_stats.append(dict(
            speedup=MEDIAN(r / u for r, u in zip(rebuilds, updates)),
            setup_inclusive_speedup=sum(rebuilds) / (setup_ns + sum(updates)),
            setup_ns=setup_ns, rebuild_ns=MEDIAN(rebuilds), update_ns=MEDIAN(updates)))
        counts["graphs"] += 1
        log_row(log, dict(seed=seed, edges=sorted(edges), base=astuple(base.ranks),
                          setup_ns=setup_ns, cases=rows))
    for name, rows in (("pooled", graph_stats), ("p0.12", graph_stats[::2]),
                       ("p0.55", graph_stats[1::2])):
        counts[name] = {k: MEDIAN(row[k] for row in rows) for k in rows[0]}


def main():
    path = Path(os.environ["MATHGRAPH_ARTIFACT_DIR"])
    path.mkdir(parents=True, exist_ok=True)
    protocol = digest(HERE / "preregistration.md")
    if protocol != PROTOCOL:
        raise ValueError("preregistration hash mismatch")
    result = dict(
        verdict="INCONCLUSIVE", protocol_sha256=protocol, code_sha256={
            name: digest(HERE / name) for name in ("run.py", "homology.py", "test_shortcut.py")},
        checkout=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        reproduction=REPRO, python=sys.version, platform=platform.platform(),
        dependencies="Python standard library", settings=dict(
            small_orders=list(range(6)), large_order=25, seeds=[0, 127],
            probabilities=[0.12, 0.55], shortcuts_per_seed_cap=8, timing_repetitions=3,
            wall_seconds=1500, memory_bytes=4 * 1024**3, speed_threshold=2),
        small={}, large=dict(graphs=0, insertions=0, relabeled_insertions=0,
                             delta_betti=Counter()), witness=None, error=None)
    def timeout(*_):
        raise TimeoutError("1500 second wall limit")
    signal.signal(signal.SIGALRM, timeout)
    start = time.monotonic()
    signal.alarm(1500)
    try:
        with gzip.open(path / "small.jsonl.gz", "xt") as log:
            small(result, log)
        with gzip.open(path / "large.jsonl.gz", "xt") as log:
            larger(result, log)
        check_memory()
        speed = result["large"]["pooled"]["speedup"]
        result["verdict"] = "PASS" if speed >= 2 else "SPEED_GATE_FAILED"
    except Disagreement as err:
        result["verdict"] = "FALSIFIED"
        result["witness"] = err.witness()
    except (MemoryError, TimeoutError, OSError, ValueError) as err:
        result["error"] = repr(err)
    finally:
        signal.alarm(0)
        result.update(wall_seconds=time.monotonic() - start, peak_bytes=peak_bytes())
        output = json.dumps(result, indent=2) + "\n"
        (path / "result.json").write_text(output)
        print(output, end="")
    return int(result["verdict"] == "INCONCLUSIVE")


if __name__ == "__main__":
    sys.exit(main())

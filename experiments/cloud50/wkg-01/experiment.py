#!/usr/bin/env python3
"""Bounded, standard-library experiment for mathgraph-wkg.1."""
import argparse
import heapq
import json
import os
import platform
import random
import resource
import signal
import statistics
import subprocess
from pathlib import Path

FAMILIES = ("layered", "preferential")
SIZES = tuple(range(32, 257, 32))
SEEDS = range(128)
WALL_SECONDS = 1500
MEMORY_BYTES = 4 * 1024**3


def vertices(mask):
    while mask:
        bit = mask & -mask
        yield bit.bit_length() - 1
        mask ^= bit


def generate(family, n, seed):
    rng = random.Random(seed)
    if family == "layered":
        layer = n // 4
        return [
            (u, v)
            for u in range(3 * layer)
            for v in range((u // layer + 1) * layer, (u // layer + 2) * layer)
            if rng.random() < 0.22
        ]
    degree = [0] * n
    edges = []
    for v in range(1, n):
        candidates = list(range(v))
        for _ in range(min(2, v)):
            u = rng.choices(candidates, weights=[1 + degree[i] for i in candidates])[0]
            edges.append((u, v))
            degree[u] += 1
            candidates.remove(u)
    return edges


def graph(n, edges):
    children = [[] for _ in range(n)]
    parents = [[] for _ in range(n)]
    for u, v in edges:
        children[u].append(v)
        parents[v].append(u)
    remaining = list(map(len, parents))
    ready = [u for u in range(n) if not remaining[u]]
    order = []
    while ready:
        u = heapq.heappop(ready)
        order.append(u)
        for v in children[u]:
            remaining[v] -= 1
            if remaining[v] == 0:
                heapq.heappush(ready, v)
    if len(order) != n:
        raise ValueError("expected a DAG")
    return order, parents, children


def inclusive_paths(order, neighbors):
    masks = [1 << u for u in range(len(order))]
    for u in order:
        for v in neighbors[u]:
            masks[u] |= masks[v]
    return masks


def capacity(n):
    return (n * (n - 1) // 2) // (2 * (2 * n + (n - 1).bit_length()))


def hybrid(order, parents, children, priority, k):
    n = len(order)
    rank = {u: i for i, u in enumerate(priority)}
    roots = list(range(n))
    depth = [0] * n
    height = [0] * n
    votes = [0] * n
    for u in order:
        if parents[u]:
            p = min(parents[u], key=lambda v: (-depth[v], rank[roots[v]]))
            roots[u], depth[u] = roots[p], depth[p] + 1
        votes[roots[u]] += 1
    for u in reversed(order):
        height[u] = max((1 + height[v] for v in children[u]), default=0)
    layers = {}
    reverse_rank = {}
    for u in priority:
        h = height[u]
        reverse_rank[u] = (layers.get(h, 0), h)
        layers[h] = layers.get(h, 0) + 1
    lists = (
        iter(sorted(priority, key=lambda u: -votes[u])),
        iter(sorted(priority, key=reverse_rank.__getitem__)),
    )
    selected = []
    used = set()
    for i in range(k):
        u = next(u for u in lists[i % 2] if u not in used)
        selected.append(u)
        used.add(u)
    return selected


def decode(order, parents, children, landmarks):
    """Compute the two vectors by graph traversal per landmark."""
    def reachable(start, adjacency):
        mask = 0
        pending = [start]
        while pending:
            u = pending.pop()
            if not mask & (1 << u):
                mask |= 1 << u
                pending.extend(adjacency[u])
        return mask

    rows = [0] * len(order)
    for landmark in landmarks:
        descendants = reachable(landmark, children)
        for u in vertices(reachable(landmark, parents)):
            rows[u] |= descendants & ~(1 << u)
    return rows


def antichain(rows):
    """Return a maximum antichain and minimum chain cover size."""
    n = len(rows)
    left = [-1] * n
    right = [-1] * n

    def augment(u):
        nonlocal seen
        for v in vertices(rows[u]):
            if seen & (1 << v):
                continue
            seen |= 1 << v
            if right[v] == -1 or augment(right[v]):
                right[v], left[u] = u, v
                return True
        return False

    matched = 0
    for u in range(n):
        seen = 0
        matched += augment(u)
    pending = [u for u in range(n) if left[u] == -1]
    seen_left = sum(1 << u for u in pending)
    seen_right = 0
    while pending:
        u = pending.pop()
        candidates = rows[u] & ~seen_right
        if left[u] >= 0:
            candidates &= ~(1 << left[u])
        for v in vertices(candidates):
            seen_right |= 1 << v
            p = right[v]
            if p == -1:
                raise AssertionError("matching leaves an augmenting path")
            if not seen_left & (1 << p):
                pending.append(p)
                seen_left |= 1 << p
    return list(vertices(seen_left & ~seen_right)), n - matched


def conflict(rows, subset):
    mask = sum(1 << u for u in subset)
    for u in subset:
        v = rows[u] & mask
        if v:
            return [u, next(vertices(v))]
    return None


def evaluate(n, edges, priority, include_uniform=True):
    order, parents, children = graph(n, edges)
    exact = [(mask ^ (1 << u)) for u, mask in
             enumerate(inclusive_paths(order[::-1], children))]
    answer, width = antichain(exact)
    if len(answer) != width or conflict(exact, answer):
        raise AssertionError("exact antichain fails its width or validity check")
    k = capacity(n)
    selection = {"hybrid": hybrid(order, parents, children, priority, k)}
    if include_uniform:
        selection["uniform"] = priority[:k]
    record = {"n": n, "exact_bits": n * (n - 1) // 2,
              "sketch_bits": k * (2 * n + (n - 1).bit_length()), "width": width}
    for method, landmarks in selection.items():
        rows = decode(order, parents, children, landmarks)
        if any(row & ~truth for row, truth in zip(rows, exact)):
            raise AssertionError("sketch invented a comparability")
        subset, cover = antichain(rows)
        if len(subset) != cover or conflict(rows, subset):
            raise AssertionError("decoded relation failed its antichain check")
        pair = conflict(exact, subset)
        record[method] = {
            "landmarks": landmarks, "antichain": subset, "cover": cover,
            "cover_excess": cover - width, "comparable_pair": pair,
            "raw_size_ratio": len(subset) / width,
            "valid_recovery": 0 if pair else len(subset) / width,
            "exact_hit": pair is None and len(subset) == width,
        }
    return record


def minimize(witness):
    n, edges, priority = witness["n"], witness["edges"], witness["priority"]
    evaluations = 0
    while n > 11:
        for removed in range(n):
            relabel = {u: u - (u > removed) for u in range(n) if u != removed}
            smaller = [(relabel[u], relabel[v]) for u, v in edges if removed not in (u, v)]
            ranked = [relabel[u] for u in priority if u != removed]
            trial = evaluate(n - 1, smaller, ranked, include_uniform=False)
            evaluations += 1
            if trial["hybrid"]["comparable_pair"]:
                n, edges, priority = n - 1, smaller, ranked
                witness = {**trial, "edges": edges, "priority": priority}
                break
        else:
            break
    return {**witness, "deletion_evaluations": evaluations, "at_size_floor": n == 11}


def summarize(records, method):
    results = [record[method] for record in records]
    return {
        "invalid": sum(r["comparable_pair"] is not None for r in results),
        "exact_hits": sum(r["exact_hit"] for r in results),
        **{f"median_{key}": statistics.median(r[key] for r in results) if results else None
           for key in ("valid_recovery", "raw_size_ratio", "exact_hit", "cover_excess")},
    }


def run(args):
    from test_experiment import check_oracle, check_relabeling

    def timeout(*_):
        raise TimeoutError("search time limit reached")

    signal.signal(signal.SIGALRM, timeout)
    signal.alarm(WALL_SECONDS - 1)
    records = {family: [] for family in FAMILIES}
    report = {
        "bead": "mathgraph-wkg.1",
        "source_revision": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        "python": platform.python_version(),
        "third_party_dependencies": {},
        "settings": {"generator": "experiment.py generate, protocol v1",
                     "seed_range_inclusive": [0, 127], "sizes": SIZES,
                     "wall_seconds": WALL_SECONDS, "memory_bytes": MEMORY_BYTES,
                     "reproduction": "python3 experiments/cloud50/wkg-01/experiment.py"},
        "oracle": {}, "witnesses": {}, "error": None,
    }
    try:
        try:
            resource.setrlimit(resource.RLIMIT_AS, (MEMORY_BYTES, MEMORY_BYTES))
        except ValueError as error:
            if platform.system() != "Darwin":
                raise
            report["address_space_limit_error"] = str(error)
        report["oracle"]["small_dags"] = check_oracle()
        report["oracle"]["relabeling_cases"] = check_relabeling()
        with args.log.open("w") as log:
            for family in FAMILIES:
                for seed in SEEDS:
                    n = SIZES[seed % len(SIZES)]
                    edges = generate(family, n, seed)
                    priority = list(range(n))
                    random.Random(10000 + seed).shuffle(priority)
                    record = evaluate(n, edges, priority)
                    log.write(json.dumps({"family": family, "seed": seed, **record}) + "\n")
                    records[family].append(record)
                    if record["hybrid"]["comparable_pair"] and "original" not in report["witnesses"]:
                        report["witnesses"]["original"] = {
                            "family": family, "seed": seed, "edges": edges,
                            "priority": priority, **record,
                        }
            if report["witnesses"]:
                report["witnesses"]["reduced"] = minimize(report["witnesses"]["original"])
        if "address_space_limit_error" in report:
            # Darwin reports ru_maxrss in bytes.
            report["peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            if report["peak_rss_bytes"] > MEMORY_BYTES:
                raise MemoryError("search exceeded its resident memory budget")
    except (Exception, KeyboardInterrupt) as error:
        report["error"] = f"{type(error).__name__}: {error}"
    finally:
        signal.alarm(0)
    report["families"] = {
        family: {"expected": len(SEEDS), "completed": len(cases),
                 "skipped": len(SEEDS) - len(cases),
                 "hybrid": summarize(cases, "hybrid"), "uniform": summarize(cases, "uniform")}
        for family, cases in records.items()
    }
    if report["error"]:
        report["verdict"] = "INCONCLUSIVE"
    elif any(f["hybrid"]["invalid"] or f["hybrid"]["median_valid_recovery"] < 0.95
             for f in report["families"].values()):
        report["verdict"] = "FALSIFIED"
    else:
        report["verdict"] = "EMPIRICAL_PASS"
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(report["verdict"], json.dumps(report["families"]))
    if report["error"]:
        print(report["error"])
        return 1
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("results.json"))
    parser.add_argument("--log", type=Path, default=Path(os.environ.get(
        "MATHGRAPH_ARTIFACT_DIR", ".")) / "mathgraph-wkg.1-cases.jsonl")
    raise SystemExit(run(parser.parse_args()))

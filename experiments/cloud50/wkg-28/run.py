#!/usr/bin/env python3
"""Bounded GF(2) collapse and triangle peel experiment."""
import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction
import hashlib
from itertools import combinations, zip_longest
import json
import os
from pathlib import Path
import platform
from random import Random
import resource
import signal
import subprocess
import sys
import time


HERE = Path(__file__).resolve().parent
ACYCLIC = (1, 0, 0)
WALL_SECONDS = 1_500
MEMORY_BYTES = 4 * 1024**3
STATE_LIMIT = 20_000
SPLIT_SEED = 64
CASE_TOTALS = {"controls": 4, "exhaustive": 1_024,
               "uniform_train": 64, "uniform_test": 64,
               "structured_train": 64, "structured_test": 64}
COMMAND = 'MATHGRAPH_ARTIFACT_DIR="$(mktemp -d)" python3.12 experiments/cloud50/wkg-28/run.py'


@dataclass(frozen=True)
class Complex:
    vertices: frozenset
    edges: frozenset
    triangles: frozenset


def edge_pairs(triangle):
    return combinations(triangle, 2)


def complex_from(triangles=(), bare_edges=()):
    triangles = frozenset(triangles)
    edges = frozenset(bare_edges) | frozenset(
        edge for triangle in triangles for edge in edge_pairs(triangle)
    )
    return Complex(frozenset(v for edge in edges for v in edge), edges, triangles)


def binary_rank(columns):
    pivots = {}
    for column in columns:
        while column:
            leading = column.bit_length()
            if leading not in pivots:
                pivots[leading] = column
                break
            column ^= pivots[leading]
    return len(pivots)


def betti(k):
    vertices = {v: i for i, v in enumerate(sorted(k.vertices))}
    edges = {e: i for i, e in enumerate(sorted(k.edges))}
    rank1 = binary_rank((1 << vertices[u]) | (1 << vertices[v]) for u, v in edges)
    rank2 = binary_rank(
        sum(1 << edges[e] for e in edge_pairs(t)) for t in sorted(k.triangles)
    )
    return len(vertices) - rank1, len(edges) - rank1 - rank2, len(k.triangles) - rank2


def incidence(triangles):
    index = defaultdict(set)
    for triangle in triangles:
        for edge in edge_pairs(triangle):
            index[edge].add(triangle)
    return index


def peel(k):
    index = incidence(k.triangles)
    counts = Counter(map(len, index.values()))
    if len(k.edges) > len(index):
        counts[0] = len(k.edges) - len(index)
    histogram = tuple(counts[d] for d in range(max(counts, default=0) + 1))
    remaining = set(k.triangles)
    depth = 0
    while free_triangles := {next(iter(ts)) for ts in index.values() if len(ts) == 1}:
        depth += 1
        remaining.difference_update(free_triangles)
        for triangle in free_triangles:
            for edge in edge_pairs(triangle):
                index[edge].remove(triangle)
    return depth, frozenset(remaining), histogram


def exact_collapse(k):
    """A separate single-pair state search. Memoize only exhausted states."""
    dead = set()
    visited = 0

    def search(state):
        nonlocal visited
        if state in dead:
            return False
        visited += 1
        if visited > STATE_LIMIT:
            raise RuntimeError(f"exact collapse exceeded {STATE_LIMIT} states")
        if len(state.vertices) == 1:
            return True

        cofaces = Counter(e for t in state.triangles for e in edge_pairs(t))
        for t in sorted(state.triangles):
            for e in edge_pairs(t):
                if cofaces[e] == 1:
                    child = Complex(state.vertices, state.edges - {e}, state.triangles - {t})
                    if search(child):
                        return True

        degree = Counter(v for e in state.edges for v in e)
        for e in sorted(state.edges):
            if cofaces[e] == 0:
                for v in e:
                    if degree[v] == 1:
                        child = Complex(state.vertices - {v}, state.edges - {e}, state.triangles)
                        if search(child):
                            return True
        dead.add(state)
        return False

    if len(k.vertices) - len(k.edges) + len(k.triangles) != 1:
        return False, 0
    return search(k), visited


def dunce_hat():
    outer = (0, 1, 2, 0, 1, 2, 0, 2, 1)
    triangles = []
    for i, u in enumerate(outer):
        j = (i + 1) % len(outer)
        v, w, x = outer[j], 3 + i, 3 + j
        triangles.extend([tuple(sorted((u, v, w))), tuple(sorted((v, w, x))), (min(w, x), max(w, x), 12)])
    return complex_from(triangles)


def structured(seed):
    rng = Random(seed)
    stalled = seed % 2 == 0
    if stalled:
        base = dunce_hat()
    else:
        cycle = {tuple(sorted((v, (v + 1) % 12))) for v in range(12)}
        chord_pool = sorted(set(combinations(range(12), 2)) - cycle)
        base_edges = cycle | set(rng.sample(chord_pool, 15))
        base = complex_from((u, v, 12) for u, v in base_edges)
    require((len(base.vertices), len(base.edges), len(base.triangles)) == (13, 39, 27),
            "structured base face vector")
    k = base
    additions = []
    for v in range(13, 13 + Random(seed // 2).randint(0, 32)):
        triangle = (*rng.choice(sorted(k.edges)), v)
        additions.append(triangle)
        k = complex_from(k.triangles | {triangle})
    return k, base, additions, stalled


def certify_structured(k, base, additions, stalled):
    triangles, edges, vertices = set(k.triangles), set(k.edges), set(k.vertices)
    for u, v, w in reversed(additions):
        triangle = (u, v, w)
        require({t for t in triangles if w in t} == {triangle}
                and {e for e in edges if w in e} == {(u, w), (v, w)},
                "invalid expansion reversal")
        triangles.remove(triangle)
        edges.remove((u, w))  # Remove the free edge with its triangle.
        edges.remove((v, w))  # Remove the remaining edge with its leaf.
        vertices.remove(w)
    require(Complex(frozenset(vertices), frozenset(edges), frozenset(triangles)) == base,
            "reversed expansions failed to recover base")
    if stalled:
        degrees = Counter(e for t in base.triangles for e in edge_pairs(t))
        require(min(degrees.values()) >= 2 and base.triangles <= k.triangles,
                "invalid obstruction certificate")
    collapsible, states = exact_collapse(base)
    require(collapsible != stalled, "incorrect structured base label")
    return collapsible, states


def require(condition, message):
    if not condition:
        raise ValueError(message)


def checked_case(k, reference):
    b = betti(k)
    depth, core, histogram = peel(k)
    top = max(k.vertices, default=0)

    def relabel(face):
        return tuple(sorted(top - v for v in face))

    renamed = Complex(frozenset(top - v for v in k.vertices),
                      frozenset(map(relabel, k.edges)),
                      frozenset(map(relabel, k.triangles)))
    require(betti(renamed) == b and peel(renamed) == (depth, frozenset(map(relabel, core)), histogram),
            "relabeling changed results")
    collapsible, states = reference()
    require(collapsible == (b == ACYCLIC and not core), "core criterion disagrees with exact label")
    return {"betti": b, "collapsible": collapsible, "oracle_states": states,
            "depth": depth, "core": sorted(core), "histogram": histogram}


def controls():
    return {
        "triangle": (complex_from([(0, 1, 2)]), ACYCLIC, True, 1),
        "tetrahedron_boundary": (complex_from(combinations(range(4), 3)), (1, 0, 1), False, 0),
        "dunce": (dunce_hat(), ACYCLIC, False, 0),
        "cycle": (complex_from(bare_edges=[(0, 1), (0, 2), (1, 2)]), (1, 1, 0), False, 0),
    }


def rank_inversion():
    dunce, triangle = dunce_hat(), complex_from([(0, 1, 2)])
    depth_positive, core, _ = peel(dunce)
    depth_negative, _, _ = peel(triangle)
    require(core == dunce.triangles and depth_positive < depth_negative, "unexpected witness")
    # An exactly-two incidence edge crossing any proper partition is free on
    # either side, so a connected graph of such edges rules out any smaller core.
    neighbors = defaultdict(set)
    for shared in incidence(core).values():
        if len(shared) == 2:
            a, b = sorted(shared)
            neighbors[a].add(b)
            neighbors[b].add(a)
    start = min(core)
    seen, queue = {start}, [start]
    while queue:
        for neighbor in neighbors[queue.pop()] - seen:
            seen.add(neighbor)
            queue.append(neighbor)
    require(seen == core, "dunce support minimality certificate failed")
    for t in sorted(core):
        require(not peel(complex_from(core - {t}))[1], "smaller obstruction after deletion")
    return {
        "prediction": "acyclic dunce hat scores above a single triangle by raw depth",
        "positive": {"triangles": sorted(core), "depth": depth_positive, "betti": betti(dunce)},
        "negative": {"triangles": sorted(triangle.triangles), "depth": depth_negative,
                     "betti": betti(triangle)},
        "minimality": {"connected_across_degree_two_edges": True,
                       "single_triangle_deletions_checked": len(core)},
    }


def average_precision(pairs):
    groups = defaultdict(list)
    for score, label in pairs:
        groups[score].append(label)
    positives = sum(sum(labels) for labels in groups.values())
    if not positives:
        return None
    seen, hits = 0, 0
    ap = Fraction(0)
    for score in sorted(groups, reverse=True):
        labels = groups[score]
        new_hits = sum(labels)
        hits += new_hits
        seen += len(labels)
        ap += Fraction(hits, seen) * Fraction(new_hits, positives)
    return ap


def histogram_score(histogram, train):
    # Index zero gives bare edges for the controls. Generated inputs have none.
    neighbors = []
    for row in train:
        distance = sum(abs(a - b) for a, b in
                       zip_longest(histogram[1:], row["histogram"][1:], fillvalue=0))
        neighbors.append((distance, not row["collapsible"]))
    cutoff = sorted(distance for distance, _ in neighbors)[6]
    labels = [label for distance, label in neighbors if distance <= cutoff]
    return Fraction(sum(labels), len(labels))


def metrics(rows, train):
    labels = [not row["collapsible"] for row in rows]
    primary = average_precision((row["depth"], label) for row, label in zip(rows, labels))
    baseline = average_precision((histogram_score(row["histogram"], train), label)
                                 for row, label in zip(rows, labels))
    censored = average_precision(((bool(row["core"]), row["depth"]), label)
                                 for row, label in zip(rows, labels))
    lift = None if primary is None else primary - baseline
    return {"prevalence": sum(labels) / len(labels) if labels else None,
            "depth_ap": None if primary is None else float(primary),
            "histogram_ap": None if baseline is None else float(baseline),
            "censored_depth_ap": None if censored is None else float(censored),
            "lift": None if lift is None else float(lift)}, lift


def peak_rss():
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return rss if sys.platform == "darwin" else rss * 1024


def enforce_memory():
    soft, hard = resource.getrlimit(resource.RLIMIT_AS)
    limit = min(value for value in (soft, hard, MEMORY_BYTES) if value != resource.RLIM_INFINITY)
    try:
        resource.setrlimit(resource.RLIMIT_AS, (limit, hard))
    except (OSError, ValueError) as error:
        return {"address_space_limit": None, "address_space_error": str(error), "rss_limit": MEMORY_BYTES}
    return {"address_space_limit": limit, "rss_limit": MEMORY_BYTES}


def timeout(_signal, _frame):
    raise TimeoutError(f"exceeded {WALL_SECONDS} wall seconds")


def run(log):
    counts = {name: Counter(attempted=0, completed=0, acyclic=0, positive=0, negative=0,
                            out_of_target=0, errors=0, acyclic_positive_initial_free_edge=0,
                            max_oracle_states=0)
              for name in CASE_TOTALS}
    current = {}
    error = witness = None
    verdict = "INCONCLUSIVE"
    settings = {}
    summaries = {}
    controls_summary = {}
    generated = []

    def begin(group, name):
        current.clear()
        current.update(group=group, case=name)
        counts[group]["attempted"] += 1

    def record(k, reference, expected=None):
        current["triangles"] = sorted(k.triangles)
        row = checked_case(k, reference)
        if expected is not None:
            require((row["betti"], row["collapsible"], row["depth"]) == expected,
                    "known control disagrees with measured result")
        require(peak_rss() < MEMORY_BYTES, "peak RSS reached the four GiB limit")
        summary = counts[current["group"]]
        if row["betti"] == ACYCLIC:
            summary["acyclic"] += 1
            if row["collapsible"]:
                summary["negative"] += 1
            else:
                summary["positive"] += 1
                if len(row["histogram"]) > 1 and row["histogram"][1]:
                    summary["acyclic_positive_initial_free_edge"] += 1
        else:
            summary["out_of_target"] += 1
        summary["max_oracle_states"] = max(summary["max_oracle_states"], row["oracle_states"])
        print(json.dumps(current | row), file=log, flush=True)
        summary["completed"] += 1
        current.clear()
        return row

    start = time.monotonic()
    previous_handler = signal.signal(signal.SIGALRM, timeout)
    signal.setitimer(signal.ITIMER_REAL, WALL_SECONDS)
    try:
        settings = enforce_memory()
        for name, (k, *expected) in controls().items():
            begin("controls", name)
            row = record(k, lambda: exact_collapse(k), tuple(expected))
            controls_summary[name] = {key: row[key] for key in ("betti", "collapsible", "depth",
                                                                "histogram", "oracle_states")}
        witness = rank_inversion()
        pool = tuple(combinations(range(5), 3))
        for mask in range(1 << len(pool)):
            begin("exhaustive", mask)
            k = complex_from(t for i, t in enumerate(pool) if mask & (1 << i))
            record(k, lambda: exact_collapse(k))
        pool = tuple(combinations(range(6), 3))
        for family in ("uniform", "structured"):
            for seed in range(128):
                split = "train" if seed < SPLIT_SEED else "test"
                begin(f"{family}_{split}", seed)
                if family == "uniform":
                    rng = Random(seed)
                    k = complex_from(rng.sample(pool, rng.randint(4, 16)))
                    row = record(k, lambda: exact_collapse(k))
                else:
                    k, base, additions, stalled = structured(seed)
                    row = record(k, lambda: certify_structured(k, base, additions, stalled))
                if row["betti"] == ACYCLIC:
                    generated.append(row | {"family": family, "split": split})
        train = [row for row in generated if row["split"] == "train"]
        test = [row for row in generated if row["split"] == "test"]
        require(len(train) >= 7 and {row["collapsible"] for row in train} == {True, False},
                "training requires seven examples and both classes")
        require(sum(not row["collapsible"] for row in test) >= 20
                and any(row["collapsible"] for row in test),
                "held-out target requires 20 positives and a negative")
        summaries["pooled"], lift = metrics(test, train)
        for family in ("uniform", "structured"):
            summaries[family], _ = metrics([row for row in test if row["family"] == family], train)
        verdict = "PASS" if lift >= Fraction(1, 10) else "FAIL"
    except (MemoryError, OSError, RuntimeError, TimeoutError, ValueError) as exc:
        error = {"type": type(exc).__name__, "message": str(exc), "case": current.copy() or None}
        if current:
            counts[current["group"]]["errors"] += 1
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous_handler)
    for group, total in CASE_TOTALS.items():
        counts[group]["planned"] = total
        counts[group]["unprocessed"] = total - counts[group]["attempted"]
    return {"verdict": verdict, "error": error, "counts": counts, "metrics": summaries,
            "controls": controls_summary, "failed_prediction": witness,
            "memory": settings | {"peak_rss_bytes": peak_rss()},
            "search_wall_seconds": time.monotonic() - start}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=HERE / "result.json")
    args = parser.parse_args()
    artifact_dir = Path(os.environ["MATHGRAPH_ARTIFACT_DIR"])
    artifact_dir.mkdir(parents=True, exist_ok=True)
    protocol = HERE / "preregistration.md"
    provenance = {
        "checkout_sha": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=HERE, text=True).strip(),
        "sha256": {file.name: hashlib.sha256(file.read_bytes()).hexdigest()
                   for file in (protocol, Path(__file__))},
        "reproduce": COMMAND,
        "python": platform.python_version(),
        "platform": platform.platform(),
        "packages": {},
        "generator": "wkg-28-v1 (CPython random.Random)",
        "settings": {"field": "GF(2)", "wall_seconds": WALL_SECONDS, "memory_bytes": MEMORY_BYTES,
                     "exact_search_state_limit": STATE_LIMIT, "seeds_inclusive": [0, 127],
                     "first_test_seed": SPLIT_SEED, "nearest_neighbors": 7,
                     "minimum_ap_lift": 0.1, "minimum_held_out_positives": 20},
    }
    with (artifact_dir / "cases.jsonl").open("w") as log:
        result = provenance | run(log)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({key: result[key] for key in ("verdict", "error", "metrics", "memory")}, indent=2))
    return int(result["verdict"] == "INCONCLUSIVE")


if __name__ == "__main__":
    raise SystemExit(main())

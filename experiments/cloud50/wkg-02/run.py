#!/usr/bin/env python3
"""Bounded exact chain-cover experiment. See protocol.md."""

import argparse
import json
import platform
import random
import resource
import signal
from collections import Counter, defaultdict
from fractions import Fraction
from functools import cache
from pathlib import Path

FAMILIES = ("layered", "series_parallel")
SETTINGS = {
    "generator_version": 1, "seeds": [0, 127], "vertices": [4, 10],
    "families": FAMILIES, "draws": 64, "sampling_seed_offset": 1000,
    "layered_probabilities": [0.25, 0.5, 0.75], "series_probability": 0.5,
    "ap_lift_threshold": 0.05, "degenerate_limit_per_method": 64,
    "wall_seconds": 1500, "address_space_bytes": 4 * 1024**3,
}


def closure(n, edges):
    relation = set(edges)
    for k in range(n):
        relation.update((i, j) for i in range(n) for j in range(n)
                        if (i, k) in relation and (k, j) in relation)
    return sorted(relation)


def generate(family, seed):
    rng = random.Random(seed)
    n = 4 + seed % 7
    if family == "layered":
        layers = [0, 1, 2] + [rng.randrange(3) for _ in range(n - 3)]
        p = SETTINGS["layered_probabilities"][seed % 3]
        edges = [(i, j) for i in range(n) for j in range(n)
                 if layers[j] == layers[i] + 1 and rng.random() < p]
        return n, closure(n, edges)

    def compose(lo, hi):
        if hi - lo == 1:
            return []
        mid = rng.randrange(lo + 1, hi)
        edges = compose(lo, mid) + compose(mid, hi)
        if rng.random() < SETTINGS["series_probability"]:
            edges.extend((i, j) for i in range(lo, mid) for j in range(mid, hi))
        return edges

    return n, sorted(compose(0, n))


def maximum_matchings(n, edges):
    successors = [[] for _ in range(n)]
    for i, j in edges:
        successors[i].append(j)

    @cache
    def optimum(i, used):
        if i == n:
            return 0
        return max([optimum(i + 1, used)] + [
            1 + optimum(i + 1, used | (1 << j))
            for j in successors[i] if not used & (1 << j)
        ])

    def enumerate_optima(i, used):
        if i == n:
            yield ()
            return
        best = optimum(i, used)
        if optimum(i + 1, used) == best:
            yield from enumerate_optima(i + 1, used)
        for j in successors[i]:
            bit = 1 << j
            if not used & bit and 1 + optimum(i + 1, used | bit) == best:
                for suffix in enumerate_optima(i + 1, used | bit):
                    yield ((i, j),) + suffix

    result = list(enumerate_optima(0, 0))
    optimum.cache_clear()
    return result


def chain_paths(matching):
    successor = dict(matching)
    paths = {}
    for start in successor:
        path = ()
        node = start
        while node in successor:
            edge = node, successor[node]
            path += (edge,)
            node = edge[1]
            paths[start, node] = path
    return paths


def forced_by_exclusion(matchings, paths):
    edge_membership = defaultdict(set)
    for index, matching in enumerate(matchings):
        for edge in matching:
            edge_membership[edge].add(index)

    def separable(pair, pool):
        if not pool:
            return False
        path = paths[min(pool)].get(pair)
        if path is None:
            return True
        return any(separable(pair, pool - edge_membership[edge]) for edge in path)

    full_pool = set(range(len(matchings)))
    return {pair for pair in paths[0] if not separable(pair, full_pool)}


def longest_path_counts(n, edges):
    successors = [[] for _ in range(n)]
    for i, j in edges:
        successors[i].append(j)
    longest = -1
    counts = Counter()

    def extend(node, path):
        nonlocal longest
        if not successors[node]:
            if len(path) > longest:
                longest = len(path)
                counts.clear()
            if len(path) == longest:
                counts.update(path)
        for j in successors[node]:
            extend(j, path + ((node, j),))

    for i in range(n):
        extend(i, ())
    return counts


def average_precision(labels, scores):
    groups = defaultdict(Counter)
    for label, score in zip(labels, scores, strict=True):
        groups[score][label] += 1
    total_positive = sum(labels)
    seen = positives = 0
    ap = Fraction()
    for score in sorted(groups, reverse=True):
        group = groups[score]
        seen += group[False] + group[True]
        positives += group[True]
        ap += Fraction(group[True] * positives, total_positive * seen)
    return ap


def measure(n, edges, seed):
    matchings = maximum_matchings(n, edges)
    paths = [chain_paths(matching) for matching in matchings]
    forced = forced_by_exclusion(matchings, paths)
    if forced != set.intersection(*(set(path) for path in paths)):
        raise ValueError("edge-exclusion labels disagree with direct intersection")
    labels = [edge in forced for edge in edges]
    rng = random.Random(seed + SETTINGS["sampling_seed_offset"])
    sampled = Counter()
    for _ in range(SETTINGS["draws"]):
        sampled.update(list(rng.choice(paths)))
    baseline = longest_path_counts(n, edges)
    scores = {
        "sampling": [sampled[edge] for edge in edges],
        "baseline": [baseline[edge] for edge in edges],
    }
    degenerate = len(set(labels)) < 2
    aps = {} if degenerate else {
        method: average_precision(labels, values) for method, values in scores.items()
    }
    record = {
        "seed": seed, "vertices": n, "edges": edges, "forced": sorted(forced),
        "optimum_size": len(matchings[0]), "optima": len(matchings),
        "label_status": ("empty" if not labels else
                         "all_positive" if all(labels) else
                         "all_negative" if not any(labels) else "mixed"),
        "constant_scores": {method: len(set(values)) <= 1 for method, values in scores.items()},
        "scores": scores, "ap": {method: float(ap) for method, ap in aps.items()},
    }
    lift = None if degenerate else aps["sampling"] - aps["baseline"]
    return record, aps, lift


def minimize(record):
    seed, n = record["seed"], record["vertices"]
    edges = record["edges"]
    while True:
        for edge in edges:
            subset = [candidate for candidate in edges if candidate != edge]
            if closure(n, subset) != subset:
                continue
            candidate, _, lift = measure(n, subset, seed)
            if lift is not None and lift < 0:
                edges, record = subset, candidate
                break
        else:
            return record


def check():
    # Imported here so the experiment and checks use the same resource caps.
    from test_oracle import verify
    return verify()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--details", type=Path, required=True)
    args = parser.parse_args()
    rows = defaultdict(list)
    candidates = []
    errors = []
    oracle = None
    witness = None
    phase = "oracle"
    limit_error = None
    try:
        resource.setrlimit(resource.RLIMIT_AS, (SETTINGS["address_space_bytes"],) * 2)
    except ValueError as exc:
        if platform.system() != "Darwin":
            raise
        limit_error = str(exc)

    def timeout(_signal, _frame):
        raise TimeoutError("1,500-second search deadline")

    signal.signal(signal.SIGALRM, timeout)
    signal.alarm(SETTINGS["wall_seconds"])
    try:
        oracle = check()
        for family in FAMILIES:
            for seed in range(128):
                phase = f"{family} seed {seed}"
                record, aps, lift = measure(*generate(family, seed), seed)
                rows[family].append((record, aps))
                if lift is not None and lift < 0:
                    key = (record["vertices"], len(record["edges"]), family, seed)
                    candidates.append((key, record))
        if candidates:
            phase = "witness minimization"
            key, original = min(candidates)
            witness = {"family": key[2], "original": original, "minimized": minimize(original)}
    except Exception as error:
        errors.append({"phase": phase, "type": type(error).__name__, "message": str(error)})
    finally:
        signal.alarm(0)

    families = {}
    inconclusive = bool(errors)
    passes = []
    for family in FAMILIES:
        records = rows[family]
        mixed = [aps for _, aps in records if aps]
        status_counts = Counter(record["label_status"] for record, _ in records)
        means = {method: sum(aps[method] for aps in mixed) / len(mixed)
                 for method in ("baseline", "sampling")} if mixed else {}
        lift = means["sampling"] - means["baseline"] if means else None
        degeneracy = {
            method: sum(not aps or record["constant_scores"][method] for record, aps in records)
            for method in ("baseline", "sampling")
        }
        inconclusive |= len(records) != 128 or max(degeneracy.values()) > 64 or not mixed
        passes.append(lift is not None and lift >= Fraction(1, 20))
        families[family] = {
            "attempted_domain": 128, "completed": len(records),
            "skipped_seeds": sorted(set(range(128)) - {r["seed"] for r, _ in records}),
            "label_counts": status_counts, "ap_denominator": len(mixed),
            "mean_ap": {method: float(ap) for method, ap in means.items()},
            "mean_lift": None if lift is None else float(lift),
            "degenerate_by_method": degeneracy,
        }
    payload = {
        "verdict": "INCONCLUSIVE" if inconclusive else "PASS" if all(passes) else "FAIL",
        "source_revision": args.revision, "settings": SETTINGS, "oracle": oracle,
        "versions": {"python": platform.python_version(), "third_party_packages": {}},
        "families": families, "errors": errors, "witness": witness,
    }
    if limit_error is not None:
        payload["address_space_limit_error"] = limit_error
    args.details.write_text(json.dumps(
        {family: [record for record, _ in rows[family]] for family in FAMILIES},
        indent=2, sort_keys=True) + "\n")
    args.output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"verdict": payload["verdict"], "families": families,
                      "oracle": oracle, "errors": errors}, indent=2, sort_keys=True))
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())

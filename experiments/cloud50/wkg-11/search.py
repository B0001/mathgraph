#!/usr/bin/env python3
"""Bounded, exact-arithmetic comparison of localized heat on cospectral pairs."""

import argparse
from collections import defaultdict
from fractions import Fraction
from functools import cache
from itertools import combinations
import json
from math import factorial
from pathlib import Path
import platform
from random import Random
import subprocess

import networkx as nx
import numpy as np


TERMS = 96
SCALE_DENOMINATORS = (4, 2, 1)
SEEDS = range(128)
MIN_PAIRS = 15
MIN_RATE = Fraction(1, 5)
ROOT = Path(__file__).resolve().parents[3]


def laplacian(graph):
    adjacency = nx.to_numpy_array(graph, dtype=int).astype(object)
    return np.diag(adjacency.sum(axis=1)) - adjacency


def power_diagonals(matrix, order):
    power = np.eye(len(matrix), dtype=object)
    for _ in range(order):
        power = power @ matrix
        yield tuple(power.diagonal())


def characteristic(matrix):
    """Newton identities in descending coefficient order, including the monic 1."""
    coefficients = [1]
    traces = []
    for k, diagonal in enumerate(power_diagonals(matrix, len(matrix)), 1):
        traces.append(sum(diagonal))
        numerator = -sum(a * b for a, b in zip(coefficients, reversed(traces)))
        coefficient, remainder = divmod(numerator, k)
        if remainder:
            raise ArithmeticError("nonintegral characteristic coefficient")
        coefficients.append(coefficient)
    return tuple(coefficients)


def bucket_key(graph):
    return characteristic(laplacian(graph)), tuple(sorted(dict(graph.degree()).values()))


def switched_graphs(seed):
    rng = Random(seed)
    first = nx.empty_graph(12)
    second = first.copy()
    switching = set(range(4))
    for v in range(4, 12, 2):
        left = set(rng.sample(range(4), 2))
        right = switching - left
        for graph, neighbors in ((first, left), (second, right)):
            graph.add_edges_from((u, v) for u in sorted(neighbors))
            graph.add_edges_from((u, v + 1) for u in sorted(switching - neighbors))
    outside = [edge for edge in combinations(range(4, 12), 2) if rng.random() < 0.5]
    for graph in (first, second):
        graph.add_edges_from(outside)
    return first, second


def graph6(graph):
    return nx.to_graph6_bytes(graph, header=False).decode().strip()


def tail_bound(degree, denominator):
    x = Fraction(degree, denominator)
    return x ** (TERMS + 1) / factorial(TERMS + 1) / (1 - x / (TERMS + 2))


def heat_lower_bounds(diagonals, denominator, n):
    # Scale each Taylor term to a common integer denominator.
    common = denominator**TERMS * factorial(TERMS)
    weight = common
    totals = [common] * n
    for k, diagonal in enumerate(diagonals, 1):
        weight //= denominator * k
        totals = [a + weight * b for a, b in zip(totals, diagonal)]
    return tuple(Fraction(value, common) for value in sorted(totals))


def intervals_separate(first, second, width):
    return any(abs(a - b) > width for a, b in zip(first, second))


@cache
def signatures(identifier):
    matrix = laplacian(nx.from_graph6_bytes(identifier.encode()))
    n = len(matrix)
    degree = max(matrix.diagonal())
    shifted = degree * np.eye(n, dtype=object) - matrix
    powers = list(power_diagonals(shifted, TERMS))
    heat = [heat_lower_bounds(powers, q, n) for q in SCALE_DENOMINATORS]
    exact = sorted(zip(*powers[:n - 1]))
    moments = sorted(zip(*power_diagonals(matrix, 4)))
    return heat, exact, moments


def compare(first, second, key):
    first_heat, first_exact, first_moments = signatures(first)
    second_heat, second_exact, second_moments = signatures(second)
    scales = [
        str(Fraction(1, q))
        for q, a, b in zip(SCALE_DENOMINATORS, first_heat, second_heat)
        if intervals_separate(a, b, tail_bound(max(key[1]), q))
    ]
    if scales:
        if first_exact == second_exact:
            raise ArithmeticError("heat certificate contradicts power equality")
        classification = "recovered"
    elif first_exact == second_exact:
        classification = "equal_all_scales"
    else:
        classification = "unresolved"
    return {
        "graphs_graph6": [first, second],
        "order": len(key[1]),
        "edges": sum(key[1]) // 2,
        "characteristic_coefficients": key[0],
        "sorted_degrees": key[1],
        "heat": classification,
        "separating_scales": scales,
        "four_moments_recover": first_moments != second_moments,
    }


def analyze(buckets, counts):
    rows = []
    for key, graphs in buckets.items():
        unique = []
        for graph in sorted(graphs, key=graph6):
            if any(nx.is_isomorphic(graph, other) for other in unique):
                counts["duplicate_isomorphic_graph_entries"] += 1
            else:
                unique.append(graph)
        rows.extend(compare(a, b, key) for a, b in combinations(map(graph6, unique), 2))

    rows.sort(key=lambda row: (row["order"], row["edges"], row["graphs_graph6"]))
    witnesses = {}
    for row in rows:
        witnesses.setdefault(row["heat"], row)
    return counts | {
        "spectral_buckets": len({key[0] for key in buckets}),
        "spectral_degree_buckets": len(buckets),
        "eligible_pairs": len(rows),
        "degree_baseline_recovered": 0,
        "heat_recovered": sum(row["heat"] == "recovered" for row in rows),
        "heat_equal_all_scales": sum(row["heat"] == "equal_all_scales" for row in rows),
        "unresolved": sum(row["heat"] == "unresolved" for row in rows),
        "four_moments_recovered": sum(row["four_moments_recover"] for row in rows),
        "recovered_by_scale": {
            scale: sum(scale in row["separating_scales"] for row in rows)
            for scale in map(str, (Fraction(1, q) for q in SCALE_DENOMINATORS))
        },
        "witnesses": witnesses,
    }, rows


def search():
    atlas = defaultdict(list)
    generated = defaultdict(list)
    atlas_counts = dict(entries=0, skipped_null=0, skipped_disconnected=0,
                        duplicate_isomorphic_graph_entries=0)
    switch_counts = dict(instances=len(SEEDS), skipped_disconnected=0,
                         failed_certification=0, isomorphic_switches=0,
                         duplicate_isomorphic_graph_entries=0)
    skipped_switches = []
    for graph in nx.graph_atlas_g():
        atlas_counts["entries"] += 1
        if not graph:
            atlas_counts["skipped_null"] += 1
        elif not nx.is_connected(graph):
            atlas_counts["skipped_disconnected"] += 1
        else:
            atlas[bucket_key(graph)].append(graph)

    for seed in SEEDS:
        first, second = switched_graphs(seed)
        if not (nx.is_connected(first) and nx.is_connected(second)):
            switch_counts["skipped_disconnected"] += 1
            skipped_switches.append({"seed": seed, "reason": "disconnected"})
            continue
        key = bucket_key(first)
        if key != bucket_key(second):
            switch_counts["failed_certification"] += 1
            skipped_switches.append({
                "seed": seed, "reason": "spectral or degree mismatch",
                "graphs_graph6": [graph6(first), graph6(second)],
            })
            continue
        switch_counts["isomorphic_switches"] += int(nx.is_isomorphic(first, second))
        generated[key].extend((first, second))

    atlas_metrics, atlas_rows = analyze(atlas, atlas_counts)
    switch_metrics, switch_rows = analyze(generated, switch_counts)
    families = {"graph_atlas": atlas_metrics, "gm_switch": switch_metrics}
    totals = {
        metric: sum(family[metric] for family in families.values())
        for metric in ("eligible_pairs", "degree_baseline_recovered", "heat_recovered",
                       "heat_equal_all_scales", "unresolved", "four_moments_recovered")
    }
    count = totals["eligible_pairs"]
    recovered = totals["heat_recovered"]
    if count < MIN_PAIRS or totals["unresolved"] or switch_counts["failed_certification"]:
        verdict = "INCONCLUSIVE"
    else:
        verdict = "PASS" if Fraction(recovered, count) >= MIN_RATE else "KILLED"
    return {
        "bead": "mathgraph-wkg.11",
        "checkout_sha": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip(),
        "versions": {
            "python": platform.python_version(), "networkx": nx.__version__,
            "numpy": np.__version__,
        },
        "settings": {
            "atlas_orders_inclusive": [1, 7], "switch_seeds_inclusive": [0, 127],
            "switch_vertices": 4, "outside_vertices": 8, "outside_edge_probability": "1/2",
            "heat_scales": [str(Fraction(1, q)) for q in SCALE_DENOMINATORS],
            "taylor_last_order": TERMS, "moment_orders": [1, 2, 3, 4],
            "minimum_pairs": MIN_PAIRS, "minimum_recovery_rate": str(MIN_RATE),
            "wall_limit_seconds": 1500, "virtual_memory_limit_kib": 4194304,
        },
        "verdict": verdict,
        "scope": "empirical verdict on exhaustively compared pairs in the fixed test domain",
        "pooled": totals | {"heat_recovery_rate": str(Fraction(recovered, count)) if count else None},
        "families": families,
        "skipped_switches": skipped_switches,
    }, {"graph_atlas": atlas_rows, "gm_switch": switch_rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--summary", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    summary, evidence = search()
    for path, data in ((args.summary, summary), (args.evidence, evidence)):
        path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"verdict": summary["verdict"], **summary["pooled"]}, sort_keys=True))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Fixed cross-family rank-occupancy experiment for mathgraph-wkg.5."""

import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import platform
import random
import statistics
import subprocess
import sys

FAMILIES = ("layered", "interval", "tree")
SEEDS = range(128)
PENALTY = 1.0
ERROR_RATIO = 0.9


def generate(family, seed):
    n = 8 + seed % 10
    rng = random.Random(seed)
    if family == "layered":
        k = rng.randint(2, 5)
        levels = list(range(k)) + [rng.randrange(k) for _ in range(n - k)]
        probability = rng.uniform(0.2, 0.8)
        edges = [(i, j) for i in range(n) for j in range(n)
                 if levels[i] < levels[j] and rng.random() < probability]
    elif family == "interval":
        intervals = [sorted((rng.randint(0, 2*n), rng.randint(0, 2*n)))
                     for _ in range(n)]
        edges = [(i, j) for i in range(n) for j in range(n)
                 if intervals[i][1] < intervals[j][0]]
    elif family == "tree":
        edges = [(rng.randrange(j), j) for j in range(1, n)]
    else:
        raise ValueError(family)
    return n, edges


def summarize(n, edges):
    """Return exact extension count, exact width, density and occupancy entropy."""
    predecessors = [0] * n
    successors = [[] for _ in range(n)]
    indegree = [0] * n
    for u, v in edges:
        predecessors[v] |= 1 << u
        successors[u].append(v)
        indegree[v] += 1

    order = [v for v in range(n) if not indegree[v]]
    incoming = [0] * n
    for u in order:
        for v in successors[u]:
            incoming[v] = max(incoming[v], incoming[u] + 1)
            indegree[v] -= 1
            if indegree[v] == 0:
                order.append(v)
    if len(order) != n:
        raise ValueError("expected a DAG")

    reachable = [0] * n
    outgoing = [0] * n
    for u in reversed(order):
        for v in successors[u]:
            reachable[u] |= (1 << v) | reachable[v]
            outgoing[u] = max(outgoing[u], outgoing[v] + 1)

    matched = [-1] * n

    def augment(u, seen):
        neighbors = reachable[u]
        while neighbors:
            bit = neighbors & -neighbors
            neighbors ^= bit
            v = bit.bit_length() - 1
            if v in seen:
                continue
            seen.add(v)
            if matched[v] == -1 or augment(matched[v], seen):
                matched[v] = u
                return True
        return False

    width = n - sum(augment(u, set()) for u in order)
    height = 1 + max(incoming)
    occupancy = [0] * height
    for u in range(n):
        for rank in range(incoming[u], height - outgoing[u]):
            occupancy[rank] += 1
    total = sum(occupancy)
    probabilities = [count / total for count in occupancy]
    entropy = (-math.fsum(p * math.log(p) for p in probabilities if p)
               / math.log(height) if height > 1 else 0.0)

    dp = [0] * (1 << n)
    dp[0] = 1
    full = len(dp) - 1
    for mask, count in enumerate(dp):
        if not count:
            continue
        remaining = full ^ mask
        while remaining:
            bit = remaining & -remaining
            remaining ^= bit
            if not predecessors[bit.bit_length() - 1] & ~mask:
                dp[mask | bit] += count
    return dp[full], width, len(edges) / math.comb(n, 2) if n > 1 else 0.0, entropy


def ridge(training, feature_count):
    columns = list(zip(*(row["features"] for row in training)))[:feature_count]
    means = [statistics.mean(col) for col in columns]
    scales = [statistics.pstdev(col) or 1.0 for col in columns]

    def design(features):
        return [1.0] + [(x - mean) / scale
                        for x, mean, scale in zip(features, means, scales)]

    matrix_rows = [design(row["features"]) for row in training]
    targets = [row["log_count"] for row in training]
    p = feature_count + 1
    matrix = []
    for i in range(p):
        row = [math.fsum(x[i] * x[j] for x in matrix_rows)
               + (PENALTY if i == j and i > 0 else 0) for j in range(p)]
        row.append(math.fsum(x[i] * y for x, y in zip(matrix_rows, targets)))
        matrix.append(row)

    for i in range(p):
        pivot = max(range(i, p), key=lambda j: abs(matrix[j][i]))
        matrix[i], matrix[pivot] = matrix[pivot], matrix[i]
        divisor = matrix[i][i]
        matrix[i] = [value / divisor for value in matrix[i]]
        for j in range(p):
            if i != j:
                factor = matrix[j][i]
                matrix[j] = [a - factor * b for a, b in zip(matrix[j], matrix[i])]

    coefficients = [row[-1] for row in matrix]

    def predict(features):
        return math.fsum(a * b for a, b in zip(design(features), coefficients))

    return predict, {"means": means, "scales": scales, "coefficients": coefficients}


def evaluate(rows, residuals):
    folds = {}
    worst = None
    with residuals.open("w") as output:
        for family in FAMILIES:
            training = [row for row in rows if row["family"] != family]
            withheld = [row for row in rows if row["family"] == family]
            baseline, baseline_fit = ridge(training, 3)
            augmented, augmented_fit = ridge(training, 4)
            baseline_errors = []
            augmented_errors = []
            for row in withheld:
                record = {**row, "baseline_prediction": baseline(row["features"]),
                          "augmented_prediction": augmented(row["features"])}
                for model, errors in (("baseline", baseline_errors),
                                      ("augmented", augmented_errors)):
                    error = record[f"{model}_prediction"] - row["log_count"]
                    record[f"{model}_residual"] = error
                    errors.append(abs(error))
                output.write(json.dumps(record, allow_nan=False) + "\n")
                if worst is None or abs(record["augmented_residual"]) > abs(worst["augmented_residual"]):
                    worst = record
            b = statistics.median(baseline_errors)
            a = statistics.median(augmented_errors)
            folds[family] = {
                "training_count": len(training), "held_out_count": len(withheld),
                "baseline_median": b, "augmented_median": a,
                "relative_reduction": (b - a) / b if b else None,
                "qualifies": b > 0 and a <= ERROR_RATIO * b,
                "baseline_fit": baseline_fit, "augmented_fit": augmented_fit,
            }
    return folds, worst


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--residuals", type=Path, required=True)
    args = parser.parse_args()
    result = {
        "bead": "mathgraph-wkg.5",
        "checkout_sha": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        "script_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
        "generator_version": 1,
        "python": platform.python_version(),
        "third_party_packages": {},
        "settings": {"n_min": 8, "n_max": 17, "seed_min": 0, "seed_max": 127,
                     "features": ["n", "width", "input_edge_density", "occupancy_entropy"],
                     "ridge_penalty": PENALTY, "required_error_ratio": ERROR_RATIO,
                     "required_folds": 2, "wall_seconds": 1500, "memory_bytes": 4294967296,
                     "protocol": "preregistration.md"},
        "expected_counts": dict.fromkeys(FAMILIES, len(SEEDS)),
    }
    rows = []
    active = None
    try:
        for family in FAMILIES:
            for seed in SEEDS:
                active = {"family": family, "seed": seed}
                n, edges = generate(family, seed)
                count, width, density, entropy = summarize(n, edges)
                if seed == 0:
                    reversed_edges = [(n - 1 - u, n - 1 - v) for u, v in edges]
                    observed = summarize(n, reversed_edges)
                    if observed[:3] != (count, width, density) or not math.isclose(
                        observed[3], entropy, rel_tol=0, abs_tol=1e-15
                    ):
                        result["witness"] = {**active, "n": n, "edges": edges,
                                             "relabeled_edges": reversed_edges,
                                             "original": [count, width, density, entropy],
                                             "relabeled": observed}
                        raise ValueError("relabeling check failed")
                rows.append({**active, "n": n, "edges": edges, "count": count,
                             "features": [n, width, density, entropy],
                             "log_count": math.log(count)})
        active = None
        folds, worst = evaluate(rows, args.residuals)
        qualifying = sum(fold["qualifies"] for fold in folds.values())
        result.update(folds=folds, worst_augmented_residual=worst,
                      qualifying_folds=qualifying, verdict="PASS" if qualifying >= 2 else "FAIL")
        result["relabeling_checks_passed"] = len(FAMILIES)
    except (ArithmeticError, MemoryError, ValueError, OSError) as error:
        result.update(verdict="INCONCLUSIVE", error=f"{type(error).__name__}: {error}",
                      failing_case=active)
    result["completed_counts"] = {
        family: sum(row["family"] == family for row in rows) for family in FAMILIES
    }
    result["skipped_counts"] = {
        family: len(SEEDS) - count for family, count in result["completed_counts"].items()
    }
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(result["verdict"], result["completed_counts"])
    return int(result["verdict"] == "INCONCLUSIVE")


if __name__ == "__main__":
    sys.exit(main())

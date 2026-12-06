"""Post-run check of the case stream, witness ordering and height formula."""

import argparse
from collections import Counter
import gzip
from itertools import combinations
import json
from pathlib import Path


def check(condition, message):
    if not condition:
        raise ValueError(message)


def audit(result, cases, witnesses):
    check(witnesses == result["witnesses"], "witness file differs from result")
    total = 0
    for n, level in enumerate(result["levels"]):
        positions = list(combinations(range(n), 2))
        count = 1 << len(positions)
        check(level["n"] == n and level["complete"] and level["masks"] == count,
              f"incomplete level {n}")
        observed = {}
        histogram = Counter()
        local_failures = 0
        for mask in range(count):
            row = json.loads(next(cases))
            i, m, best, greedy, local_min, local_greedy = row
            check((i, m) == (n, mask), f"out of order at {n}, {mask}")
            # Dynamic programming on original edges in topological order.
            heights = [1] * n
            edges = []
            for bit, (u, v) in enumerate(positions):
                if mask & (1 << bit):
                    edges.append([u, v])
                    heights[v] = max(heights[v], heights[u] + 1)
            height = max(heights, default=0)
            check(best == greedy == height, f"height mismatch at {n}, {mask}")
            check(best <= local_min <= local_greedy <= n, f"size mismatch at {n}, {mask}")
            histogram[local_greedy - best] += 1
            labels = ["max_gap"]
            if n:
                labels.append("max_ratio")
            if local_min > best:
                labels.append("local_failure")
                local_failures += 1
            for label in labels:
                if label not in observed or (len(edges), edges) < observed[label][:2]:
                    observed[label] = (len(edges), edges, row[2:])
        check(level["max_gap"] == 0 and level["max_ratio"] == ("1" if n else None),
              f"extrema differ at {n}")
        check(level["double_failures"] == 0 and level["local_failures"] == local_failures,
              f"failure counts differ at {n}")
        check({str(k): v for k, v in histogram.items()} == level["local_greedy_minus_min_histogram"],
              f"local histogram differs at {n}")
        saved = witnesses[str(n)]
        check(observed.keys() == saved.keys(), f"witness labels differ at {n}")
        for label, (_, edges, sizes) in observed.items():
            w = saved[label]
            check(w["edges"] == edges and w["n"] == n and
                  [w["sizes"][k] for k in result["case_fields"][2:]] == sizes,
                  f"witness differs at {n}, {label}")
        total += count
    check(len(result["levels"]) == 8 and next(cases, None) is None, "case stream length differs")
    return total


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifact_dir", type=Path)
    parser.add_argument("--result", type=Path, default=Path(__file__).with_name("result.json"))
    args = parser.parse_args()
    with gzip.open(args.artifact_dir / "cases.jsonl.gz", "rt") as stream:
        total = audit(json.loads(args.result.read_text()), stream,
                      json.loads((args.artifact_dir / "witnesses.json").read_text()))
    print(f"Verified height, extrema, counts and witness selection across {total:,} masks.")

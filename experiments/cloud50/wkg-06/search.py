#!/usr/bin/env python3
"""Bounded, standard-library experiment for mathgraph-wkg.6."""

import argparse
from collections import Counter
from contextlib import nullcontext
from fractions import Fraction
import gzip
from itertools import combinations, permutations, product
import json
from pathlib import Path
import platform
import random
import resource
import signal
import subprocess
import sys
import time

SIZES = {4: 1 << 16, 5: 128}
LIMIT = Fraction(8, 100)


def bit(n, a, b):
    return 1 << (a * n + b)


def relations(n, mask):
    return [(a, n + b) for a, b in product(range(n), repeat=2)
            if mask & bit(n, a, b)]


def verify(n, mask, orders):
    if any(sorted(order) != list(range(2 * n)) for order in orders):
        return False
    common = set.intersection(*[
        {(a, b) for i, a in enumerate(order) for b in order[i + 1:]}
        for order in orders
    ])
    return common == set(relations(n, mask))


class Family:
    def __init__(self, n):
        self.n = n
        self.orders = list(permutations(range(n)))
        self.intervals = []
        for order in self.orders:
            table = {}
            for left in range(n):
                neighborhood = 0
                for right in range(left, n):
                    neighborhood |= 1 << order[right]
                    table[neighborhood] = (left, right)
            self.intervals.append(table)
        self.cycle_patterns = {
            k: [
                (sum(bit(n, rows[i], cols[(i + 1) % k]) for i in range(k)),
                 sum(bit(n, a, b) for a, b in zip(rows, cols)))
                for rows in permutations(range(n), k)
                if rows[0] == min(rows)
                for cols in permutations(range(n), k)
            ]
            for k in (2, 3)
        }
        # Restrict each induced submatrix in place, avoiding graph allocation.
        self.crown_patterns = []
        for k in range(3, n + 1):
            for rows in combinations(range(n), k):
                for cols in combinations(range(n), k):
                    domain = sum(bit(n, a, b) for a in rows for b in cols)
                    crowns = set()
                    for tail in permutations(rows[1:]):
                        ring = (rows[0], *tail)
                        for columns in permutations(cols):
                            crowns.add(sum(
                                bit(n, a, columns[i]) | bit(n, a, columns[i - 1])
                                for i, a in enumerate(ring)
                            ))
                    self.crown_patterns.append((domain, crowns))

    def scores(self, mask):
        signature = tuple(
            sum(mask & edges == edges and not mask & missing
                for edges, missing in patterns)
            for patterns in self.cycle_patterns.values()
        )
        return signature, sum(mask & domain in crowns
                              for domain, crowns in self.crown_patterns)

    def oracle(self, mask):
        n = self.n
        downs = [sum(1 << a for a in range(n) if mask & bit(n, a, b))
                 for b in range(n)]
        nonempty = [b for b in range(n) if downs[b]]
        isolated = [n + b for b in range(n) if not downs[b]]
        noninterval = inversion = 0
        for bottoms, table in zip(self.orders, self.intervals):
            if any(downs[b] not in table for b in nonempty):
                noninterval += 1
                continue
            intervals = {b: table[downs[b]] for b in nonempty}
            tops = sorted(nonempty, key=lambda b: (intervals[b][1], intervals[b][0]))
            lefts = [intervals[b][0] for b in tops]
            if lefts != sorted(lefts):
                inversion += 1
                continue
            forward = isolated.copy()
            reverse = []
            for position, a in enumerate(bottoms):
                forward.append(a)
                forward.extend(n + b for b in tops if intervals[b][1] == position)
            for position in reversed(range(n)):
                reverse.append(bottoms[position])
                reverse.extend(n + b for b in reversed(tops)
                               if intervals[b][0] == position)
            reverse.extend(reversed(isolated))
            if not verify(n, mask, [forward, reverse]):
                raise ValueError(f"Invalid realizer for n={n} mask={mask}")
            return False, {"realizer": [forward, reverse]}
        return True, {"noninterval": noninterval, "endpoint_inversion": inversion}


def relabel(n, mask):
    return sum(bit(n, n - 1 - a, (b + 1) % n)
               for a, b in product(range(n), repeat=2) if mask & bit(n, a, b))


def three_realizer(n, mask):
    """Try a bounded exact cover of oriented incomparable pairs by extensions."""
    edges = set(relations(n, mask))
    orientations = [(a, b) for a, b in permutations(range(2 * n), 2)
                    if (a, b) not in edges and (b, a) not in edges]
    full = (1 << len(orientations)) - 1
    candidates = [[] for _ in orientations]
    for order in permutations(range(2 * n)):
        rank = [0] * (2 * n)
        for i, a in enumerate(order):
            rank[a] = i
        if any(rank[a] > rank[b] for a, b in edges):
            continue
        indices = [i for i, (a, b) in enumerate(orientations) if rank[a] < rank[b]]
        covered = sum(1 << i for i in indices)
        for i in indices:
            candidates[i].append((covered, order))

    calls = 0
    failed = set()

    def cover(remaining, slots):
        nonlocal calls
        if calls >= 10_000:
            return None
        calls += 1
        if remaining == 0:
            return []
        if slots == 0 or (remaining, slots) in failed:
            return None
        pivot = min((i for i in range(len(orientations)) if remaining & (1 << i)),
                    key=lambda i: len(candidates[i]))
        for covered, order in candidates[pivot]:
            tail = cover(remaining & ~covered, slots - 1)
            if tail is not None:
                return [order, *tail]
            if calls >= 10_000:
                return None
        failed.add((remaining, slots))
        return None

    answer = cover(full, 3)
    if answer is not None and (len(answer) != 3 or not verify(n, mask, answer)):
        raise ValueError(f"Invalid dimension-three certificate for n={n} mask={mask}")
    return {"realizer": answer, "cover_calls": calls,
            "status": ("certified" if answer is not None else
                       "call_limit" if calls == 10_000 else "infeasible")}


def average_precision(histogram):
    positives = sum(counts[True] for counts in histogram.values())
    if not positives:
        return None
    seen = true = 0
    result = Fraction(0)
    for score in sorted(histogram, reverse=True):
        counts = histogram[score]
        seen += sum(counts.values())
        true += counts[True]
        result += Fraction(counts[True] * true, positives * seen)
    return result


def report_metrics(histograms):
    signature, crown = map(average_precision, histograms)
    return {
        "signature_ap": float(signature) if signature is not None else None,
        "crown_ap": float(crown) if crown is not None else None,
        "improvement": float(signature - crown) if signature is not None else None,
    }


def timeout(_signal, _frame):
    raise TimeoutError("25-minute wall-clock limit")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, help="Per-case certificates (gzip JSONL)")
    args = parser.parse_args()
    bound = 4 * 1024**3
    start = time.monotonic()
    result = {
        "source_revision": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True).strip(),
        "versions": {"python": platform.python_version(), "packages": [],
                     "stdlib_generator": "random.Random.getrandbits"},
        "settings": {"wall_seconds": 1500, "address_space_bytes": bound,
                     "required_ap_gain": float(LIMIT), "exhaustive": "masks 0..65535",
                     "sampled": "one 25-bit mask per seed 0..127",
                     "cycle_lengths": [2, 3], "crown_sizes": "3..n",
                     "collision_cover_call_limit": 10000},
        "families": {n: {"planned": count, "completed": 0, "dimension_gt_two": 0}
                     for n, count in SIZES.items()},
        "verdict": "INCONCLUSIVE",
    }
    signal.signal(signal.SIGALRM, timeout)
    signal.setitimer(signal.ITIMER_REAL, 1500)
    pooled = [{}, {}]
    try:
        try:
            resource.setrlimit(resource.RLIMIT_AS, (bound, bound))
        except (ValueError, OSError) as error:
            raise RuntimeError(f"Cannot enforce 4 GiB address-space limit: {error}") from error
        evidence = gzip.open(args.evidence, "wt") if args.evidence else nullcontext()
        with evidence as stream:
            for n, count in SIZES.items():
                family = Family(n)
                report = result["families"][n]
                by_score = [{}, {}]
                by_signature = {}
                masks = range(count) if n == 4 else [
                    random.Random(seed).getrandbits(25) for seed in range(count)
                ]
                report["duplicate_draws"] = len(masks) - len(set(masks))
                for i, mask in enumerate(masks):
                    signature, crowns = family.scores(mask)
                    positive, certificate = family.oracle(mask)
                    for histograms in (by_score, pooled):
                        for histogram, score in zip(histograms, (sum(signature), crowns)):
                            histogram.setdefault(score, Counter())[positive] += 1
                    pair = by_signature.setdefault(signature, {})
                    candidate = (mask.bit_count(), mask)
                    if positive not in pair or candidate < pair[positive]:
                        pair[positive] = candidate
                    if stream:
                        stream.write(json.dumps({
                            "n": n, "mask": mask, "seed": i if n == 5 else None,
                            "signature": signature, "crowns": crowns,
                            "dimension_gt_two": positive, **certificate,
                        }, separators=(",", ":")) + "\n")
                    report["completed"] += 1
                    report["dimension_gt_two"] += positive
                report.update(report_metrics(by_score))
                collisions = [
                    (pair[False][0] + pair[True][0], pair[False][1], pair[True][1], sig)
                    for sig, pair in by_signature.items() if len(pair) == 2
                ]
                report["mixed_signatures"] = len(collisions)
                if collisions:
                    _, small, large, signature = min(collisions)
                    witnesses = []
                    for positive, mask in enumerate((small, large)):
                        label, certificate = family.oracle(mask)
                        other = relabel(n, mask)
                        if (label != bool(positive) or family.oracle(other)[0] != label
                                or family.scores(other) != family.scores(mask)):
                            raise ValueError(f"Relabeling check failed for n={n} mask={mask}")
                        witness = {"mask": mask, "relations": relations(n, mask),
                                   "relabeled_mask": other, **certificate}
                        if positive:
                            witness["dimension_three_check"] = three_realizer(n, mask)
                        witnesses.append(witness)
                    report["collision"] = {"signature": signature,
                                           "ordered_witnesses": witnesses}
                    if witnesses[1]["dimension_three_check"]["status"] == "call_limit":
                        raise RuntimeError(f"Dimension-three cover limit for n={n} mask={large}")
        result["pooled"] = report_metrics(pooled)
        signature_ap, crown_ap = map(average_precision, pooled)
        positives = sum(row["dimension_gt_two"] for row in result["families"].values())
        if not 0 < positives < sum(SIZES.values()):
            raise ValueError("Pooled domain lacks a class")
        result["verdict"] = "REJECT" if signature_ap - crown_ap < LIMIT else "PASS"
    except (OSError, ValueError, MemoryError, RuntimeError) as error:
        result["error"] = f"{type(error).__name__}: {error}"
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
    for row in result["families"].values():
        row["skipped"] = row["planned"] - row["completed"]
    result["wall_seconds"] = round(time.monotonic() - start, 3)
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    result["peak_rss_kib"] = (peak + 1023) // 1024 if sys.platform == "darwin" else peak
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"verdict": result["verdict"], "pooled": result.get("pooled"),
                      "error": result.get("error")}))
    return int(result["verdict"] == "INCONCLUSIVE")


if __name__ == "__main__":
    raise SystemExit(main())

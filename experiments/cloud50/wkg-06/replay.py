#!/usr/bin/env python3
"""Verify the saved cases and recompute pooled AP without cover-search retries."""

from collections import Counter
import gzip
from itertools import combinations, permutations
import json
from math import factorial
from pathlib import Path
import random
import sys

from search import SIZES, Family, report_metrics, verify


class ExtensionPairs:
    """All two-extension realizers, up to independent renaming of the sides."""

    def __init__(self, n):
        # Name each side in its first-extension order. In the second
        # extension both sides must be reversed. Only their interleavings vary.
        # Pack each top's bottom predecessors into one column of n bits.
        self.n = n
        full_column = (1 << n) - 1
        full_matrix = (1 << (n * n)) - 1
        forward, reverse = [], []
        for places in combinations(range(2 * n), n):
            bottom = {place: a for a, place in enumerate(places)}
            top = [p for p in range(2 * n) if p not in bottom]
            pairs = [(a, b) for p, a in bottom.items()
                     for b, q in enumerate(top) if p < q]
            forward.append(sum(1 << (b * n + a) for a, b in pairs))
            reverse.append(sum(1 << ((n - 1 - b) * n + n - 1 - a)
                               for a, b in pairs))

        # A missing bit in the union means both orders put a top below a
        # bottom, which is outside this family. Intersection gives the edges.
        self.column_multisets = {
            tuple(sorted(((f & r) >> (b * n)) & full_column for b in range(n)))
            for f in forward for r in reverse if (f | r) == full_matrix
        }
        self.renamings = [
            [sum(1 << perm[a] for a in range(n) if col & (1 << a))
             for col in range(1 << n)]
            for perm in permutations(range(n))
        ]

    def realizes(self, mask):
        n = self.n
        columns = [sum(1 << a for a in range(n) if mask & (1 << (a * n + b)))
                   for b in range(n)]
        # Sorting accounts for every top renaming, including repeated columns.
        return any(tuple(sorted(rename[c] for c in columns)) in self.column_multisets
                   for rename in self.renamings)


def replay(evidence):
    histograms = [{}, {}]
    counts = Counter()
    positives = Counter()
    families = {n: Family(n) for n in SIZES}
    extension_pairs = {n: ExtensionPairs(n) for n in SIZES}
    with gzip.open(evidence, "rt") as stream:
        for n, i in ((n, i) for n, count in SIZES.items() for i in range(count)):
            row = json.loads(next(stream))
            seed = None if n == 4 else i
            mask = i if seed is None else random.Random(seed).getrandbits(25)
            if (row["n"], row["seed"], row["mask"]) != (n, seed, mask):
                raise ValueError(f"Unexpected case at n={n}, index={i}")
            signature, crowns = families[n].scores(mask)
            if (signature, crowns) != (tuple(row["signature"]), row["crowns"]):
                raise ValueError(f"Wrong scores at n={n}, mask={mask}")
            positive = row["dimension_gt_two"]
            if extension_pairs[n].realizes(mask) != (not positive):
                raise ValueError(f"Extension-pair enumeration disagrees at n={n}, mask={mask}")
            if positive:
                actual, reason = families[n].oracle(mask)
                if (not actual or sum(reason.values()) != factorial(n)
                        or any(row[key] != value for key, value in reason.items())):
                    raise ValueError(f"Wrong infeasibility at n={n}, mask={mask}")
            elif len(row["realizer"]) != 2 or not verify(n, mask, row["realizer"]):
                raise ValueError(f"Invalid realizer at n={n}, mask={mask}")
            for histogram, score in zip(histograms, (sum(signature), crowns)):
                histogram.setdefault(score, Counter())[positive] += 1
            counts[n] += 1
            positives[n] += positive
        if next(stream, None) is not None:
            raise ValueError("Extra evidence after planned domain")
    return {"verified_cases": counts, "dimension_gt_two": positives,
            "pooled": report_metrics(histograms)}


if __name__ == "__main__":
    print(json.dumps(replay(Path(sys.argv[1])), indent=2))

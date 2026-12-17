"""Check the two order-ten gaps by counting singleton and pair supports.

Standard library only. Neither the search code nor an optimizer is needed.
"""
from collections import Counter
from functools import reduce
from itertools import combinations
import json
from operator import xor
from pathlib import Path

RESULT = Path(__file__).resolve().parents[3] / "results/mathgraph-iixy.json"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def certificate(w):
    edges = [tuple(e) for e in w["edges"]]
    cycle = w["cycle"]
    require(w["n"] == 10 and edges == sorted(set(edges))
            and all(0 <= a < b < 10 for a, b in edges), "edge list")
    require(3 <= len(cycle) == len(set(cycle)), "simple cycle")
    bit = {e: 1 << i for i, e in enumerate(edges)}
    c = sum(bit[tuple(sorted((v, cycle[j-1])))] for j, v in enumerate(cycle))
    for four in combinations(range(10), 4):
        require(not all(e in bit for e in combinations(four, 2)), "K4")
    cols = [sum(bit[e] for e in combinations(t, 2)) for t in combinations(range(10), 3)
            if all(e in bit for e in combinations(t, 2))]

    # Each dependent column introduces one independent relation with a
    # fresh final coordinate. Expanding by these gives all possible fills.
    f = w["fill"]
    require(0 < f < 1 << len(cols) and
            reduce(xor, (x for i, x in enumerate(cols) if f >> i & 1), 0) == c, "fill")
    fills = [f]
    pivots = {}
    for i, x in enumerate(cols):
        y = 1 << i
        while x and x.bit_length() in pivots:
            a, b = pivots[x.bit_length()]
            x, y = x ^ a, y ^ b
        if x:
            pivots[x.bit_length()] = x, y
        else:
            fills += [s ^ y for s in fills]
    sizes = Counter(s.bit_count() for s in fills)
    require(min(sizes) == w["opt"], "OPT")

    used = 0
    for p in w["phis"]:
        require(0 <= p < 1 << len(edges) and (p & c).bit_count() % 2, "even cochain")
        support = sum(1 << i for i, x in enumerate(cols) if (p & x).bit_count() % 2)
        require(support and not support & used, "invalid packing")
        used |= support

    # Every support must meet each fill oddly. A singleton must have all
    # ones in its membership vector, and a pair must have complementary vectors.
    mult = Counter(sum(1 << j for j, s in enumerate(fills) if s >> i & 1)
                   for i in range(len(cols)))
    ones = (1 << len(fills)) - 1
    singles = mult[ones]
    pairs = sum(min(n, mult[ones ^ u]) for u, n in mult.items() if u < (ones ^ u))
    bound = (len(cols) + 2 * singles + pairs) // 3
    # If the parity differs, the unused triangles form another support.
    bound -= (bound - len(cycle)) % 2
    require(len(w["phis"]) == bound == w["pack"] < min(sizes), "PACK or gap")
    return dict(triangles=len(cols), rank=len(pivots), fill_sizes=dict(sorted(sizes.items())),
                singles=singles, pairs=pairs, opt=min(sizes), pack=bound)


if __name__ == "__main__":
    parts = json.loads(RESULT.read_text())["shards"]
    for s in (6, 7):
        gap = parts[s]["gap"]
        require(gap["original"] == gap["minimal"], "unexpected reduction")
        print(s, certificate(gap["minimal"]))

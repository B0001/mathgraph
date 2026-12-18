"""Resolve exactly the three J(9) interruptions in mathgraph-iixy."""
from collections import Counter
from functools import lru_cache, reduce
from itertools import combinations
import json
from operator import xor
import platform
import resource
import subprocess
import sys
import time

from replay import HERE, oracle, require
from ten import digest

CASES = (
    (1, "ICxvEzm~_", (0, 6, 1, 8, 4, 2, 5, 7)),
    (2, "IQyvexmfg", (0, 2, 8, 5, 7, 4, 1, 6)),
    (4, "ICrbenm~_", (0, 3, 7, 1, 6, 2, 5, 8, 4, 9)),
)
PROTOCOL = HERE.parents[2] / "sandbox-handoffs/mathgraph-ah62-prereg.md"
SECONDS, BYTES = 300, 1 << 30


def all_fills(cols, target):
    """Reduce columns with their preimages, then reduce C in the same basis."""
    pivots, null = {}, [0]
    for i, x in enumerate(cols):
        y = 1 << i
        while x and x.bit_length() in pivots:
            a, b = pivots[x.bit_length()]
            x, y = x ^ a, y ^ b
        if x:
            pivots[x.bit_length()] = x, y
        else:
            null += [z ^ y for z in null]
    f = 0
    while target:
        if target.bit_length() not in pivots:
            return []
        a, b = pivots[target.bit_length()]
        target, f = target ^ a, f ^ b
    return [f ^ z for z in null]


def packing(fills, triangles, length):
    """Search triangle subsets directly, without identifying equal labels."""
    labels = [sum(1 << j for j, f in enumerate(fills) if f >> i & 1)
              for i in range(triangles)]
    ones = (1 << len(fills)) - 1
    mult = Counter(labels)
    singles = mult[ones]
    pairs = sum(min(n, mult[u ^ ones]) for u, n in mult.items() if u < (u ^ ones))
    bound = (triangles + 2 * singles + pairs) // 3
    bound -= (bound - length) % 2
    upper = min(bound, min(map(int.bit_count, fills)))
    # An inclusion-minimal support has independent membership vectors.
    # These are affine functions on a space of dimension log2(#fills).
    max_size = len(fills).bit_length()

    @lru_cache(maxsize=50000)
    def find(free, k, smallest):
        if k == 0:
            return ()
        if any((f & free).bit_count() < k for f in fills):
            return None
        # Some support in a k-packing has size at most floor(free/k).
        # Order equal sizes by mask to avoid permuting the same supports.
        indices = [i for i in range(triangles) if free >> i & 1]
        for size in range(smallest.bit_count(), min(max_size, len(indices) // k) + 1):
            for subset in combinations(indices, size):
                if reduce(xor, (labels[i] for i in subset)) != ones:
                    continue
                mask = sum(1 << i for i in subset)
                if size == smallest.bit_count() and mask < smallest:
                    continue
                tail = find(free ^ mask, k - 1, mask)
                if tail is not None:
                    return (mask, *tail)
        return None

    for k in range(upper, -1, -2):
        supports = find((1 << triangles) - 1, k, 1)
        if supports is not None:
            return dict(singles=singles, pairs=pairs, counting_bound=bound,
                        excluded=list(range(upper, k, -2)), supports=supports)
    raise ValueError("no packing with required parity")


def cochain(cols, target, support, m):
    rhs = [(support >> i) & 1 for i in range(len(cols))]
    p, _ = oracle.solve([*cols, target], [*rhs, 1], m)
    require(p is not None and (p & target).bit_count() % 2, "even cochain")
    actual = sum(1 << i for i, x in enumerate(cols) if (p & x).bit_count() % 2)
    require(actual == support, "wrong support")
    return p


def resolve(g6, cycle):
    n, edges = oracle.decode(g6)
    require(n == 10 and len(g6) == 9 and all(63 <= ord(c) <= 126 for c in g6)
            and (ord(g6[-1]) - 63) % 8 == 0, "graph6")
    bit = {e: 1 << i for i, e in enumerate(edges)}
    require(3 <= len(cycle) == len(set(cycle)), "simple cycle")
    target = sum(bit[tuple(sorted((cycle[i-1], v)))] for i, v in enumerate(cycle))
    require(not any(all(e in bit for e in combinations(q, 2))
                    for q in combinations(range(n), 4)), "K4")
    cols = [sum(bit[e] for e in combinations(t, 2)) for t in combinations(range(n), 3)
            if all(e in bit for e in combinations(t, 2))]
    opt, pack = oracle.verify(edges, cycle)
    row = dict(n=n, edges=edges, triangles=len(cols), opt=opt, pack=pack)
    fills = all_fills(cols, target)
    if not fills:
        require((opt, pack) == (None, None), "unfillable disagreement")
        return dict(row, verdict="FALSIFIED", obstruction=cochain(cols, target, 0, len(edges)))
    for f in fills:
        require(reduce(xor, (x for i, x in enumerate(cols) if f >> i & 1), 0) == target,
                "wrong boundary")
    fill = min(fills, key=int.bit_count)
    check = packing(fills, len(cols), len(cycle))
    used, phis = 0, []
    for y in check["supports"]:
        require(y and not y & used, "empty or overlapping support")
        used |= y
        phis.append(cochain(cols, target, y, len(edges)))
    require(fill.bit_count() == opt and len(phis) == pack <= opt, "region disagreement")
    return dict(row, **check, fill=fill, fill_sizes=Counter(map(int.bit_count, fills)),
                phis=phis, verdict="PASS" if pack < opt else "FALSIFIED")


def run_case(shard, graph, cycle):
    row = dict(shard=shard, g6=graph, cycle=cycle)
    start = time.monotonic()
    try:
        raw = subprocess.check_output([sys.executable, __file__, str(shard)], timeout=SECONDS)
        row.update(json.loads(raw))
        require(row["peak_bytes"] <= BYTES, "RSS limit")
        require(time.monotonic() - start <= SECONDS, "wall limit")
    except (subprocess.SubprocessError, ValueError) as exc:
        row.update(verdict="INCONCLUSIVE", error=str(exc))
    return dict(row, seconds=round(time.monotonic() - start, 6))


def main():
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=HERE, text=True).strip()
    rows = [run_case(*case) for case in CASES]
    verdicts = {r["verdict"] for r in rows}
    verdict = next(v for v in ("FALSIFIED", "INCONCLUSIVE", "PASS") if v in verdicts)
    return dict(revision=revision, protocol_sha256=digest(PROTOCOL), python=platform.python_version(),
                command="uv run python experiments/cloud50/wkg-27-ten/timeouts.py",
                limits=dict(seconds=SECONDS, bytes=BYTES), cases=rows, verdict=verdict)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        print(json.dumps(main(), indent=2))
    else:
        # Separate processes give independent wall and peak RSS measurements.
        _, graph, cycle = next(c for c in CASES if c[0] == int(sys.argv[1]))
        result = resolve(graph, cycle)
        rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        result["peak_bytes"] = rss if sys.platform == "darwin" else rss * 1024
        print(json.dumps(result))

"""Independent replay of ten-vertex certificates using the order-nine oracle."""
from collections import Counter
from functools import cache
import gzip
import importlib.util
from itertools import combinations
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
PRIOR = HERE.parent / "wkg-27-min"


@cache
def load(name):
    spec = importlib.util.spec_from_file_location(name, PRIOR / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


oracle = load("test_min")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def graph_data(g):
    n, edges = oracle.decode(g)
    require(n == 10, "wrong order")
    bit = {e: 1 << i for i, e in enumerate(edges)}
    bit.update({(b, a): x for (a, b), x in list(bit.items())})
    cols = [bit[a, b] | bit[a, c] | bit[b, c] for a, b, c in combinations(range(n), 3)
            if (a, b) in bit and (a, c) in bit and (b, c) in bit]
    rows = [sum(1 << i for i, x in enumerate(cols) if x >> j & 1) for j in range(len(edges))]
    _, kernel = oracle.solve(rows, [0] * len(rows), len(cols))
    # Basis of edge cochains vanishing on every triangle. These detect
    # unfillable cycles without solving a fresh system for each one.
    _, obstructions = oracle.solve(cols, [0] * len(cols), len(edges))
    return edges, bit, cols, kernel, obstructions


def check(fill, supports, target, length, cols, kernel, obstructions):
    if not fill:
        require(not supports and any((x & target).bit_count() % 2 for x in obstructions),
                "false unfillable")
        return "unfillable"
    require(0 < fill < 1 << len(cols), "invalid fill")
    boundary, rest = 0, fill
    while rest:
        boundary ^= cols[(rest & -rest).bit_length() - 1]
        rest &= rest - 1
    require(boundary == target, "wrong boundary")
    cost = fill.bit_count()
    require(cost >= length - 2, "below fan bound")
    if cost == length - 2:
        require(not supports, "extra supports")
        return "fan"
    require(len(supports) == cost, "missing support")
    used = 0
    for y in supports:
        require(0 < y < 1 << len(cols) and not y & used, "invalid or overlapping support")
        require((y & fill).bit_count() == 1 and all((z & y).bit_count() % 2 == 0 for z in kernel),
                "not an odd coboundary")
        used |= y
    return "packed"


def fallback(edges, cycle, fill, statuses):
    run = load("run")
    geom = run.Geometry(edges)
    row = geom.score(cycle, statuses, 10)
    geom.check(cycle, row)
    require(row["opt"] == fill.bit_count(), "OPT mismatch")
    if run.msz.gap(row):
        original = dict(row, n=10, edges=edges, cycle=cycle)
        run.confirm(edges, cycle, row)
        minimal, trace = run.minimize(original, statuses, 10)
        return dict(original=original, minimal=minimal, trace=trace)
    return [sum(((p & col).bit_count() & 1) << t for t, col in enumerate(geom.columns))
            for p in row["phis"]]


def replay(graphs, log, extra, baseline=None):
    counts, statuses = Counter(), Counter()
    old = {}
    if baseline:
        with gzip.open(baseline, "rt") as stream:
            for r in map(json.loads, stream):
                if "cycle" in r:
                    old[r["graph"], tuple(r["cycle"])] = r["opt"]
                else:
                    require(r["g6"] == graphs[r["graph"]], "pilot order")
    with log.open() as stream, extra.open("x") as out:
        for i, g in enumerate(graphs):
            edges, bit, cols, kernel, obstruction = graph_data(g)
            require(len(kernel) > 2 and stream.readline().strip() == f"{g} {len(kernel)}",
                    f"header {i} {g}")
            counts["scored_graphs"] += 1
            for cycle in oracle.cycles(10, edges):
                target = sum(bit[v, cycle[j-1]] for j, v in enumerate(cycle))
                line = stream.readline()
                if line.endswith(" ?\n"):
                    fill = int(line[:-3])
                    supports = fallback(edges, cycle, fill, statuses)
                    print(json.dumps([g, cycle, supports]), file=out, flush=True)
                    if isinstance(supports, dict):
                        return dict(gap=supports, graph=i, g6=g, counts=counts, statuses=statuses)
                    counts["fallback"] += 1
                else:
                    fill, *supports = map(int, line.split())
                try:
                    route = check(fill, supports, target, len(cycle), cols, kernel, obstruction)
                except ValueError as exc:
                    raise ValueError((i, g, cycle, line)) from exc
                if baseline:
                    expected = old.pop((i, cycle), None)
                    if expected is None and oracle.polygon(bit, cycle):
                        expected = len(cycle) - 2
                    require((fill.bit_count() or None) == expected, "pilot disagreement")
                counts[route] += 1
                counts["cycles"] += 1
        require(not stream.read(1) and not old, "extra cases")
    require(not any(statuses[k] for k in ("fill_1", "joint_1", "region_1")), "timeout")
    return dict(counts=counts, statuses=statuses)

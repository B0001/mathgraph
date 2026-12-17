"""Integral first homology of locally in-semicomplete digraphs (mathgraph-j2c5)."""

import argparse
import itertools
import json
import platform
import signal
import sys
import time
from pathlib import Path

import lis
import run

PREREG = lis.ROOT / "sandbox-handoffs/mathgraph-j2c5-prereg.md"
PROTOCOL = "7a372e56b187884dda747a0d124ee01996c34dae3f7ff64d366a3d6a12a1fee5"
RESULT = lis.ROOT / "results/mathgraph-j2c5.json"
PRIMES = (2, 3, 5, 7, 1_000_000_007)
SECONDS, RSS = 1800, 1 << 30


def induced_cycles(vertices, out, inn):
    """Enumerate by vertex set. In- and out-degree one alone allow disjoint cycles."""
    for size in range(3, len(vertices) + 1):
        for subset in itertools.combinations(sorted(vertices), size):
            s = set(subset)
            if not all(len(out[v] & s) == len(inn[v] & s) == 1 for v in s):
                continue
            order = [subset[0]]
            while (w := next(iter(out[order[-1]] & s))) != order[0]:
                order.append(w)
            if len(order) == size:
                yield order


def insert(order, f, x, out, inn):
    """Extend the normalized integer labels in place. Return the new order or None."""
    for i, b in enumerate(order):
        a = order[i - 1]
        if a in inn[x] and b in out[x]:
            break
    else:
        return None

    # Move the unit edge to a->b by adding the coboundary of the suffix indicator.
    suffix = set(order[i:])
    for u, v in f:
        f[u, v] += (v in suffix) - (u in suffix)
    path = order[i:] + order[:i]
    incoming = inn[x] & set(order)
    neighbours = incoming | (out[x] & set(order))
    for j, v in enumerate(path):
        if v in incoming:
            value = -1 if v == a else -1 - f[v, a]
        elif v in neighbours:
            value = f[x, path[j - 1]] if j else 0
        else:
            continue
        f[x, v], f[v, x] = value, -value
    if f[x, b] != 0:
        return None
    for u, v in itertools.combinations(neighbours, 2):
        # A triangle is transitive exactly when some vertex has two outgoing arcs.
        if (u, v) not in f or not ((u in out[x] and v in out[x]) or
                                   (x in out[u] and v in out[u]) or
                                   (x in out[v] and u in out[v])):
            continue
        if f[x, u] + f[u, v] != f[x, v]:
            return None
    return [x, *path]


def certificate(component, out, inn):
    """Return a unit-period cocycle on a strong component, or None for rank zero."""
    for order in induced_cycles(component, out, inn):
        f = {}
        for i, v in enumerate(order):
            u = order[i - 1]
            f[u, v], f[v, u] = int(i == 0), -int(i == 0)
        while len(order) < len(component):
            x = min(v for v in component - set(order) if out[v].intersection(order))
            order = insert(order, f, x, out, inn)
            if order is None:
                break
        else:
            return f
    return None


def ranks(n, arcs):
    """Return (rank on the union of initial SCCs, rank on G). Assumes LiS."""
    out, inn = lis.adjacency(n, arcs)
    initial = total = 0
    for component in lis.initial_components(n, arcs):
        f = certificate(component, out, inn)
        if f is None:
            continue
        initial += 1
        killed = any(f[u, v] + f[v, w] != f[u, w]
                     for x in set(range(n)) - component
                     for u, v, w in itertools.combinations(inn[x] & component, 3))
        total += not killed
    return initial, total


def compare(n, arcs, row):
    row["lis"] += 1
    d, g = ranks(n, arcs)
    component, = lis.initial_components(n, arcs)
    row["strong"] += len(component) == n
    row["ones"] += g
    row["reduction_strict"] += d > g
    full = run.betti(n, arcs, PRIMES, kmax=1)
    sub = full if len(component) == n else run.betti(*lis.induced(n, arcs, component), PRIMES, kmax=1)
    if any((sub[p][1], full[p][1]) != (d, g) for p in PRIMES):
        return {"n": n, "arcs": arcs, "initial": sorted(component), "formula_D_G": [d, g],
                "oracle_D_G": {p: [sub[p][1], full[p][1]] for p in PRIMES}}


def census(result, reference):
    for stage, n in [("L", i) for i in range(2, 7)] + [("O", 7)]:
        key = f"{stage}{n}"
        row = dict.fromkeys(("count", "lis", "strong", "ones", "reduction_strict"), 0)
        result["domains"][key] = row
        for arcs in lis.stream(n, ["-c"], ["-o"] if stage == "O" else [], 0, 1):
            row["count"] += 1
            if row["count"] % 1024 == 0 and run.peak_rss() > RSS:
                raise MemoryError("RSS limit")
            if lis.is_lis(n, arcs):
                witness = compare(n, arcs, row)
                if witness:
                    result["witness"] = witness
                    return "FALSIFIED"
        print(key, row, flush=True)
        if any(reference[key][field] != count for field, count in row.items()):
            raise RuntimeError(f"{key} count gate")
        if run.peak_rss() > RSS:
            raise MemoryError("RSS limit")
    return "PASS"


def timeout(*_):
    raise TimeoutError("wall limit")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=RESULT)
    args = parser.parse_args()
    run.require(not args.output.exists(), f"refusing to overwrite {args.output}")
    run.require(run.sha(PREREG) == PROTOCOL, "protocol has changed")
    run.require(run.GENG and run.DIRECTG, "need nauty geng and directg")
    start = time.monotonic()
    result = {
        "bead": "mathgraph-j2c5", "domains": {}, "primes": PRIMES,
        "scope": "Exhaustive connected LiS, L2..6 with digons, O7 oriented. Compare G and initial SCC.",
        "limits": {"wall_seconds": SECONDS, "scorer_rss_bytes": RSS},
        "provenance": {
            "checkout": run.git_sha(), "protocol_sha256": PROTOCOL,
            "sha256": {Path(p).name: run.sha(p) for p in
                       (__file__, lis.__file__, run.__file__, lis.RESULT, run.GENG, run.DIRECTG)},
            "nauty": str(Path(run.GENG).resolve().parents[1]),
            "stream": "geng -q -c n | directg -q -T [-o for O] -s0/1",
            "python": sys.version, "platform": platform.platform(),
            "command": "uv run python experiments/cloud50/glmy-turan/lis_integral.py",
        },
    }
    signal.signal(signal.SIGALRM, timeout)
    signal.alarm(SECONDS)
    try:
        result["verdict"] = census(result, json.loads(lis.RESULT.read_text())["per_domain"])
    except (RuntimeError, OSError, MemoryError) as error:
        result.update(verdict="INCONCLUSIVE", reason=str(error))
    finally:
        signal.alarm(0)
    result.update(seconds=round(time.monotonic() - start, 2), peak_rss_bytes=run.peak_rss())
    with args.output.open("x") as file:
        json.dump(result, file, indent=2)
        file.write("\n")
    print(result["verdict"])
    return int(result["verdict"] != "PASS")


if __name__ == "__main__":
    sys.exit(main())

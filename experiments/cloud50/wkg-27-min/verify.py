"""Exact unit-weight OPT and PACK by region labels, standard library only (mathgraph-ab9z).

Let Z = ker d2 have basis z_1..z_d and let F0 be one fill of C. Label each
triangle t by u(t) = (z_1(t), ..., z_d(t), F0(t)) in F_2^(d+1). By Lemma 0 of
sandbox-handoffs/mathgraph-lpo5.md a triangle set y is a support exactly when
its labels sum to e = (0, ..., 0, 1). A minimal support therefore uses
linearly independent labels, one triangle from each. PACK is the largest
number of such label sets packable into the label multiplicities; OPT is the
least fill in the 2^d coset F0 + Z.
"""
import argparse
from functools import lru_cache, reduce
from itertools import combinations
from operator import xor
import json
from pathlib import Path


def solve(rows, rhs, nvars):
    """rows . x = rhs over GF(2); rows are bitmasks over nvars. (x, null basis) or (None, None)."""
    pivots = []
    for r, b in zip(rows, rhs):
        for col, pr, pb in pivots:
            if r >> col & 1:
                r, b = r ^ pr, b ^ pb
        if r:
            pivots.append((r.bit_length() - 1, r, b))
        elif b:
            return None, None
    # back substitution from the lowest pivot column upward
    pivots.sort()
    reduced = []
    for col, r, b in pivots:
        for col2, r2, b2 in reduced:
            if r >> col2 & 1:
                r, b = r ^ r2, b ^ b2
        reduced.append((col, r, b))
    x = sum(1 << col for col, _, b in reduced if b)
    fixed = {col for col, _, _ in reduced}
    null = []
    for f in range(nvars):
        if f not in fixed:
            null.append((1 << f) | sum(1 << col for col, r, _ in reduced if r >> f & 1))
    return x, null


def complex_of(edges, cycle):
    edges = sorted({tuple(sorted(e)) for e in edges})
    bit = {e: 1 << i for i, e in enumerate(edges)}
    vertices = sorted({v for e in edges for v in e})
    triangles = [bit[(a, b)] | bit[(a, c)] | bit[(b, c)] for a, b, c in combinations(vertices, 3)
                 if (a, b) in bit and (a, c) in bit and (b, c) in bit]
    target = sum(bit[tuple(sorted((v, cycle[i - 1])))] for i, v in enumerate(cycle))
    return edges, triangles, target


def independent(labels):
    span = {0}
    for u in labels:
        if u in span:
            return False
        span |= {s ^ u for s in span}
    return True


def verify(edges, cycle):
    """(OPT, PACK), or (None, None) when C bounds no triangle chain."""
    assert len(cycle) >= 3 and len(set(cycle)) == len(cycle)
    edges, triangles, target = complex_of(edges, cycle)
    rows = [sum(1 << t for t, mask in enumerate(triangles) if mask >> e & 1) for e in range(len(edges))]
    f0, kernel = solve(rows, [target >> e & 1 for e in range(len(edges))], len(triangles))
    if f0 is None:
        return None, None
    d = len(kernel)
    for z in kernel:  # each basis vector is a 2-cycle
        boundary = 0
        for t in range(len(triangles)):
            if z >> t & 1:
                boundary ^= triangles[t]
        assert boundary == 0
    opt = min(bin(reduce(xor, (z for i, z in enumerate(kernel) if a >> i & 1), f0)).count('1')
              for a in range(1 << d))
    count = {}
    for t in range(len(triangles)):
        u = sum((z >> t & 1) << i for i, z in enumerate(kernel)) | (f0 >> t & 1) << d
        if u:
            count[u] = count.get(u, 0) + 1
    labels = sorted(count)
    e = 1 << d
    supports = []
    for size in range(1, d + 2):
        for rest in combinations(labels, size - 1):
            last = e
            for u in rest:
                last ^= u
            if last in count and (not rest or last > rest[-1]) and independent((*rest, last)):
                supports.append((*rest, last))
    position = {u: i for i, u in enumerate(labels)}
    by_first = [[] for _ in labels]
    for s in supports:
        by_first[min(position[u] for u in s)].append([position[u] for u in s])

    @lru_cache(maxsize=None)
    def best(state):
        # The first label with spare triangles is either never used again or
        # used by a support whose least label it is.
        i = next((i for i, c in enumerate(state) if c), None)
        if i is None:
            return 0
        rest = list(state)
        rest[i] = 0
        value = best(tuple(rest))
        for s in by_first[i]:
            if all(state[j] for j in s):
                rest = list(state)
                for j in s:
                    rest[j] -= 1
                value = max(value, 1 + best(tuple(rest)))
                if value == opt:  # weak duality: no packing exceeds OPT
                    break
        return value

    return opt, best(tuple(count[u] for u in labels))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('witness', type=Path)
    record = json.loads(parser.parse_args().witness.read_text())
    opt, pack = verify(record['edges'], record['cycle'])
    if (opt, pack) != (record['opt'], record['pack']) or not pack < opt:
        raise SystemExit('Witness check failed')
    print(f'Verified OPT={opt}, PACK={pack}')

"""Exact certificate that unit-weight fill packing fails on the Fano book (mathgraph-wktq).

Standard library only. Every book is rebuilt from its definition and checked from
its edge list; result.json is written next to this file. See README.md.
"""
import hashlib
import importlib.util
import json
import subprocess
from functools import reduce
from itertools import combinations
from operator import or_, xor
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location(
    'wkg27_weighted_verify', HERE.parent / 'wkg-27-weighted' / 'verify.py')
_weighted = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_weighted)
bits, geometry, support = _weighted.bits, _weighted.geometry, _weighted.support

# (points s of F_2^r, r). The K5 points are e_u + e_v with coordinate 4 dropped, in edge order.
INSTANCES = {
    'fano': (tuple(range(1, 8)), 3),
    'pg(3,2)': (tuple(range(1, 16)), 4),
    'k5-signature': (tuple((1 << u | 1 << v) & 15 for u, v in combinations(range(5), 2)), 4),
}
EXPECTED = {'fano': (18, 14), 'pg(3,2)': (24, 16), 'k5-signature': (24, 20)}  # (OPT, PACK)


def book(points, r):
    """Hubs 0..r-1 on a cycle; middles r+2i and r+2i+1 join hub i to hub i+1 (mod r).

    H_s visits hub i, then middle r+2i+(bit i of s). Apex 3r+j cones H_{points[j]}; C = H_0.
    """
    def hexagon(s):
        return [v for i in range(r) for v in (i, r + 2 * i + (s >> i & 1))]

    edges = {(h, r + 2 * i + b) for i in range(r) for b in (0, 1) for h in (i, (i + 1) % r)}
    for j, s in enumerate(points):
        edges |= {(v, 3 * r + j) for v in hexagon(s)}
    return 3 * r + len(points), sorted(edges), hexagon(0)


def eliminate(vectors):
    """GF(2) reduction: pivots {top bit: (vector, combination)} and a kernel basis."""
    pivots, kernel = {}, []
    for j, vector in enumerate(vectors):
        combination = 1 << j
        while vector and vector.bit_length() - 1 in pivots:
            pv, pc = pivots[vector.bit_length() - 1]
            vector, combination = vector ^ pv, combination ^ pc
        if vector:
            pivots[vector.bit_length() - 1] = (vector, combination)
        else:
            kernel.append(combination)
    return pivots, kernel


def solve(pivots, target):
    """A combination of the eliminated vectors that sums to target, or None."""
    combination = 0
    while target:
        if target.bit_length() - 1 not in pivots:
            return None
        pv, pc = pivots[target.bit_length() - 1]
        target, combination = target ^ pv, combination ^ pc
    return combination


def odd(a, b):
    return (a & b).bit_count() % 2 == 1


def coset(fill, kernel):
    return [reduce(xor, (z for k, z in enumerate(kernel) if mask >> k & 1), fill)
            for mask in range(1 << len(kernel))]


def replay(n, edges, cycle, certificates):
    """Certificates are edge masks: each odd on C, supports nonempty and pairwise disjoint."""
    _, columns, boundary = geometry(n, edges, cycle)
    used = 0
    for phi in certificates:
        d = support(phi, columns)
        assert d and not d & used and odd(phi, boundary), 'invalid certificate collection'
        used |= d
    return len(certificates)


def generic_bounds(n, edges, cycle):
    """Uses no book structure: OPT over every fill, and PACK <= |T|//3 if no support has <= 2 triangles."""
    triangles, columns, boundary = geometry(n, edges, cycle)
    pivots, kernel = eliminate(columns)
    fill = solve(pivots, boundary)
    assert fill is not None
    fills = coset(fill, kernel)
    assert all(reduce(xor, (columns[t] for t in bits(f)), 0) == boundary for f in fills)

    def possible_support(y):  # necessary for y = delta(phi) with phi odd on C
        return odd(y, fill) and not any(odd(y, z) for z in kernel)

    small = {k: sum(possible_support(sum(1 << t for t in c))
                    for c in combinations(range(len(triangles)), k)) for k in (1, 2, 3)}
    assert small[1] == small[2] == 0
    sizes = sorted(f.bit_count() for f in fills)
    return {'triangles': len(triangles), 'dim_Z2': len(kernel), 'fill_sizes': sizes,
            'possible_supports_by_size': small, 'opt': sizes[0], 'pack_upper': len(triangles) // 3}


def max_packing(patterns, capacity, k):
    """Most patterns, repetition allowed, with every cone in at most `capacity` of them.

    Exact branch and bound. Patterns are ordered so cones close early; the bound divides
    the capacity later patterns can still reach by their smallest size.
    """
    pending, order = list(patterns), []
    while pending:  # next, every pending pattern through the open cone with the fewest
        cone = min({c for p in pending for c in bits(p)},
                   key=lambda c: sum(p >> c & 1 for p in pending))
        order += [p for p in pending if p >> cone & 1]
        pending = [p for p in pending if not p >> cone & 1]
    reach = [reduce(or_, order[i:]) for i in range(len(order))]
    smallest = [min(p.bit_count() for p in order[i:]) for i in range(len(order))]
    best = [-1, {}]

    def search(i, caps, placed, chosen):
        if i == len(order):
            if placed > best[0]:
                best[:] = [placed, dict(chosen)]
            return
        if placed + sum(caps[c] for c in bits(reach[i])) // smallest[i] <= best[0]:
            return
        cones = list(bits(order[i]))
        for x in range(min(caps[c] for c in cones), -1, -1):
            left = caps[:]
            for c in cones:
                left[c] -= x
            search(i + 1, left, placed + x, chosen + [(order[i], x)])

    search(0, [capacity] * k, 0, [])
    return best[0], tuple(best[1][p] for p in patterns)


def cone_instance(points, r):
    """Exact OPT and PACK through the cone lemma, with explicit certificates for PACK."""
    n, edges, cycle = book(points, r)
    triangles, columns, boundary = geometry(n, edges, cycle)
    assert all(sum(v >= 3 * r for v in t) == 1 for t in triangles)  # one apex per triangle
    assert all(sum(col >> e & 1 for col in columns) == 2              # two triangles per spoke
               for e, (_, v) in enumerate(edges) if v >= 3 * r)
    cones = [sum(1 << j for j, t in enumerate(triangles) if t[2] == x) for x in range(3 * r, n)]
    size, k = 2 * r, len(cones)
    assert all(c.bit_count() == size for c in cones)
    pivots, kernel = eliminate(columns)
    fill = solve(pivots, boundary)
    # Fills and 2-cycles are unions of whole cones because the coset generators are.
    assert all(m & c in (0, c) for m in kernel + [fill] for c in cones)
    as_cones = lambda m: sum(1 << i for i, c in enumerate(cones) if m & c)
    kc, fc = [as_cones(z) for z in kernel], as_cones(fill)
    opt = min(f.bit_count() for f in coset(fill, kernel))
    # A support's cone-parity pattern is valid and has >= 1 triangle in each of its cones.
    valid = [f for f in range(1, 1 << k) if odd(f, fc) and not any(odd(f, z) for z in kc)]
    minimal = [f for f in valid if not any(g != f and g & f == g for g in valid)]
    pack, counts = max_packing(minimal, size, k)
    delta = [0] * len(edges)
    for t, col in enumerate(columns):
        for e in bits(col):
            delta[e] |= 1 << t
    dpivots, _ = eliminate(delta)
    free, certificates = list(cones), []
    for f, x in zip(minimal, counts):
        for _ in range(x):
            y = 0
            for i in bits(f):
                low = free[i] & -free[i]
                free[i] ^= low
                y |= low
            phi = solve(dpivots, y)
            assert phi is not None and support(phi, columns) == y
            certificates.append(phi)
    assert replay(n, edges, cycle, certificates) == pack
    record = {'r': r, 'n': n, 'edges': len(edges), 'cycle_length': len(cycle), 'cones': k,
              'cone_size': size, 'dim_Z2': len(kernel), 'opt': opt, 'valid_patterns': len(valid),
              'min_pattern': min(f.bit_count() for f in valid), 'pack': pack}
    return record, certificates


def graph6(n, edges):
    present = set(edges)
    flags = [(i, j) in present for j in range(1, n) for i in range(j)]
    flags += [False] * (-len(flags) % 6)
    return chr(63 + n) + ''.join(chr(63 + sum(flags[k + b] << (5 - b) for b in range(6)))
                                 for k in range(0, len(flags), 6))


def main():
    table, witness = {}, None
    for name, (points, r) in INSTANCES.items():
        table[name], certificates = cone_instance(points, r)
        assert (table[name]['opt'], table[name]['pack']) == EXPECTED[name], (name, table[name])
        witness = witness or certificates
    n, edges, cycle = book(*INSTANCES['fano'])
    generic = generic_bounds(n, edges, cycle)
    assert generic['opt'] == 18 and generic['pack_upper'] == 14 == replay(n, edges, cycle, witness)
    revision = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=HERE, capture_output=True,
                              text=True).stdout.strip() or None
    result = {
        'bead': 'mathgraph-wktq', 'verdict': 'PASS', 'source_revision': revision,
        'verifier_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'command': 'uv run python experiments/cloud50/wkg-27-fano/verify.py',
        'fano_book': {'n': n, 'edges': edges, 'cycle': cycle, 'graph6': graph6(n, edges),
                      **generic, 'pack': len(witness),
                      'certificates': [[edges[e] for e in bits(phi)] for phi in witness]},
        'cone_level': table,
    }
    (HERE / 'result.json').write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
    print(json.dumps({name: [rec['n'], rec['opt'], rec['pack']] for name, rec in table.items()}))


if __name__ == '__main__':
    main()

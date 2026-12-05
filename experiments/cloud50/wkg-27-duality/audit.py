"""Audit the saved primal/dual certificates and count labeled pairs directly."""
import argparse
from collections import Counter
from functools import reduce
from itertools import combinations, permutations
import json
from operator import xor
from pathlib import Path


def labeled_counts(n):
    """Enumerate literal graph and cycle masks; use triangle spans for fillability."""
    pairs = list(combinations(range(n), 2))
    bit = {e: 1 << i for i, e in enumerate(pairs)}
    triangles = [sum(bit[e] for e in combinations(t, 2)) for t in combinations(range(n), 3)]
    cycles = []
    for length in range(3, n + 1):
        for p in permutations(range(n), length):
            if min(p) == p[0] and p[1] < p[-1]:
                mask = sum(bit[tuple(sorted((v, p[i-1])))] for i, v in enumerate(p))
                cycles.append((mask, length))
    counts = Counter()
    for graph in range(1 << len(pairs)):
        span = {0}
        for triangle in triangles:
            if graph & triangle == triangle and triangle not in span:
                span.update([x ^ triangle for x in span])
        for c, length in cycles:
            if c & graph == c:
                counts[n, length, c in span] += 1
    return counts


def check_record(row, edges, cycle):
    pairs = sorted(edges)
    vertices = sorted({v for e in pairs for v in e})
    bits = {e: 1 << i for i, e in enumerate(pairs)}
    triangles = []
    for triple in combinations(vertices, 3):
        tri = list(combinations(triple, 2))
        if all(e in bits for e in tri):
            triangles.append(sum(bits[e] for e in tri))
    c = sum(bits[tuple(sorted((v, cycle[i-1])))] for i, v in enumerate(cycle))
    assert (len(pairs), len(triangles)) == (row['edges_count'], row['triangles'])

    def coboundary(phi):
        assert 0 <= phi < 1 << len(pairs) and (phi & c).bit_count() % 2 == 1
        return sum(((phi & t).bit_count() % 2) << i for i, t in enumerate(triangles))

    if row['opt'] is None:
        assert coboundary(row['infeasibility_phi']) == 0
        return
    fill = row['fill_mask']
    assert 0 <= fill < 1 << len(triangles)
    assert fill.bit_count() == row['opt']
    assert reduce(xor, (t for i, t in enumerate(triangles) if fill >> i & 1), 0) == c
    used = 0
    for phi in row['packing_phis']:
        d = coboundary(phi)
        assert d and not used & d and (d & fill).bit_count() % 2 == 1
        used |= d
    size = len(row['packing_phis'])
    if row['domain'] == 'A' or len(edges) <= 22:
        assert row['pack'] == size == row['opt']
    else:
        assert 'pack' not in row and size == row['pack_lower_bound'] <= row['opt']


def audit(path):
    if not __debug__:
        raise SystemExit('Run with Python assertions enabled')
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    by_name = {r['name']: r for r in rows if r['domain'] == 'A'}
    direct = Counter()
    for n in range(3, 7):
        for length in range(3, n + 1):
            cycle = list(range(length))
            ring = {(i, i+1) for i in range(length-1)} | {(0, length-1)}
            extra = sorted(set(combinations(range(n), 2)) - ring)
            for mask in range(1 << len(extra)):
                row = by_name.pop(f'K{n}_C{length}_{mask}')
                edges = ring.union(e for i, e in enumerate(extra) if mask >> i & 1)
                check_record(row, edges, cycle)
                direct[n, length, row['opt'] is not None] += row['multiplicity']
    assert not by_name
    assert direct == sum((labeled_counts(n) for n in range(3, 7)), Counter())
    targeted = [row for row in rows if row['domain'] == 'B']
    assert [r['seed'] for r in targeted] == list(range(256))
    for row in targeted:
        check_record(row, [tuple(e) for e in row['edges']], row['cycle'])
    assert len(rows) == 7917 + 256
    print(f'Checked {len(rows)} records and independently counted {direct.total()} labeled pairs')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cases', type=Path)
    audit(parser.parse_args().cases)

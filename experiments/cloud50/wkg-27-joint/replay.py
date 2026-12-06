"""Standard-library replay of cases.jsonl: rebuild each complex from its edge list and
check the logged fill and the OPT disjoint odd certificates. Prints summary counts."""
from collections import Counter
from itertools import combinations
import json
import sys

stats, lb_gap = Counter(), Counter()
for line in open(sys.argv[1]):
    row = json.loads(line)
    if row.get('domain') != 'w8j':
        continue
    edges = sorted(tuple(sorted(e)) for e in row['edges'])
    bit = {e: 1 << i for i, e in enumerate(edges)}
    vertices = sorted({v for e in edges for v in e})
    triangles = [sum(bit[p] for p in combinations(t, 2)) for t in combinations(vertices, 3)
                 if all(p in bit for p in combinations(t, 2))]
    cyc = row['cycle']
    c = sum(bit[tuple(sorted((v, cyc[i - 1])))] for i, v in enumerate(cyc))
    boundary = 0
    for i, t in enumerate(triangles):
        if row['fill_mask'] >> i & 1:
            boundary ^= t
    assert boundary == c and row['fill_mask'].bit_count() == row['opt'] == row['pack']
    used = 0
    for p in row['packing_phis']:
        d = sum(((t & p).bit_count() % 2) << i for i, t in enumerate(triangles))
        assert d and not used & d and (p & c).bit_count() % 2 == 1
        used |= d
    assert len(row['packing_phis']) == row['opt']
    stats['verified'] += 1
    lb_gap[row['opt'] - row['baseline_lb']] += 1
print(f"verified {stats['verified']}; OPT - baseline LB histogram {dict(sorted(lb_gap.items()))}")

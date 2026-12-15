"""Standard-library audit of the finite mathgraph-bizi exclusion proof."""
from collections import Counter
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path

import replay_wens

ROOT = Path(__file__).resolve().parents[3]
INPUT = ROOT / 'results/mathgraph-wens.json'
OUTPUT = ROOT / 'results/mathgraph-bizi.json'
PROTOCOL = ROOT / 'sandbox-handoffs/mathgraph-bizi-prereg.md'


def oracle():
    if not __debug__:
        raise RuntimeError('verification requires assertions')
    raw = INPUT.read_bytes()
    assert sha256(raw).hexdigest() == 'e1811290c5c47c168556f6f0348f4ad088170af4a92ffd8507fb04205a234cc5'
    case = json.loads(raw)['cases'][0]
    assert replay_wens.witness(case) == dict(
        edges=550, odd_sizes={7: 253, 11: 1288, 15: 506, 23: 1}, used=504, opt=154, pack=72)
    return case['points']


def images(points, d):
    # Choose the smaller member of each coset. Read its nonpivot bits in order.
    coords = [1 << i for i in range(11)]
    coords.remove(1 << (d.bit_length() - 1))
    reps = {min(s, s ^ d) for s in points} - {0}
    return sorted(sum(1 << i for i, bit in enumerate(coords) if v & bit) for v in reps)


def minimum(points):
    """Meet in the middle. Overlap cancels and would imply a smaller odd solution."""
    previous = {0}
    for k in range(1, (len(points) + 1) // 2 + 1):
        layer = set()
        for group in combinations(points, k):
            val = 0
            for s in group:
                val ^= s
            if val in previous:
                return 2*k - 1
            layer.add(val)
        previous = layer
    return None


def exclusion(points, r, mu, hs):
    assert all(type(h) is int and 0 <= h < 2**r for h in hs)
    loads = [sum((s & h).bit_count() % 2 == 0 for h in hs) for s in points]
    assert max(loads) <= 2*r
    return len(hs) > r*mu


def audit(data):
    """Regenerate visit order and compare each first occurrence, μ and packing."""
    for name, digest in data['sha256'].items():
        assert sha256((ROOT / name).read_bytes()).hexdigest() == digest
    source = oracle()
    seen, used = set(), set()
    order = sha256()
    counts, raw, excluded = Counter(), 0, 0
    groups = data['groups']
    assert len(groups) <= 2048
    for d, group in enumerate(groups):
        assert d == group['d']
        r, parent = (10, images(source, d)) if d else (11, source)
        removals = [0] + parent if d else parent
        for s, saved in zip(removals, group['mu'], strict=True):
            raw += 1
            points = frozenset(parent) - {s}
            order.update(bytes([r, len(points)]))
            order.update(b''.join(p.to_bytes(2, 'big') for p in sorted(points)))
            key = (r, points)
            if key in seen:
                assert saved == 'alias'
                continue
            seen.add(key)
            mu = minimum(points)
            assert mu == saved and 0 < min(points) <= max(points) < 2**r
            arm = 'delete' if not d else 'project-delete' if s else 'project'
            n = 3*r + len(points)
            assert n < 56
            counts[f'{arm} n={n} mu={mu}'] += 1
            if mu is None:
                continue
            index = str(s) if str(s) in group['pack'] else '0'
            used.add((d, index))
            if exclusion(points, r, mu, group['pack'][index]):
                excluded += 1
    assert raw <= 49151 and order.hexdigest() == data['visit_sha256']
    assert used == {(g['d'], i) for g in groups for i in g['pack']}
    assert data['raw'] == raw and data['distinct'] == len(seen)
    assert data['counts'] == counts
    assert data['excluded'] == excluded
    assert data['unfillable'] == sum(m is None for g in groups for m in g['mu'])
    if len(groups) == 2048 and excluded + data['unfillable'] == len(seen):
        return 'EXHAUSTIVE NEGATIVE'
    return 'INCONCLUSIVE'


def main():
    data = json.loads(OUTPUT.read_text())
    verdict = audit(data)
    assert verdict == data['verdict']
    print(verdict, data['raw'], 'visits,', data['distinct'], 'distinct,', data['excluded'], 'excluded')
    print(data['counts'])


if __name__ == '__main__':
    main()

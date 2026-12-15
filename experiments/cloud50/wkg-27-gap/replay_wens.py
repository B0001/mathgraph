"""Independent, standard-library verification of the mathgraph-wens evidence."""
from collections import Counter
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import random

ROOT = Path(__file__).resolve().parents[3]
RESULT = ROOT / 'results/mathgraph-wens.json'


def samples():
    for r in (9, 10):
        for seed in range(64):
            order = list(range(1, 2**r))
            random.Random(seed).shuffle(order)
            cap = {1, 2, 4, 8, 15}
            for p in order:
                if all(p ^ q not in cap for q in cap):
                    cap.add(p)
            sums = {a ^ b for a, b in combinations(cap, 2)}
            assert cap.isdisjoint(sums) and len(cap | sums) == 2**r - 1
            yield 'cap', r, seed, sorted(cap)
    for r in range(9, 15):
        for m in (2*r, 3*r, 4*r):
            for i in range(8):
                seed = 10000*r + 100*m + i
                yield 'random', r, seed, sorted(random.Random(seed).sample(range(1, 2**r), m))


def exclusion(case, sample):
    arm, r, seed, points = sample
    assert (case['arm'], case['r'], case['seed'], case['points']) == sample
    assert len(set(points)) == len(points) and 0 < min(points) <= max(points) < 2**r
    pairs = {a ^ b for a, b in combinations(points, 2)}
    if pairs.intersection(points):
        mu = 3
    else:
        # Any shared element would cancel to leave a dependency of size 1 or 3.
        assert any(a ^ b ^ c in pairs for a, b, c in combinations(points, 3))
        mu = 5
    hs = case['hs']
    assert case['status'] == 'miss' and mu == case['mu'] and len(hs) > r*mu
    assert all(type(h) is int and 0 <= h < 2**r for h in hs)
    for s in points:
        assert sum((h & s).bit_count() % 2 for h in hs) >= len(hs) - 2*r


def code_check(points):
    """Enumerate all dependencies by polynomial multiplication, independently of BFS."""
    g = sum(2**i for i in (11, 9, 7, 6, 5, 1, 0))

    def remainder(p):
        while p.bit_length() >= g.bit_length():
            p ^= g << (p.bit_length() - g.bit_length())
        return p

    cols = [remainder(2**j) for j in range(23)]
    assert sorted(cols) == points and len(set(cols)) == 23 and min(cols) > 0
    words = {0}
    for j in range(12):
        words |= {w ^ (g << j) for w in words}
    assert len(words) == 4096
    odd = {w for w in words if w.bit_count() % 2}
    # Bit j flags an odd number of support triangles in cone j.
    patterns = {sum(2**j for j, s in enumerate(cols) if (h & s).bit_count() % 2 == 0)
                for h in range(2048)}
    assert patterns == odd
    sizes = Counter(w.bit_count() for w in odd)
    assert min(sizes) == 7
    # A single deletion cannot survive the registered fractional test.
    small = [w for w in odd if w.bit_count() == 7]
    for i in range(23):
        through = [w for w in small if w >> i & 1]
        assert len(through) == 77 < len(small)
        assert all(sum(w >> j & 1 for w in through) == 21 for j in range(23) if j != i)
    return sizes


def ring(s):
    return [v for i in range(11) for v in (i, 11 + 2*i + (s >> i & 1))]


def sides(vertices):
    return {tuple(sorted(e)) for e in zip(vertices, vertices[1:] + vertices[:1])}


def witness(case):
    points, w = case['points'], case['witness']
    assert (case['arm'], case['r'], case['status']) == ('cyclic', 11, 'hit')
    sizes = code_check(points)
    assert case['mu'] == case['min_zeros'] == min(sizes)
    assert w['n'] == 56 and w['cycle'] == ring(0)
    edges = sides(ring(0)) | sides(ring(2047))
    expected = set()
    for apex, p in enumerate(points, 33):
        edges.update((v, apex) for v in ring(p))
        expected.update((a, b, apex) for a, b in sides(ring(p)))
    assert list(map(tuple, w['edges'])) == sorted(edges)
    triangles = {t: sides(t) for t in combinations(range(56), 3) if sides(t) <= edges}
    assert triangles.keys() == expected and len(triangles) == w['triangles'] == 506
    assert w['dim_Z2'] == 11 and w['opt'] == 22 * min(sizes)
    assert w['lp_dual'] == ['1/7'] * 23
    assert w['pack_upper'] == len(triangles) // min(sizes)
    used = set()
    for h, cert in zip(case['hs'], w['certificates'], strict=True):
        assert type(h) is int and 0 <= h < 2048
        phi = set(map(tuple, cert))
        assert len(phi) == len(cert) and phi <= edges and len(phi & sides(ring(0))) % 2
        support = {t for t, boundary in triangles.items() if len(phi & boundary) % 2}
        assert support.isdisjoint(used)
        assert Counter(t[2] for t in support) == Counter(
            j for j, s in enumerate(points, 33) if (h & s).bit_count() % 2 == 0)
        used.update(support)
    assert len(case['hs']) == w['pack_lower_replayed'] == w['pack_upper'] == 72
    assert w['opt'] >= 2*w['pack_upper']
    return dict(edges=len(edges), odd_sizes=dict(sorted(sizes.items())), used=len(used),
                opt=w['opt'], pack=w['pack_upper'])


def main():
    if not __debug__:
        raise RuntimeError('assertions required')
    data = json.loads(RESULT.read_text())
    for path, digest in data['sha256'].items():
        assert sha256((ROOT / path).read_bytes()).hexdigest() == digest
    first, *rest = data['cases']
    print(witness(first))
    for case, sample in zip(rest, samples(), strict=True):
        exclusion(case, sample)
    assert data['counts'] == {'cyclic': {'hit': 1}, 'cap': {'miss': 128}, 'random': {'miss': 144}}
    assert data['verdict'] == {'cyclic': 'PASS', 'cap': 'INCONCLUSIVE', 'random': 'INCONCLUSIVE'}
    print(Counter((v['arm'], v['mu']) for v in rest))
    print('Timed-out incumbents (arm, r, seed, count)',
          [(v['arm'], v['r'], v['seed'], len(v['hs'])) for v in rest if v.get('milp_status') == 1])


if __name__ == '__main__':
    main()

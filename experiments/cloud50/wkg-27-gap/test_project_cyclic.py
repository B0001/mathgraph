"""Exact controls for the cyclic projection sweep."""
from collections import Counter
from functools import reduce
from itertools import combinations
import json
from math import comb
from operator import xor

import pytest

import project_cyclic as search
import replay_bizi as replay


def test_all_small_quotients():
    for d in range(1, 32):
        q = [search.project(x, d) for x in range(32)]
        assert set(q) == set(range(16))
        assert [x for x in range(32) if not q[x]] == [0, d]
        for x in range(32):
            for y in range(32):
                assert q[x] ^ q[y] == q[x ^ y]
        for x in range(32):
            assert replay.images([x], d) == ([q[x]] if q[x] else [])


def test_odd_dependencies():
    for k in range(8):
        for points in combinations(range(1, 8), k):
            exact = next((j for j in range(1, k + 1, 2)
                          if any(reduce(xor, c) == 0 for c in combinations(points, j))), None)
            assert search.wens.gap.mu(points, 3) == replay.minimum(points) == exact
    for j in (5, 7, 9):
        assert replay.minimum(search.wens.gap.frame(j)) == j


def test_strict_exclusions():
    p = list(range(1, 8))
    hs = search.balanced(p, 3, 10)
    assert replay.exclusion(p, 3, 3, hs)
    assert not replay.exclusion(p, 3, 3, hs[:9])
    for invalid in ([0]*10, hs + [8], hs + [-1], hs + [1.0]):
        with pytest.raises(AssertionError):
            replay.exclusion(p, 3, 3, invalid)


def test_direction_classes_and_saved_packings():
    data = json.loads(replay.OUTPUT.read_text())
    assert replay.audit(data) == data['verdict'] == 'EXHAUSTIVE NEGATIVE'
    source = replay.oracle()
    # The small XORs partition all syndromes. Check the size classes in the note.
    leaders = {reduce(xor, c, 0): c for k in range(4) for c in combinations(source, k)}
    assert len(leaders) == 2048
    parents, duplicates = {}, {}
    for group in data['groups']:
        d = group['d']
        if not d:
            assert group['mu'] == [7]*23
            assert set(group['pack']) == set(map(str, source))
            assert all(len(hs) == 78 for hs in group['pack'].values())
            continue
        parent = tuple(replay.images(source, d))
        if parent in parents:
            duplicates[d] = parents[parent]
            assert group['mu'] == ['alias']*(1 + len(parent))
            continue
        parents[parent] = d
        size = len(leaders[d])
        if size == 3:
            triple = replay.images(leaders[d], d)
            assert group['mu'] == [3] + [5 if p in triple else 3 for p in parent]
        else:
            assert group['mu'] == [7 if size == 1 else 5]*23
        assert set(group['pack']) == {'0'}
        assert len(group['pack']['0']) == (72 if size == 1 else 51)
    assert duplicates == {1392: 3, 1393: 1}


def test_tampered_evidence():
    data = json.loads(replay.OUTPUT.read_text())
    first = data['groups'][0]
    first['mu'][0] = 'alias'
    with pytest.raises(AssertionError):
        replay.audit(data)
    # A lost certificate leaves a feasible list at equality but no strict exclusion.
    assert not replay.exclusion(replay.oracle()[1:], 11, 7, first['pack']['1'][:-1])


def test_block_counts_in_proof():
    """Check the incidence identities of the original book, independently of the sweep."""
    points = replay.oracle()
    patterns = [frozenset(s for s in points if (h & s).bit_count() % 2 == 0)
                for h in range(2048)]
    blocks = [z for z in patterns if len(z) == 7]
    assert len(set(blocks)) == len(blocks) == 253
    assert all(reduce(xor, b) == 0 for b in blocks)
    for k, multiplicity in enumerate((77, 21, 5, 1), 1):
        counts = Counter(t for b in blocks for t in combinations(sorted(b), k))
        assert len(counts) == comb(23, k) and set(counts.values()) == {multiplicity}
    for b in blocks:
        others = [(c & b, c - b) for c in blocks if c != b]
        assert all(len(t) in (1, 3) for t, _ in others)
        for k, size, load in ((1, 16, 6), (3, 4, 1)):
            for t in combinations(b, k):
                family = [outside for inside, outside in others if inside == set(t)]
                assert len(family) == size
                assert Counter(x for w in family for x in w) == {x: load for x in set(points) - b}

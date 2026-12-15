"""Exact controls for the cyclic projection sweep."""
from functools import reduce
from itertools import combinations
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

"""Small exact controls for the decision search."""
import importlib.util
from itertools import combinations
from pathlib import Path

import numpy as np

spec = importlib.util.spec_from_file_location('wens', Path(__file__).with_name('wens.py'))
wens = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wens)


def test_all_fano_subsets():
    for k in range(1, 8):
        for p in combinations(range(1, 8), k):
            a = wens.patterns(p, 3)
            np.testing.assert_array_equal(a.T, wens.gap.zero_matrix(p, 3))
            mu = next((j for j in (3, 5, 7) if any(
                xor_zero(q) for q in combinations(p, j))), None)
            assert wens.gap.mu(p, 3) == mu
            if mu:
                assert wens.feasible(p, 3, wens.balance(a, 3, 3*mu + 1))


def xor_zero(points):
    acc = 0
    for p in points:
        acc ^= p
    return not acc


def test_fano_packing():
    p = list(range(1, 8))
    status, hs = wens.optimize(wens.patterns(p, 3), 3, 1)
    assert status == 0 and len(hs) == 14 and wens.feasible(p, 3, hs)
    assert not wens.feasible(p, 3, hs + [0])
    assert not wens.dual_hit(p, 3, 3)
    assert wens.score(p, 3)['status'] == 'miss'
    assert wens.score([1, 2, 4], 3)['status'] == 'unfillable'


def test_evidence_and_corruptions():
    import json
    import pytest

    spec = importlib.util.spec_from_file_location('replay', Path(__file__).with_name('replay_wens.py'))
    replay = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(replay)
    replay.main()
    cyclic, cap, *_ = json.loads(replay.RESULT.read_text())['cases']
    # Still individually valid, but no longer disjoint.
    certs = cyclic['witness']['certificates']
    certs[1] = certs[0]
    cyclic['hs'][1] = cyclic['hs'][0]
    with pytest.raises(AssertionError):
        replay.witness(cyclic)
    # Enough functionals numerically, but the all-zero functional overloads every cone.
    cap['hs'] = [0] * len(cap['hs'])
    with pytest.raises(AssertionError):
        replay.exclusion(cap, next(replay.samples()))

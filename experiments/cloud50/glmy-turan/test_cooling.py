"""Replay the paired experiment without making any annealing proposals."""
from collections import Counter
from itertools import combinations, pairwise
import json
from pathlib import Path
import random
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cooling


def initial_graph(seed):
    rng = random.Random(seed)
    pairs = list(combinations(range(16), 2))
    if seed % 2:
        return {e for e in pairs if rng.random() < 0.4}
    a, b = sorted(rng.sample(range(1, 16), 2))
    consecutive = {(u, v) for u, v in pairs if u < a <= v < b or a <= u < b <= v}
    return consecutive ^ set(rng.sample(pairs, 12))


def test_pairing_before_first_proposal(monkeypatch):
    # Intercept the first objective call in the actual worker for each job.
    class StartSeen(Exception):
        pass

    def capture(kind, n, arcs, k):
        assert (kind, n, k) == ('dag', 16, 2)
        assert arcs == initial_graph(seed)
        assert cooling.satl.STEPS == steps
        raise StartSeen

    monkeypatch.setattr(cooling.run, 'objective', capture)
    monkeypatch.setattr(cooling.satl, 'STEPS', 5000)
    for seed in range(1612000, 1612032):
        for steps in (5000, 20000):
            with pytest.raises(StartSeen):
                cooling.trial((seed, steps, 0))


def test_decision_gates():
    rows = [dict(seed=s, steps=t, best=80, start=0, arcs=[[1, 2]],
                 replay={'2': 80, '3': 80}) for s in cooling.SEEDS for t in cooling.LENGTHS]
    decide = cooling.summarize
    assert decide(rows, True)['verdict'] == 'PASS'
    assert decide(rows, False)['verdict'] == 'INCONCLUSIVE'
    for bad in (rows[:-1], rows + rows[:1], [], [dict(rows[0], start=1), *rows[1:]],
                [dict(rows[0], best=79), *rows[1:]], [dict(rows[0], arcs=[[2, 1]]), *rows[1:]]):
        assert decide(bad, True)['verdict'] == 'INCONCLUSIVE'
    miss = [dict(r, best=76, replay={'2': 76, '3': 76}) if r['steps'] == 20000 else r
            for r in rows]
    assert decide(miss, True)['verdict'] == 'INCONCLUSIVE'
    assert decide(miss, True)['paired_hits'] == {'short_only': 32}
    for p in ('2', '3'):
        excess = [dict(rows[0], replay={**rows[0]['replay'], p: 81}), *rows[1:]]
        assert decide(excess, True)['verdict'] == 'FALSIFIED'
        assert decide(excess, True)['excess'] == [[1612000, 5000]]


def test_archived_pairs():
    report = json.loads(cooling.OUTPUT.read_text())
    assert report['hashes'] == cooling.hashes()
    assert report['control'] == cooling.control() == {
        'enumerated': 80, 'balanced': 80, 'layered': {'2': 80, '3': 80}}
    assert report['seconds'] <= 7200 and 'error' not in report
    assert report['driver_peak_bytes'] + 8 * report['max_child_peak_bytes'] <= 4 * 2**30
    assert report['seeds'] == list(range(1612000, 1612032))
    assert report['steps'] == [5000, 20000] and report['workers'] == 8
    rows = report['rows']
    assert [(r['seed'], r['steps']) for r in rows] == [
        (seed, length) for seed in report['seeds'] for length in report['steps']]
    counts = Counter()
    for short, long in zip(rows[::2], rows[1::2], strict=True):
        start = cooling.run.betti(16, initial_graph(short['seed']), kmax=2)[2][2]
        for r in (short, long):
            assert start == r['start'] <= r['best']
            assert all(0 <= u < v < 16 for u, v in r['arcs'])
            assert len(set(map(tuple, r['arcs']))) == len(r['arcs'])
            replay = cooling.run.betti(16, r['arcs'], kmax=2)
            assert r['replay'] == {str(p): replay[p][2] for p in (2, 3)}
            assert r['best'] == replay[2][2]
        counts[short['best'] == 80, long['best'] == 80] += 1
    assert [report['paired_hits'].get(k, 0) for k in ('neither', 'long_only', 'short_only', 'both')] == [
        counts[a, b] for a in (False, True) for b in (False, True)]
    for length in report['steps']:
        group = [r for r in rows if r['steps'] == length]
        arm = report['arms'][str(length)]
        assert arm['hits'] == sum(r['best'] == 80 for r in group)
        winner = max(group, key=lambda r: r['best'])
        assert (arm['seed'], arm['best']) == (winner['seed'], winner['best'])
    assert report['checks_passed']
    for key, value in cooling.summarize(rows, True).items():
        assert report[key] == value


def test_four_hits_without_betti_or_rank_code():
    """Field-independent certificate for these four graphs only. See the run note."""
    report = json.loads(cooling.OUTPUT.read_text())
    hits = {(r['seed'], r['steps']): r['arcs'] for r in report['rows'] if r['best'] == 80}
    assert set(hits) == {(s, t) for s in (1612018, 1612023) for t in (5000, 20000)}
    for (seed, _), arcs in hits.items():
        edges = set(map(tuple, arcs))

        def paths(size):
            return {p for p in combinations(range(16), size) if set(pairwise(p)) <= edges}

        triples = paths(3)
        # A private forbidden face forces each 3-path coefficient to vanish.
        missing = [set(combinations(p, 3)) - triples for p in paths(4)]
        counts = Counter(f for faces in missing for f in faces)
        assert all(any(counts[f] == 1 for f in faces) for faces in missing)

        # Starting with a spanning tree, each new pair gives a distinct pivot.
        triangles = [set(combinations(p, 2)) for p in triples]
        pairs = set.union(*triangles)
        seen = {(0, v) for v in range(5, 16)} | {(v, 5) for v in range(1, 5)}
        assert seen <= pairs
        while seen != pairs:
            before = len(seen)
            for triangle in triangles:
                if len(triangle - seen) == 1:
                    seen.update(triangle)
            assert len(seen) > before
        assert (len(triples), len(pairs), len(missing)) == (
            (159, 94, 65) if seed == 1612018 else (150, 85, 0))
        assert len(triples) - (len(pairs) - 15) == 80

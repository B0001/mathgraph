"""Checks for the order-nine census, including independent per-graph replay."""
from itertools import combinations
from pathlib import Path
import random
import subprocess
import sys
import time

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import satl
import satl_oracle


def record(n, arcs):
    return (' '.join(map(str, [n, len(arcs), *(v for e in arcs for v in e)])) + '\n').encode()


@pytest.fixture(scope='module')
def exe(tmp_path_factory):
    return satl.compile_scorer(tmp_path_factory.mktemp('satl'))


def test_vectors(exe):
    rng = random.Random(703)
    pairs = list(combinations(range(5), 2))
    small = [[e for i, e in enumerate(pairs) if mask >> i & 1] for mask in range(1 << len(pairs))]
    # A complete DAG exercises all 126 bits in the two widest layers.
    large = [list(combinations(range(9), 2))]
    large += [satl.run.layered(sizes, flag)[1] for flag in (False, True)
              for sizes in ([4, 5], [3, 3, 3], [2, 3, 2, 2])]
    for density in (0.1, 0.4, 0.7, 0.95):
        for _ in range(64):
            large.append([e for e in combinations(range(9), 2) if rng.random() < density])
    for n, graphs in [(5, small), (9, large)]:
        stream = bytearray()
        expected = []
        for arcs in graphs:
            pi = rng.sample(range(n), n)
            stream.extend(record(n, [(pi[i], pi[j]) for i, j in arcs]))
            b = satl.run.betti(n, arcs)
            expected.append(b[2] + b[3])
        out = subprocess.check_output([exe, str(n), 'vectors'], input=stream)
        assert [list(map(int, line.split())) for line in out.splitlines()] == expected


def test_reject_bad_input(exe):
    for line in [b'3 3 0 1 1 2 2 0\n', b'3 2 0 1 0 1\n', b'3 1 3 0\n', b'3 1 0\n']:
        assert subprocess.run([exe, '3', 'census'], input=line).returncode
    # The edgeless graph has reduced beta_0 = 2, not zero.
    ref = b'3 0\n' + bytes([2, 0, 0, 2, 0, 0])
    subprocess.run([exe, '3', 'oracle'], input=ref, check=True)
    for bad in (ref[:-1], ref[:-1] + b'\1'):
        assert subprocess.run([exe, '3', 'oracle'], input=bad).returncode


def test_shards_cover_supports_once():
    for n in (8, 9):
        supports = subprocess.check_output([satl_oracle.GENG, '-q', str(n)]).splitlines()
        split = [g for r in range(128) for g in satl_oracle.generate(n, r).splitlines()]
        assert sorted(split) == sorted(supports)


def test_census_summary(exe):
    stream = b''.join(record(9, satl.run.layered(sizes)[1])
                      for sizes in ([9], [4, 5], [3, 3, 3], [3, 2, 2, 2]))
    scored = satl.parse(9, subprocess.check_output([exe, '9', 'census'], input=stream))
    row = satl.merge(9, [scored, scored])
    assert row['count'] == 8 and row['field_diff'] == 0 and not row['witnesses']
    assert row['max']['2'] == row['max']['3'] == row['target'] == [8, 12, 8, 2, 0, 0, 0, 0, 0]
    assert row['attain']['2'] == row['attain']['3'] == [2]*4 + [0]*5


def test_search_decisions():
    arcs = satl.run.layered([4, 4, 4])[1]
    row = dict(start=0, arcs=arcs, best=27)
    assert satl.cell(12, 2, [row])['verdict'] == 'PASS'
    assert satl.cell(12, 2, [dict(row, best=28)])['verdict'] == 'INCONCLUSIVE'
    assert satl.cell(12, 2, [dict(row, arcs=[], best=0)])['verdict'] == 'INCONCLUSIVE'


def test_census_gates(exe, tmp_path):
    data = subprocess.check_output([exe, '9', 'census'], input=b'9 0\n')
    row = satl.parse(9, data)
    assert satl.decide([row], {}, 0, float('inf'))['verdict'] == 'INCONCLUSIVE'
    row['count'] = satl.EXPECTED
    assert satl.decide([row], {}, 0, 0)['verdict'] == 'INCONCLUSIVE'
    with pytest.raises(RuntimeError, match='invalid oracle'):
        satl.verify_oracle(tmp_path, exe, dict(shards=[], pins={}, seconds=0), float('inf'))


def test_missing_or_failed_generator(monkeypatch, tmp_path, exe):
    monkeypatch.setattr(satl, 'generate', lambda n, r: b'')
    monkeypatch.setattr(satl, 'DIRECTG', '/usr/bin/false')
    with pytest.raises(RuntimeError, match='directg failed'):
        satl.shard(tmp_path, exe, 1, time.time() + 30)
    assert not (tmp_path / 'part-1.json').exists()

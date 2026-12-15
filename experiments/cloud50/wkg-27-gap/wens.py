"""Decision search for mathgraph-wens. See sandbox-handoffs/mathgraph-wens-prereg.md."""
import argparse
from collections import Counter
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import random
import resource
import signal
import subprocess
import sys
import time

import numpy as np
import scipy
from scipy.optimize import LinearConstraint, milp

import importlib.util

spec = importlib.util.spec_from_file_location('gap', Path(__file__).with_name('run.py'))
gap = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gap)

ROOT = Path(__file__).resolve().parents[3]
OUTPUT = ROOT / 'results/mathgraph-wens.json'
PROTOCOL = ROOT / 'sandbox-handoffs/mathgraph-wens-prereg.md'
COMMAND = 'uv run --offline --with scipy==1.18.1 python experiments/cloud50/wkg-27-gap/wens.py'


def cyclic():
    """Remainders of successive powers of x, least significant coefficient first."""
    p, cols = 1, []
    for _ in range(23):
        cols.append(p)
        p <<= 1
        if p & 2048:
            p ^= 0xae3
    return sorted(cols)


def grid():
    yield 'cyclic', 11, None, cyclic()
    for r in (9, 10):
        for seed in range(64):
            yield 'cap', r, seed, list(gap.greedy(r, 5, seed))
    for r in range(9, 15):
        for m in (2*r, 3*r, 4*r):
            for i in range(8):
                seed = 10000*r + 100*m + i
                yield 'random', r, seed, sorted(random.Random(seed).sample(range(1, 1 << r), m))


def patterns(points, r):
    h = np.arange(1 << r, dtype=np.uint16)
    return (1 - (np.bitwise_count(h[:, None] & np.array(points, dtype=h.dtype)) % 2)).astype(float)


def feasible(points, r, hs):
    return (all(0 <= h < 1 << r for h in hs)
            and all(sum(1 - gap.dot(s, h) for h in hs) <= 2*r for s in points))


def balance(A, r, target):
    """Penalize heavily used cones exponentially, then repair overloads by swaps."""
    loads = np.zeros(A.shape[1])
    hs = []
    for _ in range(target):
        h = int((A @ np.exp2(loads)).argmin())
        hs.append(h)
        loads += A[h]
    for _ in range(12):
        changed = False
        for j, old in enumerate(hs):
            if loads.max() <= 2*r:
                return hs
            loads -= A[old]
            # Marginal squared overload plus a small preference for slack.
            costs = A @ (np.maximum(0, 2*(loads - 2*r) + 1) + np.exp2(loads - 2*r)/256)
            h = int(costs.argmin())
            if costs[h] < costs[old]:
                changed = True
                hs[j] = h
            loads += A[hs[j]]
        if not changed:
            break
    while loads.max() > 2*r:
        h = hs.pop()
        loads -= A[h]
    return hs


def optimize(A, r, limit):
    res = milp(-np.ones(len(A)), integrality=1, bounds=(0, 2*r),
               constraints=LinearConstraint(A.T, -np.inf, 2*r),
               options={'time_limit': limit, 'mip_rel_gap': 0.0})
    hs = []
    if res.x is not None:
        counts = np.rint(res.x).astype(int)
        if counts.min() >= 0 and (counts @ A).max() <= 2*r:
            hs = np.repeat(np.arange(len(A)), counts).tolist()
    return res.status, hs


def dual_hit(points, r, mu):
    bound, y = gap.lp_dual_bound(points, r)
    return bound is not None and min(y) >= 0 and int(bound) <= r*mu


def minimize(points, r):
    order = points.copy()
    random.Random(0).shuffle(order)
    for p in order:
        candidate = [s for s in points if s != p]
        mu = gap.mu(candidate, r)
        if mu and dual_hit(candidate, r, mu):
            points = candidate
    return points


def verify(points, r, hs):
    """Reuse stage D, omitting the old graph6 encoder's single-byte order field."""
    assert hs and feasible(points, r, hs)
    x = np.bincount(hs, minlength=1 << r)
    w = gap.verify(points, r, x)
    del w['graph6']
    assert w['pack_lower_replayed'] == len(hs) <= w['pack_upper']
    if w['pack_upper_route'] == 'rational LP dual':
        assert all(Fraction(v) >= 0 for v in w['lp_dual'])
    return w


def score(points, r):
    assert points == sorted(set(points)) and 0 < min(points) <= max(points) < 1 << r
    mu = gap.mu(points, r)
    rec = dict(points=points, r=r, mu=mu)
    if mu is None:
        return dict(rec, status='unfillable')
    target = r*mu + 1
    A = patterns(points, r)
    hs = balance(A, r, target)
    if len(hs) < target:
        dual = dual_hit(points, r, mu)
        status, inc = optimize(A, r, 60 if dual else 1)
        rec['milp_status'] = status
        if len(inc) > len(hs):
            hs = inc
        if dual or (status == 0 and inc and len(inc) < target):
            assert len(hs) < target
            try:
                signal.alarm(120)
                w = verify(points, r, hs)
            except (TimeoutError, RecursionError):
                return dict(rec, status='unresolved', hs=hs)
            finally:
                signal.alarm(0)
            if w['opt'] >= 2*w['pack_upper']:
                return dict(rec, status='hit', hs=hs, witness=w)
    assert feasible(points, r, hs)
    return dict(rec, status='miss' if len(hs) >= target else 'unresolved', hs=hs)


def rss():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == 'darwin' else 1024)


def timeout(*_):
    raise TimeoutError


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=OUTPUT)
    output = parser.parse_args().output
    if output.exists():
        parser.error('choose a fresh --output path for reproduction')
    start = time.monotonic()
    if not __debug__:
        raise RuntimeError('assertions required')
    signal.signal(signal.SIGALRM, timeout)
    files = [PROTOCOL, Path(__file__).resolve(), Path(gap.__file__),
             Path(gap.fano.__file__), Path(gap.fano._weighted.__file__)]
    records = []
    result = dict(bead='mathgraph-wens', command=COMMAND, python=sys.version.split()[0],
                  numpy=np.__version__, scipy=scipy.__version__,
                  revision=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
                  sha256={str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files},
                  cases=records)
    for arm, r, seed, points in grid():
        if time.monotonic() - start >= 1650 or rss() >= 4 << 30:
            break
        rec = dict(arm=arm, seed=seed, **score(points, r))
        if arm == 'cap':
            assert rec['mu'] == 5
        if arm == 'cyclic':
            rec['min_zeros'] = int(patterns(points, r).sum(axis=1).min())
        if rec['status'] == 'hit':
            reduced = minimize(points, r)
            if reduced != points:
                rec['reduced'] = score(reduced, r)
                assert rec['reduced']['status'] == 'hit'
        records.append(rec)
        if len(records) % 8 == 1 or rec['status'] == 'hit':
            print(len(records), arm, r, Counter(v['status'] for v in records), flush=True)
    result['counts'] = {a: Counter(v['status'] for v in records if v['arm'] == a)
                        for a in ('cyclic', 'cap', 'random')}
    result['verdict'] = {a: 'PASS' if c['hit'] else 'INCONCLUSIVE' for a, c in result['counts'].items()}
    result.update(wall_s=round(time.monotonic()-start, 2), peak_rss_bytes=rss())
    with output.open('x') as out:
        json.dump(result, out, separators=(',', ':'))
        out.write('\n')
    print(result['counts'], result['verdict'], result['wall_s'], result['peak_rss_bytes'])


if __name__ == '__main__':
    main()

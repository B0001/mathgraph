"""Registered cyclic book sweep. See sandbox-handoffs/mathgraph-bizi-prereg.md."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import platform
import signal
import subprocess
import time

import numpy as np
import scipy

import replay_bizi as replay
import wens

COMMAND = 'uv run --with scipy==1.18.1 python experiments/cloud50/wkg-27-gap/project_cyclic.py'


def project(s, d):
    pivot = 1 << (d.bit_length() - 1)
    if s & pivot:
        s ^= d
    return (s & (pivot - 1)) | ((s >> 1) & -pivot)


def families(source):
    yield 0, 11, source, source
    for d in range(1, 2048):
        parent = sorted({project(s, d) for s in source} - {0})
        yield d, 10, parent, [0, *parent]


def sixes(points, r):
    a = wens.patterns(points, r)
    return [int(h) for h in np.flatnonzero(a.sum(axis=1) == 6)]


def through_point(points, r):
    # The 77 hexads load each point 21 times. At r=11 we can repeat one.
    # At r=10 the five through a fixed pair cover every point.
    hs = sixes(points, r)
    assert len(hs) == 77
    if r == 11:
        return hs + hs[:1]
    a, b = points[:2]
    return [h for h in hs if wens.gap.dot(a, h) or wens.gap.dot(b, h)]


def balanced(points, r, target):
    matrix = wens.patterns(points, r)
    hs = wens.balance(matrix, r, target)
    if len(hs) >= target:
        return hs
    # Try a steeper penalty for high loads, with no swaps.
    loads = np.zeros(len(points), dtype=int)
    other = []
    for _ in range(target):
        costs = matrix @ np.exp2(5 * (loads - loads.max()))
        h = int(costs.argmin())
        if (loads + matrix[h]).max() > 2*r:
            break
        other.append(h)
        loads += matrix[h].astype(int)
    return max((hs, other), key=len)


def sweep(data, source, start):
    seen = set()
    order = sha256()
    for d, r, parent, removals in families(source):
        if time.monotonic() - start >= 6300 or wens.rss() >= 3 << 30:
            break
        pack, minima = {}, []
        for s in removals:
            points = tuple(p for p in parent if p != s)
            order.update(bytes([r, len(points)]))
            for p in points:
                order.update(p.to_bytes(2, 'big'))
            data['raw'] += 1
            if (r, points) in seen:
                minima.append('alias')
                continue
            seen.add((r, points))
            mu = wens.gap.mu(points, r)
            minima.append(mu)
            arm = 'delete' if not d else 'project-delete' if s else 'project'
            data['counts'][f'{arm} n={3*r + len(points)} mu={mu}'] += 1
            if mu is None:
                data['unfillable'] += 1
                continue
            target = r*mu + 1
            if not d:
                pack[str(s)] = through_point(points, r)
            elif '0' not in pack:
                pack['0'] = (through_point(parent, r) if d in source
                             else balanced(parent, r, max(51, target)))
            hs = pack.get(str(s), pack.get('0', []))
            if len(hs) < target:
                alt = balanced(points, r, target)
                if len(alt) > len(hs) or not hs:
                    hs = pack[str(s)] = alt
            assert wens.feasible(points, r, hs)
            data['excluded'] += len(hs) >= target
        data['groups'].append(dict(d=d, mu=minima, pack=pack))
        if d % 256 == 0:
            print(d, 'directions,', len(seen), 'distinct,', data['excluded'], 'excluded', flush=True)
    data['distinct'] = len(seen)
    data['visit_sha256'] = order.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=replay.OUTPUT)
    output = parser.parse_args().output
    if output.exists():
        parser.error('choose a fresh --output path for reproduction')
    start = time.monotonic()
    signal.signal(signal.SIGALRM, wens.timeout)
    signal.alarm(7200)
    source = replay.oracle()
    files = [replay.INPUT, replay.PROTOCOL, Path(__file__).resolve()]
    files.extend(Path(m.__file__).resolve() for m in
                 (replay, replay.replay_wens, wens, wens.gap, wens.gap.fano, wens.gap.fano._weighted))
    digests = {str(p.relative_to(replay.ROOT)): sha256(p.read_bytes()).hexdigest() for p in files}
    assert digests[str(replay.PROTOCOL.relative_to(replay.ROOT))] == (
        '0ced4810366bf2628978198a24e1409be819d77bcefc68e19e3dccc80fafae0c')
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=replay.ROOT, text=True).strip()
    data = dict(bead='mathgraph-bizi', command=COMMAND, revision=revision, sha256=digests,
                python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
                raw=0, excluded=0, unfillable=0, counts=Counter(), groups=[])
    sweep(data, source, start)
    print('Checking coverage, minima and packings', flush=True)
    data['verdict'] = replay.audit(data)
    data.update(wall_s=round(time.monotonic() - start, 3), peak_rss_bytes=wens.rss())
    assert data['peak_rss_bytes'] < 4 << 30
    with output.open('x') as out:
        json.dump(data, out, separators=(',', ':'))
        out.write('\n')
    print(data['verdict'], data['counts'], data['wall_s'], data['peak_rss_bytes'])


if __name__ == '__main__':
    main()

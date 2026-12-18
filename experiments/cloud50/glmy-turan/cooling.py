"""Paired cooling schedules for Conjecture E (mathgraph-w8pq)."""
import json
import platform
import resource
import sys
import time
from collections import Counter
from multiprocessing import Pool

import run
import satl
from satl_oracle import HERE, ROOT, sha

PROTOCOL = ROOT / 'sandbox-handoffs/mathgraph-w8pq-prereg.md'
OUTPUT = ROOT / 'results/mathgraph-w8pq.json'
SEEDS = range(1612000, 1612032)
LENGTHS = (5000, 20000)
WORKERS, WALL, MEMORY = 8, 7200, 4 * 2**30
N, K, TARGET = 16, 2, 80


def hashes():
    paths = [PROTOCOL, HERE / 'satl.py', HERE / 'run.py', HERE / 'cooling.py',
             HERE / 'satl_oracle.py']
    return {p.name: sha(p) for p in paths}


def control():
    target = max((a-1)*(b-1)*(15-a-b) for a in range(1, 15) for b in range(1, 16-a))
    values = run.betti(*run.layered([5, 5, 6]), kmax=K)
    return dict(enumerated=target, balanced=run.turan(K, N),
                layered={str(p): v[K] for p, v in values.items()})


def trial(job):
    seed, steps, deadline = job
    start = time.monotonic()
    # satl reads the schedule from a module global. Each worker runs one job
    # at a time and each call constructs its own RNG, independent of STEPS.
    satl.STEPS = steps
    restart = seed - (100000*N + 1000*K)
    row = satl.anneal((N, K, restart, deadline))
    run.require(row['seed'] == seed, 'seed mismatch')
    values = run.betti(N, row['arcs'], kmax=K)
    row.update(steps=steps, replay={str(p): v[K] for p, v in values.items()},
               seconds=round(time.monotonic()-start, 3))
    return row


def summarize(rows, checks_ok):
    index = {(r['seed'], r['steps']): r for r in rows}
    complete = len(index) == len(rows) and set(index) == {
        (s, length) for s in SEEDS for length in LENGTHS}
    paired = complete and all(index[s, 5000]['start'] == index[s, 20000]['start']
                              for s in SEEDS)
    excess = []
    for r in rows:
        arcs = [tuple(e) for e in r['arcs']]
        valid = sorted(set(arcs)) == arcs and all(0 <= u < v < N for u, v in arcs)
        if valid and max(r['replay'].values()) > TARGET:
            excess.append([r['seed'], r['steps']])
        checks_ok &= valid and r['start'] <= r['best'] == r['replay']['2']
    ok = paired and checks_ok
    arms = {}
    for length in LENGTHS:
        group = [r for r in rows if r['steps'] == length]
        hits = sum(r['best'] == TARGET for r in group)
        winner = max(group, key=lambda r: (r['best'], -r['seed']), default=None)
        verdict = ('FALSIFIED' if any(t == length for _, t in excess) else
                   'PASS' if ok and hits else 'INCONCLUSIVE')
        arms[str(length)] = dict(completed=len(group), hits=hits, verdict=verdict,
                                 best=winner and winner['best'], seed=winner and winner['seed'])
    counts = Counter()
    if paired:
        for seed in SEEDS:
            short, long = (index[seed, t]['best'] == TARGET for t in LENGTHS)
            counts['both' if short and long else 'short_only' if short else
                   'long_only' if long else 'neither'] += 1
    return dict(verdict='FALSIFIED' if excess else arms['20000']['verdict'],
                checks_passed=ok, arms=arms, paired_hits=dict(counts), excess=excess)


def peak_bytes(who):
    return resource.getrusage(who).ru_maxrss * (1 if sys.platform == 'darwin' else 1024)


def main():
    start = time.monotonic()
    deadline = start + WALL
    pins = hashes()
    reference = json.loads((ROOT / 'results/mathgraph-satl.json').read_text())['hashes']
    run.require(pins[PROTOCOL.name] ==
                'a890dee99dbfefaad056ccb0d3c0c0d995c1c308e9304e206c2b0f5bcdcd5aa5'
                and all(pins[p] == reference[p] for p in ('run.py', 'satl.py', 'satl_oracle.py')),
                'protocol or baseline changed')
    rows = []
    report = dict(bead='mathgraph-w8pq', hashes=pins, python=sys.version,
                  platform=platform.platform(), revision=run.git_sha(),
                  command='uv run python experiments/cloud50/glmy-turan/cooling.py',
                  n=N, k=K, target=TARGET, seeds=list(SEEDS), steps=LENGTHS, workers=WORKERS,
                  wall_limit_s=WALL, memory_limit_bytes=MEMORY, rows=rows)
    with OUTPUT.open('x') as out:
        try:
            report['control'] = control()
            run.require(report['control'] == dict(enumerated=80, balanced=80,
                                                 layered={'2': 80, '3': 80}), 'control failed')
            jobs = [(s, t, deadline) for s in SEEDS for t in LENGTHS]
            with Pool(WORKERS) as pool:
                results = pool.imap_unordered(trial, jobs)
                for i in range(len(jobs)):
                    rows.append(results.next(timeout=deadline-time.monotonic()))
                    print(f'{i+1}/{len(jobs)} trials replayed', flush=True)
                pool.close()
                pool.join()
        except Exception as error:
            report['error'] = repr(error)
        rows.sort(key=lambda r: (r['seed'], r['steps']))
        driver = peak_bytes(resource.RUSAGE_SELF)
        worker = peak_bytes(resource.RUSAGE_CHILDREN)
        elapsed = time.monotonic()-start
        report.update(seconds=round(elapsed, 3), driver_peak_bytes=driver,
                      max_child_peak_bytes=worker)
        ok = ('error' not in report and elapsed <= WALL and
              driver + WORKERS*worker <= MEMORY and hashes() == pins)
        report.update(summarize(rows, ok))
        json.dump(report, out, separators=(',', ':'))
        out.write('\n')
    print(report['verdict'], report['arms'], report.get('error', ''))


if __name__ == '__main__':
    main()

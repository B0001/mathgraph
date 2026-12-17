"""Order-nine DAG census and separate seeded Conjecture E search (mathgraph-satl)."""
import argparse
import json
import math
import platform
import random
import resource
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from multiprocessing import Pool
from pathlib import Path

import run
from satl_oracle import BASELINE, DIRECTG, HERE, generate, orders, pins, sha

EXPECTED = 3_424_938_010
CFLAGS = ['-std=c11', '-Wall', '-Wextra', '-O3']
CELLS = [(n, k) for n in range(12, 17) for k in (2, 3)]
RESTARTS, STEPS = 32, 5000


def compile_scorer(directory):
    exe = directory / 'satl'
    subprocess.run(['cc', *CFLAGS, HERE / 'satl.c', '-o', exe], check=True)
    return exe


def parse(n, output):
    fields = list(map(int, output.split()))
    count, different = fields[:2]
    result = dict(count=count, field_diff=different, max={}, attain={})
    for i, p in enumerate(('2', '3')):
        start = 2 + 2*n*i
        result['max'][p] = fields[start:start+2*n:2]
        result['attain'][p] = fields[start+1:start+2*n:2]
        run.require(len(result['attain'][p]) == n, 'truncated scorer output')
    tail = fields[2 + 4*n:]
    if tail:
        run.require(tail[0] == n and len(tail) == 2 + 2*tail[1], 'bad witness')
        arcs = list(zip(tail[2::2], tail[3::2]))
        replay = run.betti(n, arcs)
        result['witness'] = dict(arcs=arcs, replay=replay)
    return result


def merge(n, rows):
    result = {key: sum(row[key] for row in rows) for key in ('count', 'field_diff')}
    for key, reduce in [('max', max), ('attain', sum)]:
        result[key] = {p: [reduce(row[key][p][k] for row in rows) for k in range(n)]
                       for p in ('2', '3')}
    result['target'] = [run.turan(k, n) for k in range(n)]
    result['witnesses'] = [row['witness'] for row in rows if 'witness' in row]
    return result


def verify_oracle(directory, exe, meta, deadline):
    manifest = {s['file']: s for s in meta['shards']}
    run.require(meta['pins'] == pins() and meta['seconds'] <= 7200 and
                len(manifest) == len(meta['shards']) == len(orders()), 'invalid oracle')
    baseline = json.loads(BASELINE.read_text())['S1']['per_n']
    rows = {n: [] for n in range(1, 9)}
    for n, r in orders():
        path = directory / f'{n}-{r}.ref'
        ref = manifest[path.name]
        run.require(sha(path) == ref['sha256'], f'oracle input changed: {path}')
        with path.open('rb') as stream:
            output = subprocess.check_output([exe, str(n), 'oracle'], stdin=stream,
                                             timeout=deadline-time.time())
        row = parse(n, output)
        run.require(row['count'] == ref['count'], 'oracle count mismatch')
        rows[n].append(row)
    gate = {}
    for n, parts in rows.items():
        gate[n] = row = merge(n, parts)
        for key in ('count', 'max', 'attain', 'field_diff'):
            run.require(row[key] == baseline[str(n)][key], f'S1 mismatch n={n}, {key}')
    return gate


def shard(directory, exe, r, deadline):
    start = time.time()
    graphs = generate(9, r)
    with tempfile.TemporaryFile() as stream:
        stream.write(graphs)
        stream.seek(0)
        with subprocess.Popen([DIRECTG, '-q', '-T', '-a'], stdin=stream,
                              stdout=subprocess.PIPE) as gen:
            try:
                output = subprocess.check_output([exe, '9', 'census'], stdin=gen.stdout,
                                                 timeout=deadline-time.time())
                run.require(gen.wait(timeout=deadline-time.time()) == 0, 'directg failed')
            finally:
                gen.stdout.close()
                if gen.poll() is None:
                    gen.kill()
    row = dict(residue=r, supports=len(graphs.splitlines()), seconds=round(time.time()-start, 3),
               **parse(9, output))
    save(directory / f'part-{r}.json', row)
    return row


def save(path, data):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data, separators=(',', ':')) + '\n')
    tmp.replace(path)


def census(directory, exe, oracle, hashes):
    # An interrupted census can resume with the original deadline and inputs.
    marker = directory / 'start.json'
    if not marker.exists():
        run.require(not list(directory.glob('part-*.json')), 'orphan shards')
        save(marker, dict(start=time.time(), hashes=hashes))
    state = json.loads(marker.read_text())
    run.require(state['hashes'] == hashes, 'checkpoint inputs changed')
    deadline = state['start'] + 21600
    gate = verify_oracle(directory, exe, oracle, deadline)
    print('Oracle matched', sum(row['count'] for row in gate.values()), flush=True)
    rows = []
    with ThreadPoolExecutor(8) as pool:
        jobs = []
        for r in range(128):
            checkpoint = directory / f'part-{r}.json'
            if checkpoint.exists():
                rows.append(json.loads(checkpoint.read_text()))
            else:
                jobs.append(pool.submit(shard, directory, exe, r, deadline))
        for job in as_completed(jobs):
            rows.append(job.result())
            print(len(rows), 'shards', sum(x['count'] for x in rows), 'DAGs', flush=True)
    rows.sort(key=lambda x: x['residue'])
    run.require([x['residue'] for x in rows] == list(range(128)), 'residue mismatch')
    return decide(rows, gate, state['start'], deadline)


def decide(rows, gate, start, deadline):
    merged = merge(9, rows)
    excess = any(x > t for v in merged['max'].values() for x, t in zip(v, merged['target']))
    confirmed = any(x > t for w in merged['witnesses'] for v in w['replay'].values()
                    for x, t in zip(v, merged['target']))
    ok = merged['count'] == EXPECTED and time.time() <= deadline
    verdict = ('FALSIFIED' if confirmed else
               'PASS' if ok and not excess and not merged['witnesses'] else 'INCONCLUSIVE')
    return dict(verdict=verdict, gate=gate, n9=merged, shards=rows,
                seconds=round(time.time()-start, 3))


def anneal(job):
    n, k, restart, deadline = job
    seed = 100000*n + 1000*k + restart
    rng = random.Random(seed)
    pairs = [(i, j) for i in range(n) for j in range(i+1, n)]
    arcs = (run.layered_start(rng, n, k, 'dag') if restart % 2 == 0
            else {e for e in pairs if rng.random() < 0.4})
    initial = current = best = run.objective('dag', n, arcs, k)
    winner = sorted(arcs)
    for step in range(STEPS):
        if time.monotonic() >= deadline:
            raise TimeoutError('annealing deadline')
        trial = arcs.copy()
        for _ in range(rng.choice((1, 1, 2, 3))):
            trial ^= {rng.choice(pairs)}
        value = run.objective('dag', n, trial, k)
        temp = max(0.05, 1 - step/STEPS)
        if value >= current or rng.random() < math.exp((value-current)/temp)*0.1:
            arcs, current = trial, value
            if value > best:
                best, winner = value, sorted(arcs)
    return dict(seed=seed, start=initial, best=best, arcs=winner)


def cell(n, k, rows):
    winner = max(rows, key=lambda row: row['best'])
    replay = run.betti(n, winner['arcs'], kmax=k)
    target = run.turan(k, n)
    verdict = 'INCONCLUSIVE'
    if replay[2][k] == winner['best']:
        if max(v[k] for v in replay.values()) > target:
            verdict = 'FALSIFIED'
        elif winner['best'] == target:
            verdict = 'PASS'
    return dict(n=n, k=k, target=target, verdict=verdict, replay=replay, winner=winner,
                starts=[row['start'] for row in rows], bests=[row['best'] for row in rows])


def search():
    start = time.monotonic()
    jobs = [(n, k, r, start+7200) for n, k in CELLS for r in range(RESTARTS)]
    with Pool(8) as pool:
        rows = pool.map(anneal, jobs, chunksize=1)
    cells = [cell(n, k, rows[i*RESTARTS:(i+1)*RESTARTS]) for i, (n, k) in enumerate(CELLS)]
    run.require(time.monotonic()-start <= 7200, 'search timeout')
    return dict(cells=cells, steps=STEPS, restarts=RESTARTS,
                seconds=round(time.monotonic()-start, 3))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    directory = args.directory.resolve()
    run.require(not args.output.exists(), 'use fresh output')
    oracle_path = directory / 'oracle.json'
    oracle = json.loads(oracle_path.read_text())

    def hashes():
        return {**pins(), 'satl.c': sha(HERE / 'satl.c'), 'satl.py': sha(__file__),
                'oracle.json': sha(oracle_path)}

    evidence = dict(bead='mathgraph-satl', hashes=hashes(), python=sys.version,
                    platform=platform.platform(), nauty='2.9.3', cflags=CFLAGS,
                    compiler=subprocess.check_output(['cc', '--version'], text=True).splitlines()[0],
                    checkout=subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip(),
                    oracle_seconds=oracle['seconds'], oracle_checkout=oracle['checkout'],
                    oracle_peak_rss=max(x['peak_rss'] for x in oracle['shards']),
                    reproduction='See sandbox-handoffs/mathgraph-satl-prereg.md')
    exe = compile_scorer(directory)
    for name, stage in [('search', search),
                        ('census', lambda: census(directory, exe, oracle, evidence['hashes']))]:
        checkpoint = directory / (name + '.json')
        if checkpoint.exists():
            saved = json.loads(checkpoint.read_text())
            run.require(saved['hashes'] == evidence['hashes'], 'stage inputs changed')
            evidence[name] = saved['result']
            continue
        try:
            evidence[name] = stage()
        except (RuntimeError, TimeoutError, subprocess.SubprocessError) as error:
            evidence[name] = dict(verdict='INCONCLUSIVE', error=str(error))
        save(checkpoint, dict(hashes=evidence['hashes'], result=evidence[name]))
        print(name, evidence[name].get('error', 'finished'), flush=True)
    run.require(hashes() == evidence['hashes'], 'source changed')
    evidence['peak_rss'] = dict(driver=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                                child=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
                                units='bytes' if sys.platform == 'darwin' else 'KiB')
    with args.output.open('x') as out:
        json.dump(evidence, out, separators=(',', ':'))
        out.write('\n')


if __name__ == '__main__':
    main()

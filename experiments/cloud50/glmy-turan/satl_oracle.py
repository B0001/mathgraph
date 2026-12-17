"""Write directg records paired with the original S1 Python answer for each DAG."""
import hashlib
import json
import resource
import shutil
import subprocess
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import run

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PROTOCOL = ROOT / 'sandbox-handoffs/mathgraph-satl-prereg.md'
BASELINE = ROOT / 'results/mathgraph-xdt1.json'
GENG = shutil.which('geng')
DIRECTG = shutil.which('directg')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def pins():
    hashes = {p.name: sha(p) for p in (PROTOCOL, HERE / 'run.py', BASELINE)}
    run.require(list(hashes.values()) == [
        '4cc5629443b63fa6908c514db04818f5b23afaef15e1b0ecc0632dde16ba0aa0',
        '9e35fb3632fc40f545fda2e45e146f10e17c0a3f19131e3bd2794c0c27fdf01b',
        '4bcbe383e516680b2143a10146f32a04bbfaca80bda84d27d97a5504f23051f7',
    ], 'protocol or reference changed')
    return {**hashes, 'geng': sha(GENG), 'directg': sha(DIRECTG),
            'satl_oracle.py': sha(__file__)}


def generate(n, residue):
    args = [GENG, '-q', '-X2', '-x50000', str(n), f'{residue}/128'] if n >= 8 else [
        GENG, '-q', str(n)]
    return subprocess.check_output(args)


def orders():
    return [(n, 0) for n in range(1, 8)] + [(8, i) for i in range(128)]


def oracle(job):
    directory, n, residue, deadline = job
    start = time.monotonic()
    path = directory / f'{n}-{residue}.ref'
    graphs = generate(n, residue)
    count = 0
    with path.open('xb') as out, subprocess.Popen(
            [DIRECTG, '-q', '-T', '-a'], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        # At most 1,044 graph6 records (unsplit n=7). Avoid pipe backpressure.
        run.require(len(graphs) < 16000, 'unexpected oracle shard size')
        proc.stdin.write(graphs)
        proc.stdin.close()
        for line in proc.stdout:
            if count % 2048 == 0 and time.monotonic() >= deadline:
                raise TimeoutError(path)
            row = list(map(int, line.split()))
            run.require(row[0] == n and len(row) == 2 + 2 * row[1], 'bad record')
            b = run.betti(n, list(zip(row[2::2], row[3::2])))
            out.write(line)
            out.write(bytes(b[2] + b[3]))
            count += 1
        run.require(proc.wait() == 0, 'directg failed')
    return dict(file=path.name, count=count, sha256=sha(path), seconds=round(time.monotonic()-start, 3),
                peak_rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


def main(directory):
    start = time.monotonic()
    meta = dict(pins=pins(), python=sys.version, checkout=subprocess.check_output(
        ['git', 'rev-parse', 'HEAD'], text=True).strip(), shards=[])
    with Pool(8) as pool:
        jobs = [(directory, n, r, start + 7200) for n, r in orders()]
        for row in pool.imap_unordered(oracle, jobs):
            meta['shards'].append(row)
            print(row['file'], row['count'], row['seconds'], flush=True)
    meta['seconds'] = round(time.monotonic()-start, 3)
    run.require(time.monotonic()-start < 7200 and pins() == meta['pins'], 'oracle gate failed')
    with (directory / 'oracle.json').open('x') as out:
        json.dump(meta, out, indent=2)


if __name__ == '__main__':
    main(Path(sys.argv[1]))

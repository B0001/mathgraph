"""Exact joint packing test for mathgraph-w8j. See preregistration.md."""
import argparse
from collections import Counter
import importlib.util
import json
import os
from pathlib import Path
import platform
import resource
import signal
import sys
import time

HERE = Path(__file__).resolve().parent
MSZ = HERE.parent / 'wkg-27-duality'
sys.path.insert(0, str(MSZ))  # msz run.py does `from verify import verify`
spec = importlib.util.spec_from_file_location('msz_duality', MSZ / 'run.py')
msz = importlib.util.module_from_spec(spec)
spec.loader.exec_module(msz)  # also pins BLAS threads to one
sys.path.pop(0)

import numpy as np
import scipy
from scipy.optimize import Bounds, LinearConstraint
from scipy.sparse import coo_matrix

prior, verify, Incomplete = msz.prior, msz.verify, msz.Incomplete
PROTOCOL = '4b08d55bdd3e9d8f46bc5788024da4fd5b8bbacfbac2ccdbac7b44d7bb72e184'
EXPECTED = 105
REPRO = ('MATHGRAPH_ARTIFACT_DIR="$(mktemp -d)" uv run --offline --with scipy==1.18.1 '
         'python experiments/cloud50/wkg-27-joint/run.py')
STATS = Counter()  # ILP status tallies


def joint(edges, triangles, c, length, k):
    """Solve J(k). Returns (status, phis); phis verified when status == 0."""
    m = len(triangles)
    free = [e for e in range(len(edges)) if e not in prior.spanning_forest(edges)]
    col = {e: i for i, e in enumerate(free)}
    nx = len(free)
    block = nx + 2 * m + 1  # x, y, z, w per certificate
    rows, cols, vals, lo, hi = [], [], [], [], []

    def row(entries, low, high):
        r = len(lo)
        for j, v in entries:
            rows.append(r), cols.append(j), vals.append(v)
        lo.append(low), hi.append(high)

    upper = []
    for j in range(k):
        base = j * block
        upper += [1] * (nx + m) + [1] * m + [(length - 1) // 2]
        for t, mask in enumerate(triangles):
            row([(base + col[e], 1) for e in prior.bits(mask) if e in col]
                + [(base + nx + t, -1), (base + nx + m + t, -2)], 0, 0)
            if t < j:  # symmetry break, see preregistration
                upper[base + nx + t] = 0
        row([(base + col[e], 1) for e in prior.bits(c) if e in col]
            + [(base + block - 1, -2)], 1, 1)
    for t in range(m):
        row([(j * block + nx + t, 1) for j in range(k)], 0, 1)
    a = coo_matrix((vals, (rows, cols)), shape=(len(lo), k * block)).tocsr()
    res = msz.solve_milp(np.zeros(k * block), integrality=np.ones(k * block),
                         bounds=Bounds(0, upper), constraints=LinearConstraint(a, lo, hi),
                         options={'time_limit': 60, 'mip_rel_gap': 0.0})
    STATS[res.status] += 1
    if res.status != 0:
        return res.status, None
    phis = [sum(1 << free[i] for i in range(nx) if res.x[j * block + i] > 0.5)
            for j in range(k)]
    if not valid_collection(phis, triangles, c):
        raise Incomplete('Joint ILP returned an invalid collection')
    return 0, phis


def valid_collection(phis, triangles, c):
    used = 0
    for p in phis:
        d = sum(((t & p).bit_count() % 2) << i for i, t in enumerate(triangles))
        if not d or used & d or (p & c).bit_count() % 2 != 1:
            return False
        used |= d
    return True


def joint_pack(edges, cycle, opt, floor):
    """Descend J(k) from OPT to floor+1. Returns (pack or None, attempts, phis)."""
    edges, idx, _, triangles = prior.flag_complex(edges)
    c = prior.cycle_mask(idx, cycle)
    attempts = []
    for k in range(opt, min(floor, opt - 1), -1):  # J(OPT) is always solved
        msz.check_memory()
        start = time.monotonic()
        status, phis = joint(edges, triangles, c, len(cycle), k)
        attempts.append(dict(k=k, status=int(status), s=round(time.monotonic() - start, 3)))
        if status == 0:
            return k, attempts, phis
        if status != 2:
            return None, attempts, None
        if k <= floor:
            raise Incomplete(f'J({k}) infeasible below certified lower bound {floor}')
    return floor, attempts, None


def oracle(log):
    counts = Counter()
    for n in range(3, 6):
        for length in range(3, n + 1):
            for name, edges, cycle in msz.exhaustive(n, length):
                row = msz.score(edges, cycle)
                if row['opt'] is None:
                    counts['unfillable'] += 1
                    continue
                edges_, idx, _, triangles = prior.flag_complex(edges)
                c = prior.cycle_mask(idx, cycle)
                p = row['pack']
                at, _ = joint(edges_, triangles, c, length, p)
                above, _ = joint(edges_, triangles, c, length, p + 1)
                log(dict(domain='oracle', name=name, opt=row['opt'], pack=p,
                         joint_at_pack=int(at), joint_above=int(above)))
                if (at, above) != (0, 2):
                    raise Incomplete(f'Oracle disagreement on {name}: J(P)={at}, J(P+1)={above}')
                counts['agree'] += 1
    return counts


def opt_of(edges, cycle):
    """Checked OPT (coset enumeration vs fill MILP) without any packing."""
    edges_, idx, _, triangles = prior.flag_complex(edges)
    c = prior.cycle_mask(idx, cycle)
    opt = msz.exact_fill(prior.edge_rows(len(edges_), triangles), c, len(triangles))
    status, objective, _ = prior.fill_milp(len(edges_), triangles, c)
    if status not in (0, 2) or objective != opt:
        raise Incomplete('OPT check failed during minimization')
    return opt


def minimize(edges, cycle, pack, art):
    edges, trace = list(edges), []
    while True:
        for edge in sorted(set(edges) - msz.boundary_edges(cycle)):
            reduced = [e for e in edges if e != edge]
            opt = opt_of(reduced, cycle)
            p = joint_pack(reduced, cycle, opt, 0)[0] if opt else None
            trace.append(dict(removed=edge, opt=opt, pack=p))
            if opt and p is not None and p < opt:
                edges, pack = reduced, p
                break
        else:
            break
    witness = dict(edges=edges, cycle=cycle, opt=opt_of(edges, cycle), pack=pack)
    if verify(edges, cycle) != (witness['opt'], witness['pack']):
        raise Incomplete('Independent minimized witness verification failed')
    msz.save(art / 'deletions.json', trace)
    msz.save(art / 'minimal.json', witness)
    return witness, sum(t['pack'] is None and bool(t['opt']) for t in trace)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--result', type=Path, default=HERE / 'result.json')
    parser.add_argument('--msz-cases', type=Path,
                        help='msz cases.jsonl, to compare the recomputed baseline per seed')
    parser.add_argument('--artifact-dir', type=Path, default=os.environ.get('MATHGRAPH_ARTIFACT_DIR'))
    args = parser.parse_args()
    art = args.artifact_dir.resolve()
    art.mkdir(parents=True, exist_ok=True)
    print(f'artifacts: {art}', flush=True)
    stream = (art / 'cases.jsonl').open('x', buffering=1)
    start = time.monotonic()

    def expired(*_):
        raise Incomplete('3,600 s wall budget exhausted')

    signal.signal(signal.SIGALRM, expired)
    signal.alarm(3600)
    try:
        _, hard = resource.getrlimit(resource.RLIMIT_AS)
        resource.setrlimit(resource.RLIMIT_AS, (msz.MEMORY, hard))
        memory_policy = 'RLIMIT_AS plus peak RSS'
    except (OSError, ValueError) as exc:
        memory_policy = f'peak RSS checks; RLIMIT_AS unavailable: {exc}'
    hashes = {p.relative_to(HERE.parent).as_posix(): msz.digest(p) for p in
              (HERE / 'preregistration.md', Path(__file__), MSZ / 'run.py', MSZ / 'verify.py',
               HERE.parent / 'wkg-27' / 'run.py')}
    result = dict(bead='mathgraph-w8j', protocol_sha256=hashes['wkg-27-joint/preregistration.md'],
                  code_sha256=hashes, revision=prior.git('rev-parse', 'HEAD'),
                  python=platform.python_version(), platform=platform.platform(),
                  scipy=scipy.__version__, numpy=np.__version__, memory_enforcement=memory_policy,
                  seconds_limit=3600, memory_bytes=msz.MEMORY, solver_threads=1, solver_limit_s=60,
                  processes=1, baseline_cap=2048, reproduction=REPRO)
    msz_rows = None
    if args.msz_cases:
        with args.msz_cases.open() as f:
            msz_rows = {r['seed']: r for r in map(json.loads, f) if r.get('domain') == 'B'}
        result['msz_cases_sha256'] = msz.digest(args.msz_cases)
    counts, oracle_counts, current = Counter(), Counter(), None
    selected, gaps, cases = [], [], []

    def log(row):
        stream.write(json.dumps(row, separators=(',', ':')) + '\n')

    try:
        if result['protocol_sha256'] != PROTOCOL:
            raise Incomplete('Preregistration hash mismatch')
        current = dict(step='oracle')
        oracle_counts = oracle(log)
        print(f'oracle: {dict(oracle_counts)}', flush=True)
        current = dict(step='selection')
        for seed in range(256):
            edges, cycle = msz.targeted(seed)
            if len(edges) <= 22:
                continue
            current = dict(step='baseline', seed=seed)
            try:
                base = msz.score(edges, cycle, restricted=True)
            except Incomplete as exc:
                selected.append(seed)
                counts['unproven'] += 1
                log(dict(domain='w8j', seed=seed, edges=edges, cycle=cycle, error=str(exc)))
                continue
            if base['opt'] is None:
                continue
            selected.append(seed)
            if msz_rows is not None and msz_rows[seed].get('pack_lower_bound') != base['pack_lower_bound']:
                raise Incomplete(f'Baseline differs from msz log at seed {seed}')
            cases.append((seed, edges, cycle, base))
        result['selected_seeds'] = selected
        if len(selected) != EXPECTED:
            raise Incomplete(f'Selected {len(selected)} cases, expected {EXPECTED}')
        print(f'selected {len(selected)}', flush=True)
        for seed, edges, cycle, base in cases:
            current = dict(step='score', seed=seed)
            opt, lb = base['opt'], base['pack_lower_bound']
            pack, attempts, phis = joint_pack(edges, cycle, opt, lb)
            proven_infeasible = [a['k'] for a in attempts if a['status'] == 2]
            row = dict(domain='w8j', seed=seed, edges=edges, cycle=cycle, opt=opt,
                       baseline_lb=lb, attempts=attempts, pack=pack, packing_phis=phis,
                       fill_mask=base['fill_mask'], triangles=base['triangles'],
                       pack_bounds=[lb, min(proven_infeasible, default=opt + 1) - 1])
            log(row)
            if pack is None:
                counts['unproven'] += 1
            elif pack == opt:
                counts['equal'] += 1
            else:
                counts['gap_candidate'] += 1
                current = dict(step='verify', seed=seed)
                witness = dict(edges=edges, cycle=cycle, opt=opt, pack=pack, seed=seed)
                msz.save(art / f'witness-seed{seed}.json', witness)
                if verify(edges, cycle) != (opt, pack):
                    raise Incomplete(f'verify.py disagrees on gap candidate seed {seed}')
                gaps.append(dict(original=witness))  # certified; minimization is extra
                current = dict(step='minimize', seed=seed)
                gaps[0]['minimal'], gaps[0]['unproven_deletions'] = minimize(edges, cycle, pack, art)
                break
            if counts.total() % 15 == 0:
                print(f'scored {counts.total()} {dict(counts)}', flush=True)
        msz.check_memory()
        if gaps:
            result['verdict'] = 'FALSIFIED'
        elif counts['equal'] == EXPECTED:
            result['verdict'] = 'PASS'
        else:
            result['verdict'] = 'INCONCLUSIVE'
    except (Incomplete, MemoryError) as exc:
        result.update(verdict='FALSIFIED' if gaps else 'INCONCLUSIVE', stopped_at=current,
                      error=str(exc) or 'MemoryError')
        log(dict(current or {}, error=result['error']))
    finally:
        signal.alarm(0)
        stream.close()
    result.update(oracle=oracle_counts, counts=counts, expected=EXPECTED,
                  scored=counts.total(),
                  ilp_status=Counter({str(k): v for k, v in STATS.items()}),
                  timeouts=STATS[1], gaps=gaps, peak_rss_bytes=prior.peak_rss(),
                  elapsed_s=round(time.monotonic() - start, 2),
                  cases_sha256=msz.digest(art / 'cases.jsonl'))
    msz.save(args.result, result)
    print(result['verdict'], flush=True)


if __name__ == '__main__':
    main()

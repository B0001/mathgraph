"""Exact experiment for mathgraph-msz. See preregistration.md for its domain."""
import os

for variable in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS',
                 'MKL_NUM_THREADS', 'BLIS_NUM_THREADS'):
    os.environ[variable] = '1'

import argparse
from collections import Counter
import hashlib
import importlib.util
import itertools
import json
from math import factorial
from pathlib import Path
import platform
import random
import resource
import signal
import time
import warnings

import numpy as np
import scipy
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import csc_matrix

from verify import verify

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent / 'wkg-27' / 'run.py'
spec = importlib.util.spec_from_file_location('wkg27', PARENT)
prior = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)
PROTOCOL = '240331f9a77434a411a494f76fcc87d373d1d5faf5aa6eda1d83423fde31afe4'
OLD_STRATA = {(5, 5), (5, 4), (6, 6), (6, 5)}
MEMORY = 4 * 1024 ** 3


class Incomplete(Exception):
    pass


def solve_milp(*args, options, **kwargs):
    # SciPy passes the HiGHS thread option through unchanged.
    with warnings.catch_warnings():
        warnings.filterwarnings('ignore', message='Unrecognized options detected.*threads')
        return milp(*args, options=dict(options, threads=1), **kwargs)


prior.milp = solve_milp


def check_memory():
    if prior.peak_rss() >= MEMORY:
        raise Incomplete('4 GiB peak RSS budget exhausted')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def boundary_edges(cycle):
    return {tuple(sorted((v, cycle[i - 1]))) for i, v in enumerate(cycle)}


def strata():
    for n in range(3, 7):
        for length in range(3, n + 1):
            multiplicity = factorial(n) // (factorial(n - length) * 2 * length)
            yield n, length, multiplicity


def exhaustive(n, length):
    cycle = list(range(length))
    required = boundary_edges(cycle)
    extra = sorted(set(itertools.combinations(range(n), 2)) - required)
    for mask in range(1 << len(extra)):
        edges = required.union(extra[i] for i in prior.bits(mask))
        yield f'K{n}_C{length}_{mask}', sorted(edges), cycle


def longest_cycle(n, edges):
    neighbors = [set() for _ in range(n)]
    for a, b in edges:
        neighbors[a].add(b)
        neighbors[b].add(a)

    def extend(path, length):
        if len(path) == length:
            if path[-1] in neighbors[path[0]] and path[1] < path[-1]:
                return path
        else:
            for v in sorted(neighbors[path[-1]] - set(path)):
                if v > path[0]:
                    cycle = extend(path + [v], length)
                    if cycle:
                        return cycle

    for length in range(n, 2, -1):
        for start in range(n - length + 1):
            cycle = extend([start], length)
            if cycle:
                return cycle
    raise ValueError('Graph has no cycle')


def template(kind, vertices):
    if kind == 2:
        hub, *rim = vertices
        return boundary_edges(rim) | {tuple(sorted((hub, v))) for v in rim}
    pairs = {tuple(sorted(pair)) for pair in itertools.combinations(vertices, 2)}
    if kind == 1:
        pairs -= {tuple(sorted(pair)) for pair in zip(vertices[::2], vertices[1::2])}
    return pairs


def targeted(seed):
    rng = random.Random(seed)
    n = 7 + seed % 4
    order = list(range(n))
    rng.shuffle(order)
    sizes = (4, 6, 5)
    kind = seed % 3
    used = sizes[kind]
    edges = template(kind, order[:used])
    while used < n:
        kind = rng.randrange(3)
        fresh = min(sizes[kind] - 2, n - used)
        if sizes[kind] - fresh > used:
            kind = 0
            fresh = min(2, n - used)
        shared = rng.sample(order[:used], sizes[kind] - fresh)
        edges |= template(kind, shared + order[used:used + fresh])
        used += fresh
    for pair in itertools.combinations(range(n), 2):
        if len(edges) >= 26:
            break
        if pair not in edges and rng.random() < 0.15:
            edges.add(pair)
    return sorted(edges), longest_cycle(n, edges)


def gray_changes(size, limit):
    """Indices flipped in consecutive words of a reflected binary Gray code."""
    for i in range(1, min(1 << size, limit)):
        yield (i & -i).bit_length() - 1


def exact_fill(rows, cycle, triangle_count):
    fill, kernel = prior.gf2_solve(rows, [(cycle >> i) & 1 for i in range(len(rows))],
                                  triangle_count)
    if fill is None:
        return None
    best = fill.bit_count()
    for index in gray_changes(len(kernel), 1 << len(kernel)):
        fill ^= kernel[index]
        best = min(best, fill.bit_count())
    return best


def certificate_family(edges, rows, cycle, restricted):
    forest = prior.spanning_forest(edges)
    free = [i for i in range(len(edges)) if i not in forest]
    limit = 2048 if restricted else 1 << len(free)
    candidates = {}
    phi = support = 0
    for index in gray_changes(len(free), limit):
        e = free[index]
        phi ^= 1 << e
        support ^= rows[e]
        if support and (phi & cycle).bit_count() % 2:
            candidates.setdefault(support, phi)
    minimal = {}
    for d in sorted(candidates, key=lambda mask: (mask.bit_count(), mask)):
        if not any(sub & d == sub for sub in minimal):
            minimal[d] = candidates[d]
    return minimal, min(1 << len(free), limit)


def packing(family, triangles, cycle):
    masks = list(family)
    if not masks:
        return []
    indices, offsets = [], [0]
    for mask in masks:
        indices.extend(prior.bits(mask))
        offsets.append(len(indices))
    capacity = csc_matrix((np.ones(len(indices)), indices, offsets),
                          shape=(len(triangles), len(masks)))
    result = solve_milp(-np.ones(len(masks)), integrality=np.ones(len(masks)),
                        bounds=Bounds(0, 1), constraints=LinearConstraint(capacity, 0, 1),
                        options={'time_limit': 60, 'mip_rel_gap': 0.0})
    if result.status != 0:
        raise Incomplete(f'PACK ILP status {result.status}: {result.message}')
    chosen = [d for d, x in zip(masks, result.x) if x > 0.5]
    if abs(result.fun + len(chosen)) > 1e-6:
        raise Incomplete('PACK objective disagrees with certificates')
    used = 0
    for d in chosen:
        p = family[d]
        check = sum(((t & p).bit_count() % 2) << i for i, t in enumerate(triangles))
        if not d or check != d or (cycle & p).bit_count() % 2 != 1 or used & d:
            raise Incomplete('Invalid packing certificate')
        used |= d
    return [family[d] for d in chosen]


def score(edges, cycle, restricted=False):
    check_memory()
    edges, idx, _, triangles = prior.flag_complex(edges)
    c = prior.cycle_mask(idx, cycle)
    rows = prior.edge_rows(len(edges), triangles)
    opt = exact_fill(rows, c, len(triangles))
    status, objective, fill = prior.fill_milp(len(edges), triangles, c)
    if status not in (0, 2):
        raise Incomplete(f'OPT ILP status {status}')
    if objective != opt or (status == 2) != (opt is None):
        raise Incomplete('Fill MILP and coset enumeration disagree')
    record = dict(opt=opt, edges_count=len(edges), triangles=len(triangles))
    if opt is None:
        phi = prior.infeasibility_certificate(len(edges), triangles, c)
        if phi is None or not prior.verify_infeasibility_certificate(phi, triangles, c):
            raise Incomplete('Invalid unfillability certificate')
        return dict(record, infeasibility_phi=phi)
    if fill.bit_count() != opt or not prior.verify_fill(fill, triangles, c):
        raise Incomplete('Invalid MILP fill')
    family, visits = certificate_family(edges, rows, c, restricted)
    phis = packing(family, triangles, c)
    if len(phis) > opt:
        raise Incomplete('Packing violates weak duality')
    key = 'pack_lower_bound' if restricted else 'pack'
    return dict(record, **{key: len(phis)}, fill_mask=fill, packing_phis=phis,
                minimal_supports=len(family), cochains_visited=visits)


def gap(row):
    return row.get('pack') is not None and row['pack'] < row['opt']


def save(path, data):
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + '\n')


def minimize(witness, art):
    edges = list(map(tuple, witness['edges']))
    cycle = witness['cycle']
    trace = []
    while True:
        for edge in sorted(set(edges) - boundary_edges(cycle)):
            reduced = [e for e in edges if e != edge]
            row = score(reduced, cycle)
            trace.append(dict(removed=edge, opt=row['opt'], pack=row.get('pack')))
            if gap(row):
                edges = reduced
                witness = dict(row, edges=edges, cycle=cycle)
                break
        else:
            break
    if verify(edges, cycle) != (witness['opt'], witness['pack']):
        raise Incomplete('Independent minimized witness verification failed')
    save(art / 'deletions.json', trace)
    save(art / 'minimal.json', witness)
    return witness


def load_historical(path):
    with path.open() as stream:
        rows = (json.loads(line) for line in stream)
        return {row['name']: (row['OPT_brute'], row.get('B_coc'))
                for row in rows if row['domain'] == 'exhaustive'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--historical-cases', type=Path,
                        help='wkg.27 cases.jsonl for per-instance comparison')
    parser.add_argument('--result', type=Path, default=HERE / 'result.json')
    args = parser.parse_args()
    art = Path(os.environ['MATHGRAPH_ARTIFACT_DIR']).resolve()
    art.mkdir(parents=True, exist_ok=True)
    stream = (art / 'cases.jsonl').open('x', buffering=1)
    start = time.monotonic()

    def expired(*_):
        raise Incomplete('3,600 s wall budget exhausted')

    signal.signal(signal.SIGALRM, expired)
    signal.alarm(3600)
    try:
        _, hard = resource.getrlimit(resource.RLIMIT_AS)
        resource.setrlimit(resource.RLIMIT_AS, (MEMORY, hard))
        memory_policy = 'RLIMIT_AS plus peak RSS'
    except (OSError, ValueError) as exc:
        memory_policy = f'peak RSS checks; RLIMIT_AS unavailable: {exc}'
    historical_path = args.historical_cases
    if historical_path is None:
        local = HERE.parents[2] / '.gc/artifacts/mathgraph-wkg.27/local-l4rvk2/results/cases.jsonl'
        if local.is_file():
            historical_path = local
    historical = load_historical(historical_path) if historical_path else None
    old = Counter()
    counts_a, labeled, counts_b = Counter(), Counter(), Counter()
    strata_rows = []
    result = dict(protocol_sha256=digest(HERE / 'preregistration.md'),
                  code_sha256={p.name if p != PARENT else 'wkg-27/run.py': digest(p)
                               for p in (Path(__file__), HERE / 'verify.py', PARENT)},
                  revision=prior.git('rev-parse', 'HEAD'), python=platform.python_version(),
                  platform=platform.platform(), scipy=scipy.__version__, numpy=np.__version__,
                  memory_enforcement=memory_policy, seconds_limit=3600, memory_bytes=MEMORY,
                  solver_threads=1, solver_limit_s=60, processes=1, large_graph_cap=2048,
                  reproduction='MATHGRAPH_ARTIFACT_DIR="$(mktemp -d)" uv run --offline --with scipy==1.18.1 python experiments/cloud50/wkg-27-duality/run.py',
                  historical_cases_sha256=digest(historical_path) if historical_path else None,
                  timeouts=0)
    a_total = sum(1 << (n * (n - 1) // 2 - length) for n, length, _ in strata())
    labeled_total = sum(m << (n * (n - 1) // 2 - length) for n, length, m in strata())
    witness = None
    current = None

    def log(row):
        stream.write(json.dumps(row, separators=(',', ':')) + '\n')

    def category(row):
        if row['opt'] is None:
            return 'unfillable'
        if 'pack_lower_bound' in row:
            return 'lower_bound'
        return 'gap' if gap(row) else 'tight'

    try:
        if result['protocol_sha256'] != PROTOCOL:
            raise Incomplete('Preregistration hash mismatch')
        for n, length, weight in strata():
            counts = Counter()
            for name, edges, cycle in exhaustive(n, length):
                current = dict(domain='A', name=name, multiplicity=weight)
                row = score(edges, cycle)
                if (n, length) in OLD_STRATA:
                    if historical is not None and historical.get(name) != (row['opt'], row.get('pack')):
                        raise Incomplete(f'Historical case mismatch: {name}')
                    old[category(row)] += 1
                log(dict(current, **row))
                outcome = category(row)
                counts[outcome] += 1
                counts_a[outcome] += 1
                labeled[outcome] += weight
                if gap(row) and witness is None:
                    witness = dict(row, edges=edges, cycle=cycle, source=name)
            strata_rows.append(dict(n=n, length=length, multiplicity=weight, **counts))
            print(f'A n={n} L={length}: {sum(counts.values())} scored', flush=True)
        if old != {'tight': 1083, 'unfillable': 549} or (historical is not None and len(historical) != 1632):
            raise Incomplete('Historical subset reproduction failed')
        if witness is None:
            for seed in range(256):
                edges, cycle = targeted(seed)
                current = dict(domain='B', seed=seed, edges=edges, cycle=cycle)
                try:
                    row = score(edges, cycle, restricted=len(edges) > 22)
                except Incomplete as exc:
                    if 'ILP status 1' not in str(exc):
                        raise
                    result['timeouts'] += 1
                    counts_b['timeout'] += 1
                    log(dict(current, error=str(exc)))
                    continue
                log(dict(current, **row))
                counts_b[category(row)] += 1
                if gap(row):
                    witness = dict(row, edges=edges, cycle=cycle, seed=seed)
                    break
                if seed % 32 == 31:
                    print(f'B: {seed + 1} scored', flush=True)
        if witness:
            current = dict(domain='minimization')
            save(art / 'original.json', witness)
            if verify(witness['edges'], witness['cycle']) != (witness['opt'], witness['pack']):
                raise Incomplete('Independent original witness verification failed')
            result['witness'] = minimize(witness, art)
            result['original_witness'] = witness
        check_memory()
        result['verdict'] = 'FALSIFIED' if witness else 'EXHAUSTIVE PASS'
    except (Incomplete, MemoryError) as exc:
        result.update(verdict='INCONCLUSIVE', stopped_at=current, error=str(exc) or 'MemoryError')
        result['timeouts'] += int('ILP status 1' in str(exc))
        if current:
            log(dict(current, error=result['error']))
    finally:
        signal.alarm(0)
        stream.close()
    result.update(A=dict(fixed_cycle=counts_a, labeled_pairs=labeled, strata=strata_rows,
                         fixed_cycle_total=a_total, labeled_total=labeled_total,
                         unprocessed=a_total - counts_a.total(),
                         unprocessed_labeled=labeled_total - labeled.total()),
                  historical=old, B=dict(counts=counts_b, total=256, unprocessed=256-counts_b.total()),
                  peak_rss_bytes=prior.peak_rss(), elapsed_s=time.monotonic()-start,
                  cases_sha256=digest(art / 'cases.jsonl'))
    save(args.result, result)
    print(result['verdict'], flush=True)


if __name__ == '__main__':
    main()

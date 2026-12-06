"""Exact weighted fill versus odd-certificate packing (mathgraph-0ud)."""
import os

for variable in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS',
                 'MKL_NUM_THREADS', 'BLIS_NUM_THREADS'):
    os.environ[variable] = '1'

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
import hashlib
import importlib.util
from itertools import combinations
import json
from pathlib import Path
import platform
import random
import resource
import signal
import subprocess
import time
import warnings

import networkx as nx
from networkx.generators.atlas import ATLAS_FILE
import numpy as np
import scipy
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import csc_matrix, eye, hstack

from verify import bits, geometry, q6_minor, verify_case, verify_minor

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent / 'wkg-27' / 'run.py'
spec = importlib.util.spec_from_file_location('wkg27', PARENT)
prior = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)
PROTOCOL = '809ef99051870e12a57bb6fa80012bc636412afff961a1aff391c0417d8ac984'
MEMORY = 8 * 1024 ** 3
WALL = 3 * 60 * 60


class Incomplete(Exception):
    pass


class SolverLimit(Incomplete):
    pass


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def memory_check():
    if prior.peak_rss() >= MEMORY:
        raise Incomplete('8 GiB peak RSS budget exhausted')


def set_memory_limit():
    try:
        soft, hard = resource.getrlimit(resource.RLIMIT_AS)
        limit = min([MEMORY] + [x for x in (soft, hard) if x != resource.RLIM_INFINITY])
        resource.setrlimit(resource.RLIMIT_AS, (limit, hard))
    except (ValueError, OSError) as exc:
        return f'peak RSS checks only: {type(exc).__name__}: {exc}'
    return f'RLIMIT_AS {limit} bytes and peak RSS checks'


def solve(name, obj, upper, constraint):
    memory_check()
    with warnings.catch_warnings():
        warnings.filterwarnings('ignore', message='Unrecognized options detected.*threads')
        result = milp(obj, integrality=np.ones(len(obj)), bounds=Bounds(0, upper),
                      constraints=constraint, options={'threads': 1, 'time_limit': 60,
                                                       'mip_rel_gap': 0.0})
    memory_check()
    if result.status == 1:
        raise SolverLimit(f'{name} status {result.status}: {result.message}')
    if result.status != 0 or result.mip_gap != 0:
        raise Incomplete(f'{name} status {result.status}: {result.message}')
    rounded = np.rint(result.x).astype(np.int64)
    if np.max(np.abs(result.x - rounded)) > 1e-6 or abs(result.fun - obj @ rounded) > 1e-6:
        raise Incomplete(f'{name} solution disagrees with decoded integers')
    return rounded


def cycles_of(graph):
    def canonical(c):
        start = c.index(min(c))
        c = tuple(c[start:] + c[:start])
        return min(c, (c[0], *reversed(c[1:])))

    return sorted({canonical(c) for c in nx.simple_cycles(graph) if len(c) >= 3})


def msz_key(n, edges, cycle):
    order = (*cycle, *sorted(set(range(n)) - set(cycle)))
    position = {v: i for i, v in enumerate(order)}
    ring = {tuple(sorted((i, (i + 1) % len(cycle)))) for i in range(len(cycle))}
    extra = sorted(set(combinations(range(n), 2)) - ring)
    relabeled = {tuple(sorted((position[a], position[b]))) for a, b in edges}
    mask = sum(1 << i for i, pair in enumerate(extra) if pair in relabeled)
    return f'K{n}_C{len(cycle)}_{mask}'


def weights_of(n, edges, cycle, m):
    case_bytes = json.dumps([n, edges, cycle], separators=(',', ':')).encode('ascii')
    case_hash = int.from_bytes(hashlib.sha256(case_bytes).digest(), 'big')
    if m <= 10:
        for mask in range(1 << m):
            yield 'binary_exhaustive', mask, tuple(mask >> i & 1 for i in range(m))
    for alphabet, arm in ((2, 'binary_sample'), (3, 'ternary_sample')):
        if alphabet == 2 and m <= 10:
            continue
        for seed in range(64):
            rng = random.Random(seed ^ case_hash)
            yield arm, seed, tuple(rng.randrange(alphabet) for _ in range(m))


@dataclass
class Counts:
    planned: Counter
    reached: Counter
    by_n: dict

    @classmethod
    def create(cls):
        return cls(Counter(), Counter(), defaultdict(Counter))


class Complex:
    def __init__(self, n, edges):
        self.n = n
        self.edges, self.index, self.triangles, self.columns = prior.flag_complex(edges)
        self.rows = prior.edge_rows(len(self.edges), self.columns)
        self.m = len(self.triangles)
        self.cochains = None
        self.brute = None
        self.fill_matrix = None

    def particular(self, c, allowed=None):
        rows = self.rows if allowed is None else [row & allowed for row in self.rows]
        solution, _ = prior.gf2_solve(rows, [c >> j & 1 for j in range(len(rows))], self.m)
        return solution

    def fill_model(self, c, weights):
        if self.fill_matrix is None:
            starts, indices = [0], []
            for column in self.columns:
                indices.extend(bits(column))
                starts.append(len(indices))
            nrows = len(self.rows)
            incidence = csc_matrix((np.ones(len(indices)), indices, starts),
                                   shape=(nrows, self.m))
            self.fill_matrix = hstack((incidence, -2 * eye(nrows)), format='csc')
        rhs = np.array([c >> j & 1 for j in range(len(self.rows))])
        slack_bounds = [(row.bit_count() - b) // 2 for row, b in zip(self.rows, rhs)]
        objective = np.array([*weights, *([0] * len(rhs))], dtype=float)
        solution = solve('OPT MILP', objective, [1] * self.m + slack_bounds,
                         LinearConstraint(self.fill_matrix, rhs, rhs))
        return sum(1 << j for j, x in enumerate(solution[:self.m]) if x)

    def fill_subsets(self, c):
        if self.brute is None:
            table = defaultdict(list)
            boundaries = [0]
            for column in self.columns:
                boundaries += [boundary ^ column for boundary in boundaries]
            for mask, boundary in enumerate(boundaries):
                table[boundary].append(mask)
            self.brute = table
        return self.brute[c]

    def odd_supports(self, c):
        if self.cochains is None:
            forest = prior.spanning_forest(self.edges)
            free = [j for j in range(len(self.edges)) if j not in forest]
            supports = {}
            d = phi = 0
            for k in range(1, 1 << len(free)):
                j = free[(k & -k).bit_length() - 1]
                d ^= self.rows[j]
                phi ^= 1 << j
                if d:
                    supports.setdefault(d, phi)
            minimal = {}
            for d in sorted(supports, key=lambda mask: (mask.bit_count(), mask)):
                if not any(d & small == small for small in minimal):
                    minimal[d] = supports[d]
            self.cochains = minimal
        return [(d, phi) for d, phi in self.cochains.items() if (phi & c).bit_count() % 2]

    def packing_model(self, allowed, weights):
        offsets, indices, upper = [0], [], []
        for d, _ in allowed:
            coords = list(bits(d))
            indices.extend(coords)
            offsets.append(len(indices))
            upper.append(min(weights[j] for j in coords))
        incidence = csc_matrix((np.ones(len(indices)), indices, offsets),
                               shape=(self.m, len(allowed)))
        solution = solve('PACK ILP', -np.ones(len(allowed)), upper,
                         LinearConstraint(incidence, 0, weights))
        return [phi for (_, phi), multiplicity in zip(allowed, solution)
                for _ in range(multiplicity)]

    def score(self, c, family, weights):
        ones = sum(1 << j for j, w in enumerate(weights) if w == 1)
        twos = sum(1 << j for j, w in enumerate(weights) if w == 2)
        zero = ((1 << self.m) - 1) ^ (ones | twos)
        allowed = [(d, phi) for d, phi in family if not d & zero]

        def cost(mask):
            return (mask & ones).bit_count() + 2 * (mask & twos).bit_count()

        if allowed:
            fill = self.fill_model(c, weights)
            phis = self.packing_model(allowed, weights)
            method = 'both_milps'
        else:
            fill = self.particular(c, zero)
            if fill is None or fill & ~zero:
                raise Incomplete('No positive-capacity certificate but also no zero-cost fill')
            phis = []
            method = 'zero_cost_certificate'
        opt = cost(fill)
        if self.m < 14 and opt != min(map(cost, self.fill_subsets(c))):
            raise Incomplete('Fill MILP or zero-cost presolve disagrees with exhaustive subsets')
        if not prior.verify_fill(fill, self.columns, c):
            raise Incomplete('Invalid fill boundary')
        loads = Counter()
        for phi in phis:
            d = sum(1 << j for j, col in enumerate(self.columns) if (col & phi).bit_count() % 2)
            if not d or (phi & c).bit_count() % 2 != 1:
                raise Incomplete('Invalid odd certificate')
            loads.update(bits(d))
        if any(loads[j] > w for j, w in enumerate(weights)) or len(phis) > opt:
            raise Incomplete('Packing exceeds capacity or violates weak duality')
        return dict(opt=opt, pack=len(phis), fill_mask=fill, packing_phis=phis,
                    method=method, minimal_supports=len(family), allowed_supports=len(allowed))


def domain(counts):
    cases = []
    atlas = nx.graph_atlas_g()
    expected = {0: 1, 1: 1, 2: 2, 3: 4, 4: 11, 5: 34, 6: 156, 7: 1044}
    if Counter(len(g) for g in atlas) != expected:
        raise Incomplete('Unexpected graph atlas size')
    for index, graph in enumerate(atlas):
        g = Complex(len(graph), graph.edges())
        memory_check()
        counts.planned['graphs'] += 1
        plans = []
        for cycle in cycles_of(graph):
            c = prior.cycle_mask(g.index, cycle)
            fillable = g.particular(c) is not None
            plans.append((cycle, c, fillable))
            counts.planned['cycles'] += 1
            counts.by_n[g.n]['cycles'] += 1
            if g.n <= 6:
                counts.planned['unit_baseline'] += 1
            if not fillable:
                counts.planned['unfillable_cycles'] += 1
                continue
            counts.by_n[g.n]['fillable_cycles'] += 1
            counts.planned['fillable_cycles'] += 1
            if g.m <= 10:
                counts.planned['binary_exhaustive'] += 1 << g.m
            else:
                counts.planned['binary_sample'] += 64
            counts.planned['ternary_sample'] += 64
        cases.append((index, g, plans))
    return cases


def witness(g, cycle, weights, record):
    return dict(record, n=g.n, edges=g.edges, cycle=cycle, triangles=g.triangles, weights=weights)


def evaluate(g, cycle, weights):
    c = prior.cycle_mask(g.index, cycle)
    if g.particular(c) is None:
        return None
    return witness(g, cycle, weights, g.score(c, g.odd_supports(c), weights))


def gap(row):
    return row is not None and row['pack'] < row['opt']


def minimize(original, save_progress):
    current = original
    cycle = current['cycle']
    n = current['n']
    boundary_edges = {tuple(sorted((v, cycle[i - 1]))) for i, v in enumerate(cycle)}
    while True:
        weights = dict(zip(current['triangles'], current['weights']))
        for edge in current['edges']:
            if edge in boundary_edges:
                continue
            g = Complex(n, (e for e in current['edges'] if e != edge))
            trial = evaluate(g, cycle, tuple(weights[t] for t in g.triangles))
            if gap(trial):
                current = trial
                save_progress(current)
                break
        else:
            g = Complex(n, current['edges'])
            for j, w in enumerate(current['weights']):
                if w == 0:
                    continue
                trial_weights = list(current['weights'])
                trial_weights[j] -= 1
                trial = evaluate(g, cycle, tuple(trial_weights))
                if gap(trial):
                    current = trial
                    save_progress(current)
                    break
            else:
                return current


def write_json(path, value):
    path.write_text(json.dumps(value, sort_keys=True, indent=2) + '\n')


def run(scores, art, counts, baseline_path, result):
    baseline = {}
    with baseline_path.open() as source:
        for line in source:
            row = json.loads(line)
            if row['domain'] == 'A':
                baseline[row['name']] = row
    if len(baseline) != 7917:
        raise Incomplete('Expected all 7,917 fixed-cycle msz baseline rows')
    cases = domain(counts)
    print(f'Planned {dict(counts.planned)}', flush=True)
    for index, g, plans in cases:
        if g.n > 6:
            break
        for cycle, c, fillable in plans:
            key = msz_key(g.n, g.edges, cycle)
            ref = baseline[key]
            row = {'opt': None, 'pack': None}
            if fillable:
                row = g.score(c, g.odd_supports(c), (1,) * g.m)
            if (row['opt'], row['pack']) != (ref['opt'], ref.get('pack')):
                raise Incomplete(f'Unit baseline disagreement at atlas={index} cycle={cycle} {key}')
            counts.reached['unit_baseline'] += 1
            counts.reached['unit_baseline_fillable' if fillable else 'unit_baseline_unfillable'] += 1
            scores.write(json.dumps(dict(row, atlas=index, cycle=cycle, arm='unit_baseline',
                                         msz=key), separators=(',', ':')) + '\n')
    scores.flush()
    print(f'Unit control {dict(counts.reached)}', flush=True)
    for index, g, plans in reversed(cases):
        if plans and index % 25 == 0:
            print(f'Atlas {index}: {sum(counts.reached[a] for a in ("binary_exhaustive", "binary_sample", "ternary_sample"))} weighted scores', flush=True)
        for cycle, c, fillable in plans:
            if not fillable:
                continue
            result['last_weighted_case'] = {'atlas': index, 'cycle': cycle}
            family = g.odd_supports(c)
            cache = {}
            for arm, draw, weights in weights_of(g.n, g.edges, cycle, g.m):
                if weights not in cache:
                    cache[weights] = g.score(c, family, weights)
                    counts.reached[cache[weights]['method']] += 1
                else:
                    counts.reached['reused'] += 1
                row = cache[weights]
                scored = dict(row, atlas=index, cycle=cycle, arm=arm, draw=draw, weights=weights)
                scores.write(json.dumps(scored, separators=(',', ':')) + '\n')
                counts.reached[arm] += 1
                if not gap(row):
                    continue
                scores.flush()
                original = witness(g, cycle, weights, scored)
                write_json(art / 'candidate.json', original)
                independently_verified = verify_case(original)
                result['verdict'] = 'FALSIFIED'
                result['first_gap'] = scored
                print(f'Independent strict gap: atlas {index}, {cycle}, {arm} {draw}', flush=True)
                evidence = {'original': original, 'minimized': original,
                            'independent': {'original': independently_verified,
                                            'minimized': independently_verified},
                            'q6_minor': {'status': 'pending'},
                            'minimization': 'pending'}
                path = art / 'witness.json'
                write_json(path, evidence)
                def save_progress(current):
                    write_json(art / 'minimization-progress.json', current)
                try:
                    reduced = minimize(original, save_progress)
                    evidence['independent']['minimized'] = verify_case(reduced)
                    evidence['minimized'] = reduced
                    evidence['minimization'] = 'locally minimal'
                    result['minimized_gap'] = {key: reduced[key] for key in
                                               ('n', 'edges', 'cycle', 'triangles', 'weights',
                                                'opt', 'pack', 'fill_mask', 'packing_phis')}
                    final = Complex(reduced['n'], reduced['edges'])
                    bound = prior.cycle_mask(final.index, reduced['cycle'])
                    active = sum(1 << j for j, w in enumerate(reduced['weights']) if w)
                    masks = [d for d, _ in final.odd_supports(bound) if d & active == d]
                    minor = q6_minor(masks, reduced['weights'])
                    verify_minor(reduced, minor)
                    evidence['q6_minor'] = minor
                    result['q6_minor'] = minor
                finally:
                    write_json(path, evidence)
                return
            counts.reached['weighted_cycles_completed'] += 1
    for arm in ('unit_baseline', 'binary_exhaustive', 'binary_sample', 'ternary_sample'):
        if counts.reached[arm] != counts.planned[arm]:
            raise Incomplete(f'Uncovered scores in {arm}')
    result['verdict'] = 'EXHAUSTIVE PASS'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--msz-cases', type=Path, required=True)
    parser.add_argument('--result', type=Path, default=HERE / 'result.json')
    args = parser.parse_args()
    art = Path(os.environ['MATHGRAPH_ARTIFACT_DIR'])
    art.mkdir(parents=True, exist_ok=True)
    protocol = digest(HERE / 'preregistration.md')
    if protocol != PROTOCOL:
        raise SystemExit('Preregistration hash mismatch')
    if scipy.__version__ != '1.18.1' or nx.__version__ != '3.7':
        raise SystemExit('Expected SciPy 1.18.1 and NetworkX 3.7')
    if args.result.exists() or (art / 'cases.jsonl').exists():
        raise SystemExit('Use fresh paths for result.json and cases.jsonl')
    pinned = dict(source_revision=subprocess.check_output(
        ['git', 'rev-parse', 'HEAD'], cwd=HERE, text=True).strip(),
        protocol_sha256=protocol, script_sha256=digest(Path(__file__)),
        verifier_sha256=digest(HERE / 'verify.py'), parent_code_sha256=digest(PARENT),
        msz_cases_sha256=digest(args.msz_cases), atlas_sha256=digest(Path(ATLAS_FILE)),
        python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
        networkx=nx.__version__, platform=platform.platform())
    with (art / 'protocol.json').open('x') as fp:
        json.dump(pinned, fp, sort_keys=True, indent=2)
        fp.write('\n')
    print(f'Frozen preregistration {protocol}', flush=True)
    started = time.monotonic()
    result = dict(pinned, verdict='INCONCLUSIVE', solver_timeouts=0,
                  processes=1, solver_threads=1, wall_limit_s=WALL, ilp_limit_s=60,
                  memory_limit_bytes=MEMORY, memory_enforcement=set_memory_limit())
    counts = Counts.create()

    def stop(_signum, _frame):
        raise Incomplete('3 h wall budget exhausted')

    signal.signal(signal.SIGALRM, stop)
    signal.alarm(WALL)
    try:
        with (art / 'cases.jsonl').open('x') as scores:
            run(scores, art, counts, args.msz_cases, result)
    except (Incomplete, AssertionError, KeyError) as exc:
        if isinstance(exc, SolverLimit):
            result['solver_timeouts'] += 1
        result['reason'] = f'{type(exc).__name__}: {exc}'
        print(result['reason'], flush=True)
    finally:
        signal.alarm(0)
        result.update(planned=dict(counts.planned), reached=dict(counts.reached),
                      atlas_by_n=dict(counts.by_n), elapsed_s=round(time.monotonic() - started, 3),
                      peak_rss_bytes=prior.peak_rss())
        with args.result.open('x') as fp:
            json.dump(result, fp, sort_keys=True, indent=2)
            fp.write('\n')
        print(result['verdict'], flush=True)
    return int(result['verdict'] == 'INCONCLUSIVE')


if __name__ == '__main__':
    raise SystemExit(main())

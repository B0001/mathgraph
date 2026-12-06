"""Exhaustive unit-weight triangle fill experiment for mathgraph-gx8."""
import argparse
from collections import Counter
import importlib.util
from itertools import combinations
import json
import os
from pathlib import Path
import platform
import resource
import signal
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PROTOCOL = '57954b0ca68c9fd16238fc60eacba503e7e853b0c2656965da1a2aaabb146d4a'
WALL = 10800
MEMORY = 8 * 1024**3
HISTORICAL = ROOT / '.gc/artifacts/mathgraph-msz/host-B7rCysHq/cases.jsonl'


def load(name, directory, filename):
    spec = importlib.util.spec_from_file_location(name, HERE.parent / directory / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


w8j = load('w8j_unit7', 'wkg-27-joint', 'run.py')  # Sets BLAS threads before NumPy loads.
minor = load('minor_unit7', 'wkg-27-weighted', 'verify.py')
msz, prior, Incomplete = w8j.msz, w8j.prior, w8j.Incomplete
import networkx as nx
from networkx.generators.atlas import ATLAS_FILE


def require(condition, reason):
    if not condition:
        raise Incomplete(reason)


def canonical(cycle):
    i = cycle.index(min(cycle))
    rotated = tuple(cycle[i:]) + tuple(cycle[:i])
    return min(rotated, (rotated[0], *rotated[:0:-1]))


def orbit(cycle, automorphisms):
    images = {}
    for perm in automorphisms:
        image = canonical(tuple(perm[v] for v in cycle))
        images.setdefault(image, perm)
    return images


def historical_key(n, edges, cycle):
    order = (*cycle, *sorted(set(range(n)) - set(cycle)))
    relabeled = {tuple(sorted((order.index(a), order.index(b)))) for a, b in edges}
    ring = msz.boundary_edges(tuple(range(len(cycle))))
    extra = sorted(set(combinations(range(n), 2)) - ring)
    mask = sum(1 << i for i, pair in enumerate(extra) if pair in relabeled)
    return f'K{n}_C{len(cycle)}_{mask}'


class Geometry:
    def __init__(self, edges):
        self.edges, self.index, self.triples, self.columns = prior.flag_complex(edges)
        self.rows = prior.edge_rows(len(self.edges), self.columns)
        self.triangle_index = {t: i for i, t in enumerate(self.triples)}

    def score(self, cycle, statuses):
        c = prior.cycle_mask(self.index, cycle)
        opt = msz.exact_fill(self.rows, c, len(self.columns))
        status, cost, fill = prior.fill_milp(len(self.edges), self.columns, c)
        statuses[f'fill_{status}'] += 1
        require(status == (2 if opt is None else 0) and cost == opt,
                f'fill disagreement: coset {opt}, MILP status {status}, value {cost}')
        if opt is None:
            phi = prior.infeasibility_certificate(len(self.edges), self.columns, c)
            return dict(opt=None, pack=None, obstruction=phi)
        for k in range(opt, 0, -1):
            status, phis = w8j.joint(self.edges, self.columns, c, len(cycle), k)
            statuses[f'joint_{status}'] += 1
            if status == 0:
                return dict(opt=opt, pack=k, fill=fill, phis=phis)
            require(status == 2, f'joint J({k}) returned status {status}')
        raise Incomplete('No odd cochain on a fillable cycle')

    def transport(self, row, perm):
        def move(mask, simplices, index):
            return sum(1 << index[tuple(sorted(perm[v] for v in simplices[i]))]
                       for i in prior.bits(mask))

        if row['opt'] is None:
            return dict(row, obstruction=move(row['obstruction'], self.edges, self.index))
        return dict(row, fill=move(row['fill'], self.triples, self.triangle_index),
                    phis=[move(p, self.edges, self.index) for p in row['phis']])

    def check(self, cycle, row):
        c = prior.cycle_mask(self.index, cycle)
        if row['opt'] is None:
            phi = row['obstruction']
            require(phi is not None and prior.verify_infeasibility_certificate(phi, self.columns, c),
                    'Invalid infeasibility certificate')
        else:
            require(row['fill'].bit_count() == row['opt']
                    and prior.verify_fill(row['fill'], self.columns, c), 'Invalid fill')
            require(len(row['phis']) == row['pack']
                    and w8j.valid_collection(row['phis'], self.columns, c), 'Invalid packing')


def load_baseline(path):
    if path is None:
        return None
    expected = json.loads((HERE.parent / 'wkg-27-duality/result.json').read_text())
    require(msz.digest(path) == expected['cases_sha256'], 'Historical case log hash mismatch')
    with path.open() as stream:
        return {r['name']: (r['opt'], r.get('pack')) for r in map(json.loads, stream)
                if r['domain'] == 'A'}


def reduce_gap(original, art, statuses):
    current = original
    trace = []
    while True:
        edges, cycle = current['edges'], current['cycle']
        for e in sorted(set(edges) - msz.boundary_edges(cycle)):
            g = Geometry([pair for pair in edges if pair != e])
            row = g.score(cycle, statuses)
            g.check(cycle, row)
            trace.append(dict(deleted=e, opt=row['opt'], pack=row['pack']))
            if msz.gap(row):
                current = dict(row, edges=g.edges, n=original['n'], cycle=cycle)
                break
        else:
            break
    require(msz.verify(edges, cycle) == (current['opt'], current['pack']),
            'Independent minimized witness disagreement')
    msz.save(art / 'minimal.json', current)
    msz.save(art / 'deletions.json', trace)
    _, columns, c = minor.geometry(current['n'], edges, cycle)
    unit = [1] * len(columns)
    masks = minor.all_admissible_supports(len(edges), columns, c, unit)
    q6 = minor.q6_minor(masks, unit)
    minor.verify_minor(current, q6)
    msz.save(art / 'q6.json', q6)
    return dict(minimal=current, q6_minor=q6, deletion_trials=len(trace))


def scan(result, art, log, baseline, witness_edges):
    atlas = nx.graph_atlas_g()
    require(len(atlas) == 1253 and sum(len(g) == 7 for g in atlas) == 1044,
            'Unexpected atlas counts')
    index_0ud, = (i for i, g in enumerate(atlas) if len(g) == 7
                  and g.number_of_edges() == len(witness_edges)
                  and nx.is_isomorphic(g, nx.Graph(witness_edges)))
    targets = {index_0ud: '0ud_minimized', 1252: 'K7'}
    require(len(atlas[1252]) == 7 and atlas[1252].number_of_edges() == 21, 'Expected K7')
    sizes, targets_done = result['by_n'], result['controls']
    statuses = result['solver_status']
    for i, graph in enumerate(atlas):
        target = targets.get(i)
        if 'gap' in result and not target:
            continue
        n = len(graph)
        counts = sizes.setdefault(str(n), Counter())
        if 'gap' not in result:
            counts['graphs_entered'] += 1
        cycles = sorted(canonical(c) for c in nx.simple_cycles(graph) if len(c) >= 3)
        require(len(cycles) == len(set(cycles)), 'Duplicate cycle')
        if not cycles:
            continue
        geom = Geometry(graph.edges)
        automorphisms = [tuple(p[v] for v in range(n))
                         for p in nx.isomorphism.GraphMatcher(graph, graph).isomorphisms_iter()]
        cache = {}
        if target:
            targets_done[target] = dict(atlas=i, planned=len(cycles), counts=Counter())
        for cycle in cycles:
            control_only = 'gap' in result
            if control_only and not target:
                break
            result['last_case'] = dict(atlas=i, cycle=cycle)
            require(prior.peak_rss() < MEMORY, 'Peak RSS exceeded 8 GiB')
            if cycle in cache:
                rep, perm, source = cache.pop(cycle)
                row = geom.transport(source, perm)
            else:
                row = geom.score(cycle, statuses)
                geom.check(cycle, row)
                rep, perm = cycle, tuple(range(n))
                for image, mapping in orbit(cycle, automorphisms).items():
                    if image != cycle:
                        require(image > cycle and image not in cache, 'Overlapping cycle orbits')
                        cache[image] = cycle, mapping, row
            geom.check(cycle, row)
            if n <= 6:
                if baseline is None:
                    ref = msz.score(geom.edges, cycle)
                    expected = ref['opt'], ref.get('pack')
                else:
                    expected = baseline[historical_key(n, geom.edges, cycle)]
                require((row['opt'], row['pack']) == expected, 'msz baseline disagreement')
                result['msz_comparisons'] += 1
            outcome = 'unfillable' if row['opt'] is None else 'gap' if msz.gap(row) else 'equal'
            record = dict(atlas=i, cycle=cycle, rep=rep, permutation=perm,
                          control_only=control_only, **row)
            log.write(json.dumps(record, separators=(',', ':')) + '\n')
            if not control_only:
                counts[outcome] += 1
                counts['cycles'] += 1
                counts['representatives'] += int(rep == cycle)
            if target:
                targets_done[target]['counts'][outcome] += 1
            if outcome == 'gap' and not control_only:
                original = dict(record, n=n, edges=geom.edges)
                msz.save(art / 'original.json', original)
                require(msz.verify(geom.edges, cycle) == (row['opt'], row['pack']),
                        'Independent original witness disagreement')
                result['gap'] = dict(original=original)
                result['gap'].update(reduce_gap(original, art, statuses))
        if i % 100 == 0 or target:
            print(f'atlas {i}, order {n}, search cycles {counts["cycles"]}', flush=True)
    require(all(sum(t['counts'].values()) == t['planned'] for t in targets_done.values())
            and len(targets_done) == 2, 'Incomplete targeted controls')
    if 'gap' not in result:
        all_counts = sum(sizes.values(), Counter())
        require(result['msz_comparisons'] == 2151 and all_counts['cycles'] == 41839
                and all_counts['equal'] == 34286 and sizes['7']['equal'] == 34286 - 1865,
                'Historical atlas totals disagree')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--result', type=Path, default=HERE / 'result.json')
    parser.add_argument('--msz-cases', type=Path,
                        default=HISTORICAL if HISTORICAL.is_file() else None)
    args = parser.parse_args()
    art = Path(os.environ['MATHGRAPH_ARTIFACT_DIR']).resolve()
    art.mkdir(exist_ok=True, parents=True)
    start = time.monotonic()
    try:
        _, hard = resource.getrlimit(resource.RLIMIT_AS)
        resource.setrlimit(resource.RLIMIT_AS, (MEMORY, hard))
        policy = 'RLIMIT_AS and peak RSS'
    except (OSError, ValueError) as exc:
        policy = f'peak RSS; RLIMIT_AS unavailable: {exc}'
    protocol = HERE / 'preregistration.md'
    weighted = HERE.parent / 'wkg-27-weighted/result.json'
    paths = [Path(__file__), protocol, Path(w8j.__file__), Path(msz.__file__),
             w8j.MSZ / 'verify.py', Path(prior.__file__),
             Path(minor.__file__), weighted, w8j.MSZ / 'result.json']
    result = dict(bead='mathgraph-gx8', revision=prior.git('rev-parse', 'HEAD'),
                  hashes={str(p.relative_to(ROOT)): msz.digest(p) for p in paths},
                  atlas_sha256=msz.digest(Path(ATLAS_FILE)), python=platform.python_version(),
                  platform=platform.platform(), scipy=w8j.scipy.__version__,
                  numpy=w8j.np.__version__, networkx=nx.__version__, processes=1, solver_threads=1,
                  wall_limit_s=WALL, memory_limit_bytes=MEMORY, memory_enforcement=policy,
                  ilp_limit_s=60, solver_status=Counter(), msz_comparisons=0, by_n={}, controls={},
                  baseline='staged msz log' if args.msz_cases else 'msz.score',
                  reproduction='MATHGRAPH_ARTIFACT_DIR="$(mktemp -d)" uv run --offline --with '
                  'scipy==1.18.1 --with networkx==3.7 python experiments/cloud50/wkg-27-unit7/run.py')

    def expired(*_):
        raise Incomplete('3 h wall limit reached')

    with (art / 'cases.jsonl').open('x') as log:
        signal.signal(signal.SIGALRM, expired)
        signal.alarm(WALL)
        try:
            require(msz.digest(protocol) == PROTOCOL, 'Frozen protocol hash mismatch')
            baseline = load_baseline(args.msz_cases)
            if args.msz_cases:
                result['msz_cases_sha256'] = msz.digest(args.msz_cases)
            edges = json.loads(weighted.read_text())['minimized_gap']['edges']
            scan(result, art, log, baseline, edges)
            require(prior.peak_rss() < MEMORY, 'Peak RSS exceeded 8 GiB')
            result['verdict'] = 'FALSIFIED' if 'gap' in result else 'EXHAUSTIVE PASS'
        except (Incomplete, MemoryError) as exc:
            result.update(verdict='FALSIFIED' if 'gap' in result else 'INCONCLUSIVE',
                          error=str(exc) or 'MemoryError')
        finally:
            signal.alarm(0)
    result.update(elapsed_s=round(time.monotonic() - start, 3),
                  peak_rss_bytes=prior.peak_rss(), cases_sha256=prior.sha(art / 'cases.jsonl'),
                  timeouts=sum(result['solver_status'][k] for k in ('fill_1', 'joint_1')))
    msz.save(args.result, result)
    print(result['verdict'], flush=True)


if __name__ == '__main__':
    main()

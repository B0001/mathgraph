"""Order-nine unit-weight fill packing scorer for mathgraph-ab9z.

See sandbox-handoffs/mathgraph-ab9z-prereg.md. Reuses the b6a geometry
(polygon triangulations, fan shortcut, joint w8j model) and adds a graph-level
T1 skip, exact coset OPT and a region-label packing ILP.
"""
import argparse
from collections import Counter
from functools import reduce
import gzip
import importlib.util
import io
import json
from itertools import combinations
from math import comb
from operator import xor
import os
from pathlib import Path
import platform
import resource
import signal
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PROTOCOL_PATH = ROOT / 'sandbox-handoffs' / 'mathgraph-ab9z-prereg.md'
PROTOCOL = '67be6a9e6a81b981ef1fd337c548afb7a10b5633770fe7338231e0ee97377765'
ENUM_D = 10           # OPT by coset enumeration when d <= ENUM_D, else the gx8 fill MILP
COLUMN_LIMIT = 20000  # region ILP columns; larger label sets are not generated
ILP_LIMIT = 60
MEMORY = 3 * 1024**3 // 2  # per shard; eight shards fit a 16 GiB host

spec = importlib.util.spec_from_file_location('unit8_for_ab9z', HERE.parent / 'wkg-27-unit8' / 'run.py')
unit8 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(unit8)  # loads unit7, w8j, msz; pins one BLAS/HiGHS thread
spec = importlib.util.spec_from_file_location('verify_ab9z', HERE / 'verify.py')
independent = importlib.util.module_from_spec(spec)
spec.loader.exec_module(independent)
w8j, msz, prior, Incomplete, require = unit8.w8j, unit8.msz, unit8.prior, unit8.Incomplete, unit8.require
np, nx = w8j.np, unit8.nx
from scipy.optimize import Bounds, LinearConstraint
from scipy.sparse import coo_matrix


def rank(vectors):
    pivots = {}
    for v in vectors:
        while v and v.bit_length() in pivots:
            v ^= pivots[v.bit_length()]
        if v:
            pivots[v.bit_length()] = v
    return len(pivots)


class Geometry(unit8.Geometry):
    def __init__(self, edges):
        super().__init__(edges)
        self.erows = prior.edge_rows(len(self.edges), self.columns)
        _, self.kernel = prior.gf2_solve(self.erows, [0] * len(self.edges), len(self.columns))
        require(len(self.kernel) == len(self.columns) - rank(self.columns), 'Kernel dimension')
        self.d = len(self.kernel)

    def opt(self, f0, statuses, c):
        if self.d <= ENUM_D:
            best = fill = f0
            for i in msz.gray_changes(self.d, 1 << self.d):
                fill ^= self.kernel[i]
                if fill.bit_count() < best.bit_count():
                    best = fill
            return best.bit_count(), best
        status, cost, fill = prior.fill_milp(len(self.edges), self.columns, c)
        statuses[f'fill_{status}'] += 1
        require(status == 0, f'Fill MILP status {status}')
        return cost, fill

    def region(self, f0, target, statuses):
        """Disjoint supports from the region-label ILP (a lower bound on PACK)."""
        e = 1 << self.d
        regions = {}
        for t in range(len(self.columns)):
            u = sum((z >> t & 1) << i for i, z in enumerate(self.kernel)) | (f0 >> t & 1) << self.d
            if u:
                regions.setdefault(u, []).append(t)
        labels = sorted(regions)
        sets = []
        for size in range(1, self.d + 2):
            if len(sets) + comb(len(labels), size - 1) > COLUMN_LIMIT:
                break
            for rest in combinations(labels, size - 1):
                last = reduce(xor, rest, e)
                if last in regions and (not rest or last > rest[-1]) and rank((*rest, last)) == size:
                    sets.append((*rest, last))
        if not sets:
            return []
        where = {u: i for i, u in enumerate(labels)}
        rows, cols = zip(*((where[u], j) for j, s in enumerate(sets) for u in s))
        a = coo_matrix((np.ones(len(rows)), (rows, cols)), shape=(len(labels), len(sets)))
        cap = [len(regions[u]) for u in labels]
        res = msz.solve_milp(-np.ones(len(sets)), integrality=np.ones(len(sets)),
                             bounds=Bounds(0, target),
                             constraints=[LinearConstraint(a, 0, cap),
                                          LinearConstraint(np.ones((1, len(sets))), 0, target)],
                             options={'time_limit': ILP_LIMIT, 'mip_rel_gap': 0.0})
        statuses[f'region_{res.status}'] += 1
        if res.status != 0:
            return []
        pool = {u: list(regions[u]) for u in labels}
        phis = []
        for s, x in zip(sets, res.x):
            for _ in range(round(x)):
                y = [0] * len(self.columns)
                for u in s:
                    y[pool[u].pop()] = 1
                p, _ = prior.gf2_solve(self.columns, y, len(self.edges))
                require(p is not None, 'Region support outside im delta')
                phis.append(p)
        return phis

    def score(self, cycle, statuses, n):
        c = prior.cycle_mask(self.index, cycle)
        floor = len(cycle) - 2
        f0, _ = prior.gf2_solve(self.erows, [c >> e & 1 for e in range(len(self.edges))],
                                len(self.columns))
        if f0 is None:
            statuses['route_unfillable'] += 1
            return dict(opt=None, pack=None, route='unfillable',
                        obstruction=prior.infeasibility_certificate(len(self.edges), self.columns, c))
        fill = self.polygon(cycle)
        if fill is not None:
            statuses['route_polygon'] += 1
            return dict(opt=floor, pack=floor, fill=fill, phis=self.shortcut(cycle, n), route='polygon')
        opt, fill = self.opt(f0, statuses, c)
        require(opt >= floor, 'Fill below the fan lower bound')
        if opt == floor:
            statuses['route_fan'] += 1
            return dict(opt=opt, pack=opt, fill=fill, phis=self.shortcut(cycle, n), route='fan')
        phis = self.region(f0, opt, statuses)
        if len(phis) == opt:
            statuses['route_region'] += 1
            return dict(opt=opt, pack=opt, fill=fill, phis=phis, route='region')
        if len(phis) <= floor:
            phis = self.shortcut(cycle, n)
        for k in range(opt, len(phis), -1):
            status, found = w8j.joint(self.edges, self.columns, c, len(cycle), k)
            statuses[f'joint_{status}'] += 1
            if status == 0:
                statuses['route_joint'] += 1
                return dict(opt=opt, pack=k, fill=fill, phis=found, route='joint')
            require(status == 2, f'Joint J({k}) returned status {status}')
        statuses['route_lower'] += 1
        return dict(opt=opt, pack=len(phis), fill=fill, phis=phis, route='lower')


def confirm(edges, cycle, row):
    require(independent.verify(edges, cycle) == (row['opt'], row['pack']),
            f'Independent verifier disagrees on gap candidate {cycle}')


def minimize(original, statuses, n):
    current, trace = original, []
    while True:
        edges, cycle = current['edges'], current['cycle']
        for e in sorted(set(edges) - msz.boundary_edges(cycle)):
            g = Geometry([pair for pair in edges if pair != e])
            row = g.score(cycle, statuses, n)
            g.check(cycle, row)
            trace.append(dict(deleted=e, opt=row['opt'], pack=row['pack']))
            if msz.gap(row):
                current = dict(row, edges=g.edges, n=n, cycle=cycle)
                break
        else:
            break
    confirm(current['edges'], current['cycle'], current)
    return current, trace


def scan(lines, n, shard, shards, log, part, statuses, art, baseline=None):
    """Score graphs i = shard (mod shards) in file order; returns the first confirmed gap."""
    counts, routes, by_d = (part.setdefault(k, Counter()) for k in ('counts', 'routes', 'by_d'))
    for i in range(shard, len(lines), shards):
        graph = unit8.standard(n, nx.from_graph6_bytes(lines[i]).edges)
        cycles = unit8.cycles_of(graph)
        geom = Geometry(graph.edges)
        t1 = geom.d <= 2
        counts['graphs'] += 1
        counts['t1_graphs'] += t1
        counts['cycles'] += len(cycles)
        by_d[str(geom.d)] += 1
        log.write(json.dumps(dict(graph=i, g6=lines[i].decode(), d=geom.d, cycles=len(cycles)),
                             separators=(',', ':')) + '\n')
        if t1:
            counts['t1_cycles'] += len(cycles)
            if baseline is not None:  # n = 8 validation: b6a found equality on every such cycle
                for cycle in cycles:
                    opt, pack = baseline.pop((i, cycle))
                    require(opt == pack, f'T1 graph {i} has a b6a gap')
            continue
        for cycle in cycles:
            part['last_case'] = dict(graph=i, cycle=cycle)
            require(prior.peak_rss() < MEMORY, 'Peak RSS exceeded 1.5 GiB')
            row = geom.score(cycle, statuses, n)
            geom.check(cycle, row)
            routes[row['route']] += 1
            if baseline is not None:
                require(baseline.pop((i, cycle)) == (row['opt'], row['pack']),
                        f'b6a disagreement at graph {i} cycle {cycle}')
            if row['route'] not in ('unfillable', 'polygon'):
                log.write(json.dumps(dict(graph=i, cycle=cycle, route=row['route'], opt=row['opt'],
                                          pack=row['pack'], fill=row['fill'], phis=row['phis']),
                                     separators=(',', ':')) + '\n')
            if msz.gap(row):
                original = dict(row, graph=i, n=n, edges=geom.edges, cycle=cycle)
                msz.save(art / f'original-{shard}.json', original)
                confirm(geom.edges, cycle, row)
                minimal, trace = minimize(original, statuses, n)
                msz.save(art / f'minimal-{shard}.json', minimal)
                msz.save(art / f'deletions-{shard}.json', trace)
                return dict(original=original, minimal=minimal, deletion_trials=len(trace))
        if counts['graphs'] % 2000 == 0:
            print(f'shard {shard}: graph {i}, {dict(counts)}, {dict(routes)}', flush=True)
    return None


def load_b6a(path):
    with gzip.open(path, 'rt') as stream:
        return {(r['graph'], tuple(r['cycle'])): (r['opt'], r['pack'])
                for r in map(json.loads, stream) if 'cycle' in r}


def deterministic_gzip(path):
    raw = gzip.GzipFile(filename='', mode='wb', fileobj=path.open('xb'), mtime=0)
    return io.TextIOWrapper(raw, encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--graphs', type=Path, required=True, help='graph6 list (geng -q N)')
    parser.add_argument('--order', type=int, default=9)
    parser.add_argument('--shard', type=int, default=0)
    parser.add_argument('--shards', type=int, default=1)
    parser.add_argument('--b6a-cases', type=Path, help='b6a cases.jsonl.gz (order-8 validation)')
    parser.add_argument('--wall', type=int, default=6 * 3600)
    parser.add_argument('--out', type=Path, required=True, help='shard result JSON')
    args = parser.parse_args()
    art = Path(os.environ['MATHGRAPH_ARTIFACT_DIR']).resolve()
    art.mkdir(exist_ok=True, parents=True)
    start = time.monotonic()
    paths = [Path(__file__), HERE / 'verify.py', PROTOCOL_PATH, Path(unit8.__file__),
             Path(unit8.unit7.__file__), Path(w8j.__file__), Path(msz.__file__), Path(prior.__file__)]
    part = dict(bead='mathgraph-ab9z', revision=prior.git('rev-parse', 'HEAD'),
                dirty=bool(prior.git('status', '--porcelain', '--untracked-files=no')),
                hashes={str(p.relative_to(ROOT)): msz.digest(p) for p in paths},
                graphs_sha256=msz.digest(args.graphs), order=args.order,
                shard=args.shard, shards=args.shards, python=platform.python_version(),
                platform=platform.platform(), scipy=w8j.scipy.__version__,
                numpy=np.__version__, networkx=nx.__version__, wall_limit_s=args.wall,
                ilp_limit_s=ILP_LIMIT, solver_status=Counter())
    statuses = part['solver_status']

    def expired(*_):
        raise Incomplete('wall limit reached')

    signal.signal(signal.SIGALRM, expired)
    signal.alarm(args.wall)
    try:
        require(msz.digest(PROTOCOL_PATH) == PROTOCOL, 'Frozen protocol hash mismatch')
        lines = args.graphs.read_bytes().split()
        baseline = load_b6a(args.b6a_cases) if args.b6a_cases else None
        name = f'cases-{args.order}-{args.shard}.jsonl.gz'
        with deterministic_gzip(art / name) as log:
            gap = scan(lines, args.order, args.shard, args.shards, log, part, statuses, art, baseline)
        part['cases_sha256'] = msz.digest(art / name)
        if gap:
            part.update(gap=gap, verdict='FALSIFIED')
        else:
            require(part['counts']['graphs'] == len(range(args.shard, len(lines), args.shards)),
                    'Incomplete coverage')
            require(baseline is None or not baseline, 'b6a cases not replayed')
            part['verdict'] = 'PASS'
    except (Incomplete, MemoryError) as exc:
        part.update(verdict='INCONCLUSIVE', error=str(exc) or 'MemoryError')
    finally:
        signal.alarm(0)
    part.update(elapsed_s=round(time.monotonic() - start, 3), peak_rss_bytes=prior.peak_rss(),
                timeouts=statuses['fill_1'] + statuses['joint_1'])
    msz.save(args.out, part)
    print(part['verdict'], flush=True)


if __name__ == '__main__':
    main()

"""Exhaustive order-eight unit-weight triangle fill experiment for mathgraph-b6a."""
import argparse
from collections import Counter, defaultdict
from functools import lru_cache
import gzip
import importlib.util
import io
import json
from math import comb, factorial
import os
from pathlib import Path
import platform
import resource
import signal
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PROTOCOL = 'bc56451940b61f5e25be9a1e002b02d620264d1bd919477d539ebfcc737ba39c'
WALL = 10800
MEMORY = 8 * 1024**3
ORDER = 8
CLASSES = 12346  # OEIS A000088(8); checked independently by the labeled-graph count
GX8_CASES = '0fc9b551d1e0568cacdd3d659043a3b7be1de0668cb52b7d6003454a233d4cb9'

spec = importlib.util.spec_from_file_location('unit7_for_unit8', HERE.parent / 'wkg-27-unit7' / 'run.py')
unit7 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(unit7)  # loads w8j and msz; pins one BLAS/HiGHS thread
w8j, msz, prior, Incomplete = unit7.w8j, unit7.msz, unit7.prior, unit7.Incomplete
require, canonical, orbit = unit7.require, unit7.canonical, unit7.orbit
import networkx as nx


# ------------------------------------------------------------ graph domain

def standard(n, edges):
    g = nx.Graph()
    g.add_nodes_from(range(n))
    g.add_edges_from(edges)
    return g


def invariant(g):
    triangles = nx.triangles(g)
    return (tuple(sorted((g.degree(v), triangles[v]) for v in g)),
            nx.weisfeiler_lehman_graph_hash(g))


def classes(graphs):
    """First graph of each isomorphism class, in input order."""
    buckets, kept = defaultdict(list), []
    for g in graphs:
        bucket = buckets[invariant(g)]
        if not any(nx.is_isomorphic(g, h) for h in bucket):
            bucket.append(g)
            kept.append(g)
    return kept


def extend(graphs, n):
    """Every graph on n vertices is some (n-1)-vertex class plus a vertex."""
    for g in graphs:
        for mask in range(1 << (n - 1)):
            yield standard(n, [*g.edges, *((v, n - 1) for v in range(n - 1) if mask >> v & 1)])


def automorphisms(g):
    return [tuple(p[v] for v in range(len(g)))
            for p in nx.isomorphism.GraphMatcher(g, g).isomorphisms_iter()]


def certify(graphs, n):
    """Pairwise nonisomorphic and orbit sizes sum to all labeled graphs => complete."""
    require(all(len(g) == n for g in graphs), f'Graph of wrong order in order-{n} list')
    require(len(classes(graphs)) == len(graphs), f'Isomorphic duplicates at order {n}')
    labeled = sum(factorial(n) // len(automorphisms(g)) for g in graphs)
    require(labeled == 2 ** comb(n, 2), f'Order {n} covers {labeled} labeled graphs')
    return labeled


def check_generator(atlas):
    """Vertex extension reproduces every atlas order; atlas orders are complete."""
    by_order = defaultdict(list)
    for g in atlas:
        by_order[len(g)].append(standard(len(g), g.edges))
    for n in range(1, 8):
        made = classes(extend(by_order[n - 1], n))
        require(len(made) == len(by_order[n]), f'Generator gives {len(made)} graphs of order {n}')
        index = defaultdict(list)
        for h in by_order[n]:
            index[invariant(h)].append(h)
        require(all(any(nx.is_isomorphic(g, h) for h in index[invariant(g)]) for g in made),
                f'Generated order-{n} graph missing from atlas')
        certify(by_order[n], n)
    return {str(n): len(v) for n, v in sorted(by_order.items())}


def generate(atlas):
    seven = [standard(7, g.edges) for g in atlas if len(g) == 7]
    return classes(extend(seven, ORDER))


def read_graphs(path):
    lines = path.read_bytes().split()
    return [standard(ORDER, nx.from_graph6_bytes(line).edges) for line in lines]


def write_graphs(path, graphs):
    with path.open('xb') as stream:
        for g in graphs:
            stream.write(nx.to_graph6_bytes(g, nodes=range(len(g)), header=False))


def cycles_of(graph):
    cycles = sorted(canonical(c) for c in nx.simple_cycles(graph) if len(c) >= 3)
    require(len(cycles) == len(set(cycles)), 'Duplicate cycle')
    return cycles


# ------------------------------------------------------------ scoring

class Geometry(unit7.Geometry):
    def __init__(self, edges):
        super().__init__(edges)
        self.adjacent = {frozenset(e) for e in self.edges}

    def shortcut(self, cycle, n):
        """p_v = edges from v to later vertices; supports = triangles with middle v."""
        order = [*cycle, *sorted(set(range(n)) - set(cycle))]
        rank = {v: i for i, v in enumerate(order)}
        return [sum(1 << j for j, (a, b) in enumerate(self.edges)
                    if v in (a, b) and rank[a + b - v] > rank[v]) for v in cycle[1:-1]]

    def polygon(self, cycle):
        """A triangulation of the cycle polygon by chords of the graph, or None."""
        @lru_cache(maxsize=None)
        def fan(i, j):
            if j - i < 2:
                return ()
            for k in range(i + 1, j):
                if ({cycle[i], cycle[k]} in self.adjacent or k == i + 1) and \
                        ({cycle[k], cycle[j]} in self.adjacent or k == j - 1):
                    left, right = fan(i, k), fan(k, j)
                    if left is not None and right is not None:
                        return (*left, *right, tuple(sorted((cycle[i], cycle[k], cycle[j]))))
            return None

        triangles = fan(0, len(cycle) - 1)
        return None if triangles is None else sum(1 << self.triangle_index[t] for t in triangles)

    def score(self, cycle, statuses, n):
        c = prior.cycle_mask(self.index, cycle)
        floor = len(cycle) - 2
        phi = prior.infeasibility_certificate(len(self.edges), self.columns, c)
        if phi is not None:
            statuses['route_unfillable'] += 1
            return dict(opt=None, pack=None, obstruction=phi, route='unfillable')
        phis = self.shortcut(cycle, n)
        fill = self.polygon(cycle)
        if fill is not None:
            statuses['route_polygon'] += 1
            return dict(opt=floor, pack=floor, fill=fill, phis=phis, route='polygon')
        status, cost, fill = prior.fill_milp(len(self.edges), self.columns, c)
        statuses[f'fill_{status}'] += 1
        require(status == 0 and cost >= floor, f'Fill MILP status {status}, value {cost}')
        for k in range(cost, floor, -1):
            status, found = w8j.joint(self.edges, self.columns, c, len(cycle), k)
            statuses[f'joint_{status}'] += 1
            if status == 0:
                statuses['route_joint'] += 1
                return dict(opt=cost, pack=k, fill=fill, phis=found, route='joint')
            require(status == 2, f'Joint J({k}) returned status {status}')
        statuses['route_floor'] += 1
        return dict(opt=cost, pack=floor, fill=fill, phis=phis, route='floor')


def verified(edges, cycle, row):
    """Independent standard-library optima for a strict gap candidate."""
    require(msz.verify(edges, cycle) == (row['opt'], row['pack']),
            f'Brute-force verifier disagrees on gap candidate {cycle}')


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
    verified(current['edges'], current['cycle'], current)
    return current, trace


def scan(graphs, n_of, log, result, key, statuses, baseline=None, art=None):
    """Score every (graph, cycle) in order. Returns the first verified gap or None."""
    counts, by_length, routes = (result[key].setdefault(k, Counter())
                                 for k in ('counts', 'by_length', 'routes'))
    for i, graph in enumerate(graphs):
        n = n_of(graph)
        cycles = cycles_of(graph)
        counts['graphs_entered'] += 1
        if not cycles:
            continue
        geom = Geometry(graph.edges)
        auts = automorphisms(graph)
        log.write(json.dumps(dict(graph=i, g6=nx.to_graph6_bytes(graph, nodes=range(len(graph)),
                                                                   header=False).decode().strip(),
                                  cycles=len(cycles), automorphisms=len(auts)),
                             separators=(',', ':')) + '\n')
        cache = {}
        for cycle in cycles:
            result[key]['last_case'] = dict(graph=i, cycle=cycle)
            require(prior.peak_rss() < MEMORY, 'Peak RSS exceeded 8 GiB')
            if cycle in cache:
                rep, perm, source = cache.pop(cycle)
                row = geom.transport(source, perm)
            else:
                row = geom.score(cycle, statuses, n)
                geom.check(cycle, row)
                rep, perm = cycle, tuple(range(len(graph)))
                for image, mapping in orbit(cycle, auts).items():
                    if image != cycle:
                        require(image > cycle and image not in cache, 'Overlapping cycle orbits')
                        cache[image] = cycle, mapping, row
                routes[row['route']] += 1
            geom.check(cycle, row)
            if baseline is not None:
                require(baseline.pop((i, cycle)) == (row['opt'], row['pack']),
                        f'gx8 disagreement at atlas {i} cycle {cycle}')
            outcome = 'unfillable' if row['opt'] is None else 'gap' if msz.gap(row) else 'equal'
            log.write(json.dumps(dict(graph=i, cycle=cycle, rep=rep, permutation=perm, **row),
                                 separators=(',', ':')) + '\n')
            counts[outcome] += 1
            counts['cycles'] += 1
            counts['representatives'] += int(rep == cycle)
            by_length[str(len(cycle))] += 1
            if outcome == 'gap':
                require(art is not None, 'Strict gap during the gx8 replay')
                original = dict(row, graph=i, n=n, edges=geom.edges, cycle=cycle)
                msz.save(art / 'original.json', original)
                verified(geom.edges, cycle, row)
                minimal, trace = minimize(original, statuses, n)
                msz.save(art / 'minimal.json', minimal)
                msz.save(art / 'deletions.json', trace)
                return dict(original=original, minimal=minimal, deletion_trials=len(trace))
        if i % 500 == 0:
            print(f'{key}: graph {i}, cycles {counts["cycles"]}, {dict(routes)}', flush=True)
    return None


def load_gx8(path):
    require(msz.digest(path) == GX8_CASES, 'gx8 case log hash mismatch')
    with path.open() as stream:
        return {(r['atlas'], tuple(r['cycle'])): (r['opt'], r['pack']) for r in map(json.loads, stream)}


def deterministic_gzip(path):
    raw = gzip.GzipFile(filename='', mode='wb', fileobj=path.open('xb'), mtime=0)
    return io.TextIOWrapper(raw, encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--graphs', type=Path, required=True,
                        help='order-8 graph6 list; generated by vertex extension if absent')
    parser.add_argument('--gx8-cases', type=Path, required=True, help='gx8 cases.jsonl (n <= 7)')
    parser.add_argument('--result', type=Path, default=HERE / 'result.json')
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
    paths = [Path(__file__), protocol, Path(unit7.__file__), Path(w8j.__file__), Path(msz.__file__),
             w8j.MSZ / 'verify.py', Path(prior.__file__)]
    result = dict(bead='mathgraph-b6a', revision=prior.git('rev-parse', 'HEAD'),
                  dirty=bool(prior.git('status', '--porcelain', '--untracked-files=no')),
                  hashes={str(p.relative_to(ROOT)): msz.digest(p) for p in paths},
                  python=platform.python_version(), platform=platform.platform(),
                  scipy=w8j.scipy.__version__, numpy=w8j.np.__version__, networkx=nx.__version__,
                  processes=1, solver_threads=1, wall_limit_s=WALL, memory_limit_bytes=MEMORY,
                  memory_enforcement=policy, ilp_limit_s=60, solver_status=Counter(),
                  gx8_replay={}, order8={},
                  reproduction='export MATHGRAPH_ARTIFACT_DIR="$(mktemp -d)"; uv run --offline '
                  '--with scipy==1.18.1 --with networkx==3.7 python '
                  'experiments/cloud50/wkg-27-unit8/run.py --graphs "$MATHGRAPH_ARTIFACT_DIR/order8.g6" '
                  '--gx8-cases GX8_CASES_JSONL')
    statuses = result['solver_status']

    def expired(*_):
        raise Incomplete('3 h wall limit reached')

    signal.signal(signal.SIGALRM, expired)
    signal.alarm(WALL)
    stage = 'protocol'
    try:
        require(msz.digest(protocol) == PROTOCOL, 'Frozen protocol hash mismatch')
        stage = 'generator check'
        atlas = nx.graph_atlas_g()
        require(len(atlas) == 1253, 'Unexpected atlas size')
        result['atlas_sha256'] = msz.digest(Path(unit7.ATLAS_FILE))
        result['atlas_orders'] = check_generator(atlas)
        stage = 'order-8 graphs'
        if args.graphs.exists():
            result['graph_source'] = 'supplied graph6 file'
        else:
            write_graphs(args.graphs, generate(atlas))
            result['graph_source'] = 'vertex extension of the order-7 atlas (this script)'
        result['graphs_sha256'] = msz.digest(args.graphs)
        graphs = read_graphs(args.graphs)
        require(len(graphs) == CLASSES, f'{len(graphs)} order-8 graphs, expected {CLASSES}')
        result['labeled_graphs_covered'] = certify(graphs, ORDER)
        result['order8']['planned'] = dict(graphs=len(graphs),
                                           cycles=sum(len(cycles_of(g)) for g in graphs))
        print(f'order 8 certified: {result["order8"]["planned"]}', flush=True)
        stage = 'gx8 replay'
        baseline = load_gx8(args.gx8_cases)
        result['gx8_cases_sha256'] = GX8_CASES
        with deterministic_gzip(art / 'gx8-replay.jsonl.gz') as log:
            scan(atlas, len, log, result, 'gx8_replay', statuses, baseline)
        require(not baseline, f'{len(baseline)} gx8 cases not replayed')
        stage = 'order-8 scan'
        with deterministic_gzip(art / 'cases.jsonl.gz') as log:
            gap = scan(graphs, len, log, result, 'order8', statuses, art=art)
        if gap:
            result['gap'] = gap
            result['verdict'] = 'FALSIFIED'
        else:
            counts = result['order8']['counts']
            require(counts['graphs_entered'] == CLASSES and
                    counts['cycles'] == result['order8']['planned']['cycles'], 'Incomplete coverage')
            require(prior.peak_rss() < MEMORY, 'Peak RSS exceeded 8 GiB')
            result['verdict'] = 'EXHAUSTIVE PASS'
    except (Incomplete, MemoryError) as exc:
        result.update(verdict='FALSIFIED' if 'gap' in result else 'INCONCLUSIVE',
                      stopped_stage=stage, error=str(exc) or 'MemoryError')
    finally:
        signal.alarm(0)
    for name in ('gx8-replay.jsonl.gz', 'cases.jsonl.gz'):
        if (art / name).exists():
            result[name.replace('.jsonl.gz', '_sha256').replace('-', '_')] = msz.digest(art / name)
    result.update(elapsed_s=round(time.monotonic() - start, 3), peak_rss_bytes=prior.peak_rss(),
                  timeouts=statuses['fill_1'] + statuses['joint_1'])
    msz.save(args.result, result)
    print(result['verdict'], flush=True)


if __name__ == '__main__':
    main()

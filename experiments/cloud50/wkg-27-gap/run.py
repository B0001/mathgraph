"""Search for a book G(P) with OPT/PACK >= 2 (mathgraph-3e9z).

Implements sandbox-handoffs/mathgraph-3e9z-prereg.md, stages A-D. Through lpo5
Theorem 2, OPT = 2r*mu(P) and PACK = f(P, r). Points are ints in [1, 2^r);
bit i is coordinate i, as in the wktq book().
"""
from collections import deque
from fractions import Fraction
import hashlib
import importlib.util
import json
from pathlib import Path
import random
import resource
import subprocess
import sys
import time

import numpy as np
from scipy.optimize import LinearConstraint, linprog, milp

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location('fano_verify', HERE.parent / 'wkg-27-fano' / 'verify.py')
fano = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fano)

DFS_WALL = 30 * 60
TOTAL_WALL = 3 * 3600
START = time.time()


def dot(a, b):
    return (a & b).bit_count() & 1


def mu(points, r):
    """Least odd zero-sum subset size: BFS distance 0 -> (0,1) in Cayley(F_2^{r+1}, {(s,1)})."""
    gens, target = [s | 1 << r for s in points], 1 << r
    dist, queue = {0: 0}, deque([0])
    while queue:
        v = queue.popleft()
        for g in gens:
            w = v ^ g
            if w not in dist:
                dist[w] = dist[v] + 1
                if w == target:
                    return dist[w]
                queue.append(w)
    return None  # unfillable


def zero_matrix(points, r):
    return np.array([[1 - dot(h, s) for h in range(1 << r)] for s in points], dtype=float)


def pack(points, r):
    """f(P, r) by HiGHS; returns (value or None, x) where None means not proven optimal."""
    A = zero_matrix(points, r)
    res = milp(-np.ones(1 << r), integrality=np.ones(1 << r),
               constraints=LinearConstraint(A, -np.inf, 2 * r),
               bounds=(0, 2 * r), options={'time_limit': 60})
    if res.status != 0:
        return None, None
    x = np.rint(res.x).astype(int)
    assert (A @ x <= 2 * r).all()
    return int(x.sum()), x


def frame(k):
    """F_{k}: e_1..e_{k-1} and their sum (an odd k-circuit)."""
    return [1 << i for i in range(k - 1)] + [(1 << (k - 1)) - 1]


class Family:
    """Members of A(r, mu0) grown one point at a time; layers[j] = sums of j distinct points."""

    def __init__(self, r, mu0):
        self.r, self.top = r, mu0 - 3  # forbidden: sums of an even number 2..mu0-3 of points
        self.layers = [{0}] + [set() for _ in range(self.top)]
        self.points = []

    def forbidden(self):
        bad = set(self.points)
        for j in range(2, self.top + 1, 2):
            bad |= self.layers[j]
        return bad

    def addable(self, s):
        return s not in self.points and all(s not in self.layers[j] for j in range(2, self.top + 1, 2))

    def add(self, s):
        for j in range(self.top, 0, -1):
            self.layers[j] |= {v ^ s for v in self.layers[j - 1]}
        self.points.append(s)

    def copy(self):
        g = Family.__new__(Family)
        g.r, g.top, g.points = self.r, self.top, list(self.points)
        g.layers = [set(L) for L in self.layers]
        return g


def seeded(r, mu0):
    fam = Family(r, mu0)
    for s in frame(mu0):
        assert fam.addable(s)
        fam.add(s)
    return fam


def maximal_dfs(r, mu0, deadline):
    """All maximal members of A(r, mu0) containing the frame, or None on timeout."""
    out, nodes = [], [0]

    def go(fam, cands, excluded):
        nodes[0] += 1
        if nodes[0] % 4096 == 0 and time.time() > deadline:
            raise TimeoutError
        cands = [c for c in cands if fam.addable(c)]
        if not cands:
            if not any(fam.addable(e) for e in excluded):
                out.append(tuple(sorted(fam.points)))
            return
        c, rest = cands[0], cands[1:]
        child = fam.copy()
        child.add(c)
        go(child, rest, excluded)
        go(fam, rest, excluded + [c])

    fam = seeded(r, mu0)
    try:
        go(fam, [s for s in range(1, 1 << r) if fam.addable(s)], [])
    except TimeoutError:
        return None, nodes[0]
    return out, nodes[0]


def greedy(r, mu0, seed):
    fam = seeded(r, mu0)
    order = list(range(1, 1 << r))
    random.Random(seed).shuffle(order)
    for s in order:
        if fam.addable(s):
            fam.add(s)
    return tuple(sorted(fam.points))


def score(points, r):
    m = mu(points, r)
    if m is None:
        return {'points': list(points), 'r': r, 'mu': None}
    f, _ = pack(points, r)
    rec = {'points': list(points), 'r': r, 'n': 3 * r + len(points), 'mu': m, 'opt': 2 * r * m, 'pack': f}
    rec['hit'] = f is not None and f <= r * m
    rec['ratio'] = None if f is None else 2 * r * m / f
    return rec


def summarize(records):
    scored = [x for x in records if x['mu'] is not None]
    unresolved = [x for x in scored if x['pack'] is None]
    best = max((x for x in scored if x['pack'] is not None), key=lambda x: x['ratio'], default=None)
    return {'sets': len(records), 'unfillable': len(records) - len(scored), 'unresolved': len(unresolved),
            'hits': sum(x['hit'] for x in scored),
            'max_ratio': best and best['ratio'], 'max_ratio_set': best and {k: best[k] for k in ('points', 'mu', 'opt', 'pack')}}


def minimize(points, r, seed):
    cur = list(points)
    order = list(points)
    random.Random(seed).shuffle(order)
    changed = True
    while changed:
        changed = False
        for p in order:
            if p in cur and len(cur) > 1:
                cand = [q for q in cur if q != p]
                rec = score(cand, r)
                if rec['mu'] is not None and rec['hit']:
                    cur, changed = cand, True
    return score(cur, r)


def lp_dual_bound(points, r):
    """Exact rational y on P with y(Z_h) >= 1 for all h != 0 (h = 0 has Z = P); returns (bound, y)."""
    A = zero_matrix(points, r)
    res = linprog(np.ones(len(points)), A_ub=-A.T, b_ub=-np.ones(1 << r), bounds=(0, None), method='highs')
    y = [Fraction(v).limit_denominator(1000) for v in res.x]
    for h in range(1 << r):
        if sum(y[i] for i, s in enumerate(points) if not dot(h, s)) < 1:
            return None, None
    return 2 * r * sum(y), y


def verify(points, r, x):
    """Triangle-level check of OPT, a replayed packing, and an HiGHS-independent PACK upper bound."""
    n, edges, cycle = fano.book(points, r)
    triangles, columns, boundary = fano.geometry(n, edges, cycle)
    assert all(sum(v >= 3 * r for v in t) == 1 for t in triangles)
    assert all(sum(col >> e & 1 for col in columns) == 2 for e, (_, v) in enumerate(edges) if v >= 3 * r)
    cones = [sum(1 << j for j, t in enumerate(triangles) if t[2] == a) for a in range(3 * r, n)]
    assert all(c.bit_count() == 2 * r for c in cones)
    pivots, kernel = fano.eliminate(columns)
    fill = fano.solve(pivots, boundary)
    assert fill is not None and all(z & c in (0, c) for z in kernel + [fill] for c in cones)
    m = mu(points, r)
    if len(kernel) <= 22:
        opt = min(f.bit_count() for f in fano.coset(fill, kernel))
        opt_route = 'coset enumeration'
    else:
        opt, opt_route = 2 * r * m, 'cone-level mu (lpo5 T2)'
    assert opt == 2 * r * m
    # Lower bound: one fresh triangle of every cone in Z_h, for each copy of h.
    delta = [0] * len(edges)
    for t, col in enumerate(columns):
        for e in fano.bits(col):
            delta[e] |= 1 << t
    dpivots, _ = fano.eliminate(delta)
    free, certificates = list(cones), []
    for h, count in enumerate(x):
        for _ in range(int(count)):
            y = 0
            for i, s in enumerate(points):
                if not dot(h, s):
                    low = free[i] & -free[i]
                    free[i] ^= low
                    y |= low
            phi = fano.solve(dpivots, y)
            assert phi is not None and fano.support(phi, columns) == y
            certificates.append(phi)
    pack_lower = fano.replay(n, edges, cycle, certificates)
    bound, y = lp_dual_bound(points, r)
    upper, route = None, None
    if bound is not None and bound // 1 <= r * m:
        upper, route = int(bound // 1), 'rational LP dual'
    else:
        patterns = sorted({sum(1 << i for i, s in enumerate(points) if not dot(h, s)) for h in range(1 << r)})
        minimal = [p for p in patterns if not any(q != p and q & p == q for q in patterns)]
        upper, _ = fano.max_packing(minimal, 2 * r, len(points))
        route = 'wktq branch and bound'
    return {'n': n, 'edges': edges, 'cycle': cycle, 'graph6': fano.graph6(n, edges),
            'triangles': len(triangles), 'dim_Z2': len(kernel), 'opt': opt, 'opt_route': opt_route,
            'pack_lower_replayed': pack_lower, 'pack_upper': upper, 'pack_upper_route': route,
            'lp_dual': y and [str(v) for v in y],
            'certificates': [[edges[e] for e in fano.bits(phi)] for phi in certificates]}


def log(*a):
    print(f'[{time.time() - START:7.1f}s]', *a, flush=True)


def main():
    cells, hits = {}, []

    def run_cell(name, sets, r, extra=None):
        records = [score(p, r) for p in sets]
        cells[name] = {**(extra or {}), **summarize(records)}
        hits.extend(x for x in records if x['mu'] is not None and x['hit'])
        log(name, json.dumps({k: v for k, v in cells[name].items() if k != 'max_ratio_set'}))

    # A1: every subset for r = 3, 4.
    for r in (3, 4):
        run_cell(f'A1 r={r} all subsets', [[s for s in range(1, 1 << r) if mask >> (s - 1) & 1]
                                            for mask in range(1, 1 << ((1 << r) - 1))], r)
    # A2: PG(r-1, 2) dominates mu = 3.
    for r in range(3, 8):
        run_cell(f'A2 r={r} PG', [list(range(1, 1 << r))], r)
    # A3: maximal members of A(r, mu0) containing the frame.
    for r in (5, 6, 7):
        for mu0 in range(5, r + 2, 2):
            sets, nodes = maximal_dfs(r, mu0, time.time() + DFS_WALL)
            name = f'A3 r={r} mu0={mu0}'
            if sets is None:
                cells[name] = {'status': 'TIMEOUT', 'dfs_nodes': nodes}
                log(name, 'TIMEOUT', nodes)
                continue
            run_cell(name, sorted(set(sets)), r, {'status': 'EXHAUSTIVE', 'dfs_nodes': nodes})
    # B: sampled greedy maximal extensions.
    for r in (6, 7, 8):
        for mu0 in (5, 7):
            if mu0 <= r + 1:
                sets = sorted({greedy(r, mu0, seed) for seed in range(300)})
                run_cell(f'B r={r} mu0={mu0}', sets, r, {'status': 'SAMPLED', 'runs': 300})
    # C: minimize every hit.
    minimized = []
    for hit in hits:
        for seed in range(10):
            minimized.append(minimize(hit['points'], hit['r'], seed))
    unique = {(x['r'], tuple(x['points'])): x for x in minimized}
    minimized = sorted(unique.values(), key=lambda x: (x['n'], x['r'], len(x['points']), x['points']))
    log('hits', len(hits), 'minimized distinct', len(minimized))
    # D: verify the reported witness.
    witness = None
    if minimized:
        best = minimized[0]
        _, x = pack(best['points'], best['r'])
        witness = {**best, **verify(best['points'], best['r'], x)}
        ok = witness['opt'] == best['opt'] and witness['pack_lower_replayed'] == witness['pack_upper'] == best['pack']
        witness['verified'] = ok and best['opt'] >= 2 * best['pack']
        (HERE / 'witness.json').write_text(json.dumps(witness, indent=1, sort_keys=True) + '\n')
        log('witness', {k: witness[k] for k in ('n', 'r', 'mu', 'opt', 'pack', 'pack_upper_route', 'verified')})
    revision = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=HERE, capture_output=True, text=True).stdout.strip()
    result = {
        'bead': 'mathgraph-3e9z', 'source_revision': revision,
        'run_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'command': 'uv run --offline --with scipy==1.18.1 python experiments/cloud50/wkg-27-gap/run.py',
        'python': sys.version.split()[0], 'wall_s': round(time.time() - START, 1),
        'peak_rss_mb': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // (1 << 20),
        'cells': cells, 'hit_count': len(hits),
        'minimized': [{k: x[k] for k in ('n', 'r', 'points', 'mu', 'opt', 'pack')} for x in minimized[:20]],
        'witness': witness and {k: witness[k] for k in ('n', 'r', 'points', 'mu', 'opt', 'pack', 'verified')},
        'verdict_q1': 'PASS' if witness and witness['verified'] else 'INCONCLUSIVE',
    }
    (HERE / 'result.json').write_text(json.dumps(result, indent=1) + '\n')
    log('verdict', result['verdict_q1'])


if __name__ == '__main__':
    main()

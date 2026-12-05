"""mathgraph-wkg.27: cocycle-packing lower bounds for minimum triangle fills.

Implements preregistration.md (frozen, sha256 recorded in result.json).
Self-contained: numpy + scipy (HiGHS via scipy.optimize.milp).
"""
import hashlib
import itertools
import json
import math
import os
import platform
import random
import resource
import signal
import statistics
import subprocess
import sys
import time

import numpy as np
import scipy
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix

HERE = os.path.dirname(os.path.abspath(__file__))
WALL_S = 1500
MEM_BYTES = 4 * 1024**3
OPT_LIMIT_S = 60.0
CERT_LIMIT_S = 10.0
MAX_CERTS = 200
N_SEEDS = 128


# ---------------------------------------------------------------- complexes

def flag_complex(edges):
    """edges: iterable of 2-tuples of ints. Returns (E, eidx, T, tmask)."""
    E = sorted({(min(a, b), max(a, b)) for a, b in edges if a != b})
    eidx = {e: i for i, e in enumerate(E)}
    adj = {}
    for a, b in E:
        adj.setdefault(a, set()).add(b)
        adj.setdefault(b, set()).add(a)
    T = sorted((a, b, c) for a, b in E for c in adj[a] & adj[b] if c > b)
    tmask = [(1 << eidx[(a, b)]) | (1 << eidx[(a, c)]) | (1 << eidx[(b, c)]) for a, b, c in T]
    return E, eidx, T, tmask


def cycle_mask(eidx, cyc):
    m = 0
    for i in range(len(cyc)):
        a, b = cyc[i], cyc[(i + 1) % len(cyc)]
        m |= 1 << eidx[(min(a, b), max(a, b))]
    return m


def bits(m):
    out, i = [], 0
    while m:
        if m & 1:
            out.append(i)
        m >>= 1
        i += 1
    return out


def popcount(m):
    return bin(m).count("1")


# ---------------------------------------------------------------- GF(2)

def gf2_solve(rows, rhs, nvars):
    """Solve rows . x = rhs over GF(2). Returns (particular, null_basis) or (None, None)."""
    piv = []
    for r, b in zip(rows, rhs):
        for col, pr, pb in piv:
            if r >> col & 1:
                r ^= pr
                b ^= pb
        if r == 0:
            if b:
                return None, None
            continue
        col = r.bit_length() - 1
        piv = [(c2, pr ^ r, pb ^ b) if pr >> col & 1 else (c2, pr, pb) for c2, pr, pb in piv]
        piv.append((col, r, b))
    x = 0
    for col, _, b in piv:
        if b:
            x |= 1 << col
    pcols = {col for col, _, _ in piv}
    null = []
    for f in range(nvars):
        if f in pcols:
            continue
        v = 1 << f
        for col, pr, _ in piv:
            if pr >> f & 1:
                v |= 1 << col
        null.append(v)
    return x, null


def edge_rows(nE, tmask):
    """Row per edge: bitmask over triangles containing it."""
    rows = [0] * nE
    for j, tm in enumerate(tmask):
        for e in bits(tm):
            rows[e] |= 1 << j
    return rows


def fillable_by_rank(nE, tmask, cmask):
    x, _ = gf2_solve(edge_rows(nE, tmask), [cmask >> e & 1 for e in range(nE)], len(tmask))
    return x is not None


def infeasibility_certificate(nE, tmask, cmask):
    """phi with delta(phi)=0 and |phi & C| odd, or None."""
    phi, _ = gf2_solve(list(tmask) + [cmask], [0] * len(tmask) + [1], nE)
    return phi


def verify_infeasibility_certificate(phi, tmask, cmask):
    return all(popcount(phi & tm) % 2 == 0 for tm in tmask) and popcount(phi & cmask) % 2 == 1


def brute_force_opt(nE, tmask, cmask):
    """Min |T| over all GF(2) fills, and the number of minimizers."""
    x0, null = gf2_solve(edge_rows(nE, tmask), [cmask >> e & 1 for e in range(nE)], len(tmask))
    if x0 is None:
        return None, 0
    best, count = None, 0
    for k in range(1 << len(null)):
        x = x0
        for i, v in enumerate(null):
            if k >> i & 1:
                x ^= v
        w = popcount(x)
        if best is None or w < best:
            best, count = w, 1
        elif w == best:
            count += 1
    return best, count


# ---------------------------------------------------------------- optimizers

def _sparse(rows, nrows, ncols):
    r, c, v = [], [], []
    for (i, j, val) in rows:
        r.append(i)
        c.append(j)
        v.append(val)
    return coo_matrix((v, (r, c)), shape=(nrows, ncols)).tocsr()


def fill_milp(nE, tmask, cmask, relax=False):
    """Exact fill ILP (or LP). Returns (status, value, x_triangle_mask)."""
    nT = len(tmask)
    deg = [0] * nE
    ent = []
    for j, tm in enumerate(tmask):
        for e in bits(tm):
            deg[e] += 1
            ent.append((e, j, 1.0))
    for e in range(nE):
        ent.append((e, nT + e, -2.0))
    c_vec = np.array([cmask >> e & 1 for e in range(nE)], dtype=float)
    if any(c_vec[e] and deg[e] == 0 for e in range(nE)):
        return 2, None, None
    A = _sparse(ent, nE, nT + nE)
    ub = np.array([1.0] * nT + [max(0, (deg[e] - int(c_vec[e])) // 2) for e in range(nE)])
    obj = np.array([1.0] * nT + [0.0] * nE)
    res = milp(obj, constraints=LinearConstraint(A, c_vec, c_vec),
               bounds=Bounds(np.zeros(nT + nE), ub),
               integrality=None if relax else np.ones(nT + nE),
               options={"time_limit": OPT_LIMIT_S, "mip_rel_gap": 0.0, "disp": False})
    if res.status != 0:
        return res.status, None, None
    if relax:
        return 0, float(res.fun), None
    xm = 0
    for j in range(nT):
        if res.x[j] > 0.5:
            xm |= 1 << j
    return 0, int(round(res.fun)), xm


def verify_fill(xm, tmask, cmask):
    b = 0
    for j in bits(xm):
        b ^= tmask[j]
    return b == cmask


def spanning_forest(E):
    """Edge indices of a union-find spanning forest of the edge list E."""
    parent = {}

    def find(v):
        while parent.setdefault(v, v) != v:
            parent[v] = parent[parent[v]]
            v = parent[v]
        return v
    out = set()
    for i, (a, b) in enumerate(E):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb
            out.add(i)
    return out


def cocycle_packing(E, tmask, cmask):
    """Greedy disjoint cocycle certificates. Returns (k, certs[(phi, Dmask)], timeouts, errors)."""
    nE, edges_of = len(E), E
    nT = len(tmask)
    L = popcount(cmask)
    nphi, nD, ns = nE, nT, nT
    nv = nphi + nD + ns + 1
    ent = []
    for j, tm in enumerate(tmask):
        for e in bits(tm):
            ent.append((j, e, 1.0))
        ent.append((j, nphi + j, -1.0))
        ent.append((j, nphi + nD + j, -2.0))
    for e in bits(cmask):
        ent.append((nT, e, 1.0))
    ent.append((nT, nv - 1, -2.0))
    A = _sparse(ent, nT + 1, nv)
    lo = np.array([0.0] * nT + [1.0])
    cons = LinearConstraint(A, lo, lo)
    obj = np.array([0.0] * nphi + [1.0] * nD + [0.0] * ns + [0.0])
    integ = np.ones(nv)
    # Gauge fixing (exact): phi and phi + delta(f) for a vertex function f have the same
    # coboundary and the same parity on the cycle C, so phi may vanish on a spanning forest.
    forest = spanning_forest(edges_of)
    used, certs, timeouts, errors = 0, [], 0, []
    while len(certs) < MAX_CERTS:
        # Exact feasibility pre-check: a certificate avoiding `used` exists iff the GF(2)
        # system {phi.t = 0 for t in used, phi.C = 1} is solvable (for fillable C, any
        # solution has nonempty coboundary). Skips slow MIP proofs of parity infeasibility.
        urows = [tmask[j] for j in bits(used)]
        if gf2_solve(urows + [cmask], [0] * len(urows) + [1], nE)[0] is None:
            break
        ub = np.array([0.0 if e in forest else 1.0 for e in range(nphi)]
                      + [0.0 if used >> j & 1 else 1.0 for j in range(nD)]
                      + [1.0] * ns + [float((L - 1) // 2)])
        res = milp(obj, constraints=cons, bounds=Bounds(np.zeros(nv), ub), integrality=integ,
                   options={"time_limit": CERT_LIMIT_S, "disp": False})
        if res.x is None:
            if res.status == 1:
                timeouts += 1
            break
        if res.status == 1:
            timeouts += 1
        phi = sum(1 << e for e in range(nphi) if res.x[e] > 0.5)
        D = sum(1 << j for j in range(nT) if res.x[nphi + j] > 0.5)
        Dre = sum(1 << j for j, tm in enumerate(tmask) if popcount(phi & tm) % 2)
        if Dre != D or popcount(phi & cmask) % 2 != 1 or D == 0 or D & used:
            errors.append({"phi": bits(phi), "D": bits(D), "D_recomputed": bits(Dre)})
            break
        certs.append((phi, D))
        used |= D
    return len(certs), certs, timeouts, errors


def star_packing(nE, tmask, cmask):
    """Max C-edges with nonempty, pairwise disjoint triangle stars (exact ILP)."""
    cedges = [e for e in bits(cmask) if any(tm >> e & 1 for tm in tmask)]
    if not cedges:
        return 0
    ent, rows = [], 0
    for tm in tmask:
        inc = [i for i, e in enumerate(cedges) if tm >> e & 1]
        if len(inc) > 1:
            for i in inc:
                ent.append((rows, i, 1.0))
            rows += 1
    n = len(cedges)
    kw = {}
    if rows:
        kw["constraints"] = LinearConstraint(_sparse(ent, rows, n), -np.inf, 1.0)
    res = milp(-np.ones(n), bounds=Bounds(np.zeros(n), np.ones(n)), integrality=np.ones(n),
               options={"time_limit": OPT_LIMIT_S, "disp": False}, **kw)
    if res.status != 0:
        return None
    return int(round(-res.fun))


# ---------------------------------------------------------------- evaluation

def evaluate(edges, cyc, brute=False):
    E, eidx, T, tmask = flag_complex(edges)
    nE = len(E)
    cmask = cycle_mask(eidx, cyc)
    L = popcount(cmask)
    rec = {"n": len({v for e in E for v in e}), "m_edges": nE, "m_tri": len(T), "L": L,
           "B_len": math.ceil(L / 3), "validity_errors": [], "unproven": False}
    fill_rank = fillable_by_rank(nE, tmask, cmask)
    phi = infeasibility_certificate(nE, tmask, cmask)
    rec["fillable"] = fill_rank
    if (phi is None) != fill_rank:
        rec["validity_errors"].append("rank_vs_certificate_disagree")
    if phi is not None:
        rec["infeas_cert"] = bits(phi)
        if not verify_infeasibility_certificate(phi, tmask, cmask):
            rec["validity_errors"].append("infeasibility_certificate_invalid")
    st, opt, xm = fill_milp(nE, tmask, cmask)
    rec["ilp_status"] = int(st)
    if st == 2:
        if fill_rank:
            rec["validity_errors"].append("ilp_infeasible_but_rank_fillable")
    elif st == 0:
        if not fill_rank:
            rec["validity_errors"].append("ilp_feasible_but_rank_unfillable")
        if not verify_fill(xm, tmask, cmask) or popcount(xm) != opt:
            rec["validity_errors"].append("fill_reverification_failed")
        rec["OPT"] = opt
    else:
        rec["unproven"] = True
    if brute:
        bopt, nmin = brute_force_opt(nE, tmask, cmask)
        rec["OPT_brute"], rec["n_opt_fills"] = bopt, nmin
        if bopt != rec.get("OPT"):
            rec["validity_errors"].append("brute_force_opt_disagree")
    if fill_rank and st == 0:
        lst, lp, _ = fill_milp(nE, tmask, cmask, relax=True)
        rec["LP"] = lp if lst == 0 else None
        rec["B_LP"] = math.ceil(lp - 1e-7) if lst == 0 else None
        k, certs, tos, errs = cocycle_packing(E, tmask, cmask)
        rec["B_coc"], rec["cert_timeouts"] = k, tos
        rec["cert_sizes"] = [popcount(D) for _, D in certs]
        if errs:
            rec["validity_errors"].append("cocycle_certificate_invalid")
            rec["cert_errors"] = errs
        if k > opt:
            rec["validity_errors"].append("B_coc_above_OPT")
        rec["B_star"] = star_packing(nE, tmask, cmask)
        if rec["B_star"] is None:
            rec["unproven"] = True
        elif rec["B_star"] > opt:
            rec["validity_errors"].append("B_star_above_OPT")
    return rec


# ---------------------------------------------------------------- generators

DIRS = [(1, 0), (0, 1), (-1, 1), (-1, 0), (0, -1), (1, -1)]


def hexagon(R):
    pts = sorted((q, r) for q in range(-R, R + 1) for r in range(-R, R + 1) if max(abs(q), abs(r), abs(q + r)) <= R)
    idx = {p: i for i, p in enumerate(pts)}
    edges = sorted({tuple(sorted((idx[p], idx[(p[0] + dq, p[1] + dr)])))
                    for p in pts for dq, dr in DIRS if (p[0] + dq, p[1] + dr) in idx})
    return pts, idx, edges


def boundary_cycle(edge_set):
    """Ordered vertex cycle if edge_set is one simple cycle, else None."""
    adj = {}
    for a, b in edge_set:
        adj.setdefault(a, []).append(b)
        adj.setdefault(b, []).append(a)
    if not adj or any(len(v) != 2 for v in adj.values()):
        return None
    start = min(adj)
    cyc, prev, cur = [start], None, start
    while True:
        nxt = adj[cur][0] if adj[cur][0] != prev else adj[cur][1]
        if nxt == start:
            break
        cyc.append(nxt)
        prev, cur = cur, nxt
    return cyc if len(cyc) == len(adj) else None


def grow_region(rng, T, lo, hi):
    """Grow an edge-connected triangle region; returns (cycle, m) or (None, m)."""
    m = rng.randint(lo, hi)
    tedges = [((a, b), (a, c), (b, c)) for a, b, c in T]
    by_edge = {}
    for j, es in enumerate(tedges):
        for e in es:
            by_edge.setdefault(e, []).append(j)
    for _ in range(50):
        region = {rng.choice(range(len(T)))}
        while len(region) < m:
            front = sorted({k for j in region for e in tedges[j] for k in by_edge[e]} - region)
            region.add(rng.choice(front))
        cnt = {}
        for j in region:
            for e in tedges[j]:
                cnt[e] = cnt.get(e, 0) + 1
        cyc = boundary_cycle([e for e, c in cnt.items() if c % 2])
        if cyc is not None:
            return cyc, m
    return None, m


def random_walk_cycle(rng, edges):
    adj = {}
    for a, b in edges:
        adj.setdefault(a, set()).add(b)
        adj.setdefault(b, set()).add(a)
    verts = sorted(adj)
    if not verts:
        return None
    for _ in range(500):
        v0 = rng.choice(verts)
        path = [v0]
        while True:
            cur = path[-1]
            if len(path) >= 4 and v0 in adj[cur] and rng.random() < 0.25:
                return path
            cand = sorted(adj[cur] - set(path))
            if not cand:
                break
            path.append(rng.choice(cand))
    return None


def gen_lattice_disk(s, host):
    _, _, edges = host
    _, _, T, _ = flag_complex(edges)
    rng = random.Random(s)
    cyc, m = grow_region(rng, T, 4, 30)
    return (edges, cyc, {"m": m}) if cyc else None


def gen_gnp(s):
    rng = random.Random(s)
    n = rng.randint(7, 12)
    p = rng.uniform(0.3, 0.6)
    edges = [(i, j) for i in range(n) for j in range(i + 1, n) if rng.random() < p]
    cyc = random_walk_cycle(rng, edges)
    return (edges, cyc, {"n": n, "p": p}) if cyc else None


def gen_lattice_plus(s, host):
    pts, idx, edges = host
    _, _, T, _ = flag_complex(edges)
    rng = random.Random(s)
    k = rng.randint(3, 15)
    d2 = sorted((idx[a], idx[b]) for a, b in itertools.combinations(pts, 2)
                if (abs(a[0] - b[0]) + abs(a[1] - b[1]) + abs(a[0] + a[1] - b[0] - b[1])) // 2 == 2)
    extra = rng.sample(d2, k)
    aug = sorted(set(edges) | {tuple(sorted(e)) for e in extra})
    meta = {"k": k}
    if s % 2 == 0:
        cyc, m = grow_region(rng, T, 4, 24)
        meta["m"] = m
    else:
        cyc = random_walk_cycle(rng, aug)
    return (aug, cyc, meta) if cyc else None


def relabel(edges, cyc, s):
    verts = sorted({v for e in edges for v in e})
    sh = verts[:]
    random.Random(10**6 + s).shuffle(sh)
    mp = dict(zip(verts, sh))
    return [(mp[a], mp[b]) for a, b in edges], [mp[v] for v in cyc]


def controls():
    hx2 = hexagon(2)
    E2, _, T2, _ = flag_complex(hx2[2])
    bd = [e for e in E2 if sum(set(e) <= set(t) for t in T2) == 1]
    oct_edges = [(a, b) for a, b in itertools.combinations(range(6), 2) if (a, b) not in {(0, 1), (2, 3), (4, 5)}]
    ann = [(i, (i + 1) % 4) for i in range(4)] + [(4 + i, 4 + (i + 1) % 4) for i in range(4)] \
        + [(i, 4 + i) for i in range(4)] + [((i + 1) % 4, 4 + i) for i in range(4)]
    return [
        ("triangle", [(0, 1), (1, 2), (0, 2)], [0, 1, 2], {"fillable": True, "OPT": 1}),
        ("octahedron_equator", oct_edges, [2, 4, 3, 5], {"fillable": True, "OPT": 4, "n_opt_fills": 2}),
        ("bare_4cycle", [(0, 1), (1, 2), (2, 3), (0, 3)], [0, 1, 2, 3], {"fillable": False}),
        ("annulus_outer", ann, [0, 1, 2, 3], {"fillable": False, "m_tri": 8}),
        ("hexagon_R2_boundary", hx2[2], boundary_cycle(bd), {"fillable": True, "OPT": 24, "m_tri": 24}),
    ]


def exhaustive():
    for n, cyc in ((5, [0, 1, 2, 3, 4]), (5, [0, 1, 2, 3]), (6, [0, 1, 2, 3, 4, 5]), (6, [0, 1, 2, 3, 4])):
        ce = {tuple(sorted((cyc[i], cyc[(i + 1) % len(cyc)]))) for i in range(len(cyc))}
        rest = [e for e in itertools.combinations(range(n), 2) if e not in ce]
        for mask in range(1 << len(rest)):
            yield f"K{n}_C{len(cyc)}_{mask}", sorted(ce) + [rest[i] for i in range(len(rest)) if mask >> i & 1], cyc


# ---------------------------------------------------------------- driver

class WallAlarm(Exception):
    pass


def peak_rss():
    r = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return r if sys.platform == "darwin" else r * 1024


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def git(*args):
    try:
        return subprocess.run(["git", *args], cwd=HERE, capture_output=True, text=True, check=True).stdout.strip()
    except Exception as exc:  # noqa: BLE001
        return f"error: {exc}"


def main():
    t0 = time.time()
    art = os.environ.get("MATHGRAPH_ARTIFACT_DIR") or os.path.join(HERE, "_artifacts")
    os.makedirs(art, exist_ok=True)
    try:
        resource.setrlimit(resource.RLIMIT_AS, (MEM_BYTES, MEM_BYTES))
        rlimit = "set"
    except (ValueError, OSError) as exc:
        rlimit = f"failed: {exc!r}"

    def on_alarm(*_):
        raise WallAlarm()
    signal.signal(signal.SIGALRM, on_alarm)
    signal.alarm(WALL_S)

    out = {
        "bead": "mathgraph-wkg.27",
        "checkout": git("rev-parse", "HEAD"),
        "git_status_porcelain": git("status", "--porcelain"),
        "protocol_sha256": sha(os.path.join(HERE, "preregistration.md")),
        "code_sha256": sha(os.path.abspath(__file__)),
        "versions": {"python": sys.version, "numpy": np.__version__, "scipy": scipy.__version__,
                     "platform": platform.platform()},
        "command": "MATHGRAPH_ARTIFACT_DIR=... uv run --offline --with scipy==1.18.1 python experiments/cloud50/wkg-27/run.py",
        "settings": {"wall_s": WALL_S, "mem_bytes": MEM_BYTES, "opt_time_limit_s": OPT_LIMIT_S,
                     "cert_time_limit_s": CERT_LIMIT_S, "max_certs": MAX_CERTS, "seeds": [0, N_SEEDS - 1]},
        "rlimit_as": rlimit,
    }
    cases_f = open(os.path.join(art, "cases.jsonl"), "w")
    validity, inconcl, recs = [], [], {"lattice_disk": [], "gnp": [], "lattice_plus": []}
    skipped = {k: [] for k in recs}
    controls_out, exh = [], {"instances": 0, "fillable": 0, "validity_errors": 0, "unproven": 0}
    reason = None

    def log(rec):
        cases_f.write(json.dumps(rec) + "\n")
        if peak_rss() > MEM_BYTES:
            raise MemoryError("peak RSS above 4 GiB")

    def instance_payload(edges, cyc):
        return {"edges": sorted([min(a, b), max(a, b)] for a, b in edges), "cycle": list(cyc)}

    try:
        # 1. controls
        for name, edges, cyc, expect in controls():
            r = evaluate(edges, cyc, brute=True)
            r.update(domain="control", name=name)
            mism = [k for k, v in expect.items() if r.get(k) != v]
            r["expect"], r["mismatch"] = expect, mism
            if mism:
                inconcl.append(f"control {name} mismatch {mism}")
            if r["validity_errors"]:
                validity.append({**r, **instance_payload(edges, cyc)})
            controls_out.append({k: r.get(k) for k in ("name", "fillable", "OPT", "OPT_brute", "n_opt_fills", "LP",
                                                        "B_len", "B_coc", "B_star", "m_tri", "L", "mismatch",
                                                        "validity_errors")})
            log(r)
        print(f"[{time.time() - t0:.1f}s] controls done", flush=True)

        # host checks: lattice hosts have no 2-cycles
        hosts = {4: hexagon(4), 3: hexagon(3)}
        out["host_checks"] = {}
        for R, h in hosts.items():
            E, _, T, tm = flag_complex(h[2])
            _, null = gf2_solve(edge_rows(len(E), tm), [0] * len(E), len(T))
            out["host_checks"][f"hexagon_R{R}"] = {"triangles": len(T), "expected": 6 * R * R,
                                                   "kernel_dim": len(null)}
            if len(T) != 6 * R * R or null:
                inconcl.append(f"host hexagon R{R} check failed")

        # 2-4. generated families with relabeling
        gens = {"lattice_disk": lambda s: gen_lattice_disk(s, hosts[4]),
                "gnp": gen_gnp,
                "lattice_plus": lambda s: gen_lattice_plus(s, hosts[3])}
        for fam, gen in gens.items():
            for s in range(N_SEEDS):
                g = gen(s)
                if g is None:
                    skipped[fam].append(s)
                    log({"domain": fam, "seed": s, "skipped": True})
                    continue
                edges, cyc, meta = g
                r = evaluate(edges, cyc)
                r.update(domain=fam, seed=s, meta=meta)
                if fam == "lattice_disk" and r.get("OPT") != meta["m"]:
                    inconcl.append(f"lattice_disk seed {s}: OPT {r.get('OPT')} != m {meta['m']}")
                re, rc = relabel(edges, cyc, s)
                rr = evaluate(re, rc)
                r["relabel"] = {k: rr.get(k) for k in ("fillable", "OPT", "LP", "B_coc", "B_star", "validity_errors")}
                if rr["validity_errors"]:
                    r["validity_errors"] += ["relabel:" + v for v in rr["validity_errors"]]
                inv = [k for k in ("fillable", "OPT") if rr.get(k) != r.get(k)]
                if (r.get("LP") is None) != (rr.get("LP") is None) or (
                        r.get("LP") is not None and abs(r["LP"] - rr["LP"]) > 1e-6):
                    inv.append("LP")
                r["relabel"]["invariant_fail"] = inv
                if inv:
                    inconcl.append(f"{fam} seed {s}: relabel invariant {inv}")
                if rr["unproven"]:
                    r["unproven"] = True
                if r["validity_errors"]:
                    validity.append({**r, **instance_payload(edges, cyc)})
                r["instance"] = instance_payload(edges, cyc)
                recs[fam].append(r)
                log(r)
            print(f"[{time.time() - t0:.1f}s] {fam} done ({len(recs[fam])} cases)", flush=True)

        # 5. exhaustive oracle
        for name, edges, cyc in exhaustive():
            r = evaluate(edges, cyc, brute=True)
            r.update(domain="exhaustive", name=name)
            exh["instances"] += 1
            exh["fillable"] += r["fillable"]
            exh["unproven"] += r["unproven"]
            exh["max_OPT"] = max(exh.get("max_OPT", 0), r.get("OPT") or 0)
            exh["B_coc_eq_OPT"] = exh.get("B_coc_eq_OPT", 0) + (r.get("B_coc") is not None and r["B_coc"] == r["OPT"])
            if r["validity_errors"]:
                exh["validity_errors"] += 1
                validity.append({**r, **instance_payload(edges, cyc)})
            if r["unproven"]:
                inconcl.append(f"exhaustive {name} unproven")
            log(r)
        print(f"[{time.time() - t0:.1f}s] exhaustive done ({exh['instances']})", flush=True)
    except WallAlarm:
        reason = "wall alarm (1500 s) fired"
    except MemoryError as exc:
        reason = f"memory bound: {exc}"
    finally:
        signal.alarm(0)
        cases_f.close()

    # ------------------------------------------------------------ scoring
    def med(xs):
        return statistics.median(xs) if xs else None

    def frac(xs):
        return sum(xs) / len(xs) if xs else None

    fam_out, pooled_tau = {}, []
    for fam, rs in recs.items():
        unproven = [r for r in rs if r["unproven"]]
        good = [r for r in rs if r["fillable"] and r.get("OPT") is not None and not r["unproven"]]
        tau = [(r["B_coc"] - r["B_len"]) / r["B_len"] for r in good]
        pooled_tau += tau
        fam_out[fam] = {
            "generated": len(rs), "skipped_seeds": skipped[fam], "unfillable": sum(not r["fillable"] for r in rs),
            "unproven": len(unproven), "denominator": len(good),
            "median_tau": med(tau),
            "median_tau_star": med([(r["B_star"] - r["B_len"]) / r["B_len"] for r in good]),
            "median_tau_LP": med([(r["B_LP"] - r["B_len"]) / r["B_len"] for r in good]),
            "median_Bcoc_over_OPT": med([r["B_coc"] / r["OPT"] for r in good]),
            "median_Blen_over_OPT": med([r["B_len"] / r["OPT"] for r in good]),
            "median_BLP_over_OPT": med([r["B_LP"] / r["OPT"] for r in good]),
            "frac_Bcoc_eq_OPT": frac([r["B_coc"] == r["OPT"] for r in good]),
            "frac_Bcoc_gt_BLP": frac([r["B_coc"] > r["B_LP"] for r in good]),
            "frac_Bcoc_lt_BLP": frac([r["B_coc"] < r["B_LP"] for r in good]),
            "frac_Bstar_eq_OPT": frac([r["B_star"] == r["OPT"] for r in good]),
            "frac_Bstar_gt_BLP": frac([r["B_star"] > r["B_LP"] for r in good]),
            "frac_Bstar_lt_BLP": frac([r["B_star"] < r["B_LP"] for r in good]),
            "frac_Bcoc_gt_Bstar": frac([r["B_coc"] > r["B_star"] for r in good]),
            "cert_timeouts": sum(r.get("cert_timeouts", 0) for r in rs),
            "relabel_Bcoc_changed": sum(r["relabel"]["B_coc"] != r["B_coc"] for r in good),
            "median_OPT": med([r["OPT"] for r in good]), "median_L": med([r["L"] for r in good]),
        }
        if unproven:
            inconcl.append(f"{fam}: {len(unproven)} unproven instances")
    all_good = [r for rs in recs.values() for r in rs if r["fillable"] and r.get("OPT") is not None and not r["unproven"]]
    gap = max(all_good, key=lambda r: (r["OPT"] - r["B_coc"], -r["m_tri"]), default=None)
    pooled = {"denominator": len(pooled_tau), "median_tau": med(pooled_tau),
              "frac_tau_ge_0.10": frac([t >= 0.10 for t in pooled_tau])}

    if validity:
        verdict = "FAIL"
        why = f"{len(validity)} validity failure(s)"
    elif reason or inconcl or pooled["denominator"] < 96:
        verdict = "INCONCLUSIVE"
        why = reason or (inconcl[:20] if inconcl else f"denominator {pooled['denominator']} < 96")
    elif pooled["median_tau"] >= 0.10:
        verdict, why = "PASS", f"pooled median tau {pooled['median_tau']:.4f} >= 0.10"
    else:
        verdict, why = "FAIL", f"pooled median tau {pooled['median_tau']:.4f} < 0.10"

    out.update({
        "verdict": verdict, "verdict_reason": why,
        "verdict_type": "exhaustive validity over 1,632 instances (family 5); empirical tightening on the tested generated families",
        "controls": controls_out, "families": fam_out, "pooled": pooled, "exhaustive": exh,
        "inconclusive_flags": inconcl, "validity_failures": len(validity),
        "witness_validity_failure": min(
            ({k: v.get(k) for k in ("domain", "name", "seed", "validity_errors", "edges", "cycle", "m_tri")}
             for v in validity), key=lambda v: (v["m_tri"], len(v["edges"])), default=None),
        "witness_largest_gap": None if gap is None else {
            "domain": gap["domain"], "seed": gap["seed"], "OPT": gap["OPT"], "B_coc": gap["B_coc"],
            "B_LP": gap["B_LP"], "B_star": gap["B_star"], "L": gap["L"], **gap["instance"]},
        "wall_s": round(time.time() - t0, 1), "peak_rss_bytes": peak_rss(),
        "cases_jsonl": os.path.join(art, "cases.jsonl"),
    })
    with open(os.path.join(HERE, "result.json"), "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps({k: out[k] for k in ("verdict", "verdict_reason", "pooled", "wall_s")}), flush=True)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""bw4: smallest Z-acyclic noncollapsible flag 2-complex, exhaustive over geng."""
import argparse
from collections import Counter
from fractions import Fraction
import hashlib
from itertools import combinations
from math import gcd
from multiprocessing import Pool
import json
import os
from pathlib import Path
import platform
import resource
import shutil
import signal
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
OEIS_A001349 = [1, 1, 2, 6, 21, 112, 853, 11117, 261080, 11716571]
MOD = 8
WALL_SECONDS = 6 * 3600
STATE_LIMIT = 200_000
ORACLE_MAX_N = 7
NAUTY_SOURCE = ("https://pallini.di.uniroma1.it/nauty2_9_3.tar.gz",
                "9fc4edae04f88a0f5883985be3b39cf7f898fd6cc96e96b9ee25452743cc1b5b")
GENG_SHA256 = "d101c89eea309041ea626d88f86e1408ca04080426ee1ce00ff9b13077d04f84"
COMMAND = ('MATHGRAPH_ARTIFACT_DIR="$(mktemp -d)" uv run python '
           'experiments/cloud50/wkg-28-minimal/run.py --max-n 10')


def require(ok, message):
    if not ok:
        raise ValueError(message)


# ---------- graphs and complexes ----------

def decode(g6):
    """graph6 (n <= 62) -> (n, sorted edges (i, j) with i < j)."""
    b = g6.strip().encode() if isinstance(g6, str) else g6.strip()
    n = b[0] - 63
    bits = 0
    for c in b[1:]:
        bits = bits << 6 | (c - 63)
    top = 6 * (len(b) - 1) - 1
    edges, k = [], 0
    for j in range(1, n):
        for i in range(j):
            if bits >> (top - k) & 1:
                edges.append((i, j))
            k += 1
    return n, sorted(edges)


def triangles(n, edges):
    adj = [0] * n
    for i, j in edges:
        adj[i] |= 1 << j
        adj[j] |= 1 << i
    out = []
    for i, j in edges:
        common = adj[i] & adj[j] & ~((1 << (j + 1)) - 1)
        while common:
            k = (common & -common).bit_length() - 1
            out.append((i, j, k))
            common &= common - 1
    return out


def sides(t):
    a, b, c = t
    return (a, b), (a, c), (b, c)


def peel(n, edges, tris):
    """Greedy collapse. Returns surviving (triangles, edges, vertices)."""
    on = {e: [] for e in edges}
    for t in tris:
        for e in sides(t):
            on[e].append(t)
    count = {e: len(ts) for e, ts in on.items()}
    alive, live = set(tris), set(edges)
    stack = [e for e in edges if count[e] == 1]
    while stack:
        e = stack.pop()
        if e not in live or count[e] != 1:
            continue
        t = next(t for t in on[e] if t in alive)
        alive.remove(t)
        live.remove(e)
        count[e] = 0
        for f in sides(t):
            if f != e:
                count[f] -= 1
                if count[f] == 1:
                    stack.append(f)
    incident = {v: set() for v in range(n)}
    for e in live:
        for v in e:
            incident[v].add(e)
    leaves = [v for v in range(n) if len(incident[v]) == 1]
    while leaves:
        v = leaves.pop()
        if len(incident[v]) != 1:
            continue
        (e,) = incident.pop(v)
        require(count[e] == 0, "leaf edge lies in a surviving triangle")
        live.remove(e)
        w = e[0] + e[1] - v
        incident[w].remove(e)
        if len(incident[w]) == 1:
            leaves.append(w)
    return alive, live, set(incident)


def core_nonempty(core):
    alive, _, verts = core
    return bool(alive) or len(verts) > 1


# ---------- homology A: Smith normal form ----------

def smith(m):
    """Nonzero invariant factors of an integer matrix (list of rows)."""
    m = [list(r) for r in m if any(r)]
    diag = []
    while m and m[0]:
        nz = [(abs(v), i, j) for i, r in enumerate(m) for j, v in enumerate(r) if v]
        if not nz:
            break
        _, i, j = min(nz)
        while True:
            p, clean = m[i][j], True
            for r in range(len(m)):
                if r != i and m[r][j]:
                    q = m[r][j] // p
                    m[r] = [a - q * b for a, b in zip(m[r], m[i])]
                    clean &= not m[r][j]
            for c in range(len(m[i])):
                if c != j and m[i][c]:
                    q = m[i][c] // p
                    for row in m:
                        row[c] -= q * row[j]
                    clean &= not m[i][c]
            if clean:
                break
            rest = [(abs(m[i][c]), i, c) for c in range(len(m[i])) if m[i][c]]
            rest += [(abs(m[r][j]), r, j) for r in range(len(m)) if m[r][j]]
            _, i, j = min(rest)
        diag.append(abs(m[i][j]))
        m = [r[:j] + r[j + 1:] for k, r in enumerate(m) if k != i]
        m = [r for r in m if any(r)]
    for a in range(len(diag)):
        for b in range(a + 1, len(diag)):
            g = gcd(diag[a], diag[b])
            diag[a], diag[b] = g, diag[a] * diag[b] // g
    return diag


def boundaries(n, edges, tris):
    eidx = {e: k for k, e in enumerate(edges)}
    d1 = [[0] * len(edges) for _ in range(n)]
    for k, (i, j) in enumerate(edges):
        d1[i][k], d1[j][k] = -1, 1
    d2 = [[0] * len(tris) for _ in edges]
    for k, (a, b, c) in enumerate(tris):
        d2[eidx[(b, c)]][k] += 1
        d2[eidx[(a, c)]][k] -= 1
        d2[eidx[(a, b)]][k] += 1
    return d1, d2


def homology_snf(n, edges, tris):
    d1, d2 = boundaries(n, edges, tris)
    s1, s2 = smith(d1), smith(d2)
    r1, r2 = len(s1), len(s2)
    betti = (n - r1 - 1, len(edges) - r1 - r2, len(tris) - r2)
    torsion = [d for d in s1 + s2 if d > 1]
    require(all(d == 1 for d in s1), "graph boundary has torsion")
    return {"betti": betti, "torsion": torsion,
            "acyclic": betti == (0, 0, 0) and not torsion}


# ---------- homology B: ranks over Q, GF(2), GF(3) and det M ----------

def rank_q(m):
    rows = [[Fraction(v) for v in r] for r in m]
    rank, cols = 0, len(rows[0]) if rows else 0
    for c in range(cols):
        piv = next((r for r in range(rank, len(rows)) if rows[r][c]), None)
        if piv is None:
            continue
        rows[rank], rows[piv] = rows[piv], rows[rank]
        for r in range(len(rows)):
            if r != rank and rows[r][c]:
                f = rows[r][c] / rows[rank][c]
                rows[r] = [a - f * b for a, b in zip(rows[r], rows[rank])]
        rank += 1
    return rank


def rank_p(m, p):
    rows = [[v % p for v in r] for r in m]
    rank, cols = 0, len(rows[0]) if rows else 0
    for c in range(cols):
        piv = next((r for r in range(rank, len(rows)) if rows[r][c]), None)
        if piv is None:
            continue
        rows[rank], rows[piv] = rows[piv], rows[rank]
        inv = pow(rows[rank][c], -1, p)
        for r in range(len(rows)):
            if r != rank and rows[r][c]:
                f = rows[r][c] * inv % p
                rows[r] = [(a - f * b) % p for a, b in zip(rows[r], rows[rank])]
        rank += 1
    return rank


def bareiss_det(m):
    m = [list(r) for r in m]
    size, sign, prev = len(m), 1, 1
    for k in range(size - 1):
        if not m[k][k]:
            swap = next((r for r in range(k + 1, size) if m[r][k]), None)
            if swap is None:
                return 0
            m[k], m[swap] = m[swap], m[k]
            sign = -sign
        for i in range(k + 1, size):
            for j in range(k + 1, size):
                m[i][j] = (m[i][j] * m[k][k] - m[i][k] * m[k][j]) // prev
        prev = m[k][k]
    return sign * m[-1][-1] if size else 1


def tree_edges(n, edges):
    nbrs = {v: [] for v in range(n)}
    for e in edges:
        nbrs[e[0]].append((e[1], e))
        nbrs[e[1]].append((e[0], e))
    seen, queue, tree = {0}, [0], set()
    for v in queue:
        for w, e in nbrs[v]:
            if w not in seen:
                seen.add(w)
                tree.add(e)
                queue.append(w)
    require(len(seen) == n, "complex is not connected")
    return tree


def homology_ranks(n, edges, tris):
    d1, d2 = boundaries(n, edges, tris)
    out = {}
    for name, rk in (("Q", rank_q), ("GF2", lambda m: rank_p(m, 2)),
                     ("GF3", lambda m: rank_p(m, 3))):
        r1, r2 = rk(d1), rk(d2)
        out[name] = (n - r1 - 1, len(edges) - r1 - r2, len(tris) - r2)
    tree = tree_edges(n, edges)
    rows = [d2[k] for k, e in enumerate(edges) if e not in tree]
    require(len(rows) == len(tris), "M is not square (chi != 1)")
    out["det"] = abs(bareiss_det(rows))
    out["acyclic"] = out["det"] == 1
    if out["acyclic"]:
        require(all(out[f] == (0, 0, 0) for f in ("Q", "GF2", "GF3")),
                "det 1 but a field Betti number is positive")
    return out


def homology(n, edges, tris):
    """Both implementations plus the preregistered consistency checks."""
    a, b = homology_snf(n, edges, tris), homology_ranks(n, edges, tris)
    require(a["acyclic"] == b["acyclic"], "SNF and det disagree on acyclicity")
    require(a["betti"] == b["Q"], "SNF and rational Betti numbers disagree")
    if b["det"]:
        prod = 1
        for d in a["torsion"]:
            prod *= d
        require(a["betti"] == (0, 0, 0) and prod == b["det"],
                "SNF torsion product differs from |det M|")
    for p, f in ((2, "GF2"), (3, "GF3")):
        t = sum(d % p == 0 for d in a["torsion"])
        q0, q1, q2 = a["betti"]
        require(b[f] == (q0, q1 + t, q2 + t), f"universal coefficients fail over {f}")
    return {"betti": list(a["betti"]), "torsion": a["torsion"], "det": b["det"],
            "GF2": list(b["GF2"]), "GF3": list(b["GF3"]), "acyclic": a["acyclic"]}


# ---------- exhaustive collapse oracle ----------

def exact_collapse(n, edges, tris):
    if n - len(edges) + len(tris) != 1:
        return False, 0
    dead, visited = set(), 0

    def search(state):
        nonlocal visited
        verts, es, ts = state
        if state in dead:
            return False
        visited += 1
        require(visited <= STATE_LIMIT, f"oracle exceeded {STATE_LIMIT} states")
        if len(verts) == 1:
            return True
        cof = Counter(e for t in ts for e in sides(t))
        for t in sorted(ts):
            for e in sides(t):
                if cof[e] == 1 and search((verts, es - {e}, ts - {t})):
                    return True
        deg = Counter(v for e in es for v in e)
        for e in sorted(es):
            if not cof[e]:
                for v in e:
                    if deg[v] == 1 and search((verts - {v}, es - {e}, ts)):
                        return True
        dead.add(state)
        return False

    return search((frozenset(range(n)), frozenset(edges), frozenset(tris))), visited


# ---------- workers ----------

def work(job):
    n, res, keep_chi1 = job
    geng = shutil.which("geng")
    proc = subprocess.Popen([geng, "-cq", str(n), f"{res}/{MOD}"],
                            stdout=subprocess.PIPE)
    counts = Counter()
    chi1, candidates = [], []
    for line in proc.stdout:
        counts["graphs"] += 1
        nn, edges = decode(line)
        tris = triangles(nn, edges)
        if nn - len(edges) + len(tris) != 1:
            continue
        counts["chi1"] += 1
        core = peel(nn, edges, tris)
        empty = not core_nonempty(core)
        if keep_chi1:
            chi1.append((line.strip().decode(), empty))
        if empty:
            continue
        counts["core"] += 1
        h = homology(nn, edges, tris)
        candidates.append((line.strip().decode(), len(core[0]), h))
        counts["witnesses"] += h["acyclic"]
    require(proc.wait() == 0, f"geng exited {proc.returncode} on n={n} res={res}")
    counts["candidates"] = len(candidates)
    return {"res": res, "counts": dict(counts), "chi1": chi1, "candidates": candidates}


def certify(g6):
    n, edges = decode(g6)
    tris = triangles(n, edges)
    require(n - len(edges) + len(tris) == 1, "witness chi != 1")
    alive = peel(n, edges, tris)[0]
    require(alive, "witness core has no triangles")
    deg = Counter(e for t in alive for e in sides(t))
    require(min(deg.values()) >= 2, "witness core has a free edge")
    tree = tree_edges(n, edges)
    _, d2 = boundaries(n, edges, tris)
    rows = [d2[k] for k, e in enumerate(edges) if e not in tree]
    require(abs(bareiss_det(rows)) == 1, "witness |det M| != 1")
    return {"graph6": g6, "n": n, "edges": edges, "E": len(edges), "T": len(tris),
            "core_triangles": sorted(alive)}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-n", type=int, default=10)
    ap.add_argument("--out", default=str(HERE / "result.json"))
    args = ap.parse_args()
    art = Path(os.environ["MATHGRAPH_ARTIFACT_DIR"])
    art.mkdir(parents=True, exist_ok=True)
    start = time.time()
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError("wall budget")))
    signal.alarm(WALL_SECONDS)

    geng = shutil.which("geng")
    git = lambda *a: subprocess.run(["git", *a], cwd=HERE, capture_output=True, text=True).stdout.strip()
    result = {
        "bead": "mathgraph-bw4", "command": COMMAND,
        "checkout": git("rev-parse", "HEAD"), "dirty": bool(git("status", "--porcelain")),
        "hashes": {p: sha(HERE / p) for p in ("preregistration.md", "run.py")},
        "geng": {"path": geng, "sha256": sha(geng) if geng else None,
                 "expected_sha256": GENG_SHA256, "source": NAUTY_SOURCE,
                 "usage": subprocess.run([geng, "-help"], capture_output=True, text=True).stderr.splitlines()[:2] if geng else None},
        "python": sys.version, "platform": platform.platform(),
        "max_n": args.max_n, "mod": MOD, "per_n": {}, "witnesses": [], "error": None,
    }
    verdict = None
    try:
        require(geng and sha(geng) == GENG_SHA256, "geng missing or hash mismatch")
        with Pool(MOD) as pool:
            for n in range(1, args.max_n + 1):
                parts = pool.map(work, [(n, r, n <= ORACLE_MAX_N) for r in range(MOD)])
                total = Counter()
                for part in parts:
                    total.update(part["counts"])
                row = {"counts": dict(total), "by_res": {p["res"]: p["counts"] for p in parts},
                       "oeis": OEIS_A001349[n - 1]}
                require(total["graphs"] == OEIS_A001349[n - 1], f"OEIS count mismatch at n={n}")
                cands = [c for p in parts for c in p["candidates"]]
                sig = Counter((tuple(h["betti"]), tuple(h["torsion"])) for _, _, h in cands)
                row["candidate_homology"] = [{"betti": list(b), "torsion": list(t), "count": k}
                                             for (b, t), k in sorted(sig.items())]
                with open(art / f"candidates-n{n}.g6", "w") as fh:
                    for g6, core_t, h in cands:
                        fh.write(f"{g6}\t{core_t}\t{json.dumps(h, separators=(',', ':'))}\n")
                if n <= ORACLE_MAX_N:
                    states, agree = 0, 0
                    for g6, empty in (c for p in parts for c in p["chi1"]):
                        nn, edges = decode(g6)
                        ok, seen = exact_collapse(nn, edges, triangles(nn, edges))
                        require(ok == empty, f"oracle disagrees with greedy on {g6}")
                        agree += 1
                        states = max(states, seen)
                    row["oracle"] = {"checked": agree, "max_states": states}
                result["per_n"][n] = row
                print(n, dict(total), f"{time.time() - start:.0f}s", flush=True)
                wit = [certify(g6) for g6, _, h in cands if h["acyclic"]]
                if wit:
                    result["witnesses"] = wit
                    result["min_n"] = n
                    verdict = "EXHAUSTIVE PASS"
                    break
        if verdict is None:
            verdict = f"INCONCLUSIVE: no witness through n={args.max_n}"
    except Exception as exc:  # noqa: BLE001 - every failure is recorded as INCONCLUSIVE
        verdict = "INCONCLUSIVE: invalid run"
        result["error"] = f"{type(exc).__name__}: {exc}"
    signal.alarm(0)
    result["verdict"] = verdict
    result["elapsed_s"] = round(time.time() - start, 1)
    result["peak_rss"] = {"self": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                          "children": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
                          "unit": "bytes" if sys.platform == "darwin" else "KiB"}
    with open(art / "witnesses.txt", "w") as fh:
        for w in result["witnesses"]:
            fh.write(f"{w['graph6']}\t{' '.join(f'{u}-{v}' for u, v in w['edges'])}\n")
    Path(args.out).write_text(json.dumps(result, indent=1) + "\n")
    print(verdict, result["error"] or "")


if __name__ == "__main__":
    main()

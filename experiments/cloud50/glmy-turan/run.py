#!/usr/bin/env python3
"""Mantel and Turan bounds for GLMY path homology (mathgraph-xdt1).

S1  every DAG with n <= 8, all degrees, GF(2) and GF(3): Theorem A, its extremal family, Conjecture E.
S2  every simple digraph with n <= 6, degrees <= 3, GF(2) and GF(3): Theorem A (C3-free), Conjecture F,
    Key Lemma, cone lemma, maxima against the C3-join constructions.
S3  exact formulas on structured families and the vertex lemma (proved; a mismatch is a code bug).
S4  seeded annealing search above the bound (DAG n = 9..12, k = 2, 3; digraph n = 7..10, k = 1).
See sandbox-handoffs/mathgraph-xdt1-prereg.md.
"""

import argparse
import hashlib
import importlib.util
import itertools
import json
import math
import platform
import random
import resource
import shutil
import subprocess
import sys
import time
from collections import Counter
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PREREG = ROOT / "sandbox-handoffs" / "mathgraph-xdt1-prereg.md"
PROTOCOL_SHA = "af28f34a619bcccfa385a99bc025a36e7f97c9a4dbb1e0ae4f90bf4402473483"
RESULT = ROOT / "results" / "mathgraph-xdt1.json"
GENG, DIRECTG = shutil.which("geng"), shutil.which("directg")
PRIMES = (2, 3)
SECONDS = 6 * 3600
PROCS = 8
A003087 = {1: 1, 2: 2, 3: 6, 4: 31, 5: 302, 6: 5984, 7: 243668, 8: 20286025}  # DAGs
A000273 = {1: 1, 2: 3, 3: 16, 4: 218, 5: 9608, 6: 1540944}                    # simple digraphs
FAMILY_DAG = {4: 2, 5: 4, 6: 2, 7: 4, 8: 2}       # extremal DAG classes (Theorem A)
FAMILY_C3FREE = {4: 6, 5: 12, 6: 10}              # extremal C3-free digraph classes (Theorem A)
WITNESSES = 10


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


# ---------------------------------------------------------------- path homology

def rank(rows, p):
    """Rank over GF(p) of rows given as [(column, sign), ...]."""
    if p == 2:
        basis = {}
        for row in rows:
            v = 0
            for c, _ in row:
                v ^= 1 << c
            while v:
                h = v.bit_length() - 1
                if h not in basis:
                    basis[h] = v
                    break
                v ^= basis[h]
        return len(basis)
    pivots = {}
    for row in rows:
        v = {}
        for c, s in row:
            v[c] = (v.get(c, 0) + s) % p
        v = {c: x for c, x in v.items() if x}
        while v:
            c = max(v)
            if c not in pivots:
                inv = pow(v[c], p - 2, p)
                pivots[c] = {cc: x * inv % p for cc, x in v.items()}
                break
            f = v[c]
            for cc, x in pivots[c].items():
                y = (v.get(cc, 0) - f * x) % p
                if y:
                    v[cc] = y
                else:
                    v.pop(cc, None)
    return len(pivots)


def allowed_paths(n, arcs, top=None):
    """Allowed paths by length: layers[k] = paths with k arcs. top=None runs until a layer is empty."""
    out = [[] for _ in range(n)]
    for a, b in arcs:
        out[a].append(b)
    layers = [[(v,) for v in range(n)]]
    while layers[-1] and (top is None or len(layers) <= top):
        layers.append([path + (w,) for path in layers[-1] for w in out[path[-1]]])
    return layers


def betti(n, arcs, primes=PRIMES, kmax=None):
    """Reduced regular GLMY Betti numbers {p: [b0, ..., b_kmax]}.

    beta_k = |A_k| - rk D_k - rk D_{k+1} + rk F_{k+1}, D = boundary on allowed paths (D_0 the
    augmentation), F = its block on non-allowed regular faces. kmax=None (DAGs only) runs to the
    longest path and pads with zeros to degree n-1.
    """
    layers = allowed_paths(n, arcs, None if kmax is None else kmax + 1)
    top = max(len(layers) - 2, 0) if kmax is None else kmax
    while len(layers) < top + 2:
        layers.append([])
    rk_d = {p: [1 if n else 0] for p in primes}
    rk_f = {p: [0] for p in primes}
    for k in range(1, top + 2):
        previous, index, rows = set(layers[k - 1]), {}, []
        for path in layers[k]:
            row = []
            for i in range(k + 1):
                if 0 < i < k and path[i - 1] == path[i + 1]:
                    continue  # non-regular face, dropped
                face = path[:i] + path[i + 1:]
                row.append((index.setdefault(face, len(index)), -1 if i % 2 else 1, face in previous))
            rows.append(row)
        for p in primes:
            rk_d[p].append(rank([[(c, s) for c, s, _ in row] for row in rows], p))
            rk_f[p].append(rank([[(c, s) for c, s, ok in row if not ok] for row in rows], p))
    pad = max(n - 1 - top, 0) if kmax is None else 0
    return {p: [len(layers[k]) - rk_d[p][k] - rk_d[p][k + 1] + rk_f[p][k + 1] for k in range(top + 1)]
            + [0] * pad for p in primes}


def turan(k, n):
    """T_k(n) = max over a_0 + ... + a_k = n, a_i >= 1, of prod(a_i - 1); 0 if n < k + 1."""
    if n < k + 1:
        return 0
    q, r = divmod(n, k + 1)
    return (q ** r) * ((q - 1) ** (k + 1 - r))  # balanced parts are optimal (AM-GM on a_i - 1)


# ---------------------------------------------------------------- combinatorial predicates

def arcset(arcs):
    return set(arcs)


def neighbours(n, arcs):
    nb = [set() for _ in range(n)]
    for a, b in arcs:
        nb[a].add(b)
        nb[b].add(a)
    return nb


def induced_c3(n, arcs, through=None):
    """Some triple carrying exactly the three arcs of a directed cycle (optionally through a vertex)."""
    A = arcset(arcs)
    return any(induced_c3_triple(A, *t) for t in itertools.combinations(range(n), 3)
               if through is None or through in t)


def diamonds(n, arcs):
    """Pairs (x, z), x != z, joined by at least two directed 2-paths."""
    out = [[] for _ in range(n)]
    for a, b in arcs:
        out[a].append(b)
    ends = Counter((x, z) for x in range(n) for y in out[x] for z in out[y] if z != x)
    return [pair for pair, c in ends.items() if c > 1]


def in_family(n, arcs):
    """Underlying graph K_{floor(n/2), ceil(n/2)} and diamond-free (Theorem A equality)."""
    nb = neighbours(n, arcs)
    side = {0: 0}
    stack = [0]
    while stack:
        x = stack.pop()
        for y in nb[x]:
            if y not in side:
                side[y] = 1 - side[x]
                stack.append(y)
            elif side[y] == side[x]:
                return False
    if len(side) < n:
        return False
    a = sum(1 for v in side if side[v] == 0)
    if sorted((a, n - a)) != [n // 2, n - n // 2]:
        return False
    if sum(len(x) for x in nb) // 2 != a * (n - a):
        return False
    return not diamonds(n, arcs)


def one_way_or_one_reversed(n, arcs):
    """DAG classification: all arcs from one side to the other, except at most one."""
    nb = neighbours(n, arcs)
    side = {0: 0}
    stack = [0]
    while stack:
        x = stack.pop()
        for y in nb[x]:
            if y not in side:
                side[y] = 1 - side[x]
                stack.append(y)
    forward = sum(1 for a, b in arcs if side[a] == 0)
    return min(forward, len(arcs) - forward) <= 1


def link_classes(n, arcs, u):
    """c_u: classes of N(u) under x ~ y when a triangle or square through u has u-arcs at x and y."""
    A = arcset(arcs)
    nb = neighbours(n, arcs)
    N = sorted(nb[u])
    parent = {x: x for x in N}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def join(x, y):
        parent[find(x)] = find(y)

    others = [w for w in range(n) if w != u]
    inn = [x for x in N if (x, u) in A]
    out = [y for y in N if (u, y) in A]
    for x, y in itertools.combinations(N, 2):
        if y in nb[x] and not induced_c3_triple(A, u, x, y):
            join(x, y)  # a triangle that is not an induced C3 carries a transitive 2-path
    for x, y in itertools.combinations(inn, 2):
        if any((w, x) in A and (w, y) in A for w in others if w not in (x, y)):
            join(x, y)  # w -> x -> u, w -> y -> u
    for x, y in itertools.combinations(out, 2):
        if any((x, w) in A and (y, w) in A for w in others if w not in (x, y)):
            join(x, y)  # u -> x -> w, u -> y -> w
    for x in inn:
        for y in out:
            if x != y and any((x, w) in A and (w, y) in A for w in others if w not in (x, y)):
                join(x, y)  # x -> u -> y against x -> w -> y
    return len({find(x) for x in N})


def induced_c3_triple(A, a, b, c):
    """Exactly three arcs inside, each vertex the tail of one and the head of one.

    Distinct tails alone also match a digon plus an incident arc (0->2, 2->0, 1->2); that
    defect voided run 1 (results/mathgraph-xdt1-run1-voided.json).
    """
    inside = [(x, y) for x in (a, b, c) for y in (a, b, c) if x != y and (x, y) in A]
    return len(inside) == 3 and len({x for x, _ in inside}) == 3 and len({y for _, y in inside}) == 3


def components(n, arcs):
    nb = neighbours(n, arcs)
    seen, c = set(), 0
    for s in range(n):
        if s in seen:
            continue
        c += 1
        stack = [s]
        seen.add(s)
        while stack:
            x = stack.pop()
            for y in nb[x] - seen:
                seen.add(y)
                stack.append(y)
    return c


def delete(n, arcs, u):
    relabel = {v: i for i, v in enumerate(w for w in range(n) if w != u)}
    return n - 1, [(relabel[a], relabel[b]) for a, b in arcs if u not in (a, b)]


def cone_apex_off_c3(n, arcs):
    """Some vertex adjacent to all others and on no induced C3."""
    nb = neighbours(n, arcs)
    return any(len(nb[v]) == n - 1 and not induced_c3(n, arcs, v) for v in range(n))


def maxdeg_vertex_off_c3(n, arcs):
    nb = neighbours(n, arcs)
    top = max((len(x) for x in nb), default=0)
    return any(len(nb[v]) == top and not induced_c3(n, arcs, v) for v in range(n))


# ---------------------------------------------------------------- enumeration

def stream(n, res, mod, acyclic):
    geng = subprocess.Popen([GENG, "-q", str(n), f"{res}/{mod}"], stdout=subprocess.PIPE)
    dig = subprocess.Popen([DIRECTG, "-q", "-T"] + (["-a"] if acyclic else []),
                           stdin=geng.stdout, stdout=subprocess.PIPE, text=True)
    geng.stdout.close()
    for line in dig.stdout:
        t = list(map(int, line.split()))
        yield t[0], [(t[2 + 2 * i], t[3 + 2 * i]) for i in range(t[1])]
    require(dig.wait() == 0 and geng.wait() == 0, f"nauty failed on n={n} {res}/{mod}")


def load_oracle():
    spec = importlib.util.spec_from_file_location("wkg24", HERE.parent / "wkg-24" / "homology.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.oracle


def keep(store, item):
    if len(store) < WITNESSES:
        store.append(item)


def s1_job(job):
    """Every DAG in one geng residue: Theorem A, family, Conjecture E, oracle gate, field differences."""
    n, res, mod, deadline = job
    oracle = load_oracle() if n <= 7 else None
    T = [turan(k, n) for k in range(max(n, 2))]
    s = {"n": n, "count": 0, "max": {p: [0] * n for p in PRIMES}, "argmax": {p: [None] * n for p in PRIMES},
         "attain": {p: [0] * n for p in PRIMES}, "violations_E": [], "violations_A": [], "family_mismatch": [],
         "classification_mismatch": [], "extremal_A": 0, "oracle_checked": 0, "oracle_mismatch": [],
         "field_diff": 0, "field_diff_examples": [], "timeout": False}
    for _, arcs in stream(n, res, mod, True):
        if time.time() > deadline:
            s["timeout"] = True
            break
        s["count"] += 1
        b = betti(n, arcs)
        for p in PRIMES:
            for k in range(n):
                v = b[p][k]
                if v > s["max"][p][k]:
                    s["max"][p][k], s["argmax"][p][k] = v, arcs
                if v > T[k]:
                    keep(s["violations_E"], {"p": p, "k": k, "beta": v, "arcs": arcs})
                if v == T[k] and T[k] > 0:
                    s["attain"][p][k] += 1
        if b[2] != b[3]:
            s["field_diff"] += 1
            keep(s["field_diff_examples"], {"arcs": arcs, "gf2": b[2], "gf3": b[3]})
        b1 = {p: (b[p][1] if n > 1 else 0) for p in PRIMES}
        if any(b1[p] > T[1] for p in PRIMES):
            keep(s["violations_A"], {"arcs": arcs, "beta1": b1})
        if n >= 4:
            extremal = [b1[p] == T[1] for p in PRIMES]
            member = in_family(n, arcs)
            if any(e != member for e in extremal):
                keep(s["family_mismatch"], {"arcs": arcs, "beta1": b1, "in_family": member})
            if member:
                s["extremal_A"] += 1
                if not one_way_or_one_reversed(n, arcs):
                    keep(s["classification_mismatch"], arcs)
        if oracle is not None:
            s["oracle_checked"] += 1
            if oracle(n, frozenset(arcs)).beta1 != b1[2]:
                keep(s["oracle_mismatch"], arcs)
    return s


def s2_job(job):
    """Every simple digraph in one geng residue, degrees <= 3."""
    n, res, mod, deadline = job
    T = [turan(k, n) for k in range(4)]
    s = {"n": n, "count": 0, "max": {p: [0] * 4 for p in PRIMES}, "argmax": {p: [None] * 4 for p in PRIMES},
         "violations_F": [], "violations_A": [], "c3free": 0, "c3free_extremal": 0, "family_mismatch": [],
         "cone_mismatch": [], "key_lemma_fail": [], "extremal_with_c3": 0, "extremal_with_c3_examples": [],
         "dense_max_beta1": 0, "field_diff": 0, "field_diff_examples": [], "timeout": False}
    for _, arcs in stream(n, res, mod, False):
        if time.time() > deadline:
            s["timeout"] = True
            break
        s["count"] += 1
        b = betti(n, arcs, kmax=3)
        for p in PRIMES:
            for k in range(4):
                if b[p][k] > s["max"][p][k]:
                    s["max"][p][k], s["argmax"][p][k] = b[p][k], arcs
        if b[2] != b[3]:
            s["field_diff"] += 1
            keep(s["field_diff_examples"], {"arcs": arcs, "gf2": b[2], "gf3": b[3]})
        b1 = {p: b[p][1] for p in PRIMES}
        c3 = induced_c3(n, arcs)
        exceeds = any(b1[p] > T[1] for p in PRIMES)
        if n >= 4 and exceeds:
            keep(s["violations_F"], {"arcs": arcs, "beta1": b1})
        if (not c3 or maxdeg_vertex_off_c3(n, arcs)) and exceeds:
            keep(s["violations_A"], {"arcs": arcs, "beta1": b1})
        if cone_apex_off_c3(n, arcs) and any(b1[p] for p in PRIMES):
            keep(s["cone_mismatch"], {"arcs": arcs, "beta1": b1})
        extremal = n >= 4 and all(b1[p] == T[1] for p in PRIMES)
        if not c3:
            s["c3free"] += 1
            if n >= 4:
                member = in_family(n, arcs)
                if any((b1[p] == T[1]) != member for p in PRIMES):
                    keep(s["family_mismatch"], {"arcs": arcs, "beta1": b1, "in_family": member})
                s["c3free_extremal"] += member
        elif extremal:
            s["extremal_with_c3"] += 1
            keep(s["extremal_with_c3_examples"], arcs)
        if n >= 5 and min(link_classes(n, arcs, u) for u in range(n)) > n // 2:
            keep(s["key_lemma_fail"], arcs)
        nb = neighbours(n, arcs)
        if min(len(x) for x in nb) > n / 2:
            s["dense_max_beta1"] = max(s["dense_max_beta1"], b1[2], b1[3])
    return s


def merge(parts, keys_max, keys_list, keys_sum):
    """Combine per-residue summaries of one n."""
    out = {"n": parts[0]["n"]}
    for key in keys_sum:
        out[key] = sum(part[key] for part in parts)
    for key in keys_list:
        out[key] = [w for part in parts for w in part[key]][:WITNESSES]
    for key in keys_max:
        out[key] = max(part[key] for part in parts)
    out["timeout"] = any(part["timeout"] for part in parts)
    width = len(parts[0]["max"][PRIMES[0]])
    out["max"], out["argmax"] = {}, {}
    for p in PRIMES:
        out["max"][p], out["argmax"][p] = [], []
        for k in range(width):
            best = max(parts, key=lambda part: part["max"][p][k])
            out["max"][p].append(best["max"][p][k])
            out["argmax"][p].append(best["argmax"][p][k])
    if "attain" in parts[0]:
        out["attain"] = {p: [sum(part["attain"][p][k] for part in parts) for k in range(width)] for p in PRIMES}
    return out


def jobs_for(n, big, mod_big, deadline):
    mod = mod_big if n >= big else 1
    return [(n, r, mod, deadline) for r in range(mod)]


def run_enumeration(fn, ns, big, mod_big, deadline, keys):
    by_n = {n: [] for n in ns}
    jobs = [job for n in ns for job in jobs_for(n, big, mod_big, deadline)]
    with Pool(PROCS) as pool:
        for part in pool.imap_unordered(fn, jobs):
            by_n[part["n"]].append(part)
    return {n: merge(by_n[n], *keys) for n in ns}


S1_KEYS = ([], ["violations_E", "violations_A", "family_mismatch", "classification_mismatch",
                "oracle_mismatch", "field_diff_examples"],
           ["count", "extremal_A", "oracle_checked", "field_diff"])
S2_KEYS = (["dense_max_beta1"], ["violations_F", "violations_A", "family_mismatch", "cone_mismatch",
                                 "key_lemma_fail", "extremal_with_c3_examples", "field_diff_examples"],
           ["count", "c3free", "c3free_extremal", "extremal_with_c3", "field_diff"])


def stage_s1(deadline, n_max=8):
    per = run_enumeration(s1_job, range(1, n_max + 1), 7, 64, deadline, S1_KEYS)
    counts_ok = all(per[n]["count"] == A003087[n] for n in per)
    timeout = any(per[n]["timeout"] for n in per)
    oracle_ok = all(not per[n]["oracle_mismatch"] for n in per) and all(
        per[n]["oracle_checked"] == A003087[n] for n in per if n <= 7)
    a_bad = any(per[n]["violations_A"] or per[n]["family_mismatch"] or per[n]["classification_mismatch"]
                for n in per)
    family_ok = all(per[n]["extremal_A"] == FAMILY_DAG[n] for n in per if n >= 4)
    e_bad = any(per[n]["violations_E"] for n in per)
    gates = counts_ok and oracle_ok and not timeout
    verdict_a = "FALSIFIED" if a_bad or (gates and not family_ok) else (
        f"PASS (proof; exhaustive over DAGs n <= {n_max})" if gates else "INCONCLUSIVE")
    verdict_e = "FALSIFIED" if e_bad else (
        f"PASS (exhaustive over DAGs n <= {n_max}, GF(2) and GF(3))" if gates else "INCONCLUSIVE")
    return {"verdict_theorem_A": verdict_a, "verdict_conjecture_E": verdict_e,
            "gates": {"counts_match_A003087": counts_ok, "oracle_agrees_n_le_7": oracle_ok,
                      "completed": not timeout, "family_counts_match": family_ok},
            "expected_family_counts": FAMILY_DAG, "per_n": per}


def stage_s2(deadline, n_max=6):
    per = run_enumeration(s2_job, range(1, n_max + 1), 6, 32, deadline, S2_KEYS)
    counts_ok = all(per[n]["count"] == A000273[n] for n in per)
    timeout = any(per[n]["timeout"] for n in per)
    gates = counts_ok and not timeout
    a_bad = any(per[n]["violations_A"] or per[n]["family_mismatch"] or per[n]["cone_mismatch"] for n in per)
    family_ok = all(per[n]["c3free_extremal"] == FAMILY_C3FREE[n] for n in per if n >= 4)
    f_bad = any(per[n]["violations_F"] for n in per)
    key_bad = any(per[n]["key_lemma_fail"] for n in per)
    joins = {"beta2_C3_join_D": {n: n - 4 for n in (5, 6)}, "beta3_C3_join_C3": {6: 1}}
    observed = {"beta2_max": {n: max(per[n]["max"][p][2] for p in PRIMES) for n in per},
                "beta3_max": {n: max(per[n]["max"][p][3] for p in PRIMES) for n in per}}
    return {"verdict_theorem_A_c3free": "FALSIFIED" if a_bad or (gates and not family_ok) else (
                f"PASS (proof; exhaustive over digraphs n <= {n_max})" if gates else "INCONCLUSIVE"),
            "verdict_conjecture_F": "FALSIFIED" if f_bad else (
                f"PASS (exhaustive over digraphs 4 <= n <= {n_max}, GF(2) and GF(3))" if gates else "INCONCLUSIVE"),
            "verdict_key_lemma": "FAILS" if key_bad else (
                f"HOLDS (exhaustive 5 <= n <= {n_max})" if gates else "INCONCLUSIVE"),
            "gates": {"counts_match_A000273": counts_ok, "completed": not timeout,
                      "c3free_family_counts_match": family_ok},
            "expected_c3free_family_counts": FAMILY_C3FREE, "join_constructions": joins,
            "observed_maxima": observed, "per_n": per}


# ---------------------------------------------------------------- S3 structured families

def layered(sizes, consecutive=True):
    layers, off = [], 0
    for s in sizes:
        layers.append(list(range(off, off + s)))
        off += s
    arcs = [(a, b) for i in range(len(layers)) for j in range(i + 1, len(layers))
            if (j == i + 1 or not consecutive) for a in layers[i] for b in layers[j]]
    return off, arcs


def join(g, h):
    (n1, e1), (n2, e2) = g, h
    return n1 + n2, e1 + [(a + n1, b + n1) for a, b in e2] + [(a, b + n1) for a in range(n1) for b in range(n2)]


C3 = (3, [(0, 1), (1, 2), (2, 0)])


def discrete(m):
    return m, []


def rp2_face_poset():
    """Transitive DAG of the face poset of the 6-vertex RP^2 (order complex = its subdivision)."""
    tris = [(1, 2, 4), (1, 2, 6), (1, 3, 5), (1, 3, 6), (1, 4, 5), (2, 3, 4), (2, 3, 5), (2, 5, 6),
            (3, 4, 6), (4, 5, 6)]
    faces = sorted({frozenset(s) for t in tris for r in (1, 2, 3) for s in itertools.combinations(t, r)},
                   key=lambda f: (len(f), sorted(f)))
    index = {f: i for i, f in enumerate(faces)}
    return len(faces), [(index[f], index[g]) for f in faces for g in faces if f < g]


def expect(name, got, want, failures):
    if got != want:
        failures.append({"case": name, "got": got, "want": want})


def stage_s3():
    failures, cases = [], 0

    def check(name, n, arcs, want, kmax=None):
        nonlocal cases
        cases += 1
        b = betti(n, arcs, kmax=kmax)
        for p in PRIMES:
            expect(f"{name} GF({p})", b[p][:len(want)], want, failures)

    check("C3", *C3, [0, 1], kmax=1)
    for m in range(1, 6):
        check(f"D{m}", *discrete(m), [m - 1])
        check(f"C3*D{m}", *join(C3, discrete(m)), [0, 0, m - 1, 0], kmax=3)
    check("C3*C3", *join(C3, C3), [0, 0, 0, 1], kmax=3)
    for a in range(2, 6):
        for b_ in range(a, 6):
            n, arcs = layered([a, b_])
            check(f"K{a},{b_} one-way", n, arcs, [0, (a - 1) * (b_ - 1)])
            arcs = [(arcs[0][1], arcs[0][0])] + arcs[1:]
            check(f"K{a},{b_} one reversed", n, arcs, [0, (a - 1) * (b_ - 1)])
    for length in range(1, 5):
        for sizes in itertools.product(range(1, 4), repeat=length):
            if sum(sizes) > 10:
                continue
            prod = math.prod(s - 1 for s in sizes)
            want = [0] * (length - 1) + [prod] if length > 1 else [sizes[0] - 1]
            check(f"layered {sizes}", *layered(sizes), want)
            check(f"ordinal sum {sizes}", *layered(sizes, consecutive=False), want)
    for k in range(1, 5):
        n, arcs = layered([2] * (k + 1))
        cases += 1
        expect(f"2^{k + 1} max degree", max(len(x) for x in neighbours(n, arcs)), 4 if k > 1 else 2, failures)
    n, arcs = layered([5, 2, 2])
    check("A5B2C2", n, arcs, [0, 0, 4])
    check("A5B2C2 minus a sink", *delete(n, arcs, n - 1), [0, 0, 0])
    check("digon 0<->2,0->3,1->2,1->3", 4, [(0, 2), (2, 0), (0, 3), (1, 2), (1, 3)], [0, 1], kmax=1)
    cases += 1
    expect("digon example in family", in_family(4, [(0, 2), (2, 0), (0, 3), (1, 2), (1, 3)]), True, failures)
    n, arcs = rp2_face_poset()
    cases += 1
    b = betti(n, arcs, kmax=2)
    expect("RP2 face poset GF(2)", b[2], [0, 1, 1], failures)
    expect("RP2 face poset GF(3)", b[3], [0, 0, 0], failures)
    # vertex lemma: beta1(G) - beta1(G-u) <= c_u - j_u, every digraph n <= 5, every u
    lemma_checked = 0
    for n in range(1, 6):
        for _, arcs in stream(n, 0, 1, False):
            b = betti(n, arcs, kmax=1)
            for u in range(n):
                m, rest = delete(n, arcs, u)
                lemma_checked += 1
                touched = components(m, rest) - (components(n, arcs) - 1) if any(u in e for e in arcs) else 0
                bound = link_classes(n, arcs, u) - touched
                br = betti(m, rest, kmax=1) if m else {p: [0, 0] for p in PRIMES}
                for p in PRIMES:
                    if b[p][1] - br[p][1] > bound:
                        failures.append({"case": "vertex lemma", "arcs": arcs, "u": u, "p": p})
    return {"verdict": "PASS" if not failures else "BUG (voids run)", "cases": cases,
            "vertex_lemma_checks": lemma_checked, "failures": failures[:WITNESSES]}


# ---------------------------------------------------------------- S4 seeded annealing

S4_CELLS = [("dag", n, k) for n in (9, 10, 11, 12) for k in (2, 3)] + [("digraph", n, 1) for n in (7, 8, 9, 10)]
S4_RESTARTS, S4_STEPS = 8, 1500


def objective(kind, n, arcs, k):
    return betti(n, sorted(arcs), primes=(2,), kmax=k)[2][k]


def layered_start(rng, n, k, kind):
    cuts = sorted(rng.sample(range(1, n), k)) if kind == "dag" else [rng.randint(1, n - 1)]
    sizes = [b - a for a, b in zip([0] + cuts, cuts + [n])]
    arcs = set(layered(sizes)[1])
    pairs = [(i, j) for i in range(n) for j in range(n) if i != j and (kind != "dag" or i < j)]
    for pair in rng.sample(pairs, len(pairs) // 10):
        arcs ^= {pair}
    return arcs


def s4_job(job):
    kind, n, k, cell, deadline = job
    pairs = [(i, j) for i in range(n) for j in range(n) if i != j and (kind != "dag" or i < j)]
    best, witness, starts, timeout = -1, None, [], False
    for restart in range(S4_RESTARTS):
        rng = random.Random(1000 * cell + restart)
        arcs = layered_start(rng, n, k, kind) if restart % 4 == 0 else {p for p in pairs if rng.random() < 0.4}
        cur = objective(kind, n, arcs, k)
        starts.append(cur)
        for step in range(S4_STEPS):
            if time.time() > deadline:
                timeout = True
                break
            trial = set(arcs)
            for _ in range(rng.choice((1, 1, 2, 3))):
                trial ^= {rng.choice(pairs)}
            val = objective(kind, n, trial, k)
            temperature = max(0.05, 1.0 - step / S4_STEPS)
            if val >= cur or rng.random() < math.exp((val - cur) / temperature) * 0.1:
                arcs, cur = trial, val
            if cur > best:
                best, witness = cur, sorted(arcs)
        if timeout:
            break
    bound = turan(k, n)
    verdict = "FALSIFIED" if best > bound else ("PASS" if best == bound and not timeout else "INCONCLUSIVE")
    return {"kind": kind, "n": n, "k": k, "bound": bound, "best": best, "verdict": verdict,
            "witness": witness if best > bound else None, "start_values": starts, "timeout": timeout}


def stage_s4(deadline):
    jobs = [(kind, n, k, i, deadline) for i, (kind, n, k) in enumerate(S4_CELLS)]
    with Pool(PROCS) as pool:
        cells = list(pool.imap_unordered(s4_job, jobs))
    cells.sort(key=lambda c: (c["kind"], c["n"], c["k"]))
    worst = ("FALSIFIED" if any(c["verdict"] == "FALSIFIED" for c in cells) else
             "PASS" if all(c["verdict"] == "PASS" for c in cells) else "PARTIAL")
    return {"verdict": worst, "restarts": S4_RESTARTS, "steps": S4_STEPS,
            "seeds": "random.Random(1000 * cell_index + restart), cells in S4_CELLS order", "cells": cells}


# ---------------------------------------------------------------- driver

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def git_sha():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=HERE, text=True).strip()
    except Exception as error:  # noqa: BLE001
        return f"unavailable: {error}"


def peak_rss():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == "darwin" else 1024)


def pilot():
    """Timing on already-seen domains (DAGs n <= 7, digraphs n <= 5); writes nothing."""
    deadline = time.time() + SECONDS
    for name, fn, n_max in (("S1", stage_s1, 7), ("S2", stage_s2, 5)):
        t0 = time.monotonic()
        out = fn(deadline, n_max)
        print(json.dumps({"stage": name, "n_max": n_max, "seconds": round(time.monotonic() - t0, 1),
                          "counts": {n: out["per_n"][n]["count"] for n in out["per_n"]}}), flush=True)
    t0 = time.monotonic()
    print(json.dumps({"stage": "S3", "verdict": stage_s3()["verdict"],
                      "seconds": round(time.monotonic() - t0, 1)}), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pilot", action="store_true", help="time already-seen domains; no scoring")
    args = parser.parse_args()
    require(GENG and DIRECTG, "nauty geng/directg not on PATH")
    if args.pilot:
        pilot()
        return
    protocol = sha(PREREG)
    if protocol != PROTOCOL_SHA:
        sys.exit(f"preregistration hash {protocol} != frozen {PROTOCOL_SHA}")
    started, deadline = time.monotonic(), time.time() + SECONDS
    result = {"bead": "mathgraph-xdt1",
              "statement": "GLMY regular path homology, reduced Betti numbers, GF(2) and GF(3). Theorem A: "
                           "beta1 <= floor((n-2)^2/4) when some maximum-degree vertex lies on no induced directed "
                           "triangle; C3-free equality iff underlying K_{floor(n/2),ceil(n/2)} and diamond-free. "
                           "Conjecture E: beta~_k <= T_k(n) for DAGs. Conjecture F: beta1 <= T_1(n) for digraphs, n >= 4."}
    stages = {}
    for name, fn in (("S3", lambda: stage_s3()), ("S1", lambda: stage_s1(deadline)),
                     ("S2", lambda: stage_s2(deadline)), ("S4", lambda: stage_s4(deadline))):
        t0 = time.monotonic()
        stages[name] = fn()
        stages[name]["seconds"] = round(time.monotonic() - t0, 1)
        print(json.dumps({"stage": name, "seconds": stages[name]["seconds"],
                          **{k: v for k, v in stages[name].items() if k.startswith("verdict")}}), flush=True)
    result.update(stages)
    result["settings"] = {"primes": PRIMES, "processes": PROCS, "wall_seconds": SECONDS, "witness_cap": WITNESSES,
                          "s1": "DAGs n=1..8 via geng -q n res/mod | directg -q -T -a (mod 64 at n=7,8)",
                          "s2": "digraphs n=1..6 via geng -q n res/mod | directg -q -T (mod 32 at n=6), degrees <= 3",
                          "s4": {"cells": S4_CELLS, "restarts": S4_RESTARTS, "steps": S4_STEPS}}
    result["provenance"] = {
        "checkout": git_sha(), "protocol_sha256": protocol, "run_py_sha256": sha(__file__),
        "wkg24_homology_sha256": sha(HERE.parent / "wkg-24" / "homology.py"),
        "nauty": {"geng": GENG, "geng_sha256": sha(Path(GENG).resolve()), "directg": DIRECTG,
                  "directg_sha256": sha(Path(DIRECTG).resolve()), "version": Path(GENG).resolve().parts[-3]},
        "python": sys.version, "platform": platform.platform(), "packages": "stdlib only",
        "reproduction": "uv run python experiments/cloud50/glmy-turan/run.py",
        "elapsed_seconds": round(time.monotonic() - started, 1), "peak_rss_bytes_driver": peak_rss(),
        "peak_rss_bytes_children": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
        * (1 if sys.platform == "darwin" else 1024)}
    RESULT.write_text(json.dumps(result, indent=1, default=str) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k == "bead"}), flush=True)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""wrh1: do level-(n - 1) link-structure prunes P1 and P2 cut the cost of the 3tz pruned geng?

  build     compile geng-m{1,2,3,6,7,22,23,35,39,55}, counting builds geng-m{7,23,39,55}c,
            and level-(maxn - 1) drivers check-m{16,32,55} from prune_link.c
  validate  exhaustive plain-geng oracle checks (n <= max-n with r/8 partitions), n = 11
            nonempty mask-6 vs mask-22 check, n = 12 edge-limited checks (EIDX > 63),
            and direct level-(maxn - 1) oracle checks across n <= 8 and n = 10..14
  measure   preregistered paired timing comparison of geng-m7 and geng-m55 at n = 13, 14
            plus counting builds on n = 13 residue 58/1024
"""
import argparse
from collections import Counter
import importlib.util
import json
from multiprocessing import Pool
import os
from pathlib import Path
import random
import resource
import signal
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("n12", HERE.parent / "wkg-28-n12" / "run.py")
n12 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(n12)
t98, bw4, require, sha, lines = n12.t98, n12.bw4, n12.require, n12.sha, n12.lines

# Modes validated against the plain-geng oracle at n <= max-n:
#   3 = 1|2, 35 = 3|32 (P2 under weakest sound mask 3)
#   6 = 2|4, 22 = 6|16 (P1 under weakest sound mask 6)
#   7 = 1|2|4, 23 = 7|16, 39 = 7|32, 55 = 7|16|32 (production candidates)
VALIDATE_MODES = (3, 6, 7, 22, 23, 35, 39, 55)
BUILD_MODES = (1, 2, *VALIDATE_MODES)
COUNT_MODES = (7, 23, 39, 55)
CHECK_MODES = (16, 32, 55)
BUILDS = ({f"m{m}": (m, False) for m in BUILD_MODES}
          | {f"m{m}c": (m, True) for m in COUNT_MODES})

# Preregistered kivn timing sample: 16 residues at n = 13 (mod 1024), 8 at n = 14 (mod 65536).
N13 = sorted({0, 58, 511} | set(random.Random(0).sample(range(1024), 13)))
N14 = sorted(random.Random(1).sample(range(65536), 8))
COUNT_RESIDUE = (13, 58, 1024)
TORSION_G6 = "L?qa``{wttym~o"
RP2_N11_G6 = ("JCpVTqu\\rZ?", "JCR`upvvd]?")
OEIS_A000088 = (1, 2, 4, 11, 34, 156, 1044, 12346, 274668)


class InvalidRunError(Exception):
    """Raised on any validation failure or output mismatch."""


def check(ok, message):
    if not ok:
        raise InvalidRunError(message)


def level_p1(n, edges, tris=None):
    """P1 at level maxn - 1: chi(H) = V(H) - E(H) + T(H) <= 0."""
    if tris is None:
        tris = bw4.triangles(n, edges)
    return n - len(edges) + len(tris) <= 0


def level_p2(n, edges, tris=None):
    """P2 at level maxn - 1: H[V(F1)] is triangle-free, F1 = {e in E(H) : t_H(e) == 1}."""
    if tris is None:
        tris = bw4.triangles(n, edges)
    t_edge = Counter(s for tri in tris for s in bw4.sides(tri))
    vf1 = {u for e in edges if t_edge[e] == 1 for u in e}
    return not any(a in vf1 and b in vf1 and c in vf1 for a, b, c in tris)


def level_m55(n, edges, tris=None):
    """Combined level-(maxn - 1) acceptance for mode 55 = 1|2|4|16|32."""
    if tris is None:
        tris = bw4.triangles(n, edges)
    t_edge = Counter(s for tri in tris for s in bw4.sides(tri))
    return (t98.gf2_b2(n, tris) == 0
            and all(t_edge[e] >= 1 for e in edges)
            and level_p1(n, edges, tris)
            and level_p2(n, edges, tris))


def verify_vertex_deletions(n, edges, base_mask):
    """Directly verify theorems P1 (on mask 6) and P2 (on mask 3) across every H = G* - v."""
    if n < 2:
        return
    if base_mask & 6 == 6:
        for v in range(n):
            nh, eh = t98.delete_vertex(n, edges, v)
            check(level_p1(nh, eh), f"P1 theorem violated at vertex {v} on ({n}, {edges})")
    if base_mask & 3 == 3:
        for v in range(n):
            nh, eh = t98.delete_vertex(n, edges, v)
            check(level_p2(nh, eh), f"P2 theorem violated at vertex {v} on ({n}, {edges})")


def oracle(job):
    """Plain geng residue -> (count, {mode: set of graph6})."""
    n, res, mod, modes, *erange = job
    got, count = {m: set() for m in modes}, 0
    for g6 in lines([t98.geng_path(), "-cq", str(n), *erange, f"{res}/{mod}"]):
        count += 1
        nn, edges = bw4.decode(g6)
        base = n12.predicates(nn, edges)
        verify_vertex_deletions(nn, edges, base)
        for m in modes:
            need = m & 7
            if base & need == need:
                got[m].add(g6)
    return count, got


def n11_mask6_pair(job):
    """Compare geng-m6 and geng-m22 on one n = 11 residue and check every output with Python."""
    res, mod, bins = job
    b = Path(bins)
    m6 = lines([b / "geng-m6", "-cq", "11", f"{res}/{mod}"])
    m22 = lines([b / "geng-m22", "-cq", "11", f"{res}/{mod}"])
    check(len(m6) == len(set(m6)) and len(m22) == len(set(m22)) and set(m6) == set(m22),
          f"geng-m22 differs from geng-m6 at n=11 {res}/{mod}")
    for g6 in m22:
        nn, edges = bw4.decode(g6)
        base = n12.predicates(nn, edges)
        check(base & 6 == 6, f"geng-m22 emitted non-mask-6 graph {g6!r} at n=11 {res}/{mod}")
        verify_vertex_deletions(nn, edges, base)
    return [g.decode() for g in m22]


def encode(n, edges):
    """graph6 bytes for n <= 62."""
    edge_set = set(edges)
    bits = [int((i, j) in edge_set) for j in range(n) for i in range(j)]
    bits += [0] * (-len(bits) % 6)
    return bytes([n + 63] + [63 + int("".join(map(str, bits[k:k + 6])), 2)
                             for k in range(0, len(bits), 6)])


def relabel(n, edges, perm):
    return n, sorted((min(perm[i], perm[j]), max(perm[i], perm[j])) for i, j in edges)


def cylinder_graph(m):
    """2m-vertex triangulated cylinder (m >= 4): passes bits 1 & 2, chi = 0 (P1 True), P2 False."""
    edges = set()
    add = lambda u, v: edges.add((min(u, v), max(u, v)))
    for i in range(m):
        j = (i + 1) % m
        add(i, j)
        add(m + i, m + j)
        add(i, m + i)
        add(i, m + j)
    return 2 * m, sorted(edges)


def slit_bipyramid(n):
    """C_{n-2}-bipyramid minus one spoke (n >= 6): passes bits 1 & 2, chi = 1 (P1 False), P2 True."""
    k = n - 2
    edges = set()
    add = lambda u, v: edges.add((min(u, v), max(u, v)))
    for i in range(k):
        add(i, (i + 1) % k)
        add(i, k + 1)
        if i != 0:
            add(i, k)
    return n, sorted(edges)


def fan_graph(n):
    """(n - 2) triangles on hub edge (0, 1): passes bits 1 & 2, chi = 1 (P1 False), P2 False."""
    edges = [(0, 1)] + [(0, i) for i in range(2, n)] + [(1, i) for i in range(2, n)]
    return n, sorted(edges)


def run_check_driver(bins, mode, encoded_payload):
    out = subprocess.run([Path(bins) / f"check-m{mode}"], input=encoded_payload,
                         capture_output=True, check=True).stdout.split()
    return [int(x) for x in out]


def hook_check(bins, max_general_n=8, seed=0):
    """Direct oracle validation of check-m{16,32,55} evaluating mgprune(H, n, n + 1)."""
    general = []
    for n in range(1, max_general_n + 1):
        g6s = lines([t98.geng_path(), "-q", str(n)])
        check(len(g6s) == OEIS_A000088[n - 1], f"general geng count mismatch at n={n}")
        general.extend(g6s)
    gen_decoded = [bw4.decode(g) for g in general]
    gen_payload = b"\n".join(general) + b"\n"

    for mode, pred in ((16, level_p1), (32, level_p2), (55, level_m55)):
        got = run_check_driver(bins, mode, gen_payload)
        want = [int(not pred(n, e)) for n, e in gen_decoded]
        check(got == want, f"check-m{mode} differs from Python oracle on general graphs n<={max_general_n}")

    rng = random.Random(seed)
    large = []

    # 1. 260 relabelled vertex deletions of 0zo's n = 13 torsion graph (n = 12, EIDX up to 65):
    #    must pass P1, P2, and full m55 (cell: P1=True, P2=True).
    nt, et = bw4.decode(TORSION_G6)
    for v in range(nt):
        nh, eh = t98.delete_vertex(nt, et, v)
        for _ in range(20):
            large.append(("torsion_del", relabel(nh, eh, rng.sample(range(nh), nh))))

    # 2. 440 relabelled vertex deletions of the two n = 11 flag RP^2 graphs (n = 10):
    #    must all pass P1.
    for g6 in RP2_N11_G6:
        nr, er = bw4.decode(g6)
        for v in range(nr):
            nh, eh = t98.delete_vertex(nr, er, v)
            for _ in range(20):
                large.append(("rp2_del", relabel(nh, eh, rng.sample(range(nh), nh))))

    # 3. Synthetic frozen-survivor boundary families at n = 12..14 (EIDX up to 90)
    #    covering the remaining three truth-table cells of (P1, P2).
    for m in (6, 7):
        base_g = cylinder_graph(m)
        for _ in range(35):
            large.append(("cyl_T_F", relabel(*base_g, rng.sample(range(base_g[0]), base_g[0]))))
    for n in (12, 13, 14):
        sb = slit_bipyramid(n)
        fn = fan_graph(n)
        for _ in range(35):
            large.append(("slit_F_T", relabel(*sb, rng.sample(range(n), n))))
            large.append(("fan_F_F", relabel(*fn, rng.sample(range(n), n))))

    # 4. 2,000 random G(n, p) graphs at n = 11..14 (EIDX up to 90).
    for k in range(2000):
        n = rng.randint(11, 14)
        p = rng.choice((0.25, 0.35, 0.5)) if k % 2 else 0.2
        e = [(i, j) for j in range(n) for i in range(j) if rng.random() < p]
        large.append(("gnp", (n, sorted(e))))

    large_payload = b"\n".join(encode(*g) for _, g in large) + b"\n"
    got16 = run_check_driver(bins, 16, large_payload)
    got32 = run_check_driver(bins, 32, large_payload)
    got55 = run_check_driver(bins, 55, large_payload)

    cells_frozen_survivors = Counter()
    max_eidx = 0
    for idx, (tag, (n, e)) in enumerate(large):
        if e:
            max_eidx = max(max_eidx, max(j * (j - 1) // 2 + i for i, j in e))
        tris = bw4.triangles(n, e)
        p1 = level_p1(n, e, tris)
        p2 = level_p2(n, e, tris)
        m55 = level_m55(n, e, tris)
        check(got16[idx] == int(not p1), f"check-m16 mismatch on large[{idx}] ({tag})")
        check(got32[idx] == int(not p2), f"check-m32 mismatch on large[{idx}] ({tag})")
        check(got55[idx] == int(not m55), f"check-m55 mismatch on large[{idx}] ({tag})")
        if tag == "torsion_del":
            check(p1 and p2 and m55, "torsion deletion rejected at level maxn - 1")
        elif tag == "rp2_del":
            check(p1, "RP^2 deletion rejected by P1")
        elif tag == "cyl_T_F":
            check(p1 and not p2 and not m55, "cylinder boundary case did not hit (P1=T, P2=F)")
        elif tag == "slit_F_T":
            check((not p1) and p2 and not m55, "slit-bipyramid boundary case did not hit (P1=F, P2=T)")
        elif tag == "fan_F_F":
            check((not p1) and (not p2) and not m55, "fan boundary case did not hit (P1=F, P2=F)")

        t_edge = Counter(s for tri in tris for s in bw4.sides(tri))
        if t98.gf2_b2(n, tris) == 0 and all(t_edge[ed] >= 1 for ed in e):
            cells_frozen_survivors[f"P1={int(p1)},P2={int(p2)}"] += 1

    check(max_eidx > 63, f"large hook check did not reach EIDX > 63 (got {max_eidx})")
    check(len(cells_frozen_survivors) == 4 and min(cells_frozen_survivors.values()) >= 70,
          f"missing frozen-survivor (P1, P2) truth-table cell: {cells_frozen_survivors}")
    return {
        "general_max_n": max_general_n,
        "general_graphs": len(general),
        "large_graphs": len(large),
        "max_eidx": max_eidx,
        "large_rej_m16": sum(got16),
        "large_rej_m32": sum(got32),
        "large_rej_m55": sum(got55),
        "frozen_survivor_cells": dict(sorted(cells_frozen_survivors.items())),
    }


def cmd_build(args):
    check(sha(n12.TARBALL) == n12.NAUTY_SHA256, "nauty tarball hash mismatch")
    bins = Path(args.bins).resolve()
    bins.mkdir(parents=True, exist_ok=True)
    src = Path(tempfile.mkdtemp()) / "nauty2_9_3"
    subprocess.run(["tar", "xzf", n12.TARBALL, "-C", src.parent], check=True)
    run = lambda *a: subprocess.run(a, cwd=src, check=True, capture_output=True)
    run("./configure", *args.configure.split())
    run("make", *n12.OBJS)
    cc = os.environ.get("CC", "gcc")
    for name, (m, count) in BUILDS.items():
        run(cc, "-O3", "-o", bins / f"geng-{name}", "-DMAXN=WORDSIZE", "-DWORDSIZE=32",
            "-DPRUNE=mgprune", f"-DMG_MODE={m}", *(["-DMG_COUNT"] if count else []),
            "-I.", "geng.c", HERE / "prune_link.c", *n12.OBJS, *args.ldflags.split())
    for m in CHECK_MODES:
        run(cc, "-O3", "-o", bins / f"check-m{m}", "-DMAXN=WORDSIZE", "-DWORDSIZE=32",
            "-DMG_CHECK_MAIN", f"-DMG_MODE={m}",
            "-I.", HERE / "prune_link.c", *n12.OBJS, *args.ldflags.split())
    return {"stage": "build", **provenance(bins), "verdict": "BUILT"}


def cmd_validate(args):
    bins = Path(args.bins)
    result = {"stage": "validate", **provenance(bins), "per_n": {}}
    check(result["geng"]["sha256"] in (bw4.GENG_SHA256, t98.GENG_LINUX_SHA256),
          "plain geng hash not pinned")
    with Pool(args.procs) as pool:
        for n in range(1, args.max_n + 1):
            parts = pool.map(oracle, [(n, r, 8, VALIDATE_MODES) for r in range(8)])
            check(sum(c for c, _ in parts) == t98.OEIS_A001349[n - 1], f"OEIS mismatch at n={n}")
            row = {}
            for m in VALIDATE_MODES:
                want = set().union(*(g[m] for _, g in parts))
                have = lines([bins / f"geng-m{m}", "-cq", str(n)])
                check(len(have) == len(set(have)) and set(have) == want,
                      f"mode {m} differs from oracle at n={n}")
                if n >= 5:
                    split = [g for r in range(8)
                             for g in lines([bins / f"geng-m{m}", "-cq", str(n), f"{r}/8"])]
                    check(sorted(split) == sorted(have),
                          f"mode {m} res/mod split is not a partition at n={n}")
                row[str(m)] = len(want)
            result["per_n"][str(n)] = row
            print(n, row, flush=True)

        if args.max_n >= 10:
            # Nonempty end-to-end geng check for P1 under mask 6 at n = 11 (2 flag RP^2 graphs).
            n11_found = [g for part in pool.map(n11_mask6_pair, [(r, 64, str(bins)) for r in range(64)])
                         for g in part]
            check(sorted(n11_found) == sorted(RP2_N11_G6),
                  f"n=11 mask 6/22 outputs {n11_found} differ from expected flag RP^2 pair")
            result["n11_m6_vs_m22"] = {"residues": 64, "count": len(n11_found), "graphs": sorted(n11_found)}
            print(11, "m6==m22", result["n11_m6_vs_m22"], flush=True)

            # n = 12 edge-limited checks (reach EIDX > 63 and geng split level 9).
            n12_checks = {}
            have_m1 = lines([bins / "geng-m1", "-cq", "12", "12:15"])
            want_m1 = set().union(*(g[1] for _, g in pool.map(
                oracle, [(12, r, 64, (1,), "12:15") for r in range(64)])))
            check(len(have_m1) == len(set(have_m1)) and set(have_m1) == want_m1,
                  "mode 1 n=12 12:15 differs from oracle")
            n12_checks["1:12:15"] = len(have_m1)

            for m, erange in ((2, "22:24"), (3, "22:24"), (35, "22:24"), (3, "33:35"), (35, "33:35")):
                have = lines([bins / f"geng-m{m}", "-cq", "12", erange])
                split = [g for r in range(64)
                         for g in lines([bins / f"geng-m{m}", "-cq", "12", erange, f"{r}/64"])]
                check(len(have) == len(set(have)) and sorted(split) == sorted(have),
                      f"mode {m} n=12 {erange} split fails")
                n12_checks[f"{m}:{erange}"] = len(have)
            check(n12_checks["2:22:24"] == 49, f"expected 49 for 2:22:24, got {n12_checks['2:22:24']}")
            check(n12_checks["3:22:24"] == n12_checks["35:22:24"] == 0,
                  "mode 35 differs from mode 3 at n=12 22:24")
            check(n12_checks["3:33:35"] == n12_checks["35:33:35"] == 0,
                  "mode 35 differs from mode 3 at n=12 33:35")
            result["n12_edge_limited"] = n12_checks
            print(12, n12_checks, flush=True)

    result["hook_level_n_minus_1"] = hook_check(bins, max_general_n=min(args.max_n, 8))
    result["verdict"] = (f"PASS: pruned geng equals the Python oracle for modes {VALIDATE_MODES} "
                         f"through n={args.max_n}, plus direct level-(maxn-1) hook validation")
    return result


def cputime(cmd):
    """(stdout lines, stderr text, child CPU seconds, wall seconds) for one geng invocation."""
    before, t0 = resource.getrusage(resource.RUSAGE_CHILDREN), time.perf_counter()
    out = subprocess.run(cmd, capture_output=True, check=True)
    after, wall = resource.getrusage(resource.RUSAGE_CHILDREN), time.perf_counter() - t0
    cpu = after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime
    return out.stdout.split(), out.stderr.decode(), round(cpu, 2), round(wall, 2)


def pair(job):
    """Time geng-m7 and geng-m55 on one residue, alternating order; require exact output equality."""
    n, res, mod, bins = job
    order = ("m7", "m55") if res % 2 == 0 else ("m55", "m7")
    runs = {b: cputime([Path(bins) / f"geng-{b}", "-cq", str(n), f"{res}/{mod}"]) for b in order}
    m7, m55 = runs["m7"][0], runs["m55"][0]
    check(sorted(m55) == sorted(m7),
          f"geng-m55 output differs from geng-m7 at n={n} {res}/{mod}: {m55!r} vs {m7!r}")
    if (n, res, mod) == COUNT_RESIDUE:
        check(m55 == [TORSION_G6.encode()],
              f"n=13 residue 58 did not keep torsion graph {TORSION_G6}: got {m55!r}")
    return {
        "n": n, "res": res, "mod": mod, "order": list(order),
        "out_m7": [g.decode() for g in m7],
        "out_m55": [g.decode() for g in m55],
        **{f"cpu_{b}": runs[b][2] for b in ("m7", "m55")},
        **{f"wall_{b}": runs[b][3] for b in ("m7", "m55")},
    }


def count_job(job):
    """Run one counting build on n = 13 residue 58/1024 and verify torsion-graph preservation."""
    bins, binary = job
    n, res, mod = COUNT_RESIDUE
    out, err, cpu, wall = cputime([Path(bins) / f"geng-{binary}", "-cq", str(n), f"{res}/{mod}"])
    check(out == [TORSION_G6.encode()],
          f"counting build geng-{binary} lost torsion graph on n=13 58/1024: {out!r}")
    rows = [list(map(int, line.split()[1:])) for line in err.splitlines() if line.startswith("MGCOUNT")]
    levels = {
        str(k): {
            "calls": c,
            "rej_frozen": rf,
            "rej_p1": rp1,
            "rej_p2": rp2,
            "accepted": c - rf - rp1 - rp2,
        }
        for k, c, rf, rp1, rp2 in rows
    }
    return binary, {"cpu_s": cpu, "wall_s": wall, "out": [g.decode() for g in out], "levels": levels}


def cmd_measure(args):
    bins = Path(args.bins)
    cpu_limit = args.cpu_hours * 3600.0
    wall_limit = args.wall_seconds
    t0 = time.perf_counter()
    prev_handler = signal.signal(
        signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError("wall budget exceeded")))
    signal.alarm(max(1, int(wall_limit)))
    result = {"stage": "measure", **provenance(bins), "procs": args.procs, "n13": N13, "n14": N14}
    jobs = [(13, r, 1024, str(bins)) for r in N13] + [(14, r, 65536, str(bins)) for r in N14]
    cpu_used = 0.0
    rows = []
    try:
        with Pool(args.procs) as pool:
            try:
                for row in pool.imap_unordered(pair, jobs):
                    rows.append(row)
                    cpu_used += row["cpu_m7"] + row["cpu_m55"]
                    print(row["n"], row["res"], row["cpu_m7"], row["cpu_m55"],
                          len(row["out_m7"]), len(row["out_m55"]), flush=True)
                    if cpu_used > cpu_limit:
                        raise TimeoutError(f"CPU budget exceeded ({cpu_used:.1f}s > {cpu_limit:.1f}s)")
                    if time.perf_counter() - t0 > wall_limit:
                        raise TimeoutError("wall budget exceeded")
            except BaseException:
                pool.terminate()
                raise

        with Pool(min(args.procs, len(COUNT_MODES))) as pool:
            try:
                cnt_rows = dict(pool.map(count_job, [(str(bins), f"m{m}c") for m in COUNT_MODES]))
            except BaseException:
                pool.terminate()
                raise
            cpu_used += sum(v["cpu_s"] for v in cnt_rows.values())
            if cpu_used > cpu_limit:
                raise TimeoutError(f"CPU budget exceeded after counts ({cpu_used:.1f}s > {cpu_limit:.1f}s)")
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, prev_handler)

    result["residues"] = sorted(rows, key=lambda r: (r["n"], r["res"]))
    result["total_child_cpu_hours"] = round(cpu_used / 3600.0, 3)
    for n, mod in ((13, 1024), (14, 65536)):
        sel = [r for r in result["residues"] if r["n"] == n]
        c7 = sum(r["cpu_m7"] for r in sel)
        c55 = sum(r["cpu_m55"] for r in sel)
        result[f"sum_cpu_m7_n{n}"] = round(c7, 2)
        result[f"sum_cpu_m55_n{n}"] = round(c55, 2)
        result[f"ratio_n{n}"] = round(c55 / c7, 4)
        result[f"est_core_hours_m7_n{n}"] = round(c7 / len(sel) * mod / 3600.0, 1)
        result[f"est_core_hours_m55_n{n}"] = round(c55 / len(sel) * mod / 3600.0, 1)

    result["counts_n13_r58"] = cnt_rows
    s7 = cnt_rows["m7c"]["levels"]["12"]["accepted"]
    s23 = cnt_rows["m23c"]["levels"]["12"]["accepted"]
    s39 = cnt_rows["m39c"]["levels"]["12"]["accepted"]
    s55 = cnt_rows["m55c"]["levels"]["12"]["accepted"]
    rej1 = s7 - s23
    rej2 = s7 - s39
    rej_union = s7 - s55
    rej_both = rej1 + rej2 - rej_union
    result["level12_ablation_n13_r58"] = {
        "frozen_survivors_m7": s7,
        "survivors_p1_m23": s23,
        "survivors_p2_m39": s39,
        "survivors_p1_p2_m55": s55,
        "rejected_by_p1": rej1,
        "rejected_by_p2": rej2,
        "rejected_by_both": rej_both,
        "rejected_by_p1_only": rej1 - rej_both,
        "rejected_by_p2_only": rej2 - rej_both,
        "rejected_union": rej_union,
        "level13_calls_m7": cnt_rows["m7c"]["levels"]["13"]["calls"],
        "level13_calls_m23": cnt_rows["m23c"]["levels"]["13"]["calls"],
        "level13_calls_m39": cnt_rows["m39c"]["levels"]["13"]["calls"],
        "level13_calls_m55": cnt_rows["m55c"]["levels"]["13"]["calls"],
    }

    r13, r14 = result["ratio_n13"], result["ratio_n14"]
    est14 = result["est_core_hours_m55_n14"]
    if r14 <= 0.5:
        result["verdict"] = (f"EFFECTIVE: link prune cuts n=14 cost ratio to {r14} "
                             f"(n=13 ratio {r13}, indicative n=14 host cost {est14} core-hours)")
    elif r13 >= 0.9 and r14 >= 0.9:
        result["verdict"] = (f"NEGLIGIBLE: cost ratio {r13} at n=13, {r14} at n=14 "
                             f"(indicative n=14 host cost {est14} core-hours)")
    else:
        result["verdict"] = (f"MODEST: cost ratio {r13} at n=13, {r14} at n=14 "
                             f"(indicative n=14 host cost {est14} core-hours)")
    return result


def provenance(bins):
    p = n12.provenance(bins)
    p["hashes"] |= {f"link/{f}": sha(HERE / f)
                    for f in ("preregistration.md", "run.py", "prune_link.c", "test_link.py")
                    if (HERE / f).exists()}
    p["bins"] = ({b: sha(Path(bins) / f"geng-{b}")
                  for b in BUILDS if (Path(bins) / f"geng-{b}").exists()}
                 | {f"check-m{m}": sha(Path(bins) / f"check-m{m}")
                    for m in CHECK_MODES if (Path(bins) / f"check-m{m}").exists()})
    return p


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--configure", default="")
    b.add_argument("--ldflags", default="")
    v = sub.add_parser("validate")
    v.add_argument("--max-n", type=int, default=10)
    v.add_argument("--procs", type=int, default=8)
    m = sub.add_parser("measure")
    m.add_argument("--procs", type=int, default=4)
    m.add_argument("--cpu-hours", type=float, default=3.0)
    m.add_argument("--wall-seconds", type=float, default=3600.0)
    for p in (b, v, m):
        p.add_argument("--bins", required=True)
        p.add_argument("--out", required=True)
    args = ap.parse_args()
    start = time.time()
    exit_code = 0
    try:
        result = {"build": cmd_build, "validate": cmd_validate, "measure": cmd_measure}[args.cmd](args)
    except TimeoutError as exc:
        result = {"stage": args.cmd, "verdict": f"INCONCLUSIVE: {exc}", "error": f"TimeoutError: {exc}"}
        exit_code = 1
    except (InvalidRunError, subprocess.CalledProcessError, ValueError) as exc:
        result = {"stage": args.cmd, "verdict": "INVALID: validation failure or output mismatch",
                  "error": f"{type(exc).__name__}: {exc}"}
        exit_code = 1
    except Exception as exc:  # noqa: BLE001
        result = {"stage": args.cmd, "verdict": "INVALID: unexpected runtime error",
                  "error": f"{type(exc).__name__}: {exc}"}
        exit_code = 1
    result |= {"bead": "mathgraph-wrh1", "elapsed_s": round(time.time() - start, 1),
               "command": " ".join(sys.argv)}
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(result, indent=1) + "\n")
    print(result["verdict"], result.get("error", ""))
    if exit_code:
        sys.exit(exit_code)


if __name__ == "__main__":
    main()

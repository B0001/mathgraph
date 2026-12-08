#!/usr/bin/env python3
"""kivn: does a GF(3)-independence prune cut the cost of the 3tz pruned geng?

  build     compile geng-m{7,8,9,15} and counting builds geng-m{7,15}c from prune_z3.c
  validate  pruned outputs equal Python-oracle filters of plain geng -c (n <= max-n),
            plus mask 9 on n = 12 with 12-15 edges (edge indices > 63)
  measure   the preregistered timing comparison of geng-m7 and geng-m15 at n = 13, 14
"""
import argparse
import importlib.util
import json
from multiprocessing import Pool
import os
from pathlib import Path
import random
import resource
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("n12", HERE.parent / "wkg-28-n12" / "run.py")
n12 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(n12)
t98, bw4, require, sha, lines = n12.t98, n12.bw4, n12.require, n12.sha, n12.lines

MODES = (7, 8, 9, 15)
BUILDS = {f"m{m}": (m, False) for m in MODES} | {"m7c": (7, True), "m15c": (15, True)}
# Preregistered sample: residue -> mod. 58 holds the n = 13 torsion graph.
N13 = sorted({0, 58, 511} | set(random.Random(0).sample(range(1024), 13)))
N14 = sorted(random.Random(1).sample(range(65536), 8))
COUNT_RESIDUE = (13, 58, 1024)


def gf3_independent(n, edges, tris):
    _, d2 = bw4.boundaries(n, edges, tris)
    return bw4.rank_p(d2, 3) == len(tris)


def predicates(n, edges):
    """n12 mask (bits 1, 2, 4) plus bit 8 for GF(3)-independent triangles."""
    return n12.predicates(n, edges) | gf3_independent(n, edges, bw4.triangles(n, edges)) << 3


def oracle(job):
    n, res, mod, *erange = job
    got, count = {m: set() for m in MODES}, 0
    for g6 in lines([t98.geng_path(), "-cq", str(n), *erange, f"{res}/{mod}"]):
        count += 1
        p = predicates(*bw4.decode(g6))
        for m in MODES:
            if p & m == m:
                got[m].add(g6)
    return count, got


def cmd_build(args):
    require(sha(n12.TARBALL) == n12.NAUTY_SHA256, "nauty tarball hash mismatch")
    bins = Path(args.bins).resolve()
    bins.mkdir(parents=True, exist_ok=True)
    src = Path(tempfile.mkdtemp()) / "nauty2_9_3"
    subprocess.run(["tar", "xzf", n12.TARBALL, "-C", src.parent], check=True)
    run = lambda *a: subprocess.run(a, cwd=src, check=True, capture_output=True)
    run("./configure", *args.configure.split())
    run("make", *n12.OBJS)
    for name, (m, count) in BUILDS.items():
        run(os.environ.get("CC", "gcc"), "-O3", "-o", bins / f"geng-{name}", "-DMAXN=WORDSIZE", "-DWORDSIZE=32",
            "-DPRUNE=mgprune", f"-DMG_MODE={m}", *(["-DMG_COUNT"] if count else []), "-I.", "geng.c",
            HERE / "prune_z3.c", *n12.OBJS, *args.ldflags.split())
    run(os.environ.get("CC", "gcc"), "-O3", "-o", bins / "check-m8", "-DMAXN=WORDSIZE", "-DWORDSIZE=32",
        "-DMG_MODE=8", "-I.", HERE / "check_hook.c", HERE / "prune_z3.c", *n12.OBJS, *args.ldflags.split())
    return {"stage": "build", **provenance(bins), "verdict": "BUILT"}


def cmd_validate(args):
    bins = Path(args.bins)
    result = {"stage": "validate", **provenance(bins), "per_n": {}}
    with Pool(args.procs) as pool:
        for n in range(1, args.max_n + 1):
            parts = pool.map(oracle, [(n, r, 8) for r in range(8)])
            require(sum(c for c, _ in parts) == t98.OEIS_A001349[n - 1], f"OEIS mismatch at n={n}")
            row = {}
            for m in MODES:
                want = set().union(*(g[m] for _, g in parts))
                have = lines([bins / f"geng-m{m}", "-cq", str(n)])
                require(len(have) == len(set(have)) and set(have) == want, f"mode {m} differs from oracle at n={n}")
                if n >= 5:
                    split = [g for r in range(8) for g in lines([bins / f"geng-m{m}", "-cq", str(n), f"{r}/8"])]
                    require(sorted(split) == sorted(have), f"mode {m} res/mod split is not a partition at n={n}")
                row[m] = len(want)
            result["per_n"][n] = row
            print(n, row, flush=True)
        have = lines([bins / "geng-m9", "-cq", "12", "12:15"])
        want = set().union(*(g[9] for _, g in pool.map(oracle, [(12, r, 64, "12:15") for r in range(64)])))
        require(len(have) == len(set(have)) and set(have) == want, "mode 9 n=12 12:15 differs from oracle")
        result["n12_m9_12:15"] = len(have)
    result["hook_m8"] = hook_check(bins)
    result["verdict"] = f"PASS: pruned geng equals the Python oracle for modes {MODES} through n={args.max_n} and m9 n=12 12:15"
    return result


def encode(n, edges):
    """graph6 for n <= 62."""
    bits = [int((i, j) in edges) for j in range(n) for i in range(j)]
    bits += [0] * (-len(bits) % 6)
    return bytes([n + 63] + [63 + int("".join(map(str, bits[k:k + 6])), 2) for k in range(0, len(bits), 6)])


def hook_check(bins, seed=0):
    """GF(3) bit alone (geng-free driver, mode 8) against the oracle at n = 11..14, where edge
    indices pass 63: 200 relabellings of 0zo's Z/3-torsion graph (GF(2)-independent,
    GF(3)-dependent) and 2000 random graphs, half sparse (p = 0.2), half denser."""
    rng, graphs = random.Random(seed), []
    n0, e0 = bw4.decode("L?qa``{wttym~o")
    for _ in range(200):
        perm = rng.sample(range(n0), n0)
        graphs.append((n0, sorted(tuple(sorted((perm[i], perm[j]))) for i, j in e0)))
    for k in range(2000):
        n = rng.randint(11, 14)
        p = rng.choice((0.25, 0.35, 0.5)) if k % 2 else 0.2
        graphs.append((n, sorted((i, j) for j in range(n) for i in range(j) if rng.random() < p)))
    out = subprocess.run([Path(bins) / "check-m8"], input=b"\n".join(encode(*g) for g in graphs) + b"\n",
                         capture_output=True, check=True).stdout.split()
    want = [int(not gf3_independent(n, e, bw4.triangles(n, e))) for n, e in graphs]
    require(out == [str(w).encode() for w in want], "check-m8 differs from the GF(3) oracle")
    require(all(want[:200]), "torsion graph relabelling is GF(3)-independent")
    return {"graphs": len(graphs), "dependent": sum(want), "independent": len(want) - sum(want),
            "max_edges": max(len(e) for _, e in graphs)}


def cputime(cmd):
    """(stdout lines, stderr, child CPU seconds, wall seconds) for one geng run."""
    before, t0 = resource.getrusage(resource.RUSAGE_CHILDREN), time.perf_counter()
    out = subprocess.run(cmd, capture_output=True, check=True)
    after, wall = resource.getrusage(resource.RUSAGE_CHILDREN), time.perf_counter() - t0
    cpu = after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime
    return out.stdout.split(), out.stderr.decode(), round(cpu, 2), round(wall, 2)


def pair(job):
    """Time geng-m7 and geng-m15 on one residue, alternating order; check m15 = GF(3) filter of m7."""
    n, res, mod, bins = job
    order = ("m7", "m15") if res % 2 == 0 else ("m15", "m7")
    runs = {b: cputime([Path(bins) / f"geng-{b}", "-cq", str(n), f"{res}/{mod}"]) for b in order}
    m7, m15 = runs["m7"][0], runs["m15"][0]
    want = [g for g in m7 if gf3_independent(*bw4.decode(g), bw4.triangles(*bw4.decode(g)))]
    require(sorted(m15) == sorted(want), f"geng-m15 differs from GF(3)-filtered geng-m7 at n={n} {res}/{mod}")
    return {"n": n, "res": res, "mod": mod, "order": order, "out_m7": [g.decode() for g in m7],
            "out_m15": len(m15), **{f"cpu_{b}": runs[b][2] for b in runs}, **{f"wall_{b}": runs[b][3] for b in runs}}


def counts(bins, binary):
    n, res, mod = COUNT_RESIDUE
    _, err, cpu, _ = cputime([Path(bins) / f"geng-{binary}", "-cq", str(n), f"{res}/{mod}"])
    rows = [list(map(int, l.split()[1:])) for l in err.splitlines() if l.startswith("MGCOUNT")]
    return {"cpu_s": cpu, "levels": {k: {"calls": c, "rej_frozen": f, "rej_z3": z} for k, c, f, z in rows}}


def cmd_measure(args):
    bins = Path(args.bins)
    result = {"stage": "measure", **provenance(bins), "procs": args.procs, "n13": N13, "n14": N14}
    jobs = [(13, r, 1024, str(bins)) for r in N13] + [(14, r, 65536, str(bins)) for r in N14]
    with Pool(args.procs) as pool:
        rows = []
        for row in pool.imap_unordered(pair, jobs):
            rows.append(row)
            print(row["n"], row["res"], row["cpu_m7"], row["cpu_m15"], len(row["out_m7"]), row["out_m15"], flush=True)
    result["residues"] = sorted(rows, key=lambda r: (r["n"], r["res"]))
    for n, mod in ((13, 1024), (14, 65536)):
        sel = [r for r in rows if r["n"] == n]
        c7, c15 = sum(r["cpu_m7"] for r in sel), sum(r["cpu_m15"] for r in sel)
        result[f"ratio_n{n}"] = round(c15 / c7, 4)
        result[f"est_core_hours_m7_n{n}"] = round(c7 / len(sel) * mod / 3600, 1)
        result[f"est_core_hours_m15_n{n}"] = round(c15 / len(sel) * mod / 3600, 1)
    result["counts"] = {b: counts(bins, b) for b in ("m7c", "m15c")}
    r13, r14 = result["ratio_n13"], result["ratio_n14"]
    if r14 <= 0.5:
        result["verdict"] = f"EFFECTIVE: Z/3 prune cuts n=14 cost to {r14} of the 3tz prune"
    elif r13 >= 0.9 and r14 >= 0.9:
        result["verdict"] = f"NEGLIGIBLE: cost ratio {r13} at n=13, {r14} at n=14"
    else:
        result["verdict"] = f"MODEST: cost ratio {r13} at n=13, {r14} at n=14"
    return result


def provenance(bins):
    p = n12.provenance(bins)
    p["hashes"] |= {f"z3/{f}": sha(HERE / f) for f in ("preregistration.md", "run.py", "prune_z3.c")}
    p["bins"] = {b: sha(Path(bins) / f"geng-{b}") for b in BUILDS if (Path(bins) / f"geng-{b}").exists()}
    return p


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--configure", default="")
    b.add_argument("--ldflags", default="")
    v = sub.add_parser("validate")
    v.add_argument("--max-n", type=int, default=9)
    v.add_argument("--procs", type=int, default=8)
    m = sub.add_parser("measure")
    m.add_argument("--procs", type=int, default=4)
    for p in (b, v, m):
        p.add_argument("--bins", required=True)
        p.add_argument("--out", required=True)
    args = ap.parse_args()
    start = time.time()
    try:
        result = {"build": cmd_build, "validate": cmd_validate, "measure": cmd_measure}[args.cmd](args)
    except Exception as exc:  # noqa: BLE001 - every failure is recorded as INCONCLUSIVE
        result = {"stage": args.cmd, "verdict": "INCONCLUSIVE: invalid run", "error": f"{type(exc).__name__}: {exc}"}
    result |= {"bead": "mathgraph-kivn", "elapsed_s": round(time.time() - start, 1), "command": " ".join(sys.argv)}
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(result, indent=1) + "\n")
    print(result["verdict"], result.get("error", ""))


if __name__ == "__main__":
    main()

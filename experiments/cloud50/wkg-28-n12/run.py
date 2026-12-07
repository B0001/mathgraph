#!/usr/bin/env python3
"""3tz: Z-acyclic noncollapsible flag 2-complexes at n = 12 via a pruned geng.

See preregistration.md for the reduction proof. Reuses bw4 (homology,
certificate) and t98 (GF(2) b2, geng pinning) unchanged.

  build     compile geng-m{1,2,4,7} from the pinned nauty tarball and prune.c
  validate  n <= 10: pruned outputs equal Python-oracle filters of plain geng -c
  shard     residues r = k (mod S) of geng-m7 -cq n r/mod
  merge     combine per-residue files into result.json
"""
import argparse
from collections import Counter
import importlib.util
import json
from multiprocessing import Pool
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
spec = importlib.util.spec_from_file_location("t98", HERE.parent / "wkg-28-n11" / "run.py")
t98 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(t98)
bw4, require, sha = t98.bw4, t98.require, t98.sha

MODES = (1, 2, 3, 4, 5, 6, 7)
# n = 12 edge-limited oracle checks: (mode, edge range); they reach EIDX > 63 and geng split level 9.
N12_CHECKS = ((1, "12:15"), (2, "22:24"), (3, "22:24"))
TARBALL = ROOT / "mathgraph-data" / "nauty" / "nauty2_9_3.tar.gz"
NAUTY_SHA256 = "9fc4edae04f88a0f5883985be3b39cf7f898fd6cc96e96b9ee25452743cc1b5b"
OBJS = ["gtoolsW.o", "nautyW1.o", "nautilW1.o", "naugraphW1.o", "schreierW.o", "naurng.o"]


def predicates(n, edges):
    """(GF(2)-independent triangles, every edge in >= 2 triangles, chi = 1), as a mask."""
    tris = bw4.triangles(n, edges)
    t = Counter(s for tri in tris for s in bw4.sides(tri))
    return ((t98.gf2_b2(n, tris) == 0) | (all(t[e] >= 2 for e in edges)) << 1
            | (n - len(edges) + len(tris) == 1) << 2)


def lines(cmd):
    out = subprocess.run(cmd, capture_output=True, check=True).stdout
    return out.split()


def oracle(job):
    """Plain geng residue -> {mode: set of graph6 whose predicates contain the mode}."""
    n, res, mod, *erange = job
    got, count = {m: set() for m in MODES}, 0
    for g6 in lines([t98.geng_path(), "-cq", str(n), *erange, f"{res}/{mod}"]):
        count += 1
        p = predicates(*bw4.decode(g6))
        for m in MODES:
            if p & m == m:
                got[m].add(g6)
    return count, got


def cmd_build(args, art):
    require(sha(TARBALL) == NAUTY_SHA256, "nauty tarball hash mismatch")
    bins = Path(args.bins).resolve()
    bins.mkdir(parents=True, exist_ok=True)
    src = Path(tempfile.mkdtemp()) / "nauty2_9_3"
    subprocess.run(["tar", "xzf", TARBALL, "-C", src.parent], check=True)
    run = lambda *a: subprocess.run(a, cwd=src, check=True, capture_output=True)
    run("./configure", *args.configure.split())
    run("make", *OBJS)
    for m in MODES:
        run(os.environ.get("CC", "gcc"), "-O3", "-o", bins / f"geng-m{m}", "-DMAXN=WORDSIZE", "-DWORDSIZE=32",
            "-DPRUNE=mgprune", f"-DMG_MODE={m}", "-I.", "geng.c", HERE / "prune.c", *OBJS, *args.ldflags.split())
    return {"bead": args.bead, "stage": "build", **provenance(bins), "configure": args.configure,
            "ldflags": args.ldflags, "verdict": "BUILT"}


def cmd_validate(args, art):
    bins = Path(args.bins)
    result = {"bead": args.bead, "stage": "validate", **provenance(bins), "per_n": {}}
    require(result["geng"]["sha256"] in (bw4.GENG_SHA256, t98.GENG_LINUX_SHA256), "plain geng hash not pinned")
    chi1 = {int(n): v["counts"]["chi1"] for n, v in
            json.loads((HERE.parent / "wkg-28-minimal" / "result.json").read_text())["per_n"].items()}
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
            require(row[4] == chi1[n], f"chi1 differs from bw4 at n={n}")
            result["per_n"][n] = row
            print(n, row, flush=True)
        if args.max_n >= 10:
            result["n12_edge_limited"] = {}
            for m, erange in N12_CHECKS:
                have = lines([bins / f"geng-m{m}", "-cq", "12", erange])
                split = [g for r in range(64) for g in lines([bins / f"geng-m{m}", "-cq", "12", erange, f"{r}/64"])]
                require(len(set(have)) == len(have) and sorted(split) == sorted(have), f"mode {m} n=12 {erange} split fails")
                if m == 1:  # plain geng with 12-15 edges is small enough for the oracle
                    want = set().union(*(g[m] for _, g in pool.map(oracle, [(12, r, 64, erange) for r in range(64)])))
                    require(set(have) == want, f"mode {m} n=12 {erange} differs from oracle")
                result["n12_edge_limited"][f"{m}:{erange}"] = len(have)
                print(12, m, erange, len(have), flush=True)
    result["verdict"] = f"PASS: pruned geng equals the Python oracle for modes {MODES} through n={args.max_n}"
    return result


def score(job):
    """One residue of the production generator: recheck, homology, certificate."""
    n, res, mod, binary, geng_sha = job
    t0 = time.time()
    kept = []
    for g6 in lines([binary, "-cq", str(n), f"{res}/{mod}"]):
        nn, edges = bw4.decode(g6)
        require(predicates(nn, edges) == 7, f"geng-m7 emitted {g6!r} outside the reduced class")
        h = bw4.homology(nn, edges, bw4.triangles(nn, edges))
        require(h["GF2"][2] == 0, f"bw4 GF(2) b2 disagrees on {g6!r}")
        kept.append({"graph6": g6.decode(), "homology": h})
        if h["acyclic"]:
            kept[-1]["certificate"] = bw4.certify(g6.decode())
    return {"n": n, "res": res, "mod": mod, "geng_m7": geng_sha, "out": len(kept), "graphs": kept,
            "witnesses": sum("certificate" in g for g in kept), "elapsed_s": round(time.time() - t0, 1)}


def cmd_shard(args, art):
    bins = Path(args.bins)
    result = {"bead": args.bead, "stage": "shard", **provenance(bins), "n": args.n, "mod": args.mod,
              "shard": args.shard, "shards": args.shards}
    name = lambda r: art / f"n{args.n}-r{r:04d}of{args.mod}.json"
    todo = [r for r in range(args.shard, args.mod, args.shards) if not name(r).exists()]
    deadline, done = time.time() + args.wall_minutes * 60, []
    with Pool(args.procs) as pool:
        for part in pool.imap_unordered(score, [(args.n, r, args.mod, bins / "geng-m7", result["bins"][7]) for r in todo]):
            name(part["res"]).write_text(json.dumps(part) + "\n")
            done.append(part["res"])
            print(part["res"], part["out"], part["witnesses"], part["elapsed_s"], flush=True)
            if time.time() > deadline:
                pool.terminate()
                break
    result["residues_done"] = sorted(done)
    result["residues_missing"] = sorted(set(todo) - set(done))
    result["verdict"] = "COMPLETE" if not result["residues_missing"] else "PARTIAL: wall budget"
    return result


def cmd_merge(args, art):
    parts = {}
    for d in args.dirs:
        for f in sorted(Path(d).rglob(f"n{args.n}-r*of{args.mod}.json")):
            p = json.loads(f.read_text())
            if p["res"] in parts:
                require(p == parts[p["res"]] | {"elapsed_s": p["elapsed_s"]},
                        f"residue {p['res']} scored twice with different results")
            parts[p["res"]] = p
    binaries = sorted({p.get("geng_m7") for p in parts.values()}, key=str)
    require(len(binaries) <= 1 and None not in binaries, f"residues come from several or unrecorded geng-m7 builds: {binaries}")
    missing = sorted(set(range(args.mod)) - set(parts))
    graphs = [g for p in parts.values() for g in p["graphs"]]
    wit = [bw4.certify(g["graph6"]) for g in graphs if g["homology"]["acyclic"]]
    result = {"bead": args.bead, "stage": "merge", **provenance(None), "n": args.n, "mod": args.mod,
              "residues": len(parts), "missing": missing, "geng_m7": binaries, "reduced_class": len(graphs),
              "graphs": graphs, "witnesses": wit,
              "residue_elapsed_s": {"sum": round(sum(p["elapsed_s"] for p in parts.values()), 1),
                                    "max": max((p["elapsed_s"] for p in parts.values()), default=0)}}
    if missing:
        result["verdict"] = f"INCONCLUSIVE: {len(missing)} residues missing"
    elif wit:
        result["verdict"] = f"EXHAUSTIVE PASS: least n = {args.n}, {len(wit)} witnesses in the reduced class"
    else:
        result["verdict"] = (f"INCONCLUSIVE: no witness at n={args.n} (reduced class has {len(graphs)} graphs, "
                             f"none Z-acyclic; with bw4/t98, no witness through n={args.n})")
    return result


def provenance(bins):
    p = t98.provenance()
    p["hashes"] |= {f"n12/{f}": sha(HERE / f) for f in ("preregistration.md", "run.py", "prune.c")}
    p["hashes"]["t98/run.py"] = sha(HERE.parent / "wkg-28-n11" / "run.py")
    if bins:
        p["bins"] = {m: sha(Path(bins) / f"geng-m{m}") for m in MODES if (Path(bins) / f"geng-m{m}").exists()}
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
    s = sub.add_parser("shard")
    s.add_argument("--n", type=int, default=12)
    s.add_argument("--mod", type=int, default=64)
    s.add_argument("--shard", type=int, required=True)
    s.add_argument("--shards", type=int, required=True)
    s.add_argument("--procs", type=int, default=os.cpu_count())
    s.add_argument("--wall-minutes", type=float, default=60)
    m = sub.add_parser("merge")
    m.add_argument("--n", type=int, default=12)
    m.add_argument("--mod", type=int, default=64)
    m.add_argument("dirs", nargs="+")
    for p in (b, v, s):
        p.add_argument("--bins", required=True)
    for p in (b, v, s, m):
        p.add_argument("--out", required=True)
        p.add_argument("--bead", default="mathgraph-3tz")
    args = ap.parse_args()
    art = Path(os.environ.get("MATHGRAPH_ARTIFACT_DIR") or tempfile.mkdtemp())
    art.mkdir(parents=True, exist_ok=True)
    start = time.time()
    try:
        result = {"build": cmd_build, "validate": cmd_validate, "shard": cmd_shard,
                  "merge": cmd_merge}[args.cmd](args, art)
    except Exception as exc:  # noqa: BLE001 - every failure is recorded as INCONCLUSIVE
        result = {"bead": args.bead, "stage": args.cmd,
                  "verdict": "INCONCLUSIVE: invalid run", "error": f"{type(exc).__name__}: {exc}"}
    result["elapsed_s"] = round(time.time() - start, 1)
    result["command"] = " ".join(sys.argv)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(result, indent=1) + "\n")
    print(result["verdict"], result.get("error", ""))


if __name__ == "__main__":
    main()

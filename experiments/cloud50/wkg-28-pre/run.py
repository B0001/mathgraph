#!/usr/bin/env python3
"""gdi4: does moving the 3tz hook's cheap maxn tests into geng's PREPRUNE cut the n = 14 cost?

  build     geng-m7 (frozen ../wkg-28-n12/prune.c, the control) and geng-mMpQ from prune_pre.c
  validate  geng-mMpQ equals the Python-oracle filter (mask M|Q) of plain geng -c for n <= max-n,
            r/8 splits partition it, and geng-m2p2 = geng-m2 on n = 12 with 22-24 edges
  measure   the preregistered timing of geng-m7 vs geng-m7p6 on kivn's residue sample
"""
import argparse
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
spec = importlib.util.spec_from_file_location("z3", HERE.parent / "wkg-28-z3" / "run.py")
z3 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(z3)
n12, t98, require, sha, lines, cputime = z3.n12, z3.t98, z3.require, z3.sha, z3.lines, z3.cputime
N13, N14 = z3.N13, z3.N14  # kivn's preregistered sample: n = 13 mod 1024, n = 14 mod 65536

# (MG_MODE, MG_PRE) builds; the oracle mask for each is M | Q. (7, 6) is the production candidate.
VALID = ((0, 2), (0, 4), (0, 6), (1, 4), (2, 2), (7, 6))
BUDGET_CORE_H = 300


def oracle(job):
    return n12.oracle(job)  # module-level wrapper so Pool can pickle it


def name(m, q):
    return f"m{m}p{q}"


def cmd_build(args):
    require(sha(n12.TARBALL) == n12.NAUTY_SHA256, "nauty tarball hash mismatch")
    bins = Path(args.bins).resolve()
    bins.mkdir(parents=True, exist_ok=True)
    src = Path(tempfile.mkdtemp()) / "nauty2_9_3"
    subprocess.run(["tar", "xzf", n12.TARBALL, "-C", src.parent], check=True)
    run = lambda *a: subprocess.run(a, cwd=src, check=True, capture_output=True)
    run("./configure", *args.configure.split())
    run("make", *n12.OBJS)
    cc = (os.environ.get("CC", "gcc"), "-O3", "-DMAXN=WORDSIZE", "-DWORDSIZE=32", "-DPRUNE=mgprune", "-I.")
    run(*cc, "-o", bins / "geng-m7", "-DMG_MODE=7", "geng.c", n12.HERE / "prune.c", *n12.OBJS, *args.ldflags.split())
    for m, q in VALID:
        run(*cc, "-o", bins / f"geng-{name(m, q)}", "-DPREPRUNE=mgpre", f"-DMG_MODE={m}", f"-DMG_PRE={q}",
            "geng.c", HERE / "prune_pre.c", *n12.OBJS, *args.ldflags.split())
    run(*cc, "-o", bins / "geng-m2", "-DMG_MODE=2", "geng.c", n12.HERE / "prune.c", *n12.OBJS, *args.ldflags.split())
    return {"stage": "build", **provenance(bins), "verdict": "BUILT"}


def cmd_validate(args):
    bins = Path(args.bins)
    result = {"stage": "validate", **provenance(bins), "per_n": {}}
    with Pool(args.procs) as pool:
        for n in range(1, args.max_n + 1):
            parts = pool.map(oracle, [(n, r, 8) for r in range(8)])
            require(sum(c for c, _ in parts) == t98.OEIS_A001349[n - 1], f"OEIS mismatch at n={n}")
            row = {}
            for m, q in VALID:
                want = set().union(*(g[m | q] for _, g in parts))
                have = lines([bins / f"geng-{name(m, q)}", "-cq", str(n)])
                require(len(have) == len(set(have)) and set(have) == want, f"{name(m, q)} differs from oracle at n={n}")
                if n >= 5:
                    split = [g for r in range(8) for g in lines([bins / f"geng-{name(m, q)}", "-cq", str(n), f"{r}/8"])]
                    require(sorted(split) == sorted(have), f"{name(m, q)} res/mod split is not a partition at n={n}")
                row[name(m, q)] = len(want)
            result["per_n"][n] = row
            print(n, row, flush=True)
    have = lines([bins / "geng-m2p2", "-cq", "12", "22:24"])
    want = lines([bins / "geng-m2", "-cq", "12", "22:24"])
    require(have == want and len(have) > 0, "geng-m2p2 differs from geng-m2 at n=12 22:24")
    result["n12_m2p2_22:24"] = len(have)
    result["verdict"] = f"PASS: geng-mMpQ equals the Python oracle (mask M|Q) for {VALID} through n={args.max_n}"
    return result


def pair(job):
    """Time geng-m7 and geng-m7p6 on one residue, alternating order; outputs must be identical."""
    n, res, mod, bins = job
    order = ("m7", "m7p6") if res % 2 == 0 else ("m7p6", "m7")
    runs = {b: cputime([Path(bins) / f"geng-{b}", "-cq", str(n), f"{res}/{mod}"]) for b in order}
    require(runs["m7"][0] == runs["m7p6"][0], f"geng-m7p6 output differs from geng-m7 at n={n} {res}/{mod}")
    return {"n": n, "res": res, "mod": mod, "order": order, "out": [g.decode() for g in runs["m7"][0]],
            **{f"cpu_{b}": runs[b][2] for b in runs}, **{f"wall_{b}": runs[b][3] for b in runs}}


def cmd_measure(args):
    bins = Path(args.bins)
    result = {"stage": "measure", **provenance(bins), "procs": args.procs, "n13": N13, "n14": N14}
    jobs = [(13, r, 1024, str(bins)) for r in N13] + [(14, r, 65536, str(bins)) for r in N14]
    with Pool(args.procs) as pool:
        rows = []
        for row in pool.imap_unordered(pair, jobs):
            rows.append(row)
            print(row["n"], row["res"], row["cpu_m7"], row["cpu_m7p6"], len(row["out"]), flush=True)
    result["residues"] = sorted(rows, key=lambda r: (r["n"], r["res"]))
    require(any(r["n"] == 13 and r["res"] == 58 and "L?qa``{wttym~o" in r["out"] for r in rows),
            "n=13 residue 58 lost 0zo's torsion graph")
    for n, mod in ((13, 1024), (14, 65536)):
        sel = [r for r in rows if r["n"] == n]
        c7, cp = sum(r["cpu_m7"] for r in sel), sum(r["cpu_m7p6"] for r in sel)
        result[f"ratio_n{n}"] = round(cp / c7, 4)
        result[f"est_core_hours_m7_n{n}"] = round(c7 / len(sel) * mod / 3600, 1)
        result[f"est_core_hours_m7p6_n{n}"] = round(cp / len(sel) * mod / 3600, 1)
    est, r13, r14 = result["est_core_hours_m7p6_n14"], result["ratio_n13"], result["ratio_n14"]
    verdict = "PASS" if est <= BUDGET_CORE_H else "FAIL"
    result["verdict"] = f"{verdict}: projected n=14 cost {est} core-hours (budget {BUDGET_CORE_H}); r13={r13}, r14={r14}"
    return result


def provenance(bins):
    p = n12.provenance(bins)
    p["hashes"] |= {f"pre/{f}": sha(HERE / f) for f in ("preregistration.md", "run.py", "prune_pre.c")
                    if (HERE / f).exists()}
    p["bins"] = {f.name: sha(f) for f in sorted(Path(bins).glob("geng-*"))}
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
    for p in (b, v, m):
        p.add_argument("--bins", required=True)
        p.add_argument("--out", required=True)
    args = ap.parse_args()
    start = time.time()
    try:
        result = {"build": cmd_build, "validate": cmd_validate, "measure": cmd_measure}[args.cmd](args)
    except Exception as exc:  # noqa: BLE001 - every failure is recorded as INCONCLUSIVE
        result = {"stage": args.cmd, "verdict": "INCONCLUSIVE: invalid run", "error": f"{type(exc).__name__}: {exc}"}
    result |= {"bead": "mathgraph-gdi4", "elapsed_s": round(time.time() - start, 1), "command": " ".join(sys.argv)}
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(result, indent=1) + "\n")
    print(result["verdict"], result.get("error", ""))


if __name__ == "__main__":
    main()

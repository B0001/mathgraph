#!/usr/bin/env python3
"""t98: Z-acyclic noncollapsible flag 2-complexes at n = 11, sharded over geng res/mod.

Reuses the bw4 scorer (experiments/cloud50/wkg-28-minimal/run.py) for decoding,
peel, both homology implementations and the witness certificate. Adds the
tree-link reduction and an exact GF(2) prefilter; see preregistration.md.

  validate  host, n <= 10: full bw4 pipeline plus reduction and prefilter checks
  shard     cloud, n = 11: residues r = k (mod S) of geng res/MOD
  merge     host: combine per-residue files into result.json
"""
import argparse
from collections import Counter
import hashlib
import importlib.util
import json
from multiprocessing import Pool
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("bw4", HERE.parent / "wkg-28-minimal" / "run.py")
bw4 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bw4)
require, decode, triangles, peel = bw4.require, bw4.decode, bw4.triangles, bw4.peel

OEIS_A001349 = bw4.OEIS_A001349 + [1006700565]
MOD = 512          # geng res/mod split at n = 11
SAMPLE = 1000      # full homology on every SAMPLE-th minimal candidate per residue
GENG_ENV = "MATHGRAPH_GENG"
# Static linux-aarch64 build of the pinned nauty 2.9.3 source (preregistration.md).
GENG_LINUX_SHA256 = "39d9242bf5771fd05dfc359a7e0f6ea276c3867db70a52228a5791ed4f9b9f6d"


def geng_path():
    return os.environ.get(GENG_ENV) or shutil.which("geng")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def adjacency(n, edges):
    adj = [0] * n
    for i, j in edges:
        adj[i] |= 1 << j
        adj[j] |= 1 << i
    return adj


def tree_link(adj):
    """Least vertex v whose neighbourhood graph G[N(v)] is a tree, else None."""
    for v, nb in enumerate(adj):
        if not nb:
            continue
        k, twice, rest = nb.bit_count(), 0, nb
        while rest:
            u = (rest & -rest).bit_length() - 1
            twice += (adj[u] & nb).bit_count()
            rest &= rest - 1
        if twice != 2 * (k - 1):
            continue
        seen = frontier = nb & -nb
        while frontier:
            u = (frontier & -frontier).bit_length() - 1
            frontier &= frontier - 1
            new = adj[u] & nb & ~seen
            seen |= new
            frontier |= new
        if seen == nb:
            return v
    return None


def gf2_b2(n, tris):
    """dim ker d2 over GF(2). With chi = 1 and K connected, b1 = b2 over any field."""
    basis = []
    for a, b, c in tris:
        x = 1 << (a * n + b) | 1 << (a * n + c) | 1 << (b * n + c)
        for y in basis:
            x = min(x, x ^ y)
        if x:
            basis.append(x)
            basis.sort(reverse=True)
    return len(tris) - len(basis)


def delete_vertex(n, edges, v):
    lab = lambda u: u - (u > v)
    return n - 1, sorted((lab(i), lab(j)) for i, j in edges if v not in (i, j))


def signature(h):
    return tuple(h["betti"]), tuple(h["torsion"])


def work(job):
    """Score one geng residue. check=True is the n <= 10 validation pipeline."""
    n, res, mod, check = job
    t0 = time.time()
    proc = subprocess.Popen([geng_path(), "-cq", str(n), f"{res}/{mod}"], stdout=subprocess.PIPE)
    c, b2, homs, kept = Counter(), Counter(), Counter(), []
    for line in proc.stdout:
        c["graphs"] += 1
        nn, edges = decode(line)
        tris = triangles(nn, edges)
        if nn - len(edges) + len(tris) != 1:
            continue
        c["chi1"] += 1
        core = bw4.core_nonempty(peel(nn, edges, tris))
        v = tree_link(adjacency(nn, edges))
        if check and v is not None:
            # Lemma: K(G) collapses onto K(G - v), so chi, homology and
            # collapsibility of K(G - v) transfer to K(G).
            m, sub = delete_vertex(nn, edges, v)
            subt = triangles(m, sub)
            require(m - len(sub) + len(subt) == 1, f"chi changes on deleting {v} from {line!r}")
            require(core or not bw4.core_nonempty(peel(m, sub, subt)),
                    f"K(G) collapsible but K(G - {v}) not: {line!r}")
            if core:
                require(signature(bw4.homology(m, sub, subt)) == signature(bw4.homology(nn, edges, tris)),
                        f"homology changes on deleting {v} from {line!r}")
            c["lemma_checked"] += 1
        if not core:
            continue
        c["core"] += 1
        h = None
        if check:  # bw4 stage: full homology on every core candidate
            h = bw4.homology(nn, edges, tris)
            homs[signature(h)] += 1
            k = gf2_b2(nn, tris)
            require(k == h["GF2"][2], f"GF(2) prefilter disagrees with bw4 on {line!r}")
            c["bw4_witnesses"] += h["acyclic"]
        if v is not None:
            continue
        c["minimal"] += 1
        k = gf2_b2(nn, tris)
        b2[k] += 1
        if h is None and (k == 0 or c["minimal"] % SAMPLE == 0):
            h = bw4.homology(nn, edges, tris)
            require(h["GF2"][2] == k, f"GF(2) prefilter disagrees with bw4 on {line!r}")
            c["sampled"] += k != 0
        if k:
            continue
        c["gf2_acyclic"] += 1
        g6 = line.strip().decode()
        kept.append({"graph6": g6, "homology": h})
        if h["acyclic"]:
            c["witnesses"] += 1
            kept[-1]["certificate"] = bw4.certify(g6)
    require(proc.wait() == 0, f"geng exited {proc.returncode} on n={n} res={res}/{mod}")
    return {"n": n, "res": res, "mod": mod, "counts": dict(c),
            "gf2_b2": {str(k): v for k, v in sorted(b2.items())},
            "homology": [{"betti": list(b), "torsion": list(t), "count": k}
                         for (b, t), k in sorted(homs.items())] if check else None,
            "gf2_acyclic": kept, "elapsed_s": round(time.time() - t0, 1)}


def provenance():
    geng = geng_path()
    git = lambda *a: subprocess.run(["git", *a], cwd=HERE, capture_output=True, text=True).stdout.strip()
    return {"checkout": git("rev-parse", "HEAD"), "dirty": bool(git("status", "--porcelain", "--", str(HERE.parent))),
            "hashes": {p: sha(HERE / p) for p in ("preregistration.md", "run.py")}
                      | {"bw4/run.py": sha(HERE.parent / "wkg-28-minimal" / "run.py")},
            "geng": {"path": geng, "sha256": sha(geng) if geng else None},
            "python": sys.version, "platform": platform.platform(), "cpus": os.cpu_count()}


def geng_counts(max_n):
    """geng -cu totals against OEIS A001349; validates a freshly staged binary."""
    for n in range(1, max_n + 1):
        out = subprocess.run([geng_path(), "-cu", str(n)], capture_output=True, text=True).stderr
        got = int(out.split(">Z ")[1].split()[0])
        require(got == OEIS_A001349[n - 1], f"geng -cu {n} gave {got}")
    return max_n


def total(parts):
    t = Counter()
    for p in parts:
        t.update(p["counts"])
    return t


def cmd_validate(args, art):
    result = {"bead": "mathgraph-t98", "stage": "validate", **provenance(), "per_n": {}}
    bw4_result = json.loads((HERE.parent / "wkg-28-minimal" / "result.json").read_text())
    with Pool(args.procs) as pool:
        for n in range(1, args.max_n + 1):
            parts = pool.map(work, [(n, r, 8, True) for r in range(8)])
            t = total(parts)
            homs = Counter()
            for p in parts:
                for row in p["homology"]:
                    homs[(tuple(row["betti"]), tuple(row["torsion"]))] += row["count"]
            ref = bw4_result["per_n"][str(n)]
            require(t["graphs"] == OEIS_A001349[n - 1], f"OEIS mismatch at n={n}")
            for key in ("graphs", "chi1", "core"):
                require(t[key] == ref["counts"].get(key, 0), f"{key} differs from bw4 at n={n}")
            require(sorted(homs.items()) == sorted(((tuple(r["betti"]), tuple(r["torsion"])), r["count"])
                                                   for r in ref["candidate_homology"]),
                    f"candidate homology differs from bw4 at n={n}")
            require(not t["bw4_witnesses"] and not t["witnesses"], f"witness at n={n}")
            b2 = Counter()
            for p in parts:
                b2.update({int(k): v for k, v in p["gf2_b2"].items()})
            result["per_n"][n] = {"counts": dict(t), "gf2_b2": dict(sorted(b2.items()))}
            print(n, dict(t), flush=True)
    result["verdict"] = f"PASS: bw4 counts reproduced, reduction and prefilter consistent through n={args.max_n}"
    return result


def cmd_shard(args, art):
    result = {"bead": args.bead, "stage": "shard", **provenance(), "n": args.n, "mod": MOD,
              "shard": args.shard, "shards": args.shards}
    require(result["geng"]["sha256"] in (bw4.GENG_SHA256, GENG_LINUX_SHA256), "geng hash not pinned")
    result["geng_counts_checked_to"] = geng_counts(10)
    todo = [r for r in range(args.shard, MOD, args.shards)
            if not (art / f"n{args.n}-r{r:03d}of{MOD}.json").exists()]
    deadline = time.time() + args.wall_minutes * 60
    done = []
    with Pool(args.procs) as pool:
        for part in pool.imap_unordered(work, [(args.n, r, MOD, False) for r in todo]):
            (art / f"n{args.n}-r{part['res']:03d}of{MOD}.json").write_text(json.dumps(part) + "\n")
            done.append(part["res"])
            print(part["res"], part["counts"], part["elapsed_s"], flush=True)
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
        for f in sorted(Path(d).rglob(f"n{args.n}-r*of{MOD}.json")):
            p = json.loads(f.read_text())
            if p["res"] in parts:
                require(p == parts[p["res"]] | {"elapsed_s": p["elapsed_s"]},
                        f"residue {p['res']} scored twice with different results")
            parts[p["res"]] = p
    missing = sorted(set(range(MOD)) - set(parts))
    t = total(parts.values())
    b2 = Counter()
    for p in parts.values():
        b2.update({int(k): v for k, v in p["gf2_b2"].items()})
    kept = [g for p in parts.values() for g in p["gf2_acyclic"]]
    wit = [bw4.certify(g["graph6"]) for g in kept if g["homology"]["acyclic"]]
    result = {"bead": "mathgraph-t98", "stage": "merge", **provenance(), "n": args.n, "mod": MOD,
              "residues": len(parts), "missing": missing, "counts": dict(t),
              "gf2_b2": dict(sorted(b2.items())), "gf2_acyclic": kept, "witnesses": wit,
              "oeis": OEIS_A001349[args.n - 1],
              "residue_elapsed_s": {"sum": round(sum(p["elapsed_s"] for p in parts.values()), 1),
                                    "max": max((p["elapsed_s"] for p in parts.values()), default=0)}}
    if missing:
        result["verdict"] = f"INCONCLUSIVE: {len(missing)} residues missing"
    elif t["graphs"] != OEIS_A001349[args.n - 1]:
        result["verdict"] = "INCONCLUSIVE: OEIS count mismatch"
    elif wit:
        result["verdict"] = f"EXHAUSTIVE PASS: least n = {args.n}, {len(wit)} witnesses"
    else:
        result["verdict"] = f"INCONCLUSIVE: no witness at n={args.n} (exhaustive negative through n={args.n})"
    with open(art / "witnesses.txt", "w") as fh:
        for w in wit:
            fh.write(f"{w['graph6']}\t{' '.join(f'{u}-{v}' for u, v in w['edges'])}\n")
    return result


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("validate")
    v.add_argument("--max-n", type=int, default=10)
    v.add_argument("--procs", type=int, default=8)
    s = sub.add_parser("shard")
    s.add_argument("--n", type=int, default=11)
    s.add_argument("--shard", type=int, required=True)
    s.add_argument("--shards", type=int, required=True)
    s.add_argument("--procs", type=int, default=os.cpu_count())
    s.add_argument("--wall-minutes", type=float, default=30)
    s.add_argument("--bead", default="mathgraph-t98")
    m = sub.add_parser("merge")
    m.add_argument("--n", type=int, default=11)
    m.add_argument("dirs", nargs="+")
    for p in (v, s, m):
        p.add_argument("--out", required=True)
    args = ap.parse_args()
    art = Path(os.environ["MATHGRAPH_ARTIFACT_DIR"])
    art.mkdir(parents=True, exist_ok=True)
    start = time.time()
    try:
        result = {"validate": cmd_validate, "shard": cmd_shard, "merge": cmd_merge}[args.cmd](args, art)
    except Exception as exc:  # noqa: BLE001 - every failure is recorded as INCONCLUSIVE
        result = {"bead": "mathgraph-t98", "stage": args.cmd,
                  "verdict": "INCONCLUSIVE: invalid run", "error": f"{type(exc).__name__}: {exc}"}
    result["elapsed_s"] = round(time.time() - start, 1)
    result["command"] = " ".join(sys.argv)
    Path(args.out).write_text(json.dumps(result, indent=1) + "\n")
    print(result["verdict"], result.get("error", ""))


if __name__ == "__main__":
    main()

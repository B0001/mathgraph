"""Preregistered juw.24: Lean-proof-certified missing blueprint edges and the semantic queue at the tips."""
import argparse
from collections import Counter
from itertools import combinations
import hashlib
import json
import math
import os
from pathlib import Path
import random
import re
from tempfile import TemporaryDirectory
import time

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
PREREG = ROOT / "sandbox-handoffs/mathgraph-juw.24-prereg.md"
PROTOCOL = "f08a244541e7253b37a73d1b4f705995f661e5688a496dfefa0840957254ac7f"
CACHE = "emb/bge-small-statements.npz"
TIP_CACHE = "emb/bge-small-tips-juw24.npz"
ROWS14 = ("results/mathgraph-juw.14-rows.jsonl", "625315957539dced98e2f1df11237b623bd1a4a2241da8394c06b884d498633a")
AUX = re.compile(r"^(proof_|match_|eq_|_)")


def is_aux(name):
    """Internal or compiler-made: closure passes through these and never reports them."""
    return any(c.startswith("_") or AUX.match(c) for c in name.split(".")) or name.startswith("_")


def closure(name, uses, memo):
    """Project constants used by `name`, expanding auxiliary constants recursively."""
    if name in memo:
        return memo[name]
    memo[name] = set()  # cycle guard
    out, stack, seen = set(), list(uses.get(name, ())), set()
    while stack:
        c = stack.pop()
        if c in seen:
            continue
        seen.add(c)
        if is_aux(c):
            stack.extend(uses.get(c, ()))
        elif c != name:
            out.add(c)
    memo[name] = out
    return out


def certified(mapped_a, mapped_b, uses, memo):
    """(label, witness) -- a declaration of one endpoint uses one of the other's."""
    for x, y, who in ((mapped_a, mapped_b, "a"), (mapped_b, mapped_a, "b")):
        for d in sorted(x):
            hit = closure(d, uses, memo) & y
            if hit:
                return 1, {"user": who, "using_decl": d, "used_decl": sorted(hit)[0]}
    return 0, None


def uses_source(roots):
    def source(mods):
        src = (ROOT / "lean/DumpUses.lean").read_text()
        assert src.count("IMPORTS\n") == 1 and src.count(":= ROOTS") == 1, "DumpUses template drifted"
        return src.replace("IMPORTS\n", "".join(f"import {m}\n" for m in mods)).replace(
            ":= ROOTS", ":= [" + ", ".join(f'"{r}"' for r in roots) + "]")
    return source


def build(data):
    from .temporal_elab import PROJECTS, build_parent, du, history, key, mirror_env, toolchain
    from .temporal_cohort import histories
    tips = {name: tip for name, _, tip in histories(data)}
    out_dir = data / "elab/uses"
    out_dir.mkdir(parents=True, exist_ok=True)
    work = Path(os.environ.get("JUW12_WORK", data / "elab-build"))
    env = mirror_env({**os.environ, "XDG_CACHE_HOME": str(work / "cache"), "MATHLIB_CACHE_DIR": str(work / "cache/mathlib")})
    for project, (_, _, roots) in PROJECTS.items():
        stats_path = out_dir / f"{key(project)}-build.json"
        if stats_path.exists() and json.loads(stats_path.read_text())["status"] == "OK":
            continue
        tip = tips[project]
        tc = toolchain(history(data, project), tip)
        stats = build_parent(project, tip, tc, data, env, out_dir, out_dir,
                             source=uses_source(roots), produced="uses.jsonl", suffix="-uses.jsonl")
        stats_path.write_text(json.dumps(stats, indent=2) + "\n")
        print(project, stats["status"], stats.get("declarations"), stats["wall_seconds"], flush=True)
        cache = work / "cache"
        if cache.exists() and du(cache) > int(os.environ.get("JUW12_CACHE_CAP_GB", 20)) * 2**30:
            import shutil
            shutil.rmtree(cache)


def tip_snapshot(data, project, tmp):
    from ..replay import Repo
    from .temporal_audit import parse_mentions
    from .temporal_cohort import histories
    from .temporal_score import snapshot
    path, tip = {n: (p, t) for n, p, t in histories(data)}[project]
    repo = Repo(str(path))
    blobs = repo.blobs(tip, ".tex", ("blueprint/src",))
    texts = repo.read(sorted({sha for sha, _ in blobs}))
    graph, blocks = snapshot([(src, texts[sha]) for sha, src in blobs], Path(tmp) / "tip")
    labeled, stmt, proof = parse_mentions(repo, tip, Path(tmp) / "mentions")
    if labeled != set(graph):
        raise ValueError(f"mention parser disagrees with snapshot labels: {project}")
    order = {b: i for i, b in enumerate(blocks)}  # document order: files in path order, blocks in file order
    return repo, tip, graph, blocks, stmt, proof, order


def embed(data):
    from ..replay import Encoder
    from .temporal_elab import PROJECTS
    enc = Encoder(cache=str(data / CACHE))
    enc.cache = str(data / TIP_CACHE)
    before = len(enc.vec)
    with TemporaryDirectory() as tmp:
        for project in PROJECTS:
            _, _, graph, blocks, *_ = tip_snapshot(data, project, Path(tmp) / project.replace("/", "__"))
            enc([f"{blocks[n].title} {blocks[n].text}" for n in sorted(graph)])
    enc.save()
    print("embedded", len(enc.vec) - before, "new statements ->", data / TIP_CACHE, flush=True)


def ident_constants(type_str):
    from .temporal_score import IDENT, KEYWORDS
    return {t for t in IDENT.findall(type_str) if t not in KEYWORDS and "." in t}


def score(data, out_path):
    from ..replay import Encoder
    from .temporal_elab import PROJECTS, ROWS_SHA, frozen_rows, key, map_name
    from .temporal_queue import pair_features, queue_metrics
    from .temporal_score import MODELS, Origin, cluster_ci, fit, lean_index, signature
    from .temporal_queue import FEATURES
    digests = {}
    rows14_path = ROOT / ROWS14[0]
    digests[ROWS14[0]] = hashlib.sha256(rows14_path.read_bytes()).hexdigest()
    if digests[ROWS14[0]] != ROWS14[1]:
        raise SystemExit("juw.14 rows digest mismatch")
    digests[TIP_CACHE] = hashlib.sha256((data / TIP_CACHE).read_bytes()).hexdigest()
    rows14 = [json.loads(line) for line in rows14_path.open()]
    rows6 = frozen_rows()  # asserts the juw.6 digest; mention-free primary rows
    encoder = Encoder(cache=str(data / TIP_CACHE))
    result = {"protocol_sha256": PROTOCOL, "rows6_sha256": ROWS_SHA, "digests": digests, "projects": {},
              "builds": {}}
    certified_out, per = [], {}
    for project, (_, _, roots) in PROJECTS.items():
        b = json.loads((data / "elab/uses" / f"{key(project)}-build.json").read_text())
        result["builds"][project] = {k: v for k, v in b.items() if k != "log_tail"}
        if b["status"] != "OK":
            result["verdict"] = "INCONCLUSIVE"
            result["error"] = f"build failed: {project}"
            out_path.write_text(json.dumps(result, indent=2) + "\n")
            print(result["verdict"], result["error"])
            return
        dump_path = data / "elab/uses" / f"{b['parent']}-uses.jsonl"
        if hashlib.sha256(dump_path.read_bytes()).hexdigest() != b["sha256"]:
            raise SystemExit(f"dump digest mismatch: {project}")
        recs = [json.loads(line) for line in dump_path.open()]
        uses = {r["name"]: r["uses"] for r in recs}
        dump = {r["name"]: r for r in recs if not is_aux(r["name"])}
        by_last = {}
        for n in dump:
            by_last.setdefault(n.rsplit(".", 1)[-1], []).append(n)
        with TemporaryDirectory() as tmp:
            repo, tip, graph, blocks, stmt, proof, order = tip_snapshot(data, project, tmp)
        decls = repo.decls(tip)
        resolve = lean_index(decls)
        sigs = {n: s for n in graph if (s := signature(blocks[n], decls, resolve))}
        mapped = {}
        for n, (names, _, _) in sigs.items():
            m = {d for d, _ in (map_name(x, dump, by_last) for x in names) if d}
            if m:
                mapped[n] = m
        nodes = sorted(mapped)
        keys = {n: hashlib.sha1(f"{blocks[n].title} {blocks[n].text}".encode()).hexdigest() for n in nodes}
        missing = [n for n in nodes if keys[n] not in encoder.vec]
        if missing:
            raise SystemExit(f"embedding cache miss at scoring: {project} {missing[:3]}")
        vectors = {n: encoder.vec[keys[n]] for n in nodes}
        origin = Origin(graph)
        memo = {}
        idx_i, idx_j, labels, shared, skipped = [], [], [], 0, Counter()
        for x, y in combinations(range(len(nodes)), 2):
            a, b_ = nodes[x], nodes[y]
            if origin.undirected.has_edge(a, b_):
                skipped["adjacent"] += 1
                continue
            if b_ in stmt.get(a, ()) or a in stmt.get(b_, ()) or b_ in proof.get(a, ()) or a in proof.get(b_, ()):
                skipped["mention"] += 1
                continue
            if mapped[a] & mapped[b_]:
                skipped["shared_declaration"] += 1
                continue
            label, witness = certified(mapped[a], mapped[b_], uses, memo)
            idx_i.append(x)
            idx_j.append(y)
            labels.append(label)
            if label:
                user, used = (a, b_) if witness["user"] == "a" else (b_, a)
                certified_out.append({"project": project, "tip": tip, "user": user, "used": used,
                                      "using_decl": witness["using_decl"], "used_decl": witness["used_decl"],
                                      "using_module": dump[witness["using_decl"]]["module"],
                                      "used_module": dump[witness["used_decl"]]["module"],
                                      "later_uses_earlier": order[user] > order[used], "_k": len(labels) - 1})
        # Agreement: blueprint edges between mapped statements, Lean-certified in either direction.
        edges = [(u, v) for u, v in graph.edges if u in mapped and v in mapped and not (mapped[u] & mapped[v])]
        agree = sum(certified(mapped[u], mapped[v], uses, memo)[0] for u, v in edges)
        i, j = np.array(idx_i), np.array(idx_j)
        X = pair_features(origin, nodes, sigs, vectors, i, j)
        # Lc: IDF-weighted Jaccard of constants in the mapped declarations' elaborated types.
        consts = {n: set().union(*(ident_constants(dump[d]["type"]) for d in mapped[n])) for n in nodes}
        df = Counter(c for n in nodes for c in consts[n])
        idf = {c: math.log((1 + len(nodes)) / (1 + d)) + 1 for c, d in df.items()}
        lc = np.array([(lambda s, u: s / u if u else 0.0)(sum(idf[c] for c in consts[nodes[a]] & consts[nodes[b]]),
                                                           sum(idf[c] for c in consts[nodes[a]] | consts[nodes[b]]))
                       for a, b in zip(i, j)])
        per[project] = {"X": X, "Lc": lc, "y": np.array(labels, float), "pairs": list(zip(i, j)), "nodes": nodes}
        result["projects"][project] = {
            "tip": tip, "statements": len(graph), "lean_resolved": len(sigs), "lean_mapped": len(nodes),
            "candidates": len(labels), "certified": int(sum(labels)), "skipped": dict(skipped),
            "dump_constants": len(recs), "blueprint_edges_between_mapped": len(edges),
            "blueprint_edges_lean_certified": agree,
            "random_k_over_candidates": {k: k / len(labels) for k in (10, 50, 200)} if labels else None}

    # ---- models trained without these labels ----
    def fitted(rows, cols, held):
        train = [r for r in rows if r["project"] != held]
        Xt = np.array([[r[c] for c in cols] for r in train], float)
        yt = np.array([r["label"] for r in train], float)
        mu, sd = Xt.mean(0), Xt.std(0)
        sd[sd == 0] = 1.0
        return mu, sd, fit((Xt - mu) / sd, yt)

    def scores_for(project, cols, mu, sd, w):
        X = per[project]["X"][:, [FEATURES.index(c) for c in cols]]
        return np.column_stack((np.ones(len(X)), (X - mu) / sd)) @ w

    arms = {"M0": (rows14, MODELS["M0"]), "MT": (rows14, MODELS["MT"]), "M1": (rows6, MODELS["M1"])}
    metrics, ranks = {}, {}
    for project in per:
        y = per[project]["y"]
        metrics[project], ranks[project] = {}, {}
        for arm, (rows, cols) in arms.items():
            s = scores_for(project, cols, *fitted(rows, cols, project))
            metrics[project][arm] = queue_metrics(s, y) if y.sum() else None
            order = np.argsort(-s, kind="stable")
            rank = np.empty(len(s), int)
            rank[order] = np.arange(1, len(s) + 1)
            ranks[project][arm] = rank
    for c in certified_out:
        c.update({f"rank_{arm}": int(ranks[c["project"]][arm][c["_k"]]) for arm in arms})
        del c["_k"]
    counts = {p: int(per[p]["y"].sum()) for p in per}
    eligible = [p for p in per if counts[p] >= 10]
    result.update(certified_total=sum(counts.values()), certified_by_project=counts, metrics=metrics)

    def delta(a, b, projects, key_="recall@50"):
        d = {p: metrics[p][a][key_] - metrics[p][b][key_] for p in projects}
        return {"delta": float(np.mean(list(d.values()))), "ci": cluster_ci(d.values()), "per_project": d}

    if sum(counts.values()) < 50 or len(eligible) < 3:
        result["verdict"] = "INCONCLUSIVE"
    else:
        scored = [p for p in per if counts[p] > 0]
        result["primary"] = delta("MT", "M0", scored)
        d = result["primary"]
        result["verdict"] = "SURVIVE" if d["delta"] >= 0.05 and d["ci"][0] > 0 else "KILL"
        result["reported"] = {"M1-M0_recall@50": delta("M1", "M0", scored),
                              **{f"{a}-M0_ap_star": delta(a, "M0", scored, "ap_star") for a in ("MT", "M1")},
                              **{f"MT-M0_recall@{k}": delta("MT", "M0", scored, f"recall@{k}") for k in (10, 200)}}
        # Grounding ablation, trained on the certified labels themselves (reported only).
        abl = {}
        for held in scored:
            out = {}
            for name, use_lc in (("S+T", False), ("S+T+Lc", True)):
                cols = [FEATURES.index(c) for c in MODELS["MT"]]
                feats = lambda p: np.column_stack([per[p]["X"][:, cols]] + ([per[p]["Lc"]] if use_lc else []))
                Xt = np.vstack([feats(p) for p in per if p != held])
                yt = np.concatenate([per[p]["y"] for p in per if p != held])
                mu, sd = Xt.mean(0), Xt.std(0)
                sd[sd == 0] = 1.0
                w = fit((Xt - mu) / sd, yt)
                s = np.column_stack((np.ones(len(per[held]["y"])), (feats(held) - mu) / sd)) @ w
                out[name] = queue_metrics(s, per[held]["y"])["recall@50"]
            abl[held] = out
        result["grounding_ablation_recall@50"] = {
            "per_project": abl, "delta_Lc": float(np.mean([v["S+T+Lc"] - v["S+T"] for v in abl.values()]))}
    if certified_out:
        result["direction_later_uses_earlier"] = sum(c["later_uses_earlier"] for c in certified_out) / len(certified_out)
    with open(out_path.with_name("mathgraph-juw.24-certified.jsonl"), "w") as fh:
        for c in sorted(certified_out, key=lambda c: (c["project"], c["rank_MT"])):
            fh.write(json.dumps(c) + "\n")
    out_path.write_text(json.dumps(result, indent=2) + "\n")
    print(result["verdict"], json.dumps({"certified": counts, "primary": result.get("primary")}), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("build", "embed", "score"):
        p = sub.add_parser(name)
        p.add_argument("--data", type=Path, default=ROOT / "mathgraph-data")
        if name == "score":
            p.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if hashlib.sha256(PREREG.read_bytes()).hexdigest() != PROTOCOL:
        parser.error("registered protocol digest mismatch")
    random.seed(20261130)
    {"build": lambda: build(args.data.resolve()), "embed": lambda: embed(args.data.resolve()),
     "score": lambda: score(args.data.resolve(), args.out)}[args.cmd]()


if __name__ == "__main__":
    main()

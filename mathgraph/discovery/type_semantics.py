"""Preregistered juw.25: elaborated-type semantic embeddings vs M1 (Branch A/B)."""
import argparse
from collections import Counter
import hashlib
from itertools import combinations
import json
import os
from pathlib import Path
import random
import resource
import signal
import subprocess
from tempfile import TemporaryDirectory
import time

import numpy as np

from ..replay import Encoder, Repo
from .lean_certified import AUX, certified, is_aux, tip_snapshot
from .temporal_audit import expected_ap
from .temporal_cohort import histories
from .temporal_elab import (
    ORDER, PROJECTS, ROWS_SHA, frozen_rows, history, key, map_name, parent_plan,
)
from .temporal_queue import FEATURES, pair_features, queue_metrics
from .temporal_score import L, MODELS, S, T, Origin, evaluate, fit, lean_features, lean_index, mean_ap, signature, snapshot

ROOT = Path(__file__).resolve().parents[2]
PREREG = ROOT / "sandbox-handoffs/mathgraph-juw.25-prereg.md"
PREREG_SHA256 = "9b0ee57d0bdd3d93e2bd3512c86055713ecaefe0dd22a3b6021f1f56a0cca4df"
JUW12_JSON = ROOT / "results/mathgraph-juw.12.json"
JUW24_JSON = ROOT / "results/mathgraph-juw.24.json"
STMT_CACHE = "emb/bge-small-statements.npz"
TIP_CACHE = "emb/bge-small-tips-juw24.npz"
TYPE_CACHE = "emb/bge-small-types-juw25.npz"
BUDGET = 1200
BOOT_SEED = 20261130
E_FEATS = ["E_cross", "E_type"]


def format_type_text(mapped_decls, dump):
    """Concatenate '<kind> <name> : <type>' in sorted declaration name order."""
    return "\n".join(f"{dump[d]['kind']} {d} : {dump[d]['type']}" for d in sorted(mapped_decls))


def bootstrap_ci(values, n=10000, seed=BOOT_SEED):
    """Project-cluster percentile bootstrap interval matching Random(20261130)."""
    rng = random.Random(seed)
    vals = list(values)
    draws = [float(np.mean(rng.choices(vals, k=len(vals)))) for _ in range(n)]
    return np.percentile(draws, [2.5, 97.5]).tolist()


def average_ranks(x):
    """Average-tie ranks (1..N) for exact Spearman rank correlation."""
    arr = np.asarray(x, dtype=float)
    n = len(arr)
    order = np.argsort(arr, kind="mergesort")
    ranks = np.empty(n, dtype=float)
    s = arr[order]
    i = 0
    while i < n:
        j = i + 1
        while j < n and s[j] == s[i]:
            j += 1
        avg = 0.5 * (i + 1 + j)
        ranks[order[i:j]] = avg
        i = j
    return ranks


def spearman_corr(x, y):
    """Tie-aware Spearman rank correlation using numpy alone."""
    if len(x) < 2:
        return None
    rx = average_ranks(x)
    ry = average_ranks(y)
    rx -= rx.mean()
    ry -= ry.mean()
    denom = float(np.sqrt((rx * rx).sum() * (ry * ry).sum()))
    return float((rx * ry).sum() / denom) if denom > 0 else 0.0


def cross_modal_features(ta, tb, ea, eb):
    """Compute (E_cross, E_type) from normalized statement and type vectors."""
    e_cross = max(float(ta @ eb), float(tb @ ea))
    e_type = float(ea @ eb)
    return e_cross, e_type


def load_dump(path, exclude_aux=False):
    recs = [json.loads(line) for line in path.open(encoding="utf-8")]
    if exclude_aux:
        return {r["name"]: r for r in recs if not is_aux(r["name"])}
    return {r["name"]: r for r in recs}


def by_last_index(dump):
    by_last = {}
    for name in dump:
        by_last.setdefault(name.rsplit(".", 1)[-1], []).append(name)
    return by_last


def branch_a_texts(data):
    """Collect unique type texts across covered endpoints on juw.12 built Lean-4 parents."""
    juw12 = json.loads(JUW12_JSON.read_text())
    rows = frozen_rows()
    plan = parent_plan(data, rows)
    lean3 = {(p, c) for p, c, tc in plan if tc is None}
    ok = {
        (p, c)
        for p, c, tc in plan
        if tc is not None
        and (data / "elab" / key(p) / f"{c}-build.json").exists()
        and json.loads((data / "elab" / key(p) / f"{c}-build.json").read_text())["status"] == "OK"
    }
    lean4 = [r for r in rows if (r["project"], r["parent"]) not in lean3 and (r["project"], r["parent"]) in ok]
    texts = set()
    with TemporaryDirectory() as tmp:
        for project in juw12["evaluation_projects"]:
            repo = Repo(str(history(data, project)))
            mine = [r for r in lean4 if r["project"] == project]
            for parent in sorted({r["parent"] for r in mine}):
                dump = load_dump(data / "elab" / key(project) / f"{parent}-decls.jsonl")
                by_last = by_last_index(dump)
                blobs = repo.blobs(parent, ".tex", ("blueprint/src",))
                bl_texts = repo.read(sorted({sha for sha, _ in blobs}))
                _, blocks = snapshot([(src, bl_texts[sha]) for sha, src in blobs], Path(tmp) / parent)
                decls_p = repo.decls(parent)
                resolve = lean_index(decls_p)
                for r in mine:
                    if r["parent"] != parent:
                        continue
                    for x in r["pair"]:
                        names, _, _ = signature(blocks[x], decls_p, resolve)
                        mapped = {m for n in names if (m := map_name(n, dump, by_last)[0])}
                        if mapped:
                            texts.add(format_type_text(mapped, dump))
    return sorted(texts)


def branch_b_texts(data):
    """Collect unique type texts across mapped tip nodes on juw.24 tip dumps."""
    texts = set()
    for project in PROJECTS:
        b = json.loads((data / "elab/uses" / f"{key(project)}-build.json").read_text())
        if b["status"] != "OK":
            raise ValueError(f"juw.24 build not OK for {project}")
        dump = load_dump(data / "elab/uses" / f"{b['parent']}-uses.jsonl", exclude_aux=True)
        by_last = by_last_index(dump)
        with TemporaryDirectory() as tmp:
            repo, tip, graph, blocks, *_ = tip_snapshot(data, project, Path(tmp))
        decls = repo.decls(tip)
        resolve = lean_index(decls)
        for n in graph:
            sig = signature(blocks[n], decls, resolve)
            if sig:
                mapped = {m for x in sig[0] if (m := map_name(x, dump, by_last)[0])}
                if mapped:
                    texts.add(format_type_text(mapped, dump))
    return sorted(texts)


def cmd_embed(data):
    if not JUW12_JSON.exists():
        raise FileNotFoundError(f"missing {JUW12_JSON}; run juw.12 score-parents first")
    juw12 = json.loads(JUW12_JSON.read_text())
    verdict = juw12.get("verdict")
    if verdict in ("SURVIVE", "KILL"):
        branch = "A"
        texts = branch_a_texts(data)
    elif verdict == "INCONCLUSIVE":
        branch = "B"
        texts = branch_b_texts(data)
    else:
        raise ValueError(f"unexpected juw.12 verdict: {verdict}")

    cache_path = data / TYPE_CACHE
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    enc = Encoder(cache=str(cache_path))
    before = len(enc.vec)
    batch = [t for t in texts if hashlib.sha1(t.encode()).hexdigest() not in enc.vec]
    if batch:
        enc(batch)
    enc.save()
    sha = hashlib.sha256(cache_path.read_bytes()).hexdigest()
    print(f"branch={branch} texts={len(texts)} new={len(enc.vec) - before} total_cache={len(enc.vec)} sha256={sha}")


def score_branch_a(data, juw12, result):
    rows = frozen_rows()
    plan = parent_plan(data, rows)
    lean3 = {(p, c) for p, c, tc in plan if tc is None}
    ok = {
        (p, c)
        for p, c, tc in plan
        if tc is not None
        and (data / "elab" / key(p) / f"{c}-build.json").exists()
        and json.loads((data / "elab" / key(p) / f"{c}-build.json").read_text())["status"] == "OK"
    }
    eval_projects = juw12["evaluation_projects"]
    lean4 = [r for r in rows if (r["project"], r["parent"]) not in lean3 and r["project"] in eval_projects]

    stmt_enc = Encoder(cache=str(data / STMT_CACHE))
    type_enc = Encoder(cache=str(data / TYPE_CACHE))
    result["digests"][STMT_CACHE] = hashlib.sha256((data / STMT_CACHE).read_bytes()).hexdigest()
    result["digests"][TYPE_CACHE] = hashlib.sha256((data / TYPE_CACHE).read_bytes()).hexdigest()

    both_rows = []
    with TemporaryDirectory() as tmp:
        for project in eval_projects:
            repo = Repo(str(history(data, project)))
            mine = [r for r in lean4 if r["project"] == project and (project, r["parent"]) in ok]
            for parent in sorted({r["parent"] for r in mine}):
                dump = load_dump(data / "elab" / key(project) / f"{parent}-decls.jsonl")
                by_last = by_last_index(dump)
                blobs = repo.blobs(parent, ".tex", ("blueprint/src",))
                bl_texts = repo.read(sorted({sha for sha, _ in blobs}))
                _, blocks = snapshot([(src, bl_texts[sha]) for sha, src in blobs], Path(tmp) / parent)
                decls_p = repo.decls(parent)
                resolve = lean_index(decls_p)
                for r in mine:
                    if r["parent"] != parent:
                        continue
                    scan = [signature(blocks[x], decls_p, resolve) for x in r["pair"]]
                    if lean_features(*scan) != {k: r[k] for k in L}:
                        raise ValueError(f"frozen L mismatch {project} {parent} {r['pair']}")
                    mapped_pair = [{m for n in sc[0] if (m := map_name(n, dump, by_last)[0])} for sc in scan]
                    if not all(mapped_pair):
                        continue
                    s_keys = [hashlib.sha1(f"{blocks[x].title} {blocks[x].text}".encode()).hexdigest() for x in r["pair"]]
                    t_keys = [hashlib.sha1(format_type_text(m, dump).encode()).hexdigest() for m in mapped_pair]
                    for sk in s_keys:
                        if sk not in stmt_enc.vec:
                            raise ValueError(f"statement embedding miss: {project} {parent} {sk}")
                    for tk in t_keys:
                        if tk not in type_enc.vec:
                            raise ValueError(f"type embedding miss: {project} {parent} {tk}")
                    ta, tb = stmt_enc.vec[s_keys[0]], stmt_enc.vec[s_keys[1]]
                    ea, eb = type_enc.vec[t_keys[0]], type_enc.vec[t_keys[1]]
                    e_cross, e_type = cross_modal_features(ta, tb, ea, eb)
                    both_rows.append({**r, "E_cross": e_cross, "E_type": e_type})

    pos_counts = Counter(r["project"] for r in both_rows if r["label"])
    active_projects = [p for p in eval_projects if pos_counts[p] >= 10]
    result["both_covered_rows"] = len(both_rows)
    result["positives_by_project"] = {p: int(pos_counts[p]) for p in eval_projects}
    if sum(pos_counts.values()) < 60 or len(active_projects) < 3:
        result["verdict"] = "INCONCLUSIVE"
        return

    sets = {
        "M0": S,
        "SL": S + L,
        "M1": S + T + L,
        "M1E": S + T + L + E_FEATS,
        "M1+E_cross": S + T + L + ["E_cross"],
        "M1+E_type": S + T + L + ["E_type"],
        "SL+E_cross": S + L + ["E_cross"],
        "SL+E_type": S + L + ["E_type"],
        "SL+E": S + L + E_FEATS,
    }
    aps = evaluate(both_rows, eval_projects, list(sets), metric=expected_ap, sets=sets)

    def contrast(a, b):
        per = {p: mean_ap(aps[a][p]) - mean_ap(aps[b][p]) for p in eval_projects}
        d = float(np.mean(list(per.values())))
        return {"delta": d, "ci": bootstrap_ci(per.values()), "per_project": per}

    primary = contrast("M1E", "M1")
    result["primary"] = primary
    result["verdict"] = "SURVIVE" if primary["delta"] >= 0.03 and primary["ci"][0] > 0 else "KILL"
    result["per_project_ap_star"] = {m: {p: mean_ap(aps[m][p]) for p in eval_projects} for m in sets}
    result["reported"] = {
        **{f"{m}_minus_M1": contrast(m, "M1") for m in ("M1+E_cross", "M1+E_type", "SL+E_cross", "SL+E_type", "SL+E")},
        "SL+E_minus_SL": contrast("SL+E", "SL"),
    }
    result["spearman_E_type_vs_text_cos"] = spearman_corr(
        [r["E_type"] for r in both_rows], [r["text_cos"] for r in both_rows]
    )


def score_branch_b(data, juw24, result):
    if juw24.get("verdict") not in ("SURVIVE", "KILL"):
        result["verdict"] = "INCONCLUSIVE"
        result["error"] = f"juw.24 verdict is {juw24.get('verdict')}"
        return

    stmt_enc = Encoder(cache=str(data / TIP_CACHE))
    type_enc = Encoder(cache=str(data / TYPE_CACHE))
    result["digests"][TIP_CACHE] = hashlib.sha256((data / TIP_CACHE).read_bytes()).hexdigest()
    result["digests"][TYPE_CACHE] = hashlib.sha256((data / TYPE_CACHE).read_bytes()).hexdigest()

    per = {}
    all_e_type, all_t_cos = [], []
    for project in PROJECTS:
        b = json.loads((data / "elab/uses" / f"{key(project)}-build.json").read_text())
        if b["status"] != "OK":
            result["verdict"] = "INCONCLUSIVE"
            result["error"] = f"tip build failed: {project}"
            return
        dump_path = data / "elab/uses" / f"{b['parent']}-uses.jsonl"
        if hashlib.sha256(dump_path.read_bytes()).hexdigest() != b["sha256"]:
            raise ValueError(f"uses dump digest mismatch: {project}")
        recs = [json.loads(line) for line in dump_path.open()]
        uses = {r["name"]: r["uses"] for r in recs}
        dump = {r["name"]: r for r in recs if not is_aux(r["name"])}
        by_last = by_last_index(dump)
        with TemporaryDirectory() as tmp:
            repo, tip, graph, blocks, stmt, proof, _ = tip_snapshot(data, project, Path(tmp))
        decls = repo.decls(tip)
        resolve = lean_index(decls)
        sigs = {n: s for n in graph if (s := signature(blocks[n], decls, resolve))}
        mapped = {}
        for n, (names, _, _) in sigs.items():
            m = {m for x in names if (m := map_name(x, dump, by_last)[0])}
            if m:
                mapped[n] = m
        nodes = sorted(mapped)
        s_vecs, t_vecs = {}, {}
        for n in nodes:
            sk = hashlib.sha1(f"{blocks[n].title} {blocks[n].text}".encode()).hexdigest()
            tk = hashlib.sha1(format_type_text(mapped[n], dump).encode()).hexdigest()
            if sk not in stmt_enc.vec:
                raise ValueError(f"statement embedding miss: {project} {n}")
            if tk not in type_enc.vec:
                raise ValueError(f"type embedding miss: {project} {n}")
            s_vecs[n] = stmt_enc.vec[sk]
            t_vecs[n] = type_enc.vec[tk]

        origin = Origin(graph)
        memo = {}
        idx_i, idx_j, labels = [], [], []
        for x, y in combinations(range(len(nodes)), 2):
            a, b_ = nodes[x], nodes[y]
            if origin.undirected.has_edge(a, b_):
                continue
            if b_ in stmt.get(a, ()) or a in stmt.get(b_, ()) or b_ in proof.get(a, ()) or a in proof.get(b_, ()):
                continue
            if mapped[a] & mapped[b_]:
                continue
            label, _ = certified(mapped[a], mapped[b_], uses, memo)
            idx_i.append(x)
            idx_j.append(y)
            labels.append(label)

        expected_p = juw24["projects"][project]
        if len(labels) != expected_p["candidates"] or int(sum(labels)) != expected_p["certified"]:
            raise ValueError(f"candidate/certified mismatch against juw.24 on {project}")

        ci, cj = np.array(idx_i), np.array(idx_j)
        base_x = pair_features(origin, nodes, sigs, s_vecs, ci, cj)
        t_mat = np.array([t_vecs[n] for n in nodes], dtype=float)
        s_mat = np.array([s_vecs[n] for n in nodes], dtype=float)
        c_ab = np.einsum("ij,ij->i", s_mat[ci], t_mat[cj])
        c_ba = np.einsum("ij,ij->i", s_mat[cj], t_mat[ci])
        e_cross = np.maximum(c_ab, c_ba)
        e_type = np.einsum("ij,ij->i", t_mat[ci], t_mat[cj])
        t_cos = base_x[:, FEATURES.index("text_cos")]
        all_e_type.append(e_type)
        all_t_cos.append(t_cos)
        per[project] = {
            "base": base_x,
            "E_cross": e_cross,
            "E_type": e_type,
            "y": np.array(labels, dtype=float),
        }

    cols_s = [FEATURES.index(c) for c in S]
    cols_t = [FEATURES.index(c) for c in MODELS["MT"]]

    def build_matrix(p, names):
        parts = []
        base = per[p]["base"]
        for feat in names:
            if feat in FEATURES:
                parts.append(base[:, FEATURES.index(feat)])
            else:
                parts.append(per[p][feat])
        return np.column_stack(parts)

    models = {
        "S": S,
        "ST": S + T,
        "STE": S + T + E_FEATS,
        "ST+E_cross": S + T + ["E_cross"],
        "ST+E_type": S + T + ["E_type"],
        "S+E_cross": S + ["E_cross"],
        "S+E_type": S + ["E_type"],
        "S+E": S + E_FEATS,
    }
    projects = [p for p in PROJECTS if per[p]["y"].sum() > 0]
    metrics = {p: {} for p in projects}
    for m_name, feat_names in models.items():
        for held in projects:
            Xt = np.vstack([build_matrix(p, feat_names) for p in PROJECTS if p != held])
            yt = np.concatenate([per[p]["y"] for p in PROJECTS if p != held])
            mu, sd = Xt.mean(0), Xt.std(0)
            sd[sd == 0] = 1.0
            w = fit((Xt - mu) / sd, yt)
            Xh = build_matrix(held, feat_names)
            s = np.column_stack((np.ones(len(Xh)), (Xh - mu) / sd)) @ w
            metrics[held][m_name] = queue_metrics(s, per[held]["y"])

    def contrast(a, b, key_="recall@50"):
        d = {p: metrics[p][a][key_] - metrics[p][b][key_] for p in projects}
        return {"delta": float(np.mean(list(d.values()))), "ci": bootstrap_ci(d.values()), "per_project": d}

    primary = contrast("STE", "ST")
    result["primary"] = primary
    result["verdict"] = "SURVIVE" if primary["delta"] >= 0.05 and primary["ci"][0] > 0 else "KILL"
    result["metrics"] = metrics
    result["reported"] = {
        **{f"{m}_minus_ST": contrast(m, "ST") for m in ("ST+E_cross", "ST+E_type", "S+E_cross", "S+E_type", "S+E")},
        "S+E_minus_S": contrast("S+E", "S"),
    }
    result["spearman_E_type_vs_text_cos"] = spearman_corr(np.concatenate(all_e_type), np.concatenate(all_t_cos))


def cmd_score(data, out_path):
    juw12 = json.loads(JUW12_JSON.read_text())
    verdict = juw12.get("verdict")
    revision = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
    result = {
        "source_revision": revision,
        "prereg_sha256": PREREG_SHA256,
        "rows14_or_rows6_sha256": ROWS_SHA,
        "juw12_verdict": verdict,
        "branch": "A" if verdict in ("SURVIVE", "KILL") else "B",
        "digests": {},
    }
    try:
        if result["branch"] == "A":
            score_branch_a(data, juw12, result)
        else:
            juw24 = json.loads(JUW24_JSON.read_text())
            score_branch_b(data, juw24, result)
    except (OSError, ValueError, KeyError, TimeoutError, MemoryError, np.linalg.LinAlgError) as exc:
        result["verdict"] = "INCONCLUSIVE"
        result["error"] = f"{type(exc).__name__}: {exc}"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=2) + "\n")
    print(result["branch"], result["verdict"], json.dumps(result.get("primary")), result.get("error", ""), flush=True)


def timeout(_signum, _frame):
    raise TimeoutError("juw.25 20-minute wall budget exhausted")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("embed", "score"):
        p = sub.add_parser(name)
        p.add_argument("--data", type=Path, default=Path(os.environ.get("MATHGRAPH_DATA", ROOT / "mathgraph-data")))
        if name == "score":
            p.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if hashlib.sha256(PREREG.read_bytes()).hexdigest() != PREREG_SHA256:
        parser.error("registered prereg sha256 mismatch")
    start = time.monotonic()
    signal.signal(signal.SIGALRM, timeout)
    signal.alarm(BUDGET)
    try:
        if args.cmd == "embed":
            cmd_embed(args.data.resolve())
        else:
            cmd_score(args.data.resolve(), args.out)
    finally:
        signal.alarm(0)
    print(f"elapsed={time.monotonic() - start:.1f}s peak_rss_kib={resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}")


if __name__ == "__main__":
    main()

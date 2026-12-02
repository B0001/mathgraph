"""Preregistered juw.27: proof-to-elaborated-type similarity for Lean-certified edges."""
import argparse
from collections import defaultdict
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
from .lean_certified import certified, is_aux, tip_snapshot
from .temporal_audit import expected_ap, read_origin_blocks
from .temporal_elab import PROJECTS, history, key, map_name
from .temporal_queue import FEATURES, pair_features, queue_metrics
from .temporal_score import S, T, Origin, fit, lean_index, signature
from .type_semantics import bootstrap_ci, by_last_index, load_dump

ROOT = Path(__file__).resolve().parents[2]
PREREG = ROOT / "sandbox-handoffs/mathgraph-juw.27-prereg.md"
PREREG_SHA256 = "0d070efa1a13984a8e89e7ad81ffc3bd1721f68ea537a8d061d953c2a5de1656"
JUW24_JSON = ROOT / "results/mathgraph-juw.24.json"
JUW24_CERT = ROOT / "results/mathgraph-juw.24-certified.jsonl"
TIP_CACHE = "emb/bge-small-tips-juw24.npz"
PT_CACHE = "emb/bge-small-proof-type-juw27.npz"
BUDGET = 1200
BOOT_SEED = 20261130
N_PERM = 32
MAX_RSS_KIB = 4 * 1024 * 1024  # 4 GiB

EXTRA = ["E_cross", "E_type", "has_proof", "proof_stmt_max", "proof_type_max"]
BASE_COLS = S + T + ["E_cross", "E_type", "has_proof", "proof_stmt_max"]
AUG_COLS = BASE_COLS + ["proof_type_max"]
NO_PROOF_COLS = S + T + ["E_cross", "E_type", "has_proof"]


def extract_proof_texts(blocks, nodes):
    """Map each node to space-joined nonempty cleaned proof block texts in source order."""
    node_set = set(nodes)
    parts = defaultdict(list)
    for blk in blocks:
        if blk.kind == "proof" and blk.proof_of in node_set:
            cleaned = blk.text.strip()
            if cleaned:
                parts[blk.proof_of].append(cleaned)
    return {n: " ".join(parts[n]) for n in nodes if parts[n]}


def format_raw_type_text(mapped_decls, dump):
    """Newline-joined elaborated types in sorted declaration name order (no headers)."""
    return "\n".join(dump[d]["type"] for d in sorted(mapped_decls))


def directional_max_cos(has_a, has_b, vec_a, tgt_b, vec_b, tgt_a):
    """Max directional cosine allowing negative cosines on present side; 0 if both absent."""
    vals = []
    if has_a:
        vals.append(float(vec_a @ tgt_b))
    if has_b:
        vals.append(float(vec_b @ tgt_a))
    return max(vals) if vals else 0.0


def vectorized_directional_max(has_arr, src_mat, tgt_mat, ci, cj):
    """Vectorized counterpart of directional_max_cos over candidate index arrays (ci, cj)."""
    ha = has_arr[ci]
    hb = has_arr[cj]
    c_ab = np.einsum("ij,ij->i", src_mat[ci], tgt_mat[cj])
    c_ba = np.einsum("ij,ij->i", src_mat[cj], tgt_mat[ci])
    out = np.zeros(len(ci), dtype=float)
    both = ha & hb
    only_a = ha & ~hb
    only_b = ~ha & hb
    out[both] = np.maximum(c_ab[both], c_ba[both])
    out[only_a] = c_ab[only_a]
    out[only_b] = c_ba[only_b]
    return out


def collect_project_inputs(data, project):
    """Build deterministic tip snapshot, mapped decls, proof texts, and raw type strings."""
    b = json.loads((data / "elab/uses" / f"{key(project)}-build.json").read_text())
    if b["status"] != "OK":
        raise ValueError(f"juw.24 tip build failed for {project}")
    dump_path = data / "elab/uses" / f"{b['parent']}-uses.jsonl"
    if hashlib.sha256(dump_path.read_bytes()).hexdigest() != b["sha256"]:
        raise ValueError(f"uses dump digest mismatch for {project}")
    recs = [json.loads(line) for line in dump_path.open()]
    uses = {r["name"]: r["uses"] for r in recs}
    dump = {r["name"]: r for r in recs if not is_aux(r["name"])}
    by_last = by_last_index(dump)
    with TemporaryDirectory() as tmp:
        repo, tip, graph, blocks, stmt, proof, _ = tip_snapshot(data, project, Path(tmp) / "snap")
        origin_blocks = read_origin_blocks(repo, tip, Path(tmp) / "blocks")
    decls = repo.decls(tip)
    resolve = lean_index(decls)
    sigs = {n: s for n in graph if (s := signature(blocks[n], decls, resolve))}
    mapped = {}
    for n, (names, _, _) in sigs.items():
        m = {m for x in names if (m := map_name(x, dump, by_last)[0])}
        if m:
            mapped[n] = m
    nodes = sorted(mapped)
    proof_texts = extract_proof_texts(origin_blocks, nodes)
    type_texts = {n: format_raw_type_text(mapped[n], dump) for n in nodes}
    return {
        "tip": tip,
        "graph": graph,
        "blocks": blocks,
        "stmt": stmt,
        "proof": proof,
        "sigs": sigs,
        "mapped": mapped,
        "nodes": nodes,
        "uses": uses,
        "dump": dump,
        "proof_texts": proof_texts,
        "type_texts": type_texts,
        "uses_sha256": b["sha256"],
    }


def witness_path(using_decl, used_decl, uses):
    """Return shortest Lean constant dependency chain [using_decl, ..., used_decl] through aux decls."""
    queue = [[using_decl]]
    seen = {using_decl}
    while queue:
        path = queue.pop(0)
        cur = path[-1]
        for nxt in sorted(uses.get(cur, ())):
            if nxt == used_decl:
                return path + [nxt]
            if is_aux(nxt) and nxt not in seen:
                seen.add(nxt)
                queue.append(path + [nxt])
    return [using_decl, used_decl]


def cmd_embed(data):
    texts = set()
    for project in PROJECTS:
        info = collect_project_inputs(data, project)
        texts.update(t for t in info["proof_texts"].values() if t)
        texts.update(info["type_texts"].values())
    texts = sorted(texts)
    cache_path = data / PT_CACHE
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    enc = Encoder(cache=str(cache_path))
    before = len(enc.vec)
    batch = [t for t in texts if hashlib.sha1(t.encode()).hexdigest() not in enc.vec]
    if batch:
        enc(batch)
    enc.save()
    sha = hashlib.sha256(cache_path.read_bytes()).hexdigest()
    print(f"texts={len(texts)} new={len(enc.vec) - before} total_cache={len(enc.vec)} sha256={sha}")


def ranks_from_scores(scores):
    order = np.argsort(-scores, kind="stable")
    rank = np.empty(len(scores), dtype=int)
    rank[order] = np.arange(1, len(scores) + 1)
    return rank


def cmd_score(data, out_path):
    if not JUW24_JSON.exists() or not JUW24_CERT.exists():
        raise FileNotFoundError("missing juw.24 outputs; run lean_certified score first")
    juw24 = json.loads(JUW24_JSON.read_text())
    cert_rows = [json.loads(line) for line in JUW24_CERT.open() if line.strip()]
    cert_by_proj = defaultdict(dict)
    for r in cert_rows:
        cert_by_proj[r["project"]][tuple(sorted((r["user"], r["used"])))] = r

    stmt_enc = Encoder(cache=str(data / TIP_CACHE))
    pt_enc = Encoder(cache=str(data / PT_CACHE))
    revision = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
    result = {
        "source_revision": revision,
        "prereg_sha256": PREREG_SHA256,
        "digests": {
            "juw24_json": hashlib.sha256(JUW24_JSON.read_bytes()).hexdigest(),
            "juw24_cert": hashlib.sha256(JUW24_CERT.read_bytes()).hexdigest(),
            TIP_CACHE: hashlib.sha256((data / TIP_CACHE).read_bytes()).hexdigest(),
            PT_CACHE: hashlib.sha256((data / PT_CACHE).read_bytes()).hexdigest(),
        },
        "projects": {},
    }

    per = {}
    try:
        for project in PROJECTS:
            info = collect_project_inputs(data, project)
            nodes = info["nodes"]
            blocks = info["blocks"]
            graph = info["graph"]
            stmt, proof = info["stmt"], info["proof"]
            mapped, uses = info["mapped"], info["uses"]

            dim = len(next(iter(stmt_enc.vec.values())))
            zero_vec = np.zeros(dim, dtype=np.float32)
            s_vecs, e_vecs, p_vecs = {}, {}, {}
            has_proof = np.zeros(len(nodes), dtype=bool)
            for idx_n, n in enumerate(nodes):
                sk = hashlib.sha1(f"{blocks[n].title} {blocks[n].text}".encode()).hexdigest()
                ek = hashlib.sha1(info["type_texts"][n].encode()).hexdigest()
                if sk not in stmt_enc.vec:
                    raise ValueError(f"statement embedding miss: {project} {n}")
                if ek not in pt_enc.vec:
                    raise ValueError(f"type embedding miss: {project} {n}")
                s_vecs[n] = stmt_enc.vec[sk]
                e_vecs[n] = pt_enc.vec[ek]
                pt = info["proof_texts"].get(n, "")
                if pt:
                    pk = hashlib.sha1(pt.encode()).hexdigest()
                    if pk not in pt_enc.vec:
                        raise ValueError(f"proof embedding miss: {project} {n}")
                    p_vecs[n] = pt_enc.vec[pk]
                    has_proof[idx_n] = True
                else:
                    p_vecs[n] = zero_vec

            origin = Origin(graph)
            memo = {}
            idx_i, idx_j, labels, pos_keys, pair_names = [], [], [], set(), []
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
                pair_names.append((a, b_))
                if label:
                    pos_keys.add((a, b_))

            exp_proj = juw24["projects"][project]
            if len(labels) != exp_proj["candidates"] or int(sum(labels)) != exp_proj["certified"]:
                raise ValueError(f"candidate/certified count mismatch vs juw.24 on {project}")
            if pos_keys != set(cert_by_proj[project]):
                raise ValueError(f"positive key set mismatch vs juw.24 on {project}")

            ci, cj = np.array(idx_i), np.array(idx_j)
            base_x = pair_features(origin, nodes, info["sigs"], s_vecs, ci, cj)
            s_mat = np.array([s_vecs[n] for n in nodes], dtype=float)
            e_mat = np.array([e_vecs[n] for n in nodes], dtype=float)
            p_mat = np.array([p_vecs[n] for n in nodes], dtype=float)

            e_cross = np.maximum(
                np.einsum("ij,ij->i", s_mat[ci], e_mat[cj]),
                np.einsum("ij,ij->i", s_mat[cj], e_mat[ci]),
            )
            e_type = np.einsum("ij,ij->i", e_mat[ci], e_mat[cj])
            has_proof_count = has_proof[ci].astype(float) + has_proof[cj].astype(float)
            proof_stmt_max = vectorized_directional_max(has_proof, p_mat, s_mat, ci, cj)
            proof_type_max = vectorized_directional_max(has_proof, p_mat, e_mat, ci, cj)

            y_arr = np.array(labels, dtype=float)
            pos_mask = y_arr == 1.0
            pos_with_proof = int((has_proof_count[pos_mask] > 0).sum()) if pos_mask.any() else 0
            cand_with_proof = int((has_proof_count > 0).sum())
            result["projects"][project] = {
                "tip": info["tip"],
                "uses_sha256": info["uses_sha256"],
                "nodes": len(nodes),
                "nodes_with_proof": int(has_proof.sum()),
                "candidates": len(labels),
                "candidates_with_proof": cand_with_proof,
                "certified": int(pos_mask.sum()),
                "certified_with_proof": pos_with_proof,
            }
            per[project] = {
                "nodes": nodes,
                "pairs": pair_names,
                "ci": ci,
                "cj": cj,
                "base_x": base_x,
                "extra": {
                    "E_cross": e_cross,
                    "E_type": e_type,
                    "has_proof": has_proof_count,
                    "proof_stmt_max": proof_stmt_max,
                    "proof_type_max": proof_type_max,
                },
                "has_proof": has_proof,
                "p_mat": p_mat,
                "e_mat": e_mat,
                "uses": uses,
                "y": y_arr,
            }
    except (OSError, ValueError, KeyError, TimeoutError, MemoryError, np.linalg.LinAlgError) as exc:
        result["verdict"] = "INCONCLUSIVE"
        result["error"] = f"{type(exc).__name__}: {exc}"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(result, indent=2) + "\n")
        print(result["verdict"], result["error"], flush=True)
        return

    total_pos = sum(v["certified"] for v in result["projects"].values())
    total_pos_proof = sum(v["certified_with_proof"] for v in result["projects"].values())
    pos_proof_cov = total_pos_proof / total_pos if total_pos else 0.0
    eligible_projects = [p for p, v in result["projects"].items() if v["certified"] >= 10]
    scored_projects = [p for p, v in result["projects"].items() if v["certified"] > 0]
    result["total_certified"] = total_pos
    result["positive_proof_coverage"] = pos_proof_cov
    result["eligible_projects"] = eligible_projects

    if total_pos < 50 or len(eligible_projects) < 3 or pos_proof_cov < 0.40:
        result["verdict"] = "INCONCLUSIVE"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(result, indent=2) + "\n")
        print(result["verdict"], flush=True)
        return

    def feat_mat(p, cols, override_last=None):
        parts = []
        bx = per[p]["base_x"]
        ex = per[p]["extra"]
        for c in cols:
            if override_last is not None and c == "proof_type_max":
                parts.append(override_last)
            elif c in FEATURES:
                parts.append(bx[:, FEATURES.index(c)])
            else:
                parts.append(ex[c])
        return np.column_stack(parts)

    fitted_weights = {}
    metrics = {p: {} for p in scored_projects}
    scores_by = {p: {} for p in scored_projects}
    for model_name, cols in (("no_proof", NO_PROOF_COLS), ("base", BASE_COLS), ("aug", AUG_COLS)):
        for held in scored_projects:
            Xt = np.vstack([feat_mat(p, cols) for p in PROJECTS if p != held])
            yt = np.concatenate([per[p]["y"] for p in PROJECTS if p != held])
            mu, sd = Xt.mean(0), Xt.std(0)
            sd[sd == 0] = 1.0
            w = fit((Xt - mu) / sd, yt)
            fitted_weights[held, model_name] = (mu, sd, w)
            Xh = feat_mat(held, cols)
            s = np.column_stack((np.ones(len(Xh)), (Xh - mu) / sd)) @ w
            scores_by[held][model_name] = s
            metrics[held][model_name] = {
                **queue_metrics(s, per[held]["y"]),
                "ap_star": expected_ap(s, per[held]["y"]),
            }

    deltas = [metrics[p]["aug"]["recall@50"] - metrics[p]["base"]["recall@50"] for p in scored_projects]
    delta_r50 = float(np.mean(deltas))
    ci95 = bootstrap_ci(deltas)
    result["primary"] = {
        "delta": delta_r50,
        "ci": ci95,
        "per_project": {p: metrics[p]["aug"]["recall@50"] - metrics[p]["base"]["recall@50"] for p in scored_projects},
    }
    result["verdict"] = "SURVIVE" if delta_r50 >= 0.05 and ci95[0] > 0 else "KILL"
    result["metrics"] = metrics
    result["no_proof_comparison"] = {
        "base_minus_no_proof_r50": float(np.mean([metrics[p]["base"]["recall@50"] - metrics[p]["no_proof"]["recall@50"] for p in scored_projects])),
        "aug_minus_no_proof_r50": float(np.mean([metrics[p]["aug"]["recall@50"] - metrics[p]["no_proof"]["recall@50"] for p in scored_projects])),
    }

    # 32 within-project permutations of held-out type assignments on the added feature only
    rng = random.Random(BOOT_SEED)
    perm_deltas = []
    sorted_projects = sorted(scored_projects)
    for _ in range(N_PERM):
        per_proj_d = {}
        for held in sorted_projects:
            n_nodes = len(per[held]["nodes"])
            idx_perm = list(range(n_nodes))
            rng.shuffle(idx_perm)
            e_perm = per[held]["e_mat"][idx_perm]
            pt_perm = vectorized_directional_max(
                per[held]["has_proof"], per[held]["p_mat"], e_perm, per[held]["ci"], per[held]["cj"]
            )
            mu, sd, w = fitted_weights[held, "aug"]
            Xh = feat_mat(held, AUG_COLS, override_last=pt_perm)
            s_perm = np.column_stack((np.ones(len(Xh)), (Xh - mu) / sd)) @ w
            r_perm = queue_metrics(s_perm, per[held]["y"])["recall@50"]
            per_proj_d[held] = r_perm - metrics[held]["base"]["recall@50"]
        perm_deltas.append(float(np.mean([per_proj_d[p] for p in scored_projects])))
    result["permutation_diagnostic"] = {
        "n_permutations": N_PERM,
        "observed_delta": delta_r50,
        "mean_perm_delta": float(np.mean(perm_deltas)),
        "perm_deltas": perm_deltas,
        "p_ge_observed": sum(v >= delta_r50 for v in perm_deltas) / N_PERM,
    }

    witness_rows = []
    for p in scored_projects:
        uses_p = per[p]["uses"]
        rank_base = ranks_from_scores(scores_by[p]["base"])
        rank_aug = ranks_from_scores(scores_by[p]["aug"])
        pairs = per[p]["pairs"]
        y = per[p]["y"]
        for k, pair in enumerate(pairs):
            if y[k] == 1.0 and (rank_base[k] <= 50 or rank_aug[k] <= 50):
                w = cert_by_proj[p][pair]
                witness_rows.append({
                    "kind": "certified_top50",
                    "project": p,
                    "pair": list(pair),
                    "user": w["user"],
                    "used": w["used"],
                    "using_decl": w["using_decl"],
                    "used_decl": w["used_decl"],
                    "using_module": w["using_module"],
                    "used_module": w["used_module"],
                    "witness_path": witness_path(w["using_decl"], w["used_decl"], uses_p),
                    "rank_base": int(rank_base[k]),
                    "rank_aug": int(rank_aug[k]),
                })
        neg_idx = [k for k in range(len(pairs)) if y[k] == 0.0]
        neg_idx.sort(key=lambda k: int(rank_aug[k]))
        for k in neg_idx[:5]:
            witness_rows.append({
                "kind": "hard_negative",
                "project": p,
                "pair": list(pairs[k]),
                "rank_base": int(rank_base[k]),
                "rank_aug": int(rank_aug[k]),
                "score_aug": float(scores_by[p]["aug"][k]),
                "E_cross": float(per[p]["extra"]["E_cross"][k]),
                "E_type": float(per[p]["extra"]["E_type"][k]),
                "proof_stmt_max": float(per[p]["extra"]["proof_stmt_max"][k]),
                "proof_type_max": float(per[p]["extra"]["proof_type_max"][k]),
            })

    wit_path = out_path.with_name("mathgraph-juw.27-witnesses.jsonl")
    wit_path.write_text("".join(json.dumps(r) + "\n" for r in witness_rows))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=2) + "\n")
    print(result["verdict"], json.dumps(result["primary"]), flush=True)


def timeout(_signum, _frame):
    raise TimeoutError("juw.27 20-minute wall budget exhausted")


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
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    if rss > MAX_RSS_KIB * 1024:  # macOS ru_maxrss is in bytes, Linux in KiB
        print(f"WARNING: rss={rss}", flush=True)
    print(f"elapsed={time.monotonic() - start:.1f}s rss={rss}")


if __name__ == "__main__":
    main()

"""Preregistered juw.30: elaborated vs scanned Lean signatures on juw.24 tips."""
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
import time

import numpy as np

from ..replay import Encoder
from .lean_certified import certified
from .proof_type_semantics import (
    JUW24_CERT, JUW24_JSON, PT_CACHE, TIP_CACHE, collect_project_inputs,
    vectorized_directional_max,
)
from .temporal_audit import expected_ap
from .temporal_elab import PROJECTS
from .temporal_queue import FEATURES, intersections, pair_features, queue_metrics
from .temporal_score import IDENT, L, Origin, S, T, fit, lean_features, sig_tokens
from .type_semantics import bootstrap_ci

ROOT = Path(__file__).resolve().parents[2]
PREREG = ROOT / "sandbox-handoffs/mathgraph-juw.30-prereg.md"
PREREG_SHA256 = "1540b7e85cb267250e0f468c9802ea4306ca88338b23b184868fd80463f46590"
BUDGET = 1200
BOOT_SEED = 20261130
LE = ["sig_shared_elab", "sig_xref_elab", "sig_mod_elab"]
MODELS = {
    "ST": S + T,
    "M1_scan": S + T + L,
    "M1_elab": S + T + LE,
    "M1_elab_proof": S + T + LE + ["has_proof", "proof_stmt_max"],
    **{f"M1_elab-{feat}": S + T + [x for x in LE if x != feat] for feat in LE},
}


def elab_signature(mapped_decls, dump):
    """Build (names, joined elaborated headers, modules) matching temporal_elab.parent_signature."""
    names = sorted(mapped_decls)
    head = " ".join(f"{dump[d]['kind']} {d} : {dump[d]['type']}" for d in names)
    mods = {dump[d]["module"] for d in names}
    return (names, head, mods)


def vectorized_lean_features(sigs, nodes, ci, cj):
    """Vectorized [sig_shared, sig_xref, sig_mod] matching temporal_score.lean_features."""
    names, heads, modules = zip(*(sigs[n] for n in nodes))
    tokens = [sig_tokens(head) for head in heads]
    sizes = np.array(list(map(len, tokens)))
    shared = intersections(tokens, tokens)[ci, cj]
    union = sizes[ci] + sizes[cj] - shared
    lasts = [{name.rsplit(".", 1)[-1] for name in group} for group in names]
    references = [{token.rsplit(".", 1)[-1] for token in IDENT.findall(head)} for head in heads]
    xref = intersections(references, lasts)
    mods = intersections(modules, modules)
    return np.column_stack((
        np.where(union > 0, shared / np.maximum(union, 1), 0.0),
        ((xref[ci, cj] > 0) | (xref[cj, ci] > 0)).astype(float),
        (mods[ci, cj] > 0).astype(float),
    ))


def audit_le(elab_sigs, nodes, ci, cj, le_mat, labels, rng):
    """Verify vectorized LE equals scalar temporal_score.lean_features within 1e-12."""
    pos_indices = np.where(labels == 1.0)[0].tolist()
    neg_indices = np.where(labels == 0.0)[0].tolist()
    sample = pos_indices + rng.sample(neg_indices, min(500, len(neg_indices)))
    max_diff = 0.0
    for idx in sample:
        a, b = nodes[int(ci[idx])], nodes[int(cj[idx])]
        ref = lean_features(elab_sigs[a], elab_sigs[b])
        for j_col, key_src in enumerate(L):
            diff = abs(float(le_mat[idx, j_col]) - ref[key_src])
            if diff > max_diff:
                max_diff = diff
            if diff > 1e-12:
                raise ValueError(f"LE audit failure on {(a, b)} {key_src}: {le_mat[idx, j_col]} vs {ref[key_src]}")
    return len(sample), max_diff


def run_study(data, out_path, observe_ranking=None):
    if not JUW24_JSON.exists() or not JUW24_CERT.exists():
        raise FileNotFoundError("missing juw.24 outputs")
    juw24 = json.loads(JUW24_JSON.read_text())
    cert_rows = [json.loads(line) for line in JUW24_CERT.open() if line.strip()]
    cert_by_proj = defaultdict(set)
    for r in cert_rows:
        cert_by_proj[r["project"]].add(tuple(sorted((r["user"], r["used"]))))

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
        "audit": {},
    }

    per = {}
    rng = random.Random(BOOT_SEED)
    dim = len(next(iter(stmt_enc.vec.values())))
    zero_vec = np.zeros(dim, dtype=np.float32)

    try:
        for project in PROJECTS:
            info = collect_project_inputs(data, project)
            nodes = info["nodes"]
            blocks = info["blocks"]
            graph = info["graph"]
            stmt, proof = info["stmt"], info["proof"]
            mapped, uses, dump = info["mapped"], info["uses"], info["dump"]

            s_vecs, p_vecs = {}, {}
            has_proof = np.zeros(len(nodes), dtype=bool)
            for idx_n, n in enumerate(nodes):
                sk = hashlib.sha1(f"{blocks[n].title} {blocks[n].text}".encode()).hexdigest()
                if sk not in stmt_enc.vec:
                    raise ValueError(f"statement embedding miss: {project} {n}")
                s_vecs[n] = stmt_enc.vec[sk]
                pt = info["proof_texts"].get(n, "")
                if pt:
                    pk = hashlib.sha1(pt.encode()).hexdigest()
                    if pk not in pt_enc.vec:
                        raise ValueError(f"proof embedding miss: {project} {n}")
                    p_vecs[n] = pt_enc.vec[pk]
                    has_proof[idx_n] = True
                else:
                    p_vecs[n] = zero_vec

            elab_sigs = {n: elab_signature(mapped[n], dump) for n in nodes}
            origin = Origin(graph)
            memo = {}
            idx_i, idx_j, labels, pos_keys = [], [], [], set()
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
                if label:
                    pos_keys.add((a, b_))

            exp_proj = juw24["projects"][project]
            if len(labels) != exp_proj["candidates"] or int(sum(labels)) != exp_proj["certified"]:
                raise ValueError(f"candidate/certified mismatch vs juw.24 on {project}")
            if pos_keys != cert_by_proj[project]:
                raise ValueError(f"positive key mismatch vs juw.24 on {project}")

            ci, cj = np.array(idx_i), np.array(idx_j)
            base_x = pair_features(origin, nodes, info["sigs"], s_vecs, ci, cj)
            le_mat = vectorized_lean_features(elab_sigs, nodes, ci, cj)
            y_arr = np.array(labels, dtype=float)
            checked_n, max_diff = audit_le(elab_sigs, nodes, ci, cj, le_mat, y_arr, rng)
            result["audit"][project] = {"rows_checked": checked_n, "max_diff": max_diff}

            s_mat = np.array([s_vecs[n] for n in nodes], dtype=float)
            p_mat = np.array([p_vecs[n] for n in nodes], dtype=float)
            has_proof_count = has_proof[ci].astype(float) + has_proof[cj].astype(float)
            proof_stmt_max = vectorized_directional_max(has_proof, p_mat, s_mat, ci, cj)

            result["projects"][project] = {
                "tip": info["tip"],
                "uses_sha256": info["uses_sha256"],
                "nodes": len(nodes),
                "candidates": len(labels),
                "certified": int(y_arr.sum()),
                "scan_xref_pos_rate": float(base_x[y_arr == 1.0, FEATURES.index("sig_xref")].mean()),
                "elab_xref_pos_rate": float(le_mat[y_arr == 1.0, 1].mean()),
                "scan_xref_neg_rate": float(base_x[y_arr == 0.0, FEATURES.index("sig_xref")].mean()),
                "elab_xref_neg_rate": float(le_mat[y_arr == 0.0, 1].mean()),
            }
            per[project] = {
                "base_x": base_x,
                "extra": {
                    "sig_shared_elab": le_mat[:, 0],
                    "sig_xref_elab": le_mat[:, 1],
                    "sig_mod_elab": le_mat[:, 2],
                    "has_proof": has_proof_count,
                    "proof_stmt_max": proof_stmt_max,
                },
                "y": y_arr,
            }
            if observe_ranking is not None:
                positive_indices = np.flatnonzero(y_arr)
                per[project]["positive_indices"] = positive_indices
                per[project]["positive_pairs"] = [(nodes[ci[k]], nodes[cj[k]]) for k in positive_indices]
    except (OSError, ValueError, KeyError, TimeoutError, MemoryError, np.linalg.LinAlgError) as exc:
        result["verdict"] = "INCONCLUSIVE"
        result["error"] = f"{type(exc).__name__}: {exc}"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(result, indent=2) + "\n")
        print(result["verdict"], result["error"], flush=True)
        return

    total_pos = sum(v["certified"] for v in result["projects"].values())
    eligible = [p for p, v in result["projects"].items() if v["certified"] >= 10]
    scored = [p for p, v in result["projects"].items() if v["certified"] > 0]
    if total_pos < 50 or len(eligible) < 3:
        result["verdict"] = "INCONCLUSIVE"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(result, indent=2) + "\n")
        print(result["verdict"], flush=True)
        return

    def feat_mat(p, cols):
        bx, ex = per[p]["base_x"], per[p]["extra"]
        return np.column_stack([bx[:, FEATURES.index(c)] if c in FEATURES else ex[c] for c in cols])

    metrics = {p: {} for p in scored}
    for m_name, cols in MODELS.items():
        for held in scored:
            Xt = np.vstack([feat_mat(p, cols) for p in PROJECTS if p != held])
            yt = np.concatenate([per[p]["y"] for p in PROJECTS if p != held])
            mu, sd = Xt.mean(0), Xt.std(0)
            sd[sd == 0] = 1.0
            w = fit((Xt - mu) / sd, yt)
            Xh = feat_mat(held, cols)
            s = np.column_stack((np.ones(len(Xh)), (Xh - mu) / sd)) @ w
            if observe_ranking is not None:
                observe_ranking(held, m_name, per[held]["positive_indices"], per[held]["positive_pairs"], s)
            metrics[held][m_name] = {
                **queue_metrics(s, per[held]["y"]),
                "ap_star": expected_ap(s, per[held]["y"]),
            }

    def contrast(a, b, metric="recall@50"):
        d = {p: metrics[p][a][metric] - metrics[p][b][metric] for p in scored}
        return {"delta": float(np.mean(list(d.values()))), "ci": bootstrap_ci(d.values()), "per_project": d}

    primary = contrast("M1_elab", "M1_scan", "recall@50")
    result["primary"] = primary
    result["verdict"] = "SURVIVE" if primary["delta"] >= 0.03 and primary["ci"][0] > 0 else "KILL"
    result["metrics"] = metrics
    result["reported"] = {
        "M1_elab_minus_M1_scan_ap_star": contrast("M1_elab", "M1_scan", "ap_star"),
        "M1_elab_proof_minus_M1_scan_r50": contrast("M1_elab_proof", "M1_scan", "recall@50"),
        "M1_elab_proof_minus_M1_elab_r50": contrast("M1_elab_proof", "M1_elab", "recall@50"),
        "M1_elab_proof_minus_M1_scan_ap_star": contrast("M1_elab_proof", "M1_scan", "ap_star"),
        "M1_elab_minus_ST_r50": contrast("M1_elab", "ST", "recall@50"),
        "M1_scan_minus_ST_r50": contrast("M1_scan", "ST", "recall@50"),
        **{f"loo_{feat}_minus_M1_elab_r50": contrast(f"M1_elab-{feat}", "M1_elab", "recall@50") for feat in LE},
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=2) + "\n")
    print(result["verdict"], json.dumps(primary), flush=True)


def timeout(_signum, _frame):
    raise TimeoutError("juw.30 20-minute wall budget exhausted")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path(os.environ.get("MATHGRAPH_DATA", ROOT / "mathgraph-data")))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if hashlib.sha256(PREREG.read_bytes()).hexdigest() != PREREG_SHA256:
        parser.error("registered prereg sha256 mismatch")
    start = time.monotonic()
    signal.signal(signal.SIGALRM, timeout)
    signal.alarm(BUDGET)
    try:
        run_study(args.data.resolve(), args.out)
    finally:
        signal.alarm(0)
    print(f"elapsed={time.monotonic() - start:.1f}s rss={resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}")


if __name__ == "__main__":
    main()

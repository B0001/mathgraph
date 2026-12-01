"""Live blueprint horizon review queue using juw.15's validated MT = S + text_cos ranker.

Fits L2 logistic regression on the 4,041 frozen horizon rows from juw.14
(results/mathgraph-juw.14-rows.jsonl) and embeds those exact frozen parameters
so scoring works offline with numpy + networkx alone whenever an embedding cache
covers the blueprint's statements.

Calibration (juw.15, 7 projects, 80 origins, 392 positives, 6.3k median cands):
MT reaches Recall@50 = 0.1849 and Precision@50 = 0.0141 (~72.3 reviews per true
edge within 180 days), vs M0 = S alone (Recall@50 = 0.1213, ~167.8 reviews/edge).
Outputs are a ranked review queue for human triage, not an assertion layer.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
import math
import os
from pathlib import Path
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple

import networkx as nx
import numpy as np

from ..graph import build_graph
from ..latex import read_project
from ..replay import Encoder
from .publish_hypotheses import graph_from_json
from .temporal_horizon_queue import pair_features_text
from .temporal_score import S, T, Origin, fit

ROOT = Path(__file__).resolve().parents[2]
JUW14_ROWS = ROOT / "results/mathgraph-juw.14-rows.jsonl"
DEFAULT_CACHE = Path(os.environ.get("MATHGRAPH_DATA", ROOT / "mathgraph-data")) / "emb/bge-small-statements.npz"

# Exact parameters fitted on all 4,041 frozen rows of results/mathgraph-juw.14-rows.jsonl
# via temporal_score.fit(..., lambda=1.0). Verified against live refit in tests.
FROZEN_MODELS: Dict[str, Dict[str, Any]] = {
    "M0": {
        "features": list(S),
        "mu": [
            0.7422494221032045, 1.203929929034289, 0.2558772581044296,
            0.17198713189804504, 0.5721356099975253, 0.17198713189804504,
            0.19418545278724395, 0.16694765498896613, 0.07399383889121663,
            0.0934222501722925, 0.03261986534407968,
        ],
        "sd": [
            0.6440434374409999, 0.8211586269549561, 0.43635316761699106,
            0.37736925995571746, 0.49476909136514446, 0.37736925995571724,
            0.34143608551418014, 0.34514217044905643, 0.2227406700244833,
            0.24865362351013492, 0.15170225208509502,
        ],
        "w": [
            -2.2497522601373543, -0.14042893191828298, 0.038861520530839626,
            -0.2936957101621191, 0.1804479911314035, 0.12138900674916642,
            0.010378124566793233, 0.8387147534101551, 0.24203822540295486,
            -0.3356235948608737, -0.38043493315186594, -0.21675591252050355,
        ],
    },
    "MT": {
        "features": list(S + T),
        "mu": [
            0.7422494221032045, 1.203929929034289, 0.2558772581044296,
            0.17198713189804504, 0.5721356099975253, 0.17198713189804504,
            0.19418545278724395, 0.16694765498896613, 0.07399383889121663,
            0.0934222501722925, 0.03261986534407968, 0.7381460873967378,
        ],
        "sd": [
            0.6440434374409999, 0.8211586269549561, 0.43635316761699106,
            0.37736925995571746, 0.49476909136514446, 0.37736925995571724,
            0.34143608551418014, 0.34514217044905643, 0.2227406700244833,
            0.24865362351013492, 0.15170225208509502, 0.07945389669540258,
        ],
        "w": [
            -2.35484498608947, -0.11839722309514525, 0.14453489301513475,
            -0.35028301181442506, 0.14503884184318427, 0.19830240625121306,
            -0.011773554503298055, 0.9878128882793955, 0.20395853739642794,
            -0.4006553104907719, -0.5978021850042722, -0.2896828823882734,
            0.5507011046809797,
        ],
    },
}

CALIBRATION_NOTE = (
    "Review queue only (not an assertion layer): MT = S + text_cos achieved "
    "Recall@50 = 0.1849, Precision@50 = 0.0141 (~72.3 reviews/true edge over "
    "180-day horizons across 6.3k median candidates in juw.15); M0 = S achieved "
    "Recall@50 = 0.1213 (~167.8 reviews/edge)."
)


def fit_model(
    arm: str = "MT",
    rows_path: Optional[Path] = None,
    exclude_project: Optional[str] = None,
) -> Tuple[List[str], np.ndarray, np.ndarray, np.ndarray]:
    """Return (feature_names, mu, sd, w) for arm ('MT' or 'M0')."""
    if arm not in FROZEN_MODELS:
        raise ValueError(f"unknown arm {arm!r}; expected 'MT' or 'M0'")
    if exclude_project is None and rows_path is None:
        spec = FROZEN_MODELS[arm]
        return (
            list(spec["features"]),
            np.asarray(spec["mu"], dtype=float),
            np.asarray(spec["sd"], dtype=float),
            np.asarray(spec["w"], dtype=float),
        )
    path = Path(rows_path) if rows_path is not None else JUW14_ROWS
    if not path.is_file():
        raise FileNotFoundError(f"missing training rows at {path}")
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if exclude_project is not None:
        rows = [r for r in rows if r["project"] != exclude_project]
    if not rows:
        raise ValueError(f"no training rows remaining after excluding {exclude_project!r}")
    cols = list(FROZEN_MODELS[arm]["features"])
    X = np.array([[r[f] for f in cols] for r in rows], dtype=float)
    y = np.array([r["label"] for r in rows], dtype=float)
    mu = X.mean(0)
    sd = X.std(0)
    sd[sd == 0] = 1.0
    w = fit((X - mu) / sd, y)
    return cols, mu, sd, w


def load_blueprint_snapshot(tex_files: Sequence[str]):
    """Parse LaTeX files into (DAG over unique labels, statements, doc_order, stmt_refs, proof_refs)."""
    sorted_files = sorted(str(p) for p in tex_files)
    if not sorted_files:
        raise ValueError("no .tex files provided")
    parsed = read_project(sorted_files)
    stmt_blocks = [b for b in parsed if b.kind != "proof" and b.label]
    counts = Counter(b.label for b in stmt_blocks)
    labeled = {label for label, n in counts.items() if n == 1}
    if len(labeled) < 2:
        raise ValueError(f"need at least 2 uniquely labeled statements, found {len(labeled)}")

    graph = graph_from_json(build_graph(parsed), {"uses"}).subgraph(labeled).copy()
    graph.add_nodes_from(sorted(labeled))

    statements = {b.label: b for b in stmt_blocks if b.label in labeled}
    doc_order = {b.label: idx for idx, b in enumerate(stmt_blocks) if b.label in labeled}
    stmt_refs = {label: set(blk.refs) for label, blk in statements.items()}
    proof_refs: Dict[str, set] = defaultdict(set)
    for blk in parsed:
        if blk.kind == "proof" and blk.proof_of in labeled:
            proof_refs[blk.proof_of].update(blk.refs)

    return graph, statements, doc_order, stmt_refs, proof_refs


def _resolve_vectors(
    statements: Dict[str, Any],
    nodes: Sequence[str],
    cache_path: Optional[Path],
    structure_only: bool,
    encoder: Optional[Encoder] = None,
) -> Dict[str, np.ndarray]:
    if structure_only:
        return {n: np.zeros(1, dtype=np.float32) for n in nodes}
    enc = encoder if encoder is not None else Encoder(
        cache=str(cache_path) if cache_path and cache_path.exists() else None
    )
    texts = [f"{statements[n].title} {statements[n].text}" for n in nodes]
    keys = [hashlib.sha1(t.encode()).hexdigest() for t in texts]
    missing = [n for n, k in zip(nodes, keys) if k not in enc.vec]
    if missing and enc._model is None:
        try:
            vecs = enc(texts)
        except Exception as exc:
            raise RuntimeError(
                f"{len(missing)} statement embeddings missing from cache"
                + (f" ({cache_path})" if cache_path else "")
                + f" and dense encoder failed ({type(exc).__name__}: {exc}). "
                "Install sentence-transformers or pass --structure-only for M0."
            ) from exc
    else:
        vecs = enc(texts)
    return dict(zip(nodes, vecs))


def rank_review_queue(
    tex_files: Sequence[str],
    *,
    top_k: int = 50,
    cache_path: Optional[Path] = None,
    structure_only: bool = False,
    exclude_project: Optional[str] = None,
    rows_path: Optional[Path] = None,
    encoder: Optional[Encoder] = None,
) -> Dict[str, Any]:
    """Rank unlinked, mention-free statement pairs on a live LaTeX blueprint."""
    graph, statements, doc_order, stmt_refs, proof_refs = load_blueprint_snapshot(tex_files)
    nodes = sorted(graph)
    node_idx = {n: k for k, n in enumerate(nodes)}
    origin = Origin(graph)

    resolved_cache = cache_path
    if resolved_cache is None and DEFAULT_CACHE.exists():
        resolved_cache = DEFAULT_CACHE

    vectors = _resolve_vectors(statements, nodes, resolved_cache, structure_only, encoder=encoder)

    n_nodes = len(nodes)
    ii, jj = np.triu_indices(n_nodes, k=1)
    excluded = np.zeros((n_nodes, n_nodes), dtype=bool)
    for a, b in origin.undirected.edges:
        ia, ib = node_idx[a], node_idx[b]
        excluded[ia, ib] = excluded[ib, ia] = True
    for a in nodes:
        ia = node_idx[a]
        for b in stmt_refs[a] | proof_refs[a]:
            if b in node_idx:
                ib = node_idx[b]
                excluded[ia, ib] = excluded[ib, ia] = True

    keep = ~excluded[ii, jj]
    ci, cj = ii[keep], jj[keep]
    n_cands = len(ci)
    if n_cands == 0:
        return {
            "arm": "M0" if structure_only else "MT",
            "calibration_note": CALIBRATION_NOTE,
            "statements": n_nodes,
            "authored_edges": graph.number_of_edges(),
            "candidates": 0,
            "items": [],
        }

    features = pair_features_text(origin, nodes, vectors, ci, cj)
    arm = "M0" if structure_only else "MT"
    cols, mu, sd, w = fit_model(arm=arm, rows_path=rows_path, exclude_project=exclude_project)
    n_cols = len(cols)
    X = (features[:, :n_cols] - mu) / sd
    scores = np.column_stack((np.ones(n_cands), X)) @ w
    probs = 1.0 / (1.0 + np.exp(-np.clip(scores, -30.0, 30.0)))

    order = np.argsort(-scores, kind="stable")[:top_k]
    items: List[Dict[str, Any]] = []
    for rank_idx, idx in enumerate(order, start=1):
        a = nodes[int(ci[idx])]
        b = nodes[int(cj[idx])]
        # juw.18: document order (later statement uses earlier one) is the winning direction baseline
        if doc_order[a] <= doc_order[b]:
            prereq, dep = a, b
        else:
            prereq, dep = b, a
        preserves_dag = dep not in origin.anc[prereq]
        row_feats = {name: round(float(features[idx, col_i]), 6) for col_i, name in enumerate(S)}
        item = {
            "rank": rank_idx,
            "pair": [a, b],
            "suggested_prerequisite": prereq,
            "suggested_dependent": dep,
            "preserves_acyclicity": bool(preserves_dag),
            "score": round(float(scores[idx]), 6),
            "probability": round(float(probs[idx]), 6),
            "structural_features": row_feats,
        }
        if not structure_only:
            item["text_cos"] = round(float(features[idx, len(S)]), 6)
        items.append(item)

    return {
        "arm": arm,
        "calibration_note": CALIBRATION_NOTE,
        "statements": n_nodes,
        "authored_edges": graph.number_of_edges(),
        "candidates": int(n_cands),
        "items": items,
    }


def _expand_tex(inputs: Sequence[str]) -> List[str]:
    files: List[str] = []
    for raw in inputs:
        p = Path(raw)
        if p.is_dir():
            files.extend(str(f) for f in sorted(p.rglob("*.tex")))
        else:
            files.append(str(p))
    return sorted(dict.fromkeys(files))


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("tex", nargs="+", help=".tex files or blueprint directory")
    ap.add_argument("--top-k", type=int, default=50)
    ap.add_argument("--cache", type=Path, default=None, help="bge-small .npz cache path")
    ap.add_argument("--structure-only", action="store_true", help="use M0 = S fallback without text embeddings")
    ap.add_argument("--exclude-project", default=None, help="hold out project when refitting from juw.14 rows")
    ap.add_argument("--out", type=Path, default=None, help="write JSON report to path (default stdout)")
    args = ap.parse_args(argv)
    try:
        report = rank_review_queue(
            _expand_tex(args.tex),
            top_k=args.top_k,
            cache_path=args.cache,
            structure_only=args.structure_only,
            exclude_project=args.exclude_project,
        )
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"review_queue: error: {exc}", file=sys.stderr)
        return 2
    payload = json.dumps(report, indent=2) + "\n"
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(payload, encoding="utf-8")
    else:
        sys.stdout.write(payload)
    return 0


if __name__ == "__main__":
    sys.exit(main())

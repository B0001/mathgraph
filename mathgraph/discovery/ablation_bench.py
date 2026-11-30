"""Pre-registered edge-ablation benchmark of gap_detector (mathgraph-juw.2).

The protocol is sandbox-handoffs/mathgraph-juw.2-prereg.md. This module
implements it and nothing else. `main` refuses to score unless that file is
present with the sha256 pinned below, and unless every blueprint graph
matches the node and edge counts the prereg states.

    MATHGRAPH_DATA=$PWD/mathgraph-data \\
      uv run python -m mathgraph.discovery.ablation_bench --out results/discovery-ablation.json

`evaluate` takes graphs as arguments, so the tests run it on synthetic graphs.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import math
import os
import random
import subprocess
import sys
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import networkx as nx
import numpy as np

from ..graph import build_graph
from ..latex import read_project
from ..recall import tex_files
from .ablation_harness import compute_recall_at_k
from .gap_detector import GapDetector
from .publish_hypotheses import graph_from_json

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PREREG = os.path.join(ROOT, "sandbox-handoffs", "mathgraph-juw.2-prereg.md")
PREREG_SHA256 = "3ddd65ae289edd00858ba7b2ae714519bda98177998a91b1cab055de467c3c9f"

# (project, nodes, edges), in the prereg's table order (the bootstrap draws in this order)
PROJECTS: List[Tuple[str, int, int]] = [
    ("pfr", 217, 497),
    ("carleson", 178, 220),
    ("FLT", 256, 320),
    ("con-nf", 145, 293),
    ("LeanAPAP", 49, 74),
    ("equational_theories", 150, 195),
]
SEEDS = range(20)
METHODS = ("gap_detector", "common_neighbours", "adamic_adar", "preferential_attachment", "random")
PRIMARY_BASELINE = "adamic_adar"
MARGIN = 0.05
BOOT_B, BOOT_SEED = 10000, 20261130

Edge = Tuple[str, str]


def n_masked(n_edges: int) -> int:
    """10% of the edges, rounded half up."""
    n = (n_edges + 5) // 10
    if n < 1:
        raise ValueError(f"{n_edges} edges: 10% rounds to 0, nothing to mask")
    return n


def blueprint_graph(data_dir: str, project: str) -> nx.DiGraph:
    """The project's statement-collapsed \\uses graph, prerequisite -> dependent."""
    files = tex_files(os.path.join(data_dir, "blueprints", project, "blueprint", "src"))
    if not files:
        raise FileNotFoundError(f"no .tex under {data_dir}/blueprints/{project}/blueprint/src")
    G = graph_from_json(build_graph(read_project(files)), {"uses"})
    G.name = project
    return G


def _rank(cands: Sequence[Edge], score: Callable[[Edge], float], key: Dict[Edge, float]) -> List[Edge]:
    return sorted(cands, key=lambda c: (-score(c), key[c]))


def neighbour_scores(residual: nx.DiGraph):
    """(common neighbours, Adamic-Adar, preferential attachment) as pair ->
    score functions on the undirected residual graph."""
    nbr = {x: set(residual.predecessors(x)) | set(residual.successors(x)) for x in residual}
    deg = {x: len(v) for x, v in nbr.items()}

    def cn(c):
        return len(nbr[c[0]] & nbr[c[1]])

    def aa(c):
        return sum(1.0 / math.log(deg[w]) for w in nbr[c[0]] & nbr[c[1]])

    def pa(c):
        return deg[c[0]] * deg[c[1]]
    return cn, aa, pa


def run_seed(G: nx.DiGraph, seed: int, detector=GapDetector) -> dict:
    """One masked replicate of one graph: Recall@2N for every method, plus the
    secondary ceiling and AA-nr. `detector` is replaceable only for tests."""
    edges = sorted(G.edges())
    n = n_masked(len(edges))
    rng = random.Random(seed)
    masked = rng.sample(edges, n)
    order = sorted(G.nodes())
    rng.shuffle(order)
    pos = {x: i for i, x in enumerate(order)}

    masked_set = set(masked)
    residual = nx.DiGraph()
    residual.add_nodes_from(order)
    residual.add_edges_from(sorted((e for e in edges if e not in masked_set),
                                   key=lambda e: (pos[e[0]], pos[e[1]])))

    desc = {x: nx.descendants(residual, x) for x in order}
    cands: List[Edge] = []
    key: Dict[Edge, float] = {}
    for u in order:
        for v in order:
            if u != v and not residual.has_edge(u, v) and u not in desc[v]:
                cands.append((u, v))
                key[(u, v)] = rng.random()

    cn, aa, pa = neighbour_scores(residual)
    gap = detector(residual, canonical_prior=()).detect_missing_prerequisite_bridges(top_k=None)
    raw = {(c.source_node, c.target_node): c.metadata["raw_score"] for c in gap}
    if not raw.keys() <= key.keys():
        raise AssertionError("gap_detector ranked a pair outside the acyclic candidate set")
    gap_cands = list(raw)

    k = 2 * n
    rankings = {
        "gap_detector": _rank(gap_cands, raw.__getitem__, key),
        "common_neighbours": _rank(cands, cn, key),
        "adamic_adar": _rank(cands, aa, key),
        "preferential_attachment": _rank(cands, pa, key),
        "random": _rank(cands, lambda c: 0.0, key),
    }
    recall = {m: compute_recall_at_k(masked, r, k) for m, r in rankings.items()}
    return {
        "seed": seed,
        "masked": n,
        "candidates": len(cands),
        "gap_candidates": len(gap_cands),
        "recall": recall,
        "ceiling": len(masked_set & raw.keys()) / n,
        "adamic_adar_nr": compute_recall_at_k(masked, _rank(gap_cands, aa, key), k),
    }


def cluster_bootstrap(per_project: Sequence[float], b: int = BOOT_B, seed: int = BOOT_SEED) -> List[float]:
    """95% percentile CI of the mean over projects, resampling projects."""
    rng = random.Random(seed)
    vals = list(per_project)
    reps = [sum(rng.choices(vals, k=len(vals))) / len(vals) for _ in range(b)]
    lo, hi = np.percentile(reps, [2.5, 97.5])
    return [float(lo), float(hi)]


def verdict(delta: float, ci: Sequence[float]) -> str:
    return "SURVIVE" if delta >= MARGIN and ci[0] > 0 else "KILL"


def _mean(xs):
    return sum(xs) / len(xs)


def evaluate(graphs: Dict[str, nx.DiGraph], seeds=SEEDS, detector=GapDetector,
             b: int = BOOT_B) -> dict:
    """Run the protocol over `graphs` (name -> DiGraph, in bootstrap order)."""
    projects = {}
    for name, G in graphs.items():
        if not nx.is_directed_acyclic_graph(G):
            raise ValueError(f"{name}: not a DAG")
        runs = [run_seed(G, s, detector) for s in seeds]
        projects[name] = {
            "nodes": G.number_of_nodes(),
            "edges": G.number_of_edges(),
            "masked_per_seed": runs[0]["masked"],
            "recall": {m: _mean([r["recall"][m] for r in runs]) for m in METHODS},
            "ceiling": _mean([r["ceiling"] for r in runs]),
            "adamic_adar_nr": _mean([r["adamic_adar_nr"] for r in runs]),
            "per_seed": runs,
        }

    names = list(projects)

    def per_project(f):
        return [f(projects[p]) for p in names]

    pooled = {}
    for m in METHODS:
        vals = per_project(lambda r: r["recall"][m])
        pooled[m] = {"recall": _mean(vals), "ci95": cluster_bootstrap(vals, b)}
    for extra in ("ceiling", "adamic_adar_nr"):
        vals = per_project(lambda r: r[extra])
        pooled[extra] = {"value": _mean(vals), "ci95": cluster_bootstrap(vals, b)}

    contrasts = {}
    for m in METHODS[1:]:
        d = per_project(lambda r: _mean([s["recall"]["gap_detector"] - s["recall"][m]
                                         for s in r["per_seed"]]))
        contrasts[f"gap_detector_minus_{m}"] = {
            "delta": _mean(d), "ci95": cluster_bootstrap(d, b),
            "per_project": dict(zip(names, d)),
        }
    primary = contrasts[f"gap_detector_minus_{PRIMARY_BASELINE}"]
    return {
        "projects": projects,
        "pooled": pooled,
        "contrasts": contrasts,
        "primary": {"contrast": f"gap_detector - {PRIMARY_BASELINE}", "delta": primary["delta"],
                    "ci95": primary["ci95"], "margin": MARGIN},
        "verdict": verdict(primary["delta"], primary["ci95"]),
    }


def check_prereg(path: str = PREREG, expected: str = PREREG_SHA256) -> dict:
    if not os.path.isfile(path):
        raise SystemExit(f"ablation_bench: refusing to score: no pre-registration at {path}")
    with open(path, "rb") as fh:
        sha = hashlib.sha256(fh.read()).hexdigest()
    if sha != expected:
        raise SystemExit(f"ablation_bench: refusing to score: {path} has sha256 {sha}, "
                         f"the protocol pinned {expected}")
    mtime = datetime.datetime.fromtimestamp(os.path.getmtime(path), datetime.timezone.utc)
    return {"path": os.path.relpath(path, ROOT), "sha256": sha, "mtime": mtime.isoformat()}


def _commit(path: str) -> Optional[str]:
    try:
        return subprocess.run(["git", "-C", path, "rev-parse", "--short", "HEAD"],
                              capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def load_blueprints(data_dir: str) -> Dict[str, nx.DiGraph]:
    graphs = {}
    for p, nodes, edges in PROJECTS:
        G = blueprint_graph(data_dir, p)
        if (G.number_of_nodes(), G.number_of_edges()) != (nodes, edges):
            raise SystemExit(f"ablation_bench: refusing to score: {p} has {G.number_of_nodes()} "
                             f"nodes / {G.number_of_edges()} edges, the prereg pinned "
                             f"{nodes} / {edges}")
        graphs[p] = G
    return graphs


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    data = os.environ.get("MATHGRAPH_DATA")
    if not data:
        raise SystemExit("ablation_bench: set MATHGRAPH_DATA (the prereg's command sets it)")
    prereg = check_prereg()
    graphs = load_blueprints(data)        # count check before any masking
    started = datetime.datetime.now(datetime.timezone.utc).isoformat()
    res = evaluate(graphs)
    out = {
        "bead": "mathgraph-juw.2",
        "prereg": prereg,
        "scoring_started": started,
        "blueprint_commits": {p: _commit(os.path.join(data, "blueprints", p)) for p in graphs},
        "seeds": list(SEEDS),
        "bootstrap": {"B": BOOT_B, "seed": BOOT_SEED, "cluster": "project"},
        **res,
    }
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print(f"verdict {out['verdict']} -> {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

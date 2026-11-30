"""Pre-registered degree-preserving null for homology voids and WL analogies (mathgraph-juw.4).

The protocol is sandbox-handoffs/mathgraph-juw.4-prereg.md. `main` refuses to
run unless that file has the sha256 pinned below and every blueprint graph has
the counts pinned in ablation_bench (same graphs as mathgraph-juw.2).

    MATHGRAPH_DATA=$PWD/mathgraph-data \\
      uv run python -m mathgraph.discovery.null_bench --out results/discovery-null.json

`evaluate` takes graphs and detectors as arguments, so tests run it on synthetic graphs.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import random
import sys
import time
from typing import Callable, Dict, List, Optional

import networkx as nx
import numpy as np

from . import ablation_bench as ab
from .analogy_mapper import map_structural_analogies
from .homology_holes import detect_topological_voids

PREREG = os.path.join(ab.ROOT, "sandbox-handoffs", "mathgraph-juw.4-prereg.md")
PREREG_SHA256 = "80b29d6f0709113e2c2876b2b5b8afb43a0f5fac88940f396aed15ad331a6201"

R_FULL, R_REDUCED, N_TIMED, BUDGET_S = 200, 50, 5, 1800.0
SWAP_FACTOR, TRY_FACTOR = 10, 100
KILL_INSIDE = 4


def rewire(G: nx.DiGraph, seed: int):
    """DAG-preserving directed double-edge swaps; returns (H, swaps done, tries)."""
    rng = random.Random(seed)
    edges = sorted(G.edges())
    E = len(edges)
    H = G.copy()
    done = tries = 0
    while done < SWAP_FACTOR * E and tries < TRY_FACTOR * E:
        tries += 1
        i, j = rng.sample(range(E), 2)
        (a, b), (c, d) = edges[i], edges[j]
        if a == c or b == d or a == d or c == b or H.has_edge(a, d) or H.has_edge(c, b):
            continue
        H.remove_edges_from([(a, b), (c, d)])
        H.add_edges_from([(a, d), (c, b)])
        if nx.has_path(H, d, a) or nx.has_path(H, b, c):
            H.remove_edges_from([(a, d), (c, b)])
            H.add_edges_from([(a, b), (c, d)])
            continue
        edges[i], edges[j] = (a, d), (c, b)
        done += 1
    return H, done, tries


def voids(G) -> dict:
    return {"count": len(detect_topological_voids(G))}


def analogies(G) -> dict:
    found = map_structural_analogies(G)
    wl = [c.metadata["wl_similarity"] for c in found]
    return {"count": len(found), "mean_wl": float(np.mean(wl)) if wl else None}


DETECTORS: Dict[str, Callable[[nx.DiGraph], dict]] = {
    "homology_holes": voids,
    "analogy_mapper": analogies,
}


def compare(x: float, null: List[float]) -> dict:
    """Observed vs the null's central 95%; inside is inclusive."""
    lo, mid, hi = (float(q) for q in np.percentile(null, [2.5, 50, 97.5]))
    inside = lo <= x <= hi
    n = len(null)
    ge = sum(v >= x for v in null)
    le = sum(v <= x for v in null)
    return {
        "observed": x, "R": n, "q025": lo, "q50": mid, "q975": hi,
        "null_min": float(min(null)), "null_max": float(max(null)), "null_mean": float(np.mean(null)),
        "inside": inside, "direction": "inside" if inside else ("above" if x > hi else "below"),
        "p_two_sided": min(1.0, 2 * min(ge + 1, le + 1) / (n + 1)),
    }


def evaluate(graphs: Dict[str, nx.DiGraph], detectors=None, r_full: int = R_FULL,
             r_reduced: int = R_REDUCED, budget_s: float = BUDGET_S, log=None) -> dict:
    detectors = detectors or DETECTORS
    projects = {}
    for name, G in graphs.items():
        if not nx.is_directed_acyclic_graph(G):
            raise ValueError(f"{name}: not a DAG")
        nulls: Dict[int, nx.DiGraph] = {}
        swaps = {}

        def null(r):
            if r not in nulls:
                nulls[r], done, tries = rewire(G, r)
                swaps[r] = (done, tries)
            return nulls[r]

        cells = {}
        for det, fn in detectors.items():
            obs = fn(G)
            vals, times = [], []
            for r in range(N_TIMED):
                H = null(r)
                t = time.perf_counter()
                vals.append(fn(H))
                times.append(time.perf_counter() - t)
            per = float(np.mean(times))
            R = r_full if r_full * per <= budget_s else r_reduced
            vals = vals[:R]
            for r in range(len(vals), R):
                vals.append(fn(null(r)))
            cell = {**compare(obs["count"], [v["count"] for v in vals]),
                    "seconds_per_replicate": per}
            if "mean_wl" in obs:
                wl = [v["mean_wl"] for v in vals if v["mean_wl"] is not None]
                cell["secondary_mean_wl"] = (compare(obs["mean_wl"], wl)
                                             if obs["mean_wl"] is not None and wl
                                             else {"observed": obs["mean_wl"], "defined_in_null": len(wl)})
            cells[det] = cell
            if log:
                log(f"{name} {det}: obs {cell['observed']} null [{cell['q025']}, {cell['q975']}] "
                    f"R={R} {cell['direction']}")
        E = G.number_of_edges()
        projects[name] = {
            "nodes": G.number_of_nodes(), "edges": E,
            "swaps_min_fraction_of_target": min(d for d, _ in swaps.values()) / (SWAP_FACTOR * E) if E else None,
            "swaps_per_replicate": {r: list(v) for r, v in sorted(swaps.items())},
            "detectors": cells,
        }
    verdicts = {}
    for det in detectors:
        inside = [p for p, v in projects.items() if v["detectors"][det]["inside"]]
        verdicts[det] = {"inside": inside, "n_inside": len(inside), "n_projects": len(projects),
                         "verdict": "KILL" if len(inside) >= KILL_INSIDE else "SURVIVE"}
    return {"projects": projects, "verdicts": verdicts}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    data = os.environ.get("MATHGRAPH_DATA")
    if not data:
        raise SystemExit("null_bench: set MATHGRAPH_DATA (the prereg's command sets it)")
    prereg = ab.check_prereg(PREREG, PREREG_SHA256)
    graphs = ab.load_blueprints(data)     # count check before anything runs
    started = datetime.datetime.now(datetime.timezone.utc).isoformat()
    res = evaluate(graphs, log=lambda s: print(s, flush=True))
    out = {
        "bead": "mathgraph-juw.4",
        "prereg": prereg,
        "run_started": started,
        "run_finished": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "blueprint_commits": {p: ab._commit(os.path.join(data, "blueprints", p)) for p in graphs},
        "null": {"swaps": f"{SWAP_FACTOR}*E", "max_tries": f"{TRY_FACTOR}*E", "R_full": R_FULL,
                 "R_reduced": R_REDUCED, "budget_s": BUDGET_S, "seeds": "random.Random(r), r=0..R-1"},
        **res,
    }
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print({d: v["verdict"] for d, v in out["verdicts"].items()}, "->", args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())

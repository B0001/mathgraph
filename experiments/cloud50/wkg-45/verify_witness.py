#!/usr/bin/env python3
"""Independently re-derive each recorded wkg.45 witness from the frozen export:
the residual mask, brute-force DFS loss for every recorded selection, k, the
betweenness selection and the capture ratio."""
import json
import os
import random
import sys
from fractions import Fraction
from pathlib import Path

import networkx as nx

HERE = Path(__file__).resolve().parent
data = Path(os.environ.get("MATHGRAPH_DATA", HERE.parents[2] / "mathgraph-data")) / "cloud50-wkg/blueprints.json"
projects = json.loads(data.read_bytes())["projects"]
result = json.loads((HERE / "result.json").read_text())

for name, w in result["witnesses"].items():
    edges = sorted(tuple(e) for e in projects[name]["edges"])
    masked = set(random.Random(w["seed"]).sample(edges, (len(edges) + 5) // 10))
    resid = [e for e in edges if e not in masked]
    assert sorted(map(tuple, w["residual_edges"])) == resid, name
    G = nx.DiGraph(resid)
    G.add_nodes_from(projects[name]["nodes"])
    before = sum(len(nx.descendants(G, x)) for x in G)

    def loss(e):
        G.remove_edge(*e)
        after = sum(len(nx.descendants(G, x)) for x in G)
        G.add_edge(*e)
        return before - after

    k = (5 * len(resid) + 99) // 100
    assert w["k"] == k, name
    capture = {}
    for method, sel in w["selections"].items():
        assert sum(Fraction(x) for _, _, x, _ in sel) == k, (name, method)
        for u, v, _, L in sel:
            assert loss((u, v)) == L, (name, method, u, v)
        capture[method] = sum(Fraction(x) * L for _, _, x, L in sel)
    bc = {e: round(b, 9) for e, b in nx.edge_betweenness_centrality(G, normalized=False).items()}
    t = sorted(bc.values(), reverse=True)[k - 1]
    picked = {(u, v) for u, v, _, _ in w["selections"]["betweenness"]}
    assert picked == {e for e, b in bc.items() if b >= t}, name
    ratio = capture["candidate"] / capture["betweenness"]
    assert str(ratio) == w["ratio"]["exact"], name
    print(f"{name}: seed {w['seed']} k={k} candidate {capture['candidate']} "
          f"betweenness {capture['betweenness']} ratio {float(ratio):.3f} verified")
print(f"{len(result['witnesses'])} witnesses verified")
sys.exit(0)

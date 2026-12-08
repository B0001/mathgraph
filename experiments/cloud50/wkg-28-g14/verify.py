#!/usr/bin/env python3
"""gdi4 option 3: certify the 14-vertex graphs of Espinoza, Frias-Armenta, Hernandez-Amador and
Hernandez-Hernandez, "Graph reductions and the topology of flag complexes", arXiv:2611.37649v1,
Table 1, as witnesses (K(G) Z-acyclic and not collapsible), with this repo's own bw4/3tz code.

Rows list each vertex's larger neighbours, transcribed from Table 1. Correctness of the
certificate does not depend on the transcription; attribution does, so G14a is also checked
against facts the paper states about it (44 edges, link Betti numbers in Table A.2, and
N(0,1) = the induced path 8-12-5-10-13).
"""
import importlib.util
import json
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("z3", HERE.parent / "wkg-28-z3" / "run.py")
z3 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(z3)
bw4, n12, require = z3.bw4, z3.n12, z3.require

TABLE1 = {
    "G14a": ["4 5 8 10 12 13", "5 7 8 10 12 13", "6 7 9 12 13", "6 9 10 12 13", "8 9 11 13", "9 10 11 12",
             "7 10 11 12", "8 11 13", "11 12", "11 12 13", "11 13"],
    "G14b": ["5 7 9 12 13", "5 8 9 11 13", "6 7 8 11 12 13", "6 7 9 10 12 13", "6 8 9 10 11 13", "7 8 10 11 12",
             "10 11 12", "10 11 13", "10 12 13", "11 12 13"],
    "G14c": ["4 5 7 9 12 13", "4 5 8 10 12 13", "6 7 8 10 11 13", "6 7 9 10 11 13", "8 9 11 13", "9 10 11 13",
             "8 9 12 13", "10 12 13", "11 12", "11 12", "11 12"],
}
EDGES = {"G14a": 44, "G14b": 45, "G14c": 45}
G13 = ["4 5 9 10 11 12", "4 6 8 9 11 12", "5 7 8 9 10 12", "6 7 8 10 11 12", "8 10 12", "8 11 12", "9 10 12",
       "9 11 12", "10 11", "10 11"]  # Table 1; the paper's only F2-acyclic order-13 graph with no admissible deletion
ZERO_TORSION = "L?qa``{wttym~o"  # 0zo's sole n = 13 reduced-class graph (H1 = Z/3)
LINK_BETTI_G14a = [1, 1, 1, 1, 1, 2, 1, 1, 1, 2, 2, 1, 2, 2]  # Table A.2


def graph(rows, n=14):
    return n, sorted((i, int(j)) for i, row in enumerate(rows) for j in row.split())


def link_betti(n, edges, v):
    """b1 of the link graph G[N(v)] (a 1-complex, since G is K4-free)."""
    nb = {j for e in edges if v in e for j in e if j != v}
    le = [e for e in edges if e[0] in nb and e[1] in nb]
    parent = {x: x for x in nb}
    find = lambda x: x if parent[x] == x else find(parent[x])
    comps = len(nb)
    for a, b in le:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra], comps = rb, comps - 1
    return len(le) - len(nb) + comps


def check(name):
    n, edges = graph(TABLE1[name])
    require(len(edges) == EDGES[name] and len(set(edges)) == len(edges), f"{name}: edge count")
    tris = bw4.triangles(n, edges)
    t = Counter(s for tri in tris for s in bw4.sides(tri))
    adj = {v: {j for e in edges if v in e for j in e if j != v} for v in range(n)}
    k4 = any(adj[a] & adj[b] & adj[c] for a, b, c in tris)
    require(not k4, f"{name}: contains K4, so K(G) is not its whole flag complex")
    pred = n12.predicates(n, edges)  # 3tz reduced class: GF(2)-independent, t(e) >= 2, chi = 1
    require(pred == 7, f"{name}: outside the 3tz reduced class (mask {pred})")
    h = bw4.homology(n, edges, tris)  # SNF and det implementations must agree
    require(h["acyclic"], f"{name}: not Z-acyclic {h}")
    g6 = z3.encode(n, edges).decode()
    require(bw4.decode(g6) == (n, edges), f"{name}: graph6 round trip")
    cert = bw4.certify(g6)  # chi = 1, peel core keeps every triangle with no free edge, |det M| = 1
    require(len(cert["core_triangles"]) == len(tris), f"{name}: peel removed a triangle")
    out = {"graph6": g6, "n": n, "E": len(edges), "T": len(tris), "t_hist": dict(Counter(t.values())),
           "degrees": [len(adj[v]) for v in range(n)], "homology": h,
           "link_betti": [link_betti(n, edges, v) for v in range(n)], "edges": [f"{a}-{b}" for a, b in edges]}
    if name == "G14a":
        require(out["link_betti"] == LINK_BETTI_G14a, "G14a: link Betti numbers differ from Table A.2")
        c01 = adj[0] & adj[1]
        path = [8, 12, 5, 10, 13]
        induced = {e for e in edges if e[0] in c01 and e[1] in c01}
        require(c01 == set(path) and induced == {tuple(sorted(p)) for p in zip(path, path[1:])},
                "G14a: N(0,1) is not the induced path 8-12-5-10-13")
    return out


def check_g13():
    """The paper's G13 is isomorphic to 0zo's torsion graph (canonical forms from nauty labelg)."""
    g6 = z3.encode(*graph(G13, 13)).decode()
    labelg = shutil.which("labelg")
    require(labelg, "labelg not on PATH")
    canon = subprocess.run([labelg, "-q"], input=f"{g6}\n{ZERO_TORSION}\n", capture_output=True, text=True,
                           check=True).stdout.split()
    require(canon[0] == canon[1], "G13 is not isomorphic to 0zo's torsion graph")
    n, edges = graph(G13, 13)
    h = bw4.homology(n, edges, bw4.triangles(n, edges))
    require(h["torsion"] == [3] and h["betti"] == [0, 0, 0], f"G13 homology {h}")
    return {"graph6": g6, "canonical": canon[0], "isomorphic_to_0zo": ZERO_TORSION, "homology": h}


if __name__ == "__main__":
    result = {"bead": "mathgraph-gdi4", "source": "arXiv:2611.37649v1 Table 1",
              "graphs": {name: check(name) for name in TABLE1}, "G13": check_g13()}
    result["verdict"] = ("PASS: G14a, G14b, G14c are K4-free witnesses on 14 vertices in the 3tz reduced class "
                         "(Z-acyclic by SNF and det, every edge in >= 2 triangles)")
    text = json.dumps(result, indent=1) + "\n"
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(text)
    print(result["verdict"])
    for name, g in result["graphs"].items():
        print(name, g["graph6"], g["E"], g["T"], g["t_hist"], g["homology"]["betti"], g["homology"]["torsion"])

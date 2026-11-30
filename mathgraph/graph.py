"""Assemble the output graph.

Two kinds of edge, and they are not the same kind of claim:

  depends_on   paper statement -> paper statement. Read directly off
               `\\label`/`\\ref`/`\\uses`. Exact in the sense of no
               invented edges: a ref resolves through the block that owns its
               \\label (an equation label inside a proof names that proof),
               and a block citing its own label is not an edge.
  aligns_to    paper statement -> library declaration. A retrieval guess,
               always carrying its status and score.

Keeping them distinguishable in the output is the whole point. A consumer
that cannot tell an authored edge from an inferred one will eventually treat
a guess as a fact.
"""

from __future__ import annotations

import json
from collections import Counter

from .align import Aligner, MATCHED, AMBIGUOUS, UNMATCHED
from .latex import Block


def build_graph(blocks: list[Block], aligner: Aligner | None = None,
                topk: int = 5) -> dict:
    owner = {}                        # every \label -> the block it sits in
    for b in blocks:
        for lab in b.labels:
            owner.setdefault(lab, b.id)
    for b in blocks:
        owner.setdefault(b.id, b.id)
    by_lean = {}                      # \lean name -> its statement, for \proves
    for b in blocks:
        if b.kind != "proof":
            for decl in b.declared_lean:
                by_lean.setdefault(decl, b.id)
    nodes, edges = [], []
    dangling = []

    for b in blocks:
        node = {
            "id": b.id,
            "kind": b.kind,
            "env": b.env,
            "title": b.title,
            "section": b.section,
            "file": b.file,
            "line": b.line,
            "text": b.text,
            "authored_lean": b.declared_lean,
            "in_mathlib": b.in_mathlib,
            "formalized": b.lean_ok or b.in_mathlib,
        }
        if aligner is not None and b.kind in ("theorem", "definition") \
                and len(b.text.split()) >= 4:
            al = aligner.align(b.text, title=b.title, topk=topk)
            node["alignment"] = al.to_json()
        nodes.append(node)

        if b.proof_of:
            dst = owner.get(b.proof_of) or by_lean.get(b.proof_of)
            if dst is None:
                dangling.append({"src": b.id, "dst": b.proof_of})
            else:
                edges.append({"src": b.id, "dst": dst, "type": "proves",
                              "source": b.proof_of_source or "adjacent"})
        deps: dict[str, str] = {}
        for target in sorted(set(b.uses) | set(b.refs)):
            dst = owner.get(target)
            if dst is None:
                dangling.append({"src": b.id, "dst": target})
            elif dst != b.id:
                if target in b.uses or dst not in deps:
                    deps[dst] = "uses" if target in b.uses else "ref"
        for dst, how in deps.items():
            edges.append({"src": b.id, "dst": dst, "type": "depends_on", "source": how})

    return {"nodes": nodes, "edges": edges, "dangling_refs": dangling,
            "summary": summarize(nodes, edges, dangling)}


def summarize(nodes, edges, dangling) -> dict:
    claims = [n for n in nodes if n["kind"] in ("theorem", "definition")]
    st = Counter(n.get("alignment", {}).get("status", "not_attempted")
                 for n in claims)
    return {
        "nodes": len(nodes),
        "claims": len(claims),
        "proofs": sum(1 for n in nodes if n["kind"] == "proof"),
        "internal_edges": len(edges),
        "dangling_refs": len(dangling),
        # a \label used twice: kept as two nodes, but DOT and any reader by id
        # merge them, so they are named here rather than collapsed silently
        "duplicate_ids": sorted(i for i, c in Counter(n["id"] for n in nodes).items() if c > 1),
        "alignment_status": dict(st),
        "authored_lean_annotations": sum(1 for n in nodes if n["authored_lean"]),
    }


def to_dot(graph: dict) -> str:
    """Graphviz output. Matched library declarations become their own nodes so
    the paper's boundary with the formal library is visible at a glance."""
    out = ["digraph paper {", '  rankdir=BT;',
           '  node [shape=box, style=rounded, fontname="Helvetica", fontsize=10];']
    for n in graph["nodes"]:
        if n["kind"] == "proof":
            continue
        st = n.get("alignment", {}).get("status", "not_attempted")
        fill = {"matched": "#cfe8d5", "ambiguous": "#fdf0c8",
                "unmatched": "#f6d7d7"}.get(st, "#eeeeee")
        label = (n["title"] or n["id"]).replace('"', "'")[:44]
        out.append(f'  "{n["id"]}" [label="{label}", style="rounded,filled", '
                   f'fillcolor="{fill}"];')
        if st == "matched":
            best = n["alignment"]["candidates"][0]["name"]
            out.append(f'  "lib::{best}" [label="{best[:46]}", shape=note, '
                       f'style=filled, fillcolor="#dde6f5"];')
            out.append(f'  "{n["id"]}" -> "lib::{best}" [style=dashed, '
                       f'color="#7a8ba8", label="aligns"];')
    for e in graph["edges"]:
        if e["type"] == "proves":
            continue
        out.append(f'  "{e["src"]}" -> "{e["dst"]}";')
    out.append("}")
    return "\n".join(out)


def to_json(graph: dict) -> str:
    return json.dumps(graph, indent=2, ensure_ascii=False)

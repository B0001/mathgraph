"""Recall of the authored graph against a blueprint's \\uses edges (mathgraph-cxh.5).

`graph` is exact only in the sense of no invented edges: every depends_on edge
is a \\ref/\\eqref/\\uses the authors wrote. That says nothing about recall. An
ordinary arXiv paper has no \\uses, so its graph is whatever the authors
happened to \\ref. This measures how much of a blueprint's dependency
structure survives in the paper the blueprint formalizes.

Pre-registered protocol (fixed before the paper source was read; do not tune
it to the result):

  gold     The blueprint's `graph`, collapsed to statements: a proof's edges
           are credited to the statement it proves (its `proves` edge), and an
           edge into a proof is an edge into that proof's statement. Gold
           edges are the collapsed depends_on edges whose source is `uses`,
           between two distinct statements (theorem/definition blocks).
  paper    The paper's `graph` over every *.tex under its source directory,
           collapsed the same way, keeping every depends_on edge (ref or
           uses).
  mapping  A statement maps across when its normalized title (lowercase,
           non-alphanumerics to spaces, whitespace collapsed) is non-empty
           and unique on both sides. Nothing else maps: no fuzzy matching,
           no hand alignment.
  recall   Over gold edges with both endpoints mapped: the fraction that are
           a direct edge between the mapped statements in the paper graph.
           Reported with a 95% Wilson interval. The fraction of gold edges
           that could not be scored (an endpoint unmapped) is reported beside
           it, because a recall on a small mapped subset is not the recall of
           the graph.
  secondary  The same denominator, counting a hit when the paper graph
           reaches the target transitively. Reported, not the headline.

Reproduce (PFR: arXiv 2311.05762 against its blueprint):

    mkdir -p /tmp/pfr-arxiv && cd /tmp/pfr-arxiv \\
      && curl -L https://arxiv.org/e-print/2311.05762 | gunzip > main.tex
    uv run python -m mathgraph.recall \\
      mathgraph-data/blueprints/pfr/blueprint/src/chapter /tmp/pfr-arxiv

Run with the blueprint as its own paper, recall is 1.0 by construction; that
is the pipeline's sanity check, not a result.
"""

from __future__ import annotations

import glob
import json
import os
import re
import sys

from .bench_pretrained import wilson
from .graph import build_graph
from .latex import read_project

CLAIM = ("theorem", "definition")


def norm_title(t: str) -> str:
    return " ".join(re.sub(r"[^0-9a-z]+", " ", t.lower()).split())


def tex_files(root: str) -> list[str]:
    if os.path.isfile(root):
        return [root]
    return sorted(glob.glob(os.path.join(root, "**", "*.tex"), recursive=True))


def collapse(g: dict, sources=None) -> tuple[dict, set]:
    """A `build_graph` / `mathgraph graph --json` dict collapsed to statements:
    ({statement id: normalized title}, {(src, dst)} between statements), where
    src depends on dst. A proof's edges are credited to the statement it
    proves, and an edge into a proof is an edge into that proof's statement.

    `sources` restricts which depends_on edges count (e.g. {"uses"}); None
    keeps them all."""
    kind = {n["id"]: n["kind"] for n in g["nodes"]}
    stmt_of = {e["src"]: e["dst"] for e in g["edges"] if e["type"] == "proves"}

    def lift(i):
        i = stmt_of.get(i, i)
        return i if kind.get(i) in CLAIM else None

    edges = set()
    for e in g["edges"]:
        if e["type"] != "depends_on" or (sources and e["source"] not in sources):
            continue
        s, d = lift(e["src"]), lift(e["dst"])
        if s and d and s != d:
            edges.add((s, d))
    titles = {n["id"]: norm_title(n["title"]) for n in g["nodes"]
              if n["kind"] in CLAIM}
    return titles, edges


def statement_graph(blocks, sources=None) -> tuple[dict, set]:
    """`collapse` of the graph built from `blocks`."""
    return collapse(build_graph(blocks), sources)


def unique_by_title(titles: dict) -> dict:
    """normalized title -> id, for titles held by exactly one statement."""
    seen: dict = {}
    for i, t in titles.items():
        if t:
            seen.setdefault(t, []).append(i)
    return {t: ids[0] for t, ids in seen.items() if len(ids) == 1}


def _reach(edges: set) -> dict:
    out: dict = {}
    for s, d in edges:
        out.setdefault(s, set()).add(d)
    memo: dict = {}

    def go(s):
        if s not in memo:
            seen, stack = set(), [s]
            while stack:
                for d in out.get(stack.pop(), ()):
                    if d not in seen:
                        seen.add(d)
                        stack.append(d)
            memo[s] = seen
        return memo[s]
    return go


def unique_by_label(blocks, ids) -> dict:
    """\\label -> statement id, for labels on exactly one statement in `ids`."""
    seen: dict = {}
    for b in blocks:
        if b.id in ids:
            for lab in set(b.labels):
                seen.setdefault(lab, []).append(b.id)
    return {lab: v[0] for lab, v in seen.items() if len(v) == 1}


def measure(blueprint_blocks, paper_blocks, by="title") -> dict:
    """by="title" is the registered mapping. by="label" (a post-registration
    deviation: on PFR the paper's statements are untitled, so titles map
    nothing) maps statements that share a \\label, unique on both sides."""
    bt, gold = statement_graph(blueprint_blocks, sources={"uses"})
    pt, pred = statement_graph(paper_blocks)
    if by == "label":
        bu, pu = unique_by_label(blueprint_blocks, bt), unique_by_label(paper_blocks, pt)
    else:
        bu, pu = unique_by_title(bt), unique_by_title(pt)
    to_paper = {bu[t]: pu[t] for t in bu.keys() & pu.keys()}

    scored = [(s, d) for s, d in sorted(gold) if s in to_paper and d in to_paper]
    reach = _reach(pred)
    direct = [(s, d) for s, d in scored if (to_paper[s], to_paper[d]) in pred]
    trans = [(s, d) for s, d in scored if to_paper[d] in reach(to_paper[s])]
    n, k, kt = len(scored), len(direct), len(trans)

    def ci(x):
        return [round(v, 4) for v in wilson(x, n)]
    return {
        "blueprint_statements": len(bt),
        "paper_statements": len(pt),
        "mapped_statements": len(to_paper),
        "gold_uses_edges": len(gold),
        "scored_edges": n,
        "scored_fraction": round(n / len(gold), 4) if gold else None,
        "recall": round(k / n, 4) if n else None,
        "recall_wilson95": ci(k),
        "hits": k,
        "recall_transitive": round(kt / n, 4) if n else None,
        "recall_transitive_wilson95": ci(kt),
        "missed": [{"src": s, "dst": d} for s, d in scored if (s, d) not in set(direct)],
    }


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2:
        print("usage: python -m mathgraph.recall <blueprint tex dir> <paper source dir>",
              file=sys.stderr)
        return 2
    files = [tex_files(a) for a in argv]
    for a, f in zip(argv, files):
        if not f:
            print(f"recall: error: no .tex files under {a}", file=sys.stderr)
            return 2
    bp, pp = read_project(files[0]), read_project(files[1])
    print(json.dumps({"registered_title_map": measure(bp, pp),
                      "deviation_label_map": measure(bp, pp, by="label")}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())

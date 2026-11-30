"""Arm M: blueprint LaTeX statements whose \\lean tag names a mathlib
declaration (mathgraph-em8).

Sources are every `.tex` blob in the history of each blueprint clone (bare or
not), so a node counts once it was ever tagged with a name in the pinned
mathlib index -- nodes usually gain that tag when upstreamed. One query per
(project, gold set): the latest-committed text wins, and a statement whose
tag also names one of the project's own declarations at that blob is kept
(the pinned index holds only mathlib, so the gold is still the mathlib name).

    uv run python -m mathgraph.armm      # -> artifacts/arm_m.jsonl, results/arm-m.json
"""

from __future__ import annotations

import glob
import json
import os
import subprocess
from collections import Counter

from .latex import parse
from . import index as I

MIN_WORDS = 5   # as harvest_project


def tex_blobs(repo: str) -> list[tuple[int, str]]:
    """(commit time, blob sha) for every .tex blob reachable from any ref,
    dated by the newest commit that contains it."""
    log = subprocess.run(["git", "-C", repo, "log", "--all", "--format=@%ct", "--raw",
                          "--no-abbrev", "--", "*.tex"],
                         capture_output=True, text=True, check=True).stdout
    seen: dict[str, int] = {}
    t = 0
    for line in log.splitlines():
        if line.startswith("@"):
            t = int(line[1:])
        elif line.startswith(":"):
            sha = line.split()[3]
            if set(sha) != {"0"}:
                seen[sha] = max(seen.get(sha, 0), t)
    return sorted((t, s) for s, t in seen.items())


def queries(repo: str, project: str, names: set[str]) -> list[dict]:
    blobs = tex_blobs(repo)
    if not blobs:
        return []
    cat = subprocess.run(["git", "-C", repo, "cat-file", "--batch"],
                         input="".join(s + "\n" for _, s in blobs).encode(),
                         capture_output=True, check=True).stdout
    out: dict[tuple, dict] = {}
    pos = 0
    for t, sha in blobs:
        hdr_end = cat.index(b"\n", pos)
        size = int(cat[pos:hdr_end].split()[2])
        src = cat[hdr_end + 1: hdr_end + 1 + size].decode("utf-8", "replace")
        pos = hdr_end + 1 + size + 1
        if "\\lean{" not in src:
            continue
        for b in parse(src):
            gold = sorted(x for x in b.declared_lean if x in names)
            text = (b.title + ". " + b.text).strip(". ").strip()
            if b.kind == "proof" or not gold or len(text.split()) < MIN_WORDS:
                continue
            key = (project, tuple(gold))
            if key not in out or t >= out[key]["t"]:
                out[key] = {"text": text, "title": b.title, "targets": gold, "math": b.math,
                            "project": project, "id": b.id, "mathlibok": b.in_mathlib,
                            "blob": sha, "t": t}
    return list(out.values())


def main() -> None:
    data = os.environ.get("MATHGRAPH_DATA", "mathgraph-data")
    art = os.path.join(data, "artifacts")
    idx = I.load(os.path.join(art, "idx_mathlib"))
    names = {r["name"] for r in idx["rows"]}
    repos = {os.path.basename(p): p for p in sorted(glob.glob(os.path.join(data, "r2/clones/*")))}
    for p in sorted(glob.glob(os.path.join(data, "r3/fresh-clones/*"))):
        repos.setdefault(os.path.basename(p).split("__")[-1], p)
    rows = []
    for project, repo in repos.items():
        rows += queries(repo, project, names)
    old = {(p["project"], tuple(sorted(p["targets"])))
           for p in map(json.loads, open(os.path.join(art, "blueprint_pairs.jsonl")))}
    with open(os.path.join(art, "arm_m.jsonl"), "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    rep = {"bead": "mathgraph-em8", "index": "idx_mathlib",
           "index_meta": {k: idx["meta"].get(k) for k in ("n_decls", "index_version")},
           "queries": len(rows),
           "by_project": dict(Counter(r["project"] for r in rows)),
           "mathlibok": sum(r["mathlibok"] for r in rows),
           "multi_gold": sum(len(r["targets"]) > 1 for r in rows),
           "also_in_blueprint_pairs": sum((r["project"], tuple(r["targets"])) in old for r in rows),
           "repos": {p: os.path.relpath(r, data) for p, r in repos.items()}}
    with open("results/arm-m.json", "w", encoding="utf-8") as fh:
        json.dump(rep, fh, indent=2)
        fh.write("\n")
    print(json.dumps(rep, indent=2))


if __name__ == "__main__":
    main()

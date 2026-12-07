"""Descriptive probe of github.com/openai/math as a paper-to-Lean corpus (v0e).

Static only: no Lean build, no network. Reads a pinned checkout, runs the
existing LaTeX extractor on every manuscript, reads the two places the
repository links results to Lean, resolves declaration names against a regex
index of lean/**/*.lean, and applies the preregistered GO / NO-GO /
INCONCLUSIVE rule.

Schema at the pin (read on the host, 2026-12-06):
- lean/formalization.yaml: `sources` lists papers; `status.main_results` lists
  {comparator_config, declaration, file}. No field joins the two.
- lean/docs/NNN.md: one page per result family, linking its preprints and the
  ComparatorChallenges/*.lean statements; each challenge's .json names the
  theorem declarations.
Neither names a LaTeX statement, so both are result-level links. A
statement-level link is a LaTeX theorem-like block carrying \\lean{...} markup.

    uv run --with pyyaml python -m mathgraph.discovery.openai_math_probe \
        --repo mathgraph-data/external/openai-math --out results/mathgraph-v0e.json
"""

from __future__ import annotations

import argparse
import collections
import json
import re
from pathlib import Path

from mathgraph import latex

PINNED_SHA = "231fff3d84657fd4e36282e32c099d048bbe6b68"

DECL_RE = re.compile(
    r"^[ \t]*(?:@\[[^\]]*\][ \t\n]*)?(?:(?:private|protected|noncomputable|partial|unsafe|nonrec)\s+)*"
    r"(theorem|lemma|def|abbrev|structure|class|inductive|instance|opaque|axiom)\s+([^\s:(\[{]+)", re.M)
SCOPE_RE = re.compile(r"^[ \t]*(namespace|section|end)\b[ \t]*([\w.']*)", re.M)
QUALIFIED_RE = re.compile(r"\b([A-Z][\w']*)\.[A-Za-z_][\w'!?]*")
IMPORT_MATHLIB_RE = re.compile(r"^import\s+Mathlib\b", re.M)

NOVELTY = {
    "flag complex": (r"flag (?:2-)?complex|clique complex", "msz/0ud/gx8: fills live in the flag 2-complex K(G)"),
    "triangle fill": (r"triangle fill|minimal fill|filling (?:a |the )?cycle", "msz/0ud/gx8: OPT(C), minimum triangle fill of a cycle"),
    "cocycle packing": (r"cocycle packing|pack(?:ing|s)? (?:of )?(?:disjoint )?cocycles|disjoint cocycles", "msz/0ud/gx8: PACK(C) side of the fill min-max"),
    "clutter": (r"\bclutters?\b", "msz/0ud/gx8: fills and certificates form a binary clutter and blocker"),
    "Q6": (r"\$?Q_\{?6\}?\$?|\bQ6\b", "0ud/gx8: Q6 minor is Seymour's MFMC obstruction behind the weighted gap"),
    "directed path homology": (r"path homology", "lgb: diamond cycle quotient vs directed path homology of DAGs"),
    "GLMY": (r"\bGLMY\b|Grigor'?yan", "lgb: GLMY path homology H1 compared with q(G)"),
    "DAG reachability quotient": (r"reachability[- ](?:preserving|quotient)|quotient(?:s)? of (?:a )?DAG", "1at: confluence of reachability-preserving contraction"),
    "poset dimension": (r"(?:order|poset|Dushnik[-–]Miller) dimension", "1at/lgb: DAGs as posets; lgb uses the order complex of TC"),
}


def _head(repo: Path) -> str:
    head = (repo / ".git" / "HEAD").read_text().strip()
    if head.startswith("ref: "):
        head = (repo / ".git" / head[5:]).read_text().strip()
    return head


def _read(p: Path) -> str:
    return p.read_text(encoding="utf-8", errors="replace")


def contents_summary(text: str) -> dict:
    headings = [l.lstrip("#").strip() for l in text.splitlines() if re.match(r"#{2,}\s", l)]
    links = [t.split("#")[0].rstrip("/") for t in re.findall(r"\]\(([^)\s]+)\)", text)
             if not re.match(r"[a-z]+:", t)]
    return {"headings": len(headings), "local_links": len(links),
            "distinct_local_targets": sorted(set(l for l in links if l))}


def manuscripts(repo: Path) -> dict[str, list[Path]]:
    """Main .tex file (has \\documentclass) -> it plus every non-main .tex
    below its directory."""
    tex = sorted(p for p in repo.rglob("*.tex") if ".git" not in p.parts)
    mains = [p for p in tex if "\\documentclass" in _read(p)]
    by_dir = collections.defaultdict(list)
    for m in mains:
        by_dir[m.parent].append(m)
    out = {str(m.relative_to(repo)): [m] for m in mains}
    main_set = set(mains)
    for p in tex:  # one ancestor walk per file, not a scan of every main
        if p in main_set:
            continue
        for d in p.parents:
            for m in by_dir.get(d, ()):
                out[str(m.relative_to(repo))].append(p)
    return out


def latex_summary(repo: Path, mss: dict[str, list[Path]]) -> dict:
    per, envs, kinds, failures = {}, collections.Counter(), collections.Counter(), {}
    markup = collections.Counter()
    lean_links = []
    for name, files in mss.items():
        try:
            blocks = latex.read_project([str(f) for f in files])
        except Exception as exc:  # the extractor's robustness is what is measured
            failures[name] = f"{type(exc).__name__}: {exc}"
            continue
        stmts = [b for b in blocks if b.kind != "proof"]
        if not stmts:
            failures[name] = "no theorem-like environments"
            continue
        labels = {lab for b in blocks for lab in b.labels}
        internal = sum(1 for b in blocks for r in b.refs if r in labels)
        m = {"uses": sum(len(b.uses) for b in blocks), "internal_refs": internal,
             "proves": sum(b.proof_of_source == "proves" for b in blocks),
             "lean": sum(len(b.declared_lean) for b in blocks)}
        for k, v in m.items():
            markup[k] += v
            markup[f"manuscripts_with_{k}"] += v > 0
        envs.update(b.env for b in blocks)
        kinds.update(b.kind for b in blocks)
        lean_links += [{"manuscript": name, "labels": list(b.labels), "name": n}
                       for b in stmts for n in b.declared_lean]
        per[name] = {"files": len(files), "statements": len(stmts), "blocks": len(blocks), **m}
    return {"manuscripts": len(mss), "parsed": len(per), "failed": len(failures),
            "failures": failures, "statements": sum(p["statements"] for p in per.values()),
            "by_env": dict(envs.most_common()), "by_kind": dict(kinds),
            "dependency_markup": dict(markup), "per_manuscript": per, "lean_links": lean_links}


def lean_index(lean_dir: Path) -> dict[str, dict]:
    """Fully qualified declaration name -> {file, imports_mathlib, body}."""
    out = {}
    for f in sorted(lean_dir.rglob("*.lean")):
        if ".lake" in f.parts:
            continue
        src = _read(f)
        mathlib = bool(IMPORT_MATHLIB_RE.search(src))
        events = sorted([(m.start(), "scope", m) for m in SCOPE_RE.finditer(src)]
                        + [(m.start(), "decl", m) for m in DECL_RE.finditer(src)], key=lambda e: e[0])
        stack, decls = [], []
        for pos, kind, m in events:
            if kind == "scope":
                if m.group(1) == "end":
                    if stack:
                        stack.pop()
                else:
                    stack.append(m.group(2) if m.group(1) == "namespace" else "")
                continue
            name = m.group(2)
            fq = name[6:] if name.startswith("_root_.") else ".".join([s for s in stack if s] + [name])
            decls.append((pos, fq))
        for i, (pos, fq) in enumerate(decls):
            end = decls[i + 1][0] if i + 1 < len(decls) else len(src)
            out.setdefault(fq, {"file": str(f.relative_to(lean_dir.parent)),
                                "imports_mathlib": mathlib, "body": src[pos:end]})
    return out


def schema_summary(obj, path="$", acc=None) -> dict:
    acc = {} if acc is None else acc
    e = acc.setdefault(path, {"count": 0, "types": collections.Counter(), "example": None})
    e["count"] += 1
    e["types"][type(obj).__name__] += 1
    if isinstance(obj, dict):
        for k, v in obj.items():
            schema_summary(v, f"{path}.{k}", acc)
    elif isinstance(obj, list):
        for v in obj:
            schema_summary(v, f"{path}[]", acc)
    elif e["example"] is None:
        e["example"] = str(obj)[:120]
    return acc


def result_links(repo: Path, form) -> list[dict]:
    """Result-level links: yaml main_results, plus each docs page's comparator
    challenges expanded to the theorem names in the challenge's .json."""
    lean = repo / "lean"
    out = [{"name": m["declaration"], "source": "formalization.yaml", "family": None,
            "challenge": Path(m.get("comparator_config", "")).stem, "papers": []}
           for m in (((form or {}).get("status") or {}).get("main_results") or [])]
    for doc in sorted((lean / "docs").glob("*.md")):
        text = _read(doc)
        papers = sorted(set(re.findall(r"preprints/([^/)]+)/", text)))
        for ch in re.findall(r"\(\.\./ComparatorChallenges/([^)]+)\.lean\)", text):
            cfg = lean / "ComparatorChallenges" / f"{ch}.json"
            names = json.loads(_read(cfg)).get("theorem_names", []) if cfg.exists() else [None]
            out += [{"name": n, "source": f"docs/{doc.name}", "family": doc.stem,
                     "challenge": ch, "papers": papers} for n in names]
    return out


def resolve(name: str, index: dict, by_last: dict) -> tuple[str, str | None]:
    if name in index:
        return "exact", name
    hits = [fq for fq in by_last.get(name.split(".")[-1], []) if fq == name or fq.endswith("." + name)]
    if len(hits) == 1:
        return "suffix", hits[0]
    return ("ambiguous" if hits else "unresolved"), None


def mathlib_refs(body: str, local_heads: set) -> list[str]:
    return sorted({m.group(0) for m in QUALIFIED_RE.finditer(body) if m.group(1) not in local_heads})


def decide(resolved_statement_links: int, manuscripts_with_resolved: int,
           linked_parse_fraction: float | None, statement_links: int) -> str:
    if resolved_statement_links < 50 or statement_links == 0:
        return "NO-GO"
    if (resolved_statement_links >= 200 and manuscripts_with_resolved >= 30
            and (linked_parse_fraction or 0) >= 0.70):
        return "GO"
    return "INCONCLUSIVE"


def novelty(repo: Path, contents: str, mss: dict) -> list[dict]:
    pats = {t: re.compile(p, re.I if t not in ("Q6", "GLMY") else 0) for t, (p, _) in NOVELTY.items()}
    hits = []

    def scan(text, where, source):
        terms = [t for t, p in pats.items() if p.search(text)]
        if terms:
            hits.append({"path": where, "source": source, "terms": terms,
                         "relates_to": sorted({NOVELTY[t][1] for t in terms})})

    for i, line in enumerate(contents.splitlines(), 1):
        target = re.findall(r"\]\(([^)\s]+)\)", line)
        scan(line, target[0] if target else f"CONTENTS.md:{i}", "contents")
    for name in mss:
        src = latex._strip_comments(_read(repo / name))
        title = re.search(r"\\title(?:\[[^\]]*\])?\{(.*?)\}\s*$", src, re.M | re.S)
        abstract = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", src, re.S)
        scan((title.group(1) if title else "") + "\n" + (abstract.group(1) if abstract else ""), name, "title+abstract")
    return hits


def probe(repo: Path, formalization) -> dict:
    head = _head(repo)
    contents_text = _read(repo / "CONTENTS.md") if (repo / "CONTENTS.md").exists() else ""
    mss = manuscripts(repo)
    lsum = latex_summary(repo, mss)
    index = lean_index(repo / "lean")
    by_last = collections.defaultdict(list)
    for fq in index:
        by_last[fq.split(".")[-1]].append(fq)
    local_heads = {fq.split(".")[0] for fq in index}

    raw = result_links(repo, formalization)
    stmt = lsum["lean_links"]  # LaTeX blocks with \\lean{...}: the only statement-level links
    for l in raw + stmt:
        l["resolution"], l["resolved"] = resolve(l["name"], index, by_last) if l["name"] else ("no_config", None)
    status = collections.Counter(l["resolution"] for l in raw)
    res_stmt = [l for l in stmt if l["resolved"]]
    linked_papers = sorted({pp for l in raw for pp in l["papers"]})
    parsed_dirs = {Path(m).parts[1] for m in lsum["per_manuscript"] if Path(m).parts[0] == "preprints"}
    tex_dirs = {Path(m).parts[1] for m in mss if Path(m).parts[0] == "preprints"}
    with_tex = [pp for pp in linked_papers if pp in tex_dirs]
    parsed = [pp for pp in linked_papers if pp in parsed_dirs]
    frac = len(parsed) / len(linked_papers) if linked_papers else None

    resolved_decls = sorted({l["resolved"] for l in raw if l["resolved"]})
    ml = {d: mathlib_refs(index[d]["body"], local_heads) for d in resolved_decls}

    toolchain = next((_read(p).strip() for p in (repo / "lean-toolchain", repo / "lean" / "lean-toolchain") if p.exists()), None)
    mathlib_rev = None
    for p in (repo / "lake-manifest.json", repo / "lean" / "lake-manifest.json"):
        if p.exists():
            pk = [x for x in json.loads(_read(p)).get("packages", []) if x.get("name", "").lower() == "mathlib"]
            mathlib_rev = pk[0].get("rev") if pk else None
            break

    ms_res = len({l["manuscript"] for l in res_stmt})
    schema = schema_summary(formalization) if formalization is not None else {}
    docs = [l for l in raw if l["family"]]
    return {
        "bead": "mathgraph-v0e",
        "cohort": "openai/math: model-written in one pass, no authored-edge history; not comparable with juw",
        "pinned_sha": PINNED_SHA, "observed_head": head, "head_matches_pin": head == PINNED_SHA,
        "contents": contents_summary(contents_text),
        "latex": {k: v for k, v in lsum.items() if k != "lean_links"},
        "lean": {"toolchain": toolchain, "mathlib_rev": mathlib_rev, "declarations_indexed": len(index),
                 "files_importing_mathlib": len({v["file"] for v in index.values() if v["imports_mathlib"]})},
        "formalization": {
            "present": formalization is not None,
            "schema": {k: {"count": v["count"], "types": dict(v["types"]), "example": v["example"]} for k, v in schema.items()},
            "yaml_sources": len((formalization or {}).get("sources") or []),
            "yaml_main_results": sum(l["source"] == "formalization.yaml" for l in raw),
            "doc_families": len({l["family"] for l in docs}),
            "doc_challenges": len({l["challenge"] for l in docs}),
            "doc_theorem_links": len(docs),
            "result_level_links": len(raw), "result_level_resolution": dict(status),
            "statement_level": len(stmt), "statement_level_resolved": len(res_stmt),
            "manuscripts_with_resolved_statement_links": ms_res,
            "linked_papers": len(linked_papers), "linked_papers_with_tex": len(with_tex),
            "linked_papers_parsed": len(parsed), "linked_parse_fraction": frac,
            "statement_links": stmt[:50],
        },
        "mathlib_overlap": {
            "method": "static: resolved declaration body names a qualified identifier whose head is not a local namespace",
            "resolved_declarations": len(resolved_decls),
            "referencing_mathlib_names": sum(bool(v) for v in ml.values()),
            "fraction": (sum(bool(v) for v in ml.values()) / len(ml)) if ml else None,
        },
        "novelty_hits": novelty(repo, contents_text, mss),
        "decision": decide(len(res_stmt), ms_res, frac, len(stmt)),
    }


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args(argv)
    fpath = a.repo / "lean" / "formalization.yaml"
    form = None
    if fpath.exists():
        try:
            import yaml
        except ImportError:
            raise SystemExit("PyYAML missing: run with `uv run --with pyyaml python -m ...`")
        form = yaml.safe_load(_read(fpath))
    res = probe(a.repo, form)
    if not res["head_matches_pin"]:
        raise SystemExit(f"HEAD {res['observed_head']} != pinned {PINNED_SHA}")
    a.out.write_text(json.dumps(res, indent=2, sort_keys=False) + "\n")
    f = res["formalization"]
    print(f"{res['decision']}: {f['statement_level_resolved']} resolved statement links across "
          f"{f['manuscripts_with_resolved_statement_links']} manuscripts; parse fraction {f['linked_parse_fraction']}")


if __name__ == "__main__":
    main()

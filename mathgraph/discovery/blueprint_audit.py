"""Read-only blueprint audit: Lean-certified dependencies the blueprint omits, filtered for human review.

Joins juw.24/juw.29 certificates (reachability) with juw.32 axiom status, keeps reachability-extending pairs on
standard axioms, flags cycles and "background" lemmas, and prints review entries sorted by reachability gain.
Nothing is written to any blueprint.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]
BACKGROUND = 5  # a used lemma omitted by at least this many users is reported as a convention, not per pair


def select(certificates, paths, kinds=None, theorem_only=True):
    """(entries sorted by gain, cycles, background lemma counts)."""
    status = {(p["project"], p["user"], p["used"]): p for p in paths}
    cycles, entries = [], []
    for c in certificates:
        s = status[c["project"], c["user"], c["used"]]
        if c["class"] == "cycle_forming":
            cycles.append({**c, "status": s["status"], "direct_sorry": s.get("direct_sorry", {})})
            continue
        if c["class"] != "extends_reachability" or s["status"] != "standard_axioms_only":
            continue
        if theorem_only and kinds is not None and kinds.get((c["project"], c["used"])) == "definition":
            continue
        entries.append(c)
    omitted_by = Counter((e["project"], e["used"]) for e in entries)
    background = {k: n for k, n in omitted_by.items() if n >= BACKGROUND}
    entries = [e for e in entries if (e["project"], e["used"]) not in background]
    entries.sort(key=lambda e: (-e["new_ordered_pairs"], e["project"], e["user"]))
    return entries, cycles, background


def tex_locations(git_dir, tip, labels):
    out = {}
    grep = subprocess.run(["git", "-C", str(git_dir), "grep", "-n", r"\\label{", tip, "--", "blueprint/src"],
                          capture_output=True, text=True).stdout
    for line in grep.splitlines():
        _, path, num, text = line.split(":", 3)
        for m in re.findall(r"\\label\{([^}]*)\}", text):
            if m in labels:
                out[m] = f"{path}:{num}"
    return out


def blueprint_kinds(git_dir, tip):
    """{label: environment} from \\begin{env}...\\label{x} on the same or next line (cheap, read-only)."""
    kinds = {}
    files = subprocess.run(["git", "-C", str(git_dir), "ls-tree", "-r", "--name-only", tip, "blueprint/src"],
                           capture_output=True, text=True).stdout.split()
    for f in (f for f in files if f.endswith(".tex")):
        text = subprocess.run(["git", "-C", str(git_dir), "show", f"{tip}:{f}"], capture_output=True, text=True).stdout
        for env, label in re.findall(r"\\begin\{(\w+)\}(?:\[[^\]]*\])?\s*(?:%[^\n]*\n\s*)*\\label\{([^}]*)\}", text):
            kinds[label] = env
    return kinds


def main():
    from .temporal_cohort import histories
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "mathgraph-data")
    parser.add_argument("--project", action="append", help="limit to these projects (repeatable)")
    parser.add_argument("--top", type=int, default=20)
    parser.add_argument("--include-definitions", action="store_true")
    args = parser.parse_args()
    certificates = json.load(open(ROOT / "results/mathgraph-juw.29.json"))["certificates"]
    paths = json.load(open(ROOT / "results/mathgraph-juw.32.json"))["paths"]
    hist = {n: (p, t) for n, p, t in histories(args.data.resolve())}
    projects = args.project or sorted({c["project"] for c in certificates})
    kinds = {}
    for p in projects:
        kinds.update({(p, k): ("definition" if v == "definition" else "theorem")
                      for k, v in blueprint_kinds(*hist[p]).items()})
    certificates = [c for c in certificates if c["project"] in projects]
    entries, cycles, background = select(certificates, paths, kinds, not args.include_definitions)
    print(f"# Blueprint audit: {', '.join(projects)}\n")
    print(f"{len(entries)} reachability-extending omissions on standard axioms "
          f"({'theorem targets only' if not args.include_definitions else 'all targets'}); showing {args.top}.\n")
    for e in entries[:args.top]:
        loc = tex_locations(hist[e["project"]][0], hist[e["project"]][1], {e["user"], e["used"]})
        exact = "exact" if e["exact_using_name"] and e["exact_used_name"] else "CHECK MAPPING"
        print(f"- **{e['project']}** `{e['user']}` → `{e['used']}`: +{e['new_ordered_pairs']}, {exact}\n"
              f"  - tex: {loc.get(e['user'], '?')} → {loc.get(e['used'], '?')}\n"
              f"  - lean: {' → '.join(e['lean_path'])}")
    if background:
        print("\n## Background lemmas (omitted by many users; treat as a convention)\n")
        for (p, used), n in sorted(background.items(), key=lambda kv: -kv[1]):
            print(f"- {p} `{used}`: omitted by {n} users")
    if cycles:
        print("\n## Cycle-forming discrepancies (organization questions, not patches)\n")
        for c in cycles:
            print(f"- {c['project']} `{c['user']}` → `{c['used']}` via {' → '.join(c['lean_path'])}; "
                  f"axioms: {c['status']}; direct sorry in: {', '.join(c['direct_sorry']) or 'none'}")


if __name__ == "__main__":
    main()

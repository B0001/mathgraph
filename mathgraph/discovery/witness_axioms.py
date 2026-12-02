"""Audit admissions in recorded Lean reference paths without changing the ranking labels."""

import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

from .temporal_elab import PROJECTS, build_parent, history, key, mirror_env, toolchain

ROOT = Path(__file__).resolve().parents[2]
PROTOCOL = "40dba5d5ece988668fe9f9ac24d64001aecbac21db1cf80c38be7eb09eab3904"
PATHS = "7b9309f8cfb8ebeeaaf57c94506cb4f6c16eb9f7acd8ac2eb50643e1df4bc318"
STANDARD = {"propext", "Quot.sound", "Classical.choice"}
KNOWN_ADMISSION = "ProbabilityTheory.IsLocalSubmartingale.doob_meyer"
FIXTURE_VERSIONS = ("v4.35.0", "v4.36.0-rc2")
FIXTURE_SOURCE = """module
namespace WitnessFixture
public theorem clean : True := True.intro
public theorem admitted : True := by sorry
public theorem downstream : True := admitted
end WitnessFixture
"""


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def select_paths():
    prereg = ROOT / "sandbox-handoffs/mathgraph-juw.32-prereg.md"
    source = ROOT / "results/mathgraph-juw.29.json"
    if digest(prereg) != PROTOCOL or digest(source) != PATHS:
        raise ValueError("pinned axiom audit input changed")
    result = json.loads(source.read_text())
    return {project: [r for r in result["certificates"] if r["project"] == project] for project in PROJECTS}


def dump_source(modules, names):
    template = (ROOT / "lean/DumpWitnessAxioms.lean").read_text()
    encoded = ", ".join(json.dumps(n, ensure_ascii=False) for n in sorted(names))
    return template.replace("IMPORTS\n", "".join(f"import {m}\n" for m in modules)).replace("#[NAMES]", f"#[{encoded}]")


def build(data, wanted):
    out = data / "elab/axioms"
    out.mkdir(parents=True, exist_ok=True)
    work = data / "elab-build/axiom-audit"
    work.mkdir(parents=True, exist_ok=True)
    os.environ["JUW12_WORK"] = str(work)
    cache = os.environ.get("MATHLIB_CACHE_DIR", str(work / "mathlib-cache"))
    env = mirror_env({**os.environ, "XDG_CACHE_HOME": str(work / "cache"), "MATHLIB_CACHE_DIR": cache})
    spent = sum(json.loads(p.read_text())["wall_seconds"] for p in out.glob("*-build.json"))
    for project, (_, tip, _) in PROJECTS.items():
        stat = out / f"{key(project)}-build.json"
        if stat.exists():
            continue
        if shutil.disk_usage(work).free < 40 * 2**30 or spent + 20 * 60 > 2 * 3600:
            print("Stopping before the next build due to the registered disk or time limit.", flush=True)
            break
        names = {name for row in wanted[project] for name in row["lean_path"]}
        tc = toolchain(history(data, project), tip)
        stats = build_parent(project, tip, tc, data, env, out, out,
                             source=lambda modules: dump_source(modules, names),
                             produced="witness_axioms.jsonl", suffix="-axioms.jsonl")
        (out / f"{key(project)}-build.json").write_text(json.dumps(stats, indent=2) + "\n")
        spent += stats["wall_seconds"]
        print(project, stats["status"], stats.get("declarations", stats.get("error")), flush=True)


def classify(row, declarations):
    path = row["lean_path"]
    if missing := [name for name in path if name not in declarations]:
        return {"status": "unresolved", "missing_declarations": missing}
    source, target = declarations[path[0]], declarations[path[-1]]
    if (source["module"], target["module"]) != (row["using_module"], row["used_module"]):
        raise ValueError(f"Lean module mismatch for {path}")
    fields = ("type_has_sorry", "value_has_sorry")
    direct = {n: {field: declarations[n][field] for field in fields}
              for n in path if any(declarations[n][field] for field in fields)}
    if any("sorryAx" not in declarations[n]["axioms"] for n in direct):
        raise ValueError(f"direct sorry missing from transitive audit for {path}")
    axioms = set().union(*(declarations[n]["axioms"] for n in path))
    status = "standard_axioms_only"
    if "sorryAx" in axioms:
        status = "uses_sorry"
    elif axioms - STANDARD:
        status = "uses_other_axiom"
    return {"status": status, "axioms": sorted(axioms), "direct_sorry": direct}


def load_records(directory, project, tip):
    stats_path = directory / f"{key(project)}-build.json"
    if not stats_path.exists():
        return {}, {"status": "NOT_RUN"}
    stats = json.loads(stats_path.read_text())
    if stats["status"] != "OK":
        return {}, stats
    path = directory / f"{tip}-axioms.jsonl"
    if stats["parent"] != tip or digest(path) != stats["sha256"]:
        raise ValueError(f"axiom dump provenance mismatch for {project}")
    with path.open() as handle:
        rows = list(map(json.loads, handle))
    found = {row["name"]: row for row in rows}
    if len(found) != len(rows) or len(rows) != stats["declarations"]:
        raise ValueError(f"duplicate or missing axiom rows for {project}")
    return found, stats


def verify_fixture(paths):
    for path in paths:
        with path.open() as handle:
            rows = {r["name"]: r for r in map(json.loads, handle)}
        expected = {"WitnessFixture.clean": (False, []), "WitnessFixture.admitted": (True, ["sorryAx"]),
                    "WitnessFixture.downstream": (False, ["sorryAx"])}
        if ({n: (r["value_has_sorry"], r["axioms"]) for n, r in rows.items()} != expected
                or any(r["type_has_sorry"] for r in rows.values())):
            raise ValueError(f"axiom fixture mismatch in {path}")
    return {path.name: digest(path) for path in paths}


def build_fixtures(data):
    out = data / "elab/axioms"
    out.mkdir(parents=True, exist_ok=True)
    names = [f"WitnessFixture.{name}" for name in ("clean", "admitted", "downstream")]
    for version in FIXTURE_VERSIONS:
        lean = ["lean", f"+leanprover/lean4:{version}"]
        with TemporaryDirectory() as directory:
            work = Path(directory)
            (work / "WitnessFixture.lean").write_text(FIXTURE_SOURCE)
            (work / "Dump.lean").write_text(dump_source(["WitnessFixture"], names))
            subprocess.run([*lean, "-o", "WitnessFixture.olean", "WitnessFixture.lean"], cwd=work, check=True)
            subprocess.run([*lean, "Dump.lean"], cwd=work, env={**os.environ, "LEAN_PATH": directory}, check=True)
            source = work / "witness_axioms.jsonl"
            verify_fixture([source])
            shutil.copyfile(source, out / f"fixture-{version}.jsonl")


def audit(data, wanted, fixtures):
    directory = data / "elab/axioms"
    result = {"verdict": "INCONCLUSIVE", "protocol_sha256": PROTOCOL, "witness_paths_sha256": PATHS,
              "source_revision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
              "dumper_sha256": digest(ROOT / "lean/DumpWitnessAxioms.lean"), "projects": {}, "paths": []}
    try:
        result["fixture_digests"] = verify_fixture(fixtures)
    except (OSError, ValueError, KeyError) as exc:
        result["fixture_digests"] = {}
        result["fixture_error"] = str(exc)
    cycle = None
    for project, (_, tip, _) in PROJECTS.items():
        try:
            decls, stats = load_records(directory, project, tip)
            annotated = [{**{k: row[k] for k in ("project", "used", "user", "lean_path", "class", "new_ordered_pairs")},
                          **classify(row, decls)} for row in wanted[project]]
        except (ValueError, OSError, KeyError) as exc:
            decls, stats = {}, {"status": "INVALID", "error": str(exc)}
            annotated = [{**{k: row[k] for k in ("project", "used", "user", "lean_path", "class", "new_ordered_pairs")},
                          "status": "unresolved"} for row in wanted[project]]
        result["paths"].extend(annotated)
        counts = {group: dict(Counter(r["status"] for r in annotated if r["class"] == group))
                  for group in sorted({r["class"] for r in annotated})}
        result["projects"][project] = {"tip": tip, "build": stats, "classes": counts, "declarations": decls}
        cycle = next((r for r in annotated if r["class"] == "cycle_forming"), cycle)
    clean = [r for r in result["paths"] if r["status"] == "standard_axioms_only" and r["class"] == "extends_reachability"]
    result.update(status_counts=dict(Counter(r["status"] for r in result["paths"])), known_cycle=cycle,
                  largest_clean_extension=max(clean, key=lambda r: r["new_ordered_pairs"], default=None))
    if (len(result["fixture_digests"]) == 2 and not result["status_counts"].get("unresolved")
            and cycle and cycle.get("status") == "uses_sorry"
            and cycle.get("direct_sorry", {}).get(KNOWN_ADMISSION, {}).get("value_has_sorry")):
        result["verdict"] = "VERIFIED"
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "mathgraph-data")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("build")
    sub.add_parser("fixtures")
    report = sub.add_parser("audit")
    report.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    wanted = select_paths()
    data = args.data.resolve()
    if args.command == "fixtures":
        build_fixtures(data)
        return
    if args.command == "build":
        build(data, wanted)
        return
    fixtures = [data / "elab/axioms" / f"fixture-{version}.jsonl" for version in FIXTURE_VERSIONS]
    result = audit(data, wanted, fixtures)
    args.out.write_text(json.dumps(result, indent=2) + "\n")
    print(result["verdict"], result["status_counts"], flush=True)
    return result["verdict"] != "VERIFIED"


if __name__ == "__main__":
    raise SystemExit(main())

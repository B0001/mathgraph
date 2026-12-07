#!/usr/bin/env python3
"""Clean kernel build and full declaration axiom audit for Wkg24Bound (mathgraph-5c3)."""

from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
MATHLIB_DIR = ROOT / "mathgraph-data" / "mathlib4-v4.36.0-rc2"
RESULT_PATH = HERE / "result.json"

STANDARD_AXIOMS = {"propext", "Classical.choice", "Quot.sound"}

KEY_THEOREMS = [
    "Wkg24Bound.theorem_1_tightened_and_coarse_local_bounds",
    "Wkg24Bound.theorem_2_exact_plus_one_characterization",
    "Wkg24Bound.theorem_3_universal_order_bound",
    "Wkg24Bound.theorem_3_sharp_attainment_family",
    "Wkg24Bound.Digraph.beta1_eq_glmy",
    "Wkg24Bound.Digraph.finrank_Z1_insertEdge",
    "Wkg24Bound.Digraph.B_insertEdge_eq_sup_span_genSet",
    "Wkg24Bound.Digraph.delta_beta1_tightened_local_bound",
    "Wkg24Bound.Digraph.delta_beta1_coarse_degree_bound",
    "Wkg24Bound.Digraph.delta_beta1_eq_one_iff_mStar_eq_zero",
    "Wkg24Bound.Digraph.delta_beta1_universal_order_bound",
    "Wkg24Bound.Attainment.attainmentDAG_beta1",
    "Wkg24Bound.Attainment.attainmentDAG_insertEdge_beta1",
    "Wkg24Bound.Attainment.attainmentDAG_delta_beta1",
    "Wkg24Bound.Attainment.attainmentDAG_mStar",
    "Wkg24Bound.Attainment.attainmentDAG_attains_order_bound",
    "Wkg24Bound.Attainment.path3DAG_delta_beta1",
    "Wkg24Bound.Digraph.reach_insertEdge_iff",
    "Wkg24Bound.Digraph.IsDAG.insert_shortcut",
]

DUMPER_LEAN = """import Wkg24Bound
import Lean

open Lean Elab Command

set_option maxHeartbeats 0

def auditAllWkg24BoundDecls : CommandElabM Unit := do
  let env ← getEnv
  let out ← IO.FS.Handle.mk "axiom_audit_rows.jsonl" IO.FS.Mode.write
  let mut count : Nat := 0
  for (name, info) in env.constants.toList do
    let some modIdx := env.getModuleIdxFor? name | continue
    let modName := env.header.moduleNames[modIdx.toNat]!.toString
    unless modName == "Wkg24Bound" || modName.startsWith "Wkg24Bound." do
      continue
    if name.isInternalDetail then
      continue
    let axioms ← Lean.collectAxioms name
    let kind := match info with
      | .thmInfo _ => "theorem"
      | .defnInfo _ => "def"
      | .axiomInfo _ => "axiom"
      | .opaqueInfo _ => "opaque"
      | .quotInfo _ => "quot"
      | .inductInfo _ => "inductive"
      | .ctorInfo _ => "ctor"
      | .recInfo _ => "recursor"
    let row := Json.mkObj [
      ("name", Json.str name.toString),
      ("module", Json.str modName),
      ("kind", Json.str kind),
      ("type_has_sorry", Json.bool info.type.hasSorry),
      ("value_has_sorry", Json.bool ((info.value? (allowOpaque := true)).any Expr.hasSorry)),
      ("axioms", Json.arr (axioms.qsort (·.toString < ·.toString) |>.map (Json.str ∘ Name.toString)))
    ]
    out.putStrLn row.compress
    count := count + 1
  out.flush
  logInfo m!"audited {count} declarations"

run_cmd auditAllWkg24BoundDecls
"""


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def find_bin(name: str) -> str:
    found = shutil.which(name)
    if found:
        return found
    fallback = Path.home() / ".elan" / "bin" / name
    if fallback.is_file():
        return str(fallback)
    raise FileNotFoundError(f"Could not find {name} on PATH or ~/.elan/bin")


def parse_max_rss_bytes(stderr_text: str) -> int | None:
    m = re.search(r"(\d+)\s+maximum resident set size", stderr_text)
    if not m:
        return None
    val = int(m.group(1))
    return val if platform.system() == "Darwin" else val * 1024


def strip_lean_comments_and_strings(src: str) -> str:
    # Remove block comments /- ... -/ (including nested), line comments -- ..., and string literals.
    out: List[str] = []
    i, n, depth = 0, len(src), 0
    in_str = False
    while i < n:
        if in_str:
            if src[i] == "\\" and i + 1 < n:
                i += 2
                continue
            if src[i] == '"':
                in_str = False
            i += 1
            continue
        if depth > 0:
            if src[i : i + 2] == "/-":
                depth += 1
                i += 2
            elif src[i : i + 2] == "-/":
                depth -= 1
                i += 2
            else:
                i += 1
            continue
        if src[i : i + 2] == "/-":
            depth += 1
            i += 2
        elif src[i : i + 2] == "--":
            while i < n and src[i] != "\n":
                i += 1
        elif src[i] == '"':
            in_str = True
            i += 1
        else:
            out.append(src[i])
            i += 1
    return "".join(out)


def main() -> None:
    lake = find_bin("lake")
    lean = find_bin("lean")
    env = {**os.environ, "PATH": f"{Path(lake).parent}:{os.environ.get('PATH', '')}"}

    lean_ver = subprocess.check_output([lean, "--version"], cwd=HERE, env=env, text=True).strip()
    lake_ver = subprocess.check_output([lake, "--version"], cwd=HERE, env=env, text=True).strip()
    source_rev = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    mathlib_rev = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=MATHLIB_DIR, text=True
    ).strip()

    # 1. Clean Wkg24Bound's own .lake directory (preserving the shared read-only Mathlib cache)
    #    and rebuild from scratch, measuring wall time and peak RSS.
    shutil.rmtree(HERE / ".lake", ignore_errors=True)
    t0 = time.monotonic()
    time_bin = Path("/usr/bin/time")
    peak_rss: int | None = None
    if time_bin.is_file() and platform.system() == "Darwin":
        proc = subprocess.run(
            [str(time_bin), "-l", lake, "build"],
            cwd=HERE,
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )
        peak_rss = parse_max_rss_bytes(proc.stderr)
    else:
        subprocess.run([lake, "build"], cwd=HERE, env=env, check=True)
    clean_build_seconds = round(time.monotonic() - t0, 3)

    # 2. Source-level sorry check across all .lean files.
    lean_files = sorted(
        [HERE / "Wkg24Bound.lean", *sorted((HERE / "Wkg24Bound").glob("*.lean"))]
    )
    file_digests: Dict[str, str] = {}
    source_sorry_occurrences: Dict[str, int] = {}
    for lf in lean_files:
        rel = lf.relative_to(HERE).as_posix()
        file_digests[rel] = sha256_file(lf)
        code_only = strip_lean_comments_and_strings(lf.read_text(encoding="utf-8"))
        hits = re.findall(r"\bsorry\b|\badmit\b", code_only)
        source_sorry_occurrences[rel] = len(hits)

    for cfg in ("lean-toolchain", "lakefile.toml", "lake-manifest.json"):
        file_digests[cfg] = sha256_file(HERE / cfg)

    # 3. Kernel-level Lean.collectAxioms + #print axioms check in a temp file via `lean`.
    toolchain = (HERE / "lean-toolchain").read_text(encoding="utf-8").strip()
    lean_path = subprocess.check_output(
        [lake, "env", "printenv", "LEAN_PATH"], cwd=HERE, env=env, text=True
    ).strip()
    print_cmds = "\n".join(f"#print axioms {thm}" for thm in KEY_THEOREMS)
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        dump_script = tmp / "AuditScript.lean"
        dump_script.write_text(DUMPER_LEAN + "\n" + print_cmds + "\n", encoding="utf-8")
        audit_proc = subprocess.run(
            [lean, f"+{toolchain}", str(dump_script)],
            cwd=tmp,
            env={**env, "LEAN_PATH": lean_path},
            capture_output=True,
            text=True,
            check=True,
        )
        rows = [
            json.loads(line)
            for line in (tmp / "axiom_audit_rows.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]

    rows.sort(key=lambda r: (r["module"], r["name"]))
    by_name = {r["name"]: r for r in rows}

    print_axioms_lines = [
        line.strip()
        for line in (audit_proc.stdout + "\n" + audit_proc.stderr).splitlines()
        if "depends on axioms:" in line or "does not depend on any axioms" in line
    ]

    missing_key = [k for k in KEY_THEOREMS if k not in by_name]
    sorry_decls = [r["name"] for r in rows if r["type_has_sorry"] or r["value_has_sorry"] or "sorryAx" in r["axioms"]]
    nonstandard_decls = [
        {"name": r["name"], "axioms": r["axioms"]}
        for r in rows
        if set(r["axioms"]) - STANDARD_AXIOMS
    ]
    total_source_sorrys = sum(source_sorry_occurrences.values())

    verdict = (
        "PASS"
        if (
            not missing_key
            and not sorry_decls
            and not nonstandard_decls
            and total_source_sorrys == 0
        )
        else "FAIL"
    )

    key_theorem_records: Dict[str, Any] = {
        k: {
            "module": by_name[k]["module"],
            "kind": by_name[k]["kind"],
            "type_has_sorry": by_name[k]["type_has_sorry"],
            "value_has_sorry": by_name[k]["value_has_sorry"],
            "axioms": by_name[k]["axioms"],
        }
        for k in KEY_THEOREMS
        if k in by_name
    }

    all_observed_axioms = sorted({ax for r in rows for ax in r["axioms"]})

    result: Dict[str, Any] = {
        "bead": "mathgraph-5c3",
        "parent_bead": "mathgraph-oll",
        "verdict": verdict,
        "verdict_type": "kernel_checked_formal_proof",
        "source_revision": source_rev,
        "toolchain": (HERE / "lean-toolchain").read_text(encoding="utf-8").strip(),
        "lean_version": lean_ver,
        "lake_version": lake_ver,
        "mathlib_local_mirror": "mathgraph-data/mathlib4-v4.36.0-rc2",
        "mathlib_revision": mathlib_rev,
        "network_used": False,
        "reproduction_command": "cd experiments/cloud50/wkg-24-bound/lean && lake build",
        "clean_build_wall_seconds": clean_build_seconds,
        "clean_build_peak_rss_bytes": peak_rss,
        "file_sha256": file_digests,
        "source_sorry_occurrences": source_sorry_occurrences,
        "audit_summary": {
            "audited_declarations": len(rows),
            "key_theorems_verified": len(key_theorem_records),
            "missing_key_theorems": missing_key,
            "declarations_with_sorry": sorry_decls,
            "declarations_with_nonstandard_axioms": nonstandard_decls,
            "allowed_standard_axioms": sorted(STANDARD_AXIOMS),
            "observed_axioms_union": all_observed_axioms,
        },
        "print_axioms_output": print_axioms_lines,
        "key_theorems": key_theorem_records,
        "all_declarations": rows,
    }

    RESULT_PATH.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "verdict": verdict,
                "clean_build_wall_seconds": clean_build_seconds,
                "clean_build_peak_rss_bytes": peak_rss,
                "audited_declarations": len(rows),
                "key_theorems_verified": len(key_theorem_records),
                "observed_axioms_union": all_observed_axioms,
            },
            indent=2,
        )
    )
    if verdict != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()

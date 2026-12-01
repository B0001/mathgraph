"""Preregistered juw.8: tip-elaborated project types vs line-scanned heads for authored-edge ranking."""
import argparse
import hashlib
import json
import random
from pathlib import Path
import shutil
import subprocess
import sys
import time

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
PREREG = ROOT / "sandbox-handoffs/mathgraph-juw.8-prereg.md"
PROTOCOL = "15e64d8b5e30a1346a1be73eb9a04b8cbf04489bdf45c646bb18da1701942657"
PROJECT_BUDGET, TOTAL_BUDGET = 3 * 3600, 10 * 3600
PROJECTS = {  # rows' project name -> (clone under mathgraph-data, tip, module roots)
    "pfr": ("r2/clones/pfr", "1ef23c3c5a83db690fe3b3b5c2e8299fae17b81a", ["PFR", "PFRPalomar"]),
    "FLT": ("r2/clones/FLT", "019805815d7da565ed1e9f427b6fbd0cbc9d00d3", ["FLT"]),
    "RemyDegenne/brownian-motion": ("r3/fresh-clones/RemyDegenne__brownian-motion",
                                    "8fd8dc52830cdd07cf9cc8eadd533e284425fa6f", ["BrownianMotion"]),
    "leanprover-community/sphere-eversion": ("r3/fresh-clones/leanprover-community__sphere-eversion",
                                             "33ab3d626854a0f0f04ed5772e3102d652e96475", ["SphereEversion"]),
}
# Lean modules to import where a lib's name is not itself a module (lakefile `roots`).
# Deviation from the prereg's "import <root>", recorded in the note; the module filter is unchanged.
IMPORTS = {"pfr": ["PFR", "PFRPalomar.Challenge", "PFRPalomar.Solution"]}
OPTIONS_OLD = "(o.set `format.width (10000 : Nat)).set `pp.unicode.fun true) do"
OPTIONS_NEW = ("(((o.set `format.width (10000 : Nat)).set `pp.unicode.fun true).set `pp.notation false)"
               ".set `pp.fullNames true) do")


def key(project):
    return project.replace("/", "__")


def dumper(imports):
    """The committed dumper with only the import line and print options changed (prereg)."""
    src = (ROOT / "lean/DumpDecls.lean").read_text()
    assert src.count("import Mathlib\n") == 1 and src.count(OPTIONS_OLD) == 1, "dumper drifted from prereg"
    balance = lambda t: t.count("(") - t.count(")")
    assert balance(OPTIONS_NEW) == balance(OPTIONS_OLD), "options rewrite unbalances parentheses"
    return src.replace("import Mathlib\n", "".join(f"import {r}\n" for r in imports)).replace(OPTIONS_OLD, OPTIONS_NEW)


def du(path):
    out = subprocess.run(["du", "-sk", str(path)], capture_output=True, text=True).stdout.split()
    return int(out[0]) * 1024 if out else 0


def run(cmd, cwd, deadline, log):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError("project budget exhausted")
    log.write(f"$ {' '.join(cmd)}\n")
    log.flush()
    subprocess.run(cmd, cwd=cwd, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=remaining)


def build_one(project, data, total_deadline):
    clone, tip, roots = PROJECTS[project]
    out_dir, work = data / "elab", data / "elab-build" / key(project)
    out_dir.mkdir(parents=True, exist_ok=True)
    stats_path = out_dir / f"{key(project)}-build.json"
    if stats_path.exists() and json.loads(stats_path.read_text()).get("status") == "OK":
        print(project, "already built", flush=True)
        return
    start = time.monotonic()
    deadline = min(start + PROJECT_BUDGET, total_deadline)
    stats = {"project": project, "tip": tip, "roots": roots, "status": "FAILED"}
    log_path = out_dir / f"{key(project)}-build.log"
    peak = 0
    with open(log_path, "w") as log:
        try:
            if not work.exists():
                run(["git", "clone", "--quiet", "--shared", str(data / clone), str(work)], data, deadline, log)
            run(["git", "checkout", "--quiet", "--detach", tip], work, deadline, log)
            stats["toolchain"] = (work / "lean-toolchain").read_text().strip()
            run(["lake", "exe", "cache", "get"], work, deadline, log)
            run(["lake", "build", *roots], work, deadline, log)
            peak = du(work)
            (work / "DumpDecls_juw8.lean").write_text(dumper(IMPORTS.get(project, roots)))
            run(["lake", "env", "lean", "DumpDecls_juw8.lean"], work, deadline, log)
            peak = max(peak, du(work))
            kept = 0
            dest = out_dir / f"{key(project)}-decls.jsonl"
            with open(work / "decls_elab.jsonl") as src, open(dest, "w") as fh:
                for line in src:
                    row = json.loads(line)
                    if row["module"].split(".")[0] in roots:
                        fh.write(line if line.endswith("\n") else line + "\n")
                        kept += 1
            if not kept:
                raise ValueError("dump has no project declarations")
            stats.update(status="OK", declarations=kept,
                         sha256=hashlib.sha256(dest.read_bytes()).hexdigest())
            shutil.rmtree(work / ".lake")  # ponytail: prereg bounds disk by deleting each build once dumped
        except (OSError, ValueError, AssertionError, subprocess.CalledProcessError,
                subprocess.TimeoutExpired, TimeoutError) as exc:
            stats["error"] = f"{type(exc).__name__}: {exc}"
            log.write(f"\n{stats['error']}\n")
    stats.update(wall_seconds=round(time.monotonic() - start), peak_disk_bytes=peak,
                 over_disk_budget=peak > 20 * 2**30)
    if stats["status"] != "OK":
        stats["log_tail"] = log_path.read_text()[-3000:]
    stats_path.write_text(json.dumps(stats, indent=2) + "\n")
    print(project, stats["status"], stats.get("declarations"), stats["wall_seconds"], flush=True)


# ---------- scoring ----------

ROWS_SHA = "2bc1c4555a1b5fb3d472e4890775a0f401c7ce375325e79c5b9a3fd146095bcc"
MARGIN, SEED = 0.03, 20261130
LE = ["sig_jaccard_elab", "sig_xref_elab", "same_module_elab"]


def elab_signature(scan_sig, decls_p, decls_tip, dump):
    """Elaborated signature (names, text, modules) and per-name elaborated flags, under the head-identity rule."""
    names, _, _ = scan_sig
    flags = [n in dump and n in decls_tip and decls_p[n][3] == decls_tip[n][3] for n in names]
    heads = [f"{dump[n]['kind']} {n} : {dump[n]['type']}" if ok else decls_p[n][3] for n, ok in zip(names, flags)]
    modules = {dump[n]["module"] if ok else decls_p[n][0] for n, ok in zip(names, flags)}
    return (names, " ".join(heads), modules), flags


def head_constant(type_str):
    """First identifier of the conclusion: the text after the last top-level binder comma."""
    from .temporal_score import IDENT, KEYWORDS
    depth, cut = 0, 0
    for i, ch in enumerate(type_str):
        depth += ch in "([{⦃" and 1 or ch in ")]}⦄" and -1 or 0
        if ch == "," and depth == 0:
            cut = i + 1
    tokens = [t for t in IDENT.findall(type_str[cut:]) if t not in KEYWORDS]
    return tokens[0] if tokens else ""


def elab_rows(data, rows, ok_projects):
    from .temporal_cohort import histories
    from .temporal_score import lean_features, lean_index, signature, snapshot
    from ..replay import Repo
    from tempfile import TemporaryDirectory
    paths = {name: (path, tip) for name, path, tip in histories(data)}
    out, coverage, sanity = [], {}, {}
    for project in ok_projects:
        dump = {}
        with open(data / "elab" / f"{key(project)}-decls.jsonl") as fh:
            for line in fh:
                d = json.loads(line)
                dump[d["name"]] = d
        path, tip = paths[project]
        repo = Repo(str(path))
        decls_tip = dict(repo.decls(tip))
        mine = [r for r in rows if r["project"] == project]
        covered, positives_endpoints, names_total, names_elab = 0, 0, 0, 0
        with TemporaryDirectory() as tmp:
            for parent in sorted({r["parent"] for r in mine}):
                blobs = repo.blobs(parent, ".tex", ("blueprint/src",))
                texts = repo.read(sorted({sha for sha, _ in blobs}))
                _, blocks = snapshot([(src, texts[sha]) for sha, src in blobs], Path(tmp) / parent)
                decls_p = repo.decls(parent)
                resolve = lean_index(decls_p)
                for r in (r for r in mine if r["parent"] == parent):
                    scan = [signature(blocks[x], decls_p, resolve) for x in r["pair"]]
                    frozen = {k: r[k] for k in ("sig_jaccard", "sig_xref", "same_module")}
                    if lean_features(*scan) != frozen:
                        raise ValueError(f"frozen L mismatch {project} {parent} {r['pair']}")
                    elab = [elab_signature(s, decls_p, decls_tip, dump) for s in scan]
                    f = lean_features(elab[0][0], elab[1][0])
                    r2 = {**r, **{k + "_elab": v for k, v in f.items()},
                          "covered": [any(flags) for _, flags in elab]}
                    for _, flags in elab:
                        names_total += len(flags)
                        names_elab += sum(flags)
                    if r["label"]:
                        positives_endpoints += 2
                        covered += sum(r2["covered"])
                    out.append(r2)
        coverage[project] = {"positive_endpoints": positives_endpoints, "covered": covered,
                             "names": names_total, "fallback_rate": 1 - names_elab / names_total if names_total else None}
        rng = random.Random(SEED)
        pool = sorted(n for n in dump if n in decls_tip)
        sample = []
        for n in rng.sample(pool, min(20, len(pool))):
            hc = head_constant(dump[n]["type"])
            sample.append({"name": n, "scanned_head": decls_tip[n][3], "elab_type": dump[n]["type"],
                           "head_constant": hc, "in_scanned_head": bool(hc) and hc.rsplit(".", 1)[-1] in decls_tip[n][3]})
        sanity[project] = {"pool": len(pool), "sample": sample}
    return out, coverage, sanity


def score(data, out_path):
    from .temporal_audit import expected_ap
    from .temporal_score import L, S, T, cluster_ci, delta, evaluate, mean_ap, permutation_null
    rows_path = ROOT / "results/juw6-rows.jsonl"
    if hashlib.sha256(rows_path.read_bytes()).hexdigest() != ROWS_SHA:
        raise SystemExit("frozen juw.6 rows digest mismatch")
    mentions_path = ROOT / "results/juw7-mentions.jsonl"
    mention = {(m["cohort"], m["commit"], tuple(m["pair"])): m["mention"] for m in map(json.loads, mentions_path.open())}
    rows = [r for r in map(json.loads, rows_path.open())
            if r["cohort"] == "primary" and mention[(r["cohort"], r["commit"], tuple(r["pair"]))] is False]
    builds = {p: json.loads((data / "elab" / f"{key(p)}-build.json").read_text()) for p in PROJECTS}
    ok = [p for p in PROJECTS if builds[p]["status"] == "OK"]
    result = {"protocol_sha256": PROTOCOL, "rows_sha256": ROWS_SHA,
              "mentions_sha256": hashlib.sha256(mentions_path.read_bytes()).hexdigest(),
              "builds": {p: {k: v for k, v in b.items() if k != "log_tail"} for p, b in builds.items()},
              "total_build_seconds": sum(b.get("wall_seconds", 0) for b in builds.values())}
    errors = {}
    try:
        rows, coverage, sanity = elab_rows(data, [r for r in rows if r["project"] in ok], ok)
    except (OSError, ValueError, KeyError) as exc:
        rows, coverage, sanity, errors["rows"] = [], {}, {}, f"{type(exc).__name__}: {exc}"
    result.update(coverage=coverage, sanity=sanity, errors=errors)
    pos_endpoints = sum(c["positive_endpoints"] for c in coverage.values())
    cov = sum(c["covered"] for c in coverage.values()) / pos_endpoints if pos_endpoints else 0.0
    positives = sum(r["label"] for r in rows)
    result.update(covered_fraction=cov, positives=positives, projects_ok=ok)
    if errors or len(ok) < 3 or cov < 0.5 or positives < 60 or result["total_build_seconds"] > TOTAL_BUDGET:
        result["verdict"] = "INCONCLUSIVE"
    else:
        sets = {"M0": S, "M1": S + T + L, "M1_elab": S + T + LE, "ML": S + L, "ML_elab": S + LE,
                **{f"M1_elab-{x}": [f for f in S + T + LE if f != x] for x in LE}}

        def compare(aps, a, b):
            per = delta(aps, a, b, ok)
            d = float(np.mean(list(per.values())))
            ci = cluster_ci(per.values())
            return {"delta": d, "ci": ci, "per_project": per,
                    "verdict": "SURVIVE" if d >= MARGIN and ci[0] > 0 else "KILL"}
        aps = evaluate(rows, ok, list(sets), metric=expected_ap, sets=sets)
        result["primary"] = compare(aps, "M1_elab", "M1")
        result["verdict"] = result["primary"]["verdict"]
        result["per_project_ap_star"] = {m: {p: mean_ap(aps[m][p]) for p in ok} for m in sets}
        result["reported"] = {"ML_elab-M0": compare(aps, "ML_elab", "M0")["delta"],
                              "ML-M0": compare(aps, "ML", "M0")["delta"],
                              **{f"{m}-M0": compare(aps, m, "M0")["delta"] for m in sets if m.startswith("M1_elab-")}}
        both = [r for r in rows if all(r["covered"])]
        both_aps = evaluate(both, ok, ["M1", "M1_elab"], metric=expected_ap, sets=sets)
        result["covered_rows"] = {"rows": len(both), "positives": sum(r["label"] for r in both),
                                  **compare(both_aps, "M1_elab", "M1")}
        null = permutation_null(rows, ok, metric=expected_ap, sets=sets, pair=("M1_elab", "M1"))
        result["permutation_null"] = {"n": len(null),
                                      "percentiles_2.5_50_97.5": np.percentile(null, [2.5, 50, 97.5]).tolist(),
                                      "p_ge_observed": sum(v >= result["primary"]["delta"] for v in null) / len(null)}
    out_path.write_text(json.dumps(result, indent=2) + "\n")
    print(result["verdict"], json.dumps({"ok": ok, "covered_fraction": cov, "positives": positives,
                                         "errors": errors}), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--data", type=Path, default=ROOT / "mathgraph-data")
    b.add_argument("projects", nargs="*", default=list(PROJECTS))
    s = sub.add_parser("score")
    s.add_argument("--data", type=Path, default=ROOT / "mathgraph-data")
    s.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if hashlib.sha256(PREREG.read_bytes()).hexdigest() != PROTOCOL:
        parser.error("registered protocol digest mismatch")
    if args.cmd == "build":
        total = time.monotonic() + TOTAL_BUDGET
        for project in args.projects:
            build_one(project, args.data.resolve(), total)
    else:
        score(args.data.resolve(), args.out)


if __name__ == "__main__":
    sys.exit(main())

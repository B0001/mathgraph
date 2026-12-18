"""Preregistered elaborated-type tests: juw.8 (tip builds: build/score) and juw.12 (per-parent builds:
build-parents/score-parents)."""
import argparse
import os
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


# ---------- juw.12: per-parent builds ----------

PARENT_PREREG = ROOT / "sandbox-handoffs/mathgraph-juw.12-prereg.md"
PARENT_PROTOCOL = "04d7dd7abc0a5f8bdd4779d0f23c268093a6c85a604072016b0786c914b0c3e7"
PARENT_BUDGET, PARENTS_TOTAL = 20 * 60, 12 * 3600
CACHE_CAP = int(os.environ.get("JUW12_CACHE_CAP_GB", 20)) * 2**30  # Docker VM volume: 10 GB (note deviation)
MIN_FREE = 40 * 2**30
ORDER = ["pfr", "FLT", "RemyDegenne/brownian-motion", "leanprover-community/sphere-eversion"]
JUW28_PREREG = ROOT / "sandbox-handoffs/mathgraph-juw.28-prereg.md"
JUW28_PROTOCOL = "5b130961527e013af3575c737ae0f3d9c0f4825b1f9c9c732f0d11a5cf305d1b"
MATHLIB_URLS = ("https://github.com/leanprover-community/mathlib4.git", "https://github.com/leanprover-community/mathlib4")


def mirror_env(env):
    """juw.28: resolve upstream Mathlib clones to a local bare mirror (JUW28_MIRROR) via git url.insteadOf."""
    mirror = env.get("JUW28_MIRROR")
    if not mirror:
        return env
    out = {**env, "GIT_CONFIG_COUNT": str(len(MATHLIB_URLS))}
    for k, url in enumerate(MATHLIB_URLS):
        out[f"GIT_CONFIG_KEY_{k}"], out[f"GIT_CONFIG_VALUE_{k}"] = f"url.{mirror}.insteadOf", url
    return out


def network_failed(stats):
    return stats.get("status") == "FAILED" and "'cache', 'get'" in stats.get("error", "")


def frozen_rows():
    rows_path = ROOT / "results/juw6-rows.jsonl"
    if hashlib.sha256(rows_path.read_bytes()).hexdigest() != ROWS_SHA:
        raise SystemExit("frozen juw.6 rows digest mismatch")
    mention = {(m["cohort"], m["commit"], tuple(m["pair"])): m["mention"]
               for m in map(json.loads, (ROOT / "results/juw7-mentions.jsonl").open())}
    return [r for r in map(json.loads, rows_path.open())
            if r["cohort"] == "primary" and mention[(r["cohort"], r["commit"], tuple(r["pair"]))] is False]


def history(data, project):
    from .temporal_cohort import histories
    return {name: path for name, path, _ in histories(data)}[project]


def toolchain(git_dir, commit):
    r = subprocess.run(["git", "-C", str(git_dir), "show", f"{commit}:lean-toolchain"], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None  # None: Lean 3, excluded by the prereg


def parent_plan(data, rows):
    """[(project, parent, toolchain or None)], round-robin over ORDER, oldest first within a project."""
    queues = []
    for project in ORDER:
        git_dir = history(data, project)
        parents = {r["parent"] for r in rows if r["project"] == project}
        when = {c: int(subprocess.check_output(["git", "-C", str(git_dir), "log", "-1", "--format=%ct", c]))
                for c in parents}
        queues.append([(project, c, toolchain(git_dir, c)) for c in sorted(parents, key=lambda c: (when[c], c))])
    plan = []
    while any(queues):
        for q in queues:
            if q:
                plan.append(q.pop(0))
    return plan


def built_modules(work, roots):
    """Project modules with an .olean after `lake build` (old lakes: build/lib, newer: .lake/build/lib[/lean])."""
    mods = set()
    for base in (work / ".lake/build/lib/lean", work / ".lake/build/lib", work / "build/lib"):
        for f in base.rglob("*.olean") if base.exists() else []:
            mod = ".".join(f.relative_to(base).with_suffix("").parts)
            if mod.split(".")[0] in roots:
                mods.add(mod)
    return sorted(mods)


def named_dumper(imports):
    """juw.12 shim: Lean <= v4.3 cannot compile `for` loops in an anonymous `run_cmd`, so the unchanged body
    becomes a named def that `run_cmd` invokes. Print options and output are untouched."""
    src = dumper(imports)
    head = "run_cmd liftTermElabM do\n"
    assert src.count(head) == 1, "dumper drifted from prereg"
    return src.replace(head, "def juw12Dump : CommandElabM Unit := liftTermElabM do\n") + "\nrun_cmd juw12Dump\n"


def build_parent(project, parent, tc, data, env, log_dir, out_dir, source=None, produced="decls_elab.jsonl",
                 suffix="-decls.jsonl"):
    """Build `parent` and dump project declarations; juw.24 passes its own dumper `source(modules)`."""
    clone, _, roots = PROJECTS[project]
    # Case-sensitive scratch (Mathlib has case-only file renames; APFS bind mounts lose them).
    work = Path(os.environ.get("JUW12_WORK", data / "elab-build")) / key(project) / parent
    stats = {"project": project, "parent": parent, "toolchain": tc, "status": "FAILED"}
    log_path = log_dir / f"{parent}-build.log"
    start, peak = time.monotonic(), 0
    deadline = start + PARENT_BUDGET
    with open(log_path, "w") as log:
        try:
            if work.exists():
                shutil.rmtree(work)
            run(["git", "clone", "--quiet", "--shared", "--no-checkout", str(history(data, project)), str(work)],
                data, deadline, log)
            run(["git", "checkout", "--quiet", "--detach", parent], work, deadline, log)
            sources = sorted(".".join(f.relative_to(work).with_suffix("").parts)
                             for r in roots for f in [*(work / r).rglob("*.lean"), work / f"{r}.lean"] if f.exists())
            stats["source_modules"] = len(sources)
            subprocess.run(["lake", "exe", "cache", "get"], cwd=work, stdout=log, stderr=subprocess.STDOUT,
                           env=env, check=True, timeout=max(1, deadline - time.monotonic()))
            subprocess.run(["lake", "build"], cwd=work, stdout=log, stderr=subprocess.STDOUT,
                           env=env, check=True, timeout=max(1, deadline - time.monotonic()))
            mods = built_modules(work, roots)
            stats["built_modules"] = len(mods)
            if not mods:
                raise ValueError("no project modules built")
            peak = du(work)
            (work / "DumpDecls_juw12.lean").write_text((source or named_dumper)(mods))
            subprocess.run(["lake", "env", "lean", "DumpDecls_juw12.lean"], cwd=work, stdout=log,
                           stderr=subprocess.STDOUT, env=env, check=True, timeout=max(1, deadline - time.monotonic()))
            peak = max(peak, du(work))
            dest = out_dir / f"{parent}{suffix}"
            kept = 0
            with open(work / produced) as src, open(dest, "w") as fh:
                for line in src:
                    if json.loads(line)["module"].split(".")[0] in roots:
                        fh.write(line if line.endswith("\n") else line + "\n")
                        kept += 1
            if not kept:
                raise ValueError("dump has no project declarations")
            stats.update(status="OK", declarations=kept, sha256=hashlib.sha256(dest.read_bytes()).hexdigest())
        except (OSError, ValueError, AssertionError, subprocess.CalledProcessError,
                subprocess.TimeoutExpired, TimeoutError) as exc:
            stats["error"] = f"{type(exc).__name__}: {exc}"
            log.write(f"\n{stats['error']}\n")
    shutil.rmtree(work, ignore_errors=True)  # ponytail: drop the whole small checkout, not just .lake
    stats.update(wall_seconds=round(time.monotonic() - start), peak_disk_bytes=peak)
    if stats["status"] != "OK":
        stats["log_tail"] = log_path.read_text(errors="replace")[-3000:]
    return stats


def build_parents(data, retry_failed=False, network_only=False):
    rows = frozen_rows()
    plan = parent_plan(data, rows)
    cache = Path(os.environ.get("JUW12_WORK", data / "elab-build")) / "cache"
    env = mirror_env({**os.environ, "XDG_CACHE_HOME": str(cache), "MATHLIB_CACHE_DIR": str(cache / "mathlib")})
    state_path = data / "elab/juw12-toolchains-before.json"
    state_path.parent.mkdir(parents=True, exist_ok=True)
    if not state_path.exists():
        state_path.write_text(json.dumps(subprocess.check_output(["elan", "toolchain", "list"], text=True).split()))
    before = set(json.loads(state_path.read_text()))
    stats_of = lambda project, parent: data / "elab" / key(project) / f"{parent}-build.json"
    for i, (project, parent, tc) in enumerate(plan):
        out_dir = stats_of(project, parent).parent
        out_dir.mkdir(parents=True, exist_ok=True)
        if tc is None:
            continue
        old = json.loads(stats_of(project, parent).read_text()) if stats_of(project, parent).exists() else None
        if old and (old["status"] == "OK" or not retry_failed or (network_only and not network_failed(old))):
            continue
        spent = sum(json.loads(f.read_text())["wall_seconds"] for f in (data / "elab").glob("*/*-build.json"))
        if spent >= PARENTS_TOTAL or shutil.disk_usage(data).free < MIN_FREE:
            print("STOP: budget or disk floor reached", spent, flush=True)
            (data / "elab/juw12-stopped.json").write_text(json.dumps(
                {"spent_seconds": spent, "free_bytes": shutil.disk_usage(data).free}) + "\n")
            return
        stats = build_parent(project, parent, tc, data, env, out_dir, out_dir)
        stats_of(project, parent).write_text(json.dumps(stats, indent=2) + "\n")
        print(i, project, parent[:12], tc, stats["status"], stats.get("declarations"), stats["wall_seconds"],
              flush=True)
        if cache.exists() and du(cache) > CACHE_CAP:
            shutil.rmtree(cache)
        later = {t for _, _, t in plan[i + 1:]}
        if tc not in before and tc not in later:
            subprocess.run(["elan", "toolchain", "uninstall", tc], capture_output=True)
    shutil.rmtree(cache, ignore_errors=True)


def map_name(n, dump, by_last):
    """juw.12 rule: full name in the p-dump, else a unique last-component match; else (None, cause)."""
    if n in dump:
        return n, None
    hits = by_last.get(n.rsplit(".", 1)[-1], [])
    if len(hits) == 1:
        return hits[0], None
    return None, "ambiguous" if hits else "absent"


def parent_signature(scan_sig, decls_p, dump, by_last):
    names, _, _ = scan_sig
    mapped = [map_name(n, dump, by_last) for n in names]
    heads = [f"{dump[m]['kind']} {m} : {dump[m]['type']}" if m else decls_p[n][3] for n, (m, _) in zip(names, mapped)]
    modules = {dump[m]["module"] if m else decls_p[n][0] for n, (m, _) in zip(names, mapped)}
    return (names, " ".join(heads), modules), [cause for _, cause in mapped]


def score_parents(data, out_path):
    from tempfile import TemporaryDirectory
    from collections import Counter
    from ..replay import Repo
    from .temporal_audit import expected_ap
    from .temporal_score import L, S, T, cluster_ci, delta, evaluate, lean_features, lean_index, mean_ap, \
        permutation_null, signature, snapshot
    rows = frozen_rows()
    plan = parent_plan(data, rows)
    lean3 = {(p, c) for p, c, tc in plan if tc is None}
    builds = {}
    for p, c, tc in plan:
        f = data / "elab" / key(p) / f"{c}-build.json"
        if tc is not None:
            builds[p, c] = json.loads(f.read_text()) if f.exists() else {"status": "NOT_RUN"}
    ok = {k for k, b in builds.items() if b["status"] == "OK"}
    spent = sum(b.get("wall_seconds", 0) for b in builds.values())
    result = {"protocol_sha256": PARENT_PROTOCOL, "rows_sha256": ROWS_SHA,
              "lean3_excluded": {"parents": len(lean3), "rows": sum((r["project"], r["parent"]) in lean3 for r in rows),
                                 "positives": sum(r["label"] for r in rows if (r["project"], r["parent"]) in lean3)},
              "builds": {f"{p}@{c}": {k: v for k, v in b.items() if k != "log_tail"} for (p, c), b in builds.items()},
              "build_status": dict(Counter(b["status"] for b in builds.values())),
              "total_build_seconds": spent, "stopped": (data / "elab/juw12-stopped.json").exists()}
    lean4 = [r for r in rows if (r["project"], r["parent"]) not in lean3]
    out, coverage, causes, sanity, errors = [], {}, Counter(), {}, {}
    try:
        for project in ORDER:
            repo = Repo(str(history(data, project)))
            mine = [r for r in lean4 if r["project"] == project]
            cov = coverage[project] = {"positive_endpoints": 2 * sum(r["label"] for r in mine), "covered": 0,
                                       "names": 0, "fallback": 0}
            with TemporaryDirectory() as tmp:
                for parent in sorted({r["parent"] for r in mine}):
                    if (project, parent) not in ok:
                        continue
                    dump = {d["name"]: d for d in map(json.loads,
                            (data / "elab" / key(project) / f"{parent}-decls.jsonl").open())}
                    by_last = {}
                    for n in dump:
                        by_last.setdefault(n.rsplit(".", 1)[-1], []).append(n)
                    blobs = repo.blobs(parent, ".tex", ("blueprint/src",))
                    texts = repo.read(sorted({sha for sha, _ in blobs}))
                    _, blocks = snapshot([(src, texts[sha]) for sha, src in blobs], Path(tmp) / parent)
                    decls_p = repo.decls(parent)
                    resolve = lean_index(decls_p)
                    for r in (r for r in mine if r["parent"] == parent):
                        scan = [signature(blocks[x], decls_p, resolve) for x in r["pair"]]
                        if lean_features(*scan) != {k: r[k] for k in L}:
                            raise ValueError(f"frozen L mismatch {project} {parent} {r['pair']}")
                        elab = [parent_signature(s, decls_p, dump, by_last) for s in scan]
                        f = lean_features(elab[0][0], elab[1][0])
                        covered = [any(c is None for c in cs) for _, cs in elab]
                        for _, cs in elab:
                            cov["names"] += len(cs)
                            cov["fallback"] += sum(c is not None for c in cs)
                            causes.update(c for c in cs if c)
                        if r["label"]:
                            cov["covered"] += sum(covered)
                        out.append({**r, **{k + "_elab": v for k, v in f.items()}, "covered": covered,
                                    "_sigs": [(s[1], e[0][1]) for s, e in zip(scan, elab)]})
            cov["fallback_rate"] = cov["fallback"] / cov["names"] if cov["names"] else None
    except (OSError, ValueError, KeyError) as exc:
        errors["rows"] = f"{type(exc).__name__}: {exc}"
    positives = Counter(r["project"] for r in out if r["label"])
    projects = [p for p in ORDER if positives[p] >= 10]
    pos_end = sum(c["positive_endpoints"] for c in coverage.values())
    frac = sum(c["covered"] for c in coverage.values()) / pos_end if pos_end else 0.0
    rng = random.Random(SEED)
    for p in projects:
        pool = [(r["pair"][i], *r["_sigs"][i]) for r in out if r["project"] == p for i in (0, 1) if r["covered"][i]]
        pool = sorted(set(pool))
        sanity[p] = [{"label": a, "scanned": s, "elaborated": e} for a, s, e in rng.sample(pool, min(20, len(pool)))]
    for r in out:
        del r["_sigs"]
    result.update(coverage=coverage, covered_fraction=frac, fallback_causes=dict(causes), errors=errors,
                  positives=dict(positives), evaluation_projects=projects, sanity=sanity)
    if errors or len(projects) < 3 or sum(positives[p] for p in projects) < 60 or frac < 0.7 \
            or spent > PARENTS_TOTAL or result["stopped"]:
        result["verdict"] = "INCONCLUSIVE"
    else:
        rows_eval = [r for r in out if r["project"] in projects]
        sets = {"M0": S, "M1": S + T + L, "M1_elab": S + T + LE, "ML": S + L, "ML_elab": S + LE,
                **{f"M1_elab-{x}": [f for f in S + T + LE if f != x] for x in LE}}

        def compare(aps, a, b):
            per = delta(aps, a, b, projects)
            d = float(np.mean(list(per.values())))
            ci = cluster_ci(per.values())
            return {"delta": d, "ci": ci, "per_project": per,
                    "verdict": "SURVIVE" if d >= MARGIN and ci[0] > 0 else "KILL"}
        aps = evaluate(rows_eval, projects, list(sets), metric=expected_ap, sets=sets)
        result["primary"] = compare(aps, "M1_elab", "M1")
        result["verdict"] = result["primary"]["verdict"]
        result["per_project_ap_star"] = {m: {p: mean_ap(aps[m][p]) for p in projects} for m in sets}
        result["reported"] = {f"{m}-M0": compare(aps, m, "M0")["delta"] for m in sets if m != "M0"}
        both = [r for r in rows_eval if all(r["covered"])]
        both_projects = [p for p in projects if any(r["label"] and r["project"] == p for r in both)]
        if len(both_projects) >= 2:
            result["covered_rows"] = {"rows": len(both), "positives": sum(r["label"] for r in both),
                                      **compare(evaluate(both, both_projects, ["M1", "M1_elab"], metric=expected_ap,
                                                         sets=sets), "M1_elab", "M1")}
        null = permutation_null(rows_eval, projects, metric=expected_ap, sets=sets, pair=("M1_elab", "M1"))
        result["permutation_null"] = {"n": len(null),
                                      "percentiles_2.5_50_97.5": np.percentile(null, [2.5, 50, 97.5]).tolist(),
                                      "p_ge_observed": sum(v >= result["primary"]["delta"] for v in null) / len(null)}
    out_path.write_text(json.dumps(result, indent=2) + "\n")
    print(result["verdict"], json.dumps({"projects": projects, "covered_fraction": frac, "errors": errors}),
          flush=True)


# ---------- mathgraph-ehq: Lean-only references at past parents anticipating authored edges ----------

EHQ_PREREG = ROOT / "sandbox-handoffs/mathgraph-ehq-prereg.md"
EHQ_PROTOCOL = "9024905429c8ac4306ed5f6107c7ed85a19687267f362efed2484f7730e13fab"
EHQ_PROJECTS = ("pfr", "FLT", "RemyDegenne/brownian-motion")
EHQ_HORIZON = 180 * 86400
EHQ_BUILD_BUDGET, EHQ_SCORE_BUDGET = 12 * 3600, 3600
EHQ_SEED, EHQ_BOOT, EHQ_MAX_CONTROLS = 0, 10000, 5
EHQ_THRESHOLD, EHQ_MIN_COVERAGE, EHQ_MIN_POSITIVES = 1.5, 0.80, 20
EHQ_STANDARD_AXIOMS = frozenset({"propext", "Quot.sound", "Classical.choice"})
EHQ_DIGESTS = {
    "results/mathgraph-juw.28.json": "d5ff2dc7194a0e7e81b18e4b67c3da45eb45c801d48b15683322ac9db7021851",
    "results/juw6-rows.jsonl": ROWS_SHA,
    "results/juw7-mentions.jsonl": "a47331739e1fe8043ddd9568cbcf40569a6ff8c2cd20a80fc7732aba9d73b0a5",
    "emb/bge-small-statements.npz": "5eb466b402bb248e4d9160c4a39a43a07ce9b59fb57eb69899699985182476a1",
    "r3/fresh-census.json": "8a855ed647be4ae16aa2c08a5ed018478dd40947735baa2b8debe57a6688fc34",
}


def default_ehq_uses_dir():
    return Path(os.environ.get("EHQ_USES_DIR", ROOT / "build/ehq-uses"))


def _json_num(val):
    import math
    if val is None or (isinstance(val, float) and math.isnan(val)):
        return None
    if isinstance(val, float) and math.isinf(val):
        return "inf" if val > 0 else "-inf"
    return float(val)


def longest_path_depths(graph):
    """Longest prerequisite path length ending at each node (0 at sources)."""
    import networkx as nx
    depths = {}
    if nx.is_directed_acyclic_graph(graph):
        for u in nx.topological_sort(graph):
            depths[u] = max((depths[w] + 1 for w in graph.predecessors(u)), default=0)
        return depths
    for u in graph:
        depths[u] = max((len(p) - 1 for src in graph if src != u
                         for p in nx.all_simple_paths(graph, src, u)), default=0)
    return depths


def quantile_binner(values, probs):
    """Tie-preserving monotone threshold bins: bin(x) = sum(x > q for q in quantiles)."""
    cuts = [float(q) for q in np.quantile(values, probs)] if len(values) else []
    return cuts, (lambda x: sum(int(x > q) for q in cuts))


def directed_reference_witnesses(mapped_a, mapped_b, uses, memo):
    """All (using_decl in mapped_b, used_decl in mapped_a) with used_decl in aux-closure(using_decl)."""
    from .lean_certified import closure
    out = []
    for d_b in sorted(mapped_b):
        reached = closure(d_b, uses, memo)
        for d_a in sorted(mapped_a):
            if d_a in reached:
                out.append((d_b, d_a))
    return out


def classify_reference_axioms(witnesses, uses, all_recs):
    """juw.32 transitive axiom classification on the canonical witness path, plus sorry-free alternative check."""
    from .lean_certified import is_aux
    from .proof_type_semantics import witness_path

    def audit_one(d_b, d_a):
        path = witness_path(d_b, d_a, uses)
        if (len(path) < 2 or path[0] != d_b or path[-1] != d_a
                or not all(is_aux(n) for n in path[1:-1])
                or not all(nxt in uses.get(cur, ()) for cur, nxt in zip(path, path[1:]))
                or any(n not in all_recs for n in path)):
            raise ValueError(f"unverifiable witness path: {d_b} -> {d_a}: {path}")
        axioms = set()
        direct = []
        for n in path:
            rec = all_recs[n]
            if "axioms" not in rec:
                raise ValueError(f"missing axioms field in DumpUses record for {n}")
            axioms.update(rec["axioms"])
            if rec.get("type_has_sorry") or rec.get("value_has_sorry"):
                direct.append(n)
        if direct and "sorryAx" not in axioms:
            raise ValueError(f"direct sorry missing sorryAx in transitive axioms: {path}")
        if "sorryAx" in axioms:
            status = "uses_sorry"
        elif axioms - EHQ_STANDARD_AXIOMS:
            status = "uses_other_axiom"
        else:
            status = "standard_axioms_only"
        return {"using_decl": d_b, "used_decl": d_a, "lean_path": path,
                "status": status, "axioms": sorted(axioms), "direct_sorry": direct}

    primary = audit_one(*witnesses[0])
    alt_clean = (primary["status"] != "uses_sorry") or any(
        audit_one(d_b, d_a)["status"] != "uses_sorry" for d_b, d_a in witnesses[1:]
    )
    primary["has_sorry_free_witness"] = alt_clean
    return primary


def match_parent_controls(mapped_nodes, graph, cand_pairs, cos_by_pair, ref_by_b, pool_by_b, rng,
                          max_controls=EHQ_MAX_CONTROLS, degree_fn=None):
    """Up-to-5 without-replacement control matching within (parent, b) on depth ±1, degree tercile, cosine decile."""
    deg = graph.in_degree if degree_fn is None else degree_fn
    depths = longest_path_depths(graph)
    sorted_nodes = sorted(mapped_nodes)
    _, tercile_of = quantile_binner([deg(w) for w in sorted_nodes], [1.0 / 3.0, 2.0 / 3.0])
    terciles = {w: tercile_of(deg(w)) for w in sorted_nodes}
    _, decile_of = quantile_binner([cos_by_pair[p] for p in cand_pairs], [k / 10.0 for k in range(1, 10)])
    deciles = {p: decile_of(cos_by_pair[p]) for p in cand_pairs}

    matched_sets, unmatched = [], []
    for b in sorted_nodes:
        refs = ref_by_b.get(b, ())
        if not refs:
            continue
        avail = list(pool_by_b.get(b, ()))
        for a, _ in refs:
            da, ta, ca = depths[a], terciles[a], deciles[(a, b)]
            elig = [pair for pair in avail
                    if abs(depths[pair[0]] - da) <= 1 and terciles[pair[0]] == ta and deciles[pair] == ca]
            if not elig:
                unmatched.append((a, b))
                continue
            chosen = rng.sample(elig, min(max_controls, len(elig)))
            chosen_set = set(chosen)
            avail = [pair for pair in avail if pair not in chosen_set]
            matched_sets.append(((a, b), chosen))
    return matched_sets, unmatched


def strict_candidates(pairs, graph, past_edges, reverse_refs, statements, proofs):
    """One ordered population for strict deciles, references and controls."""
    return [
        (u, v) for u, v in pairs
        if (u, v) not in reverse_refs and (u, v) not in past_edges
        and not graph.has_edge(v, u)
        and all(v not in refs.get(u, ()) and u not in refs.get(v, ())
                for refs in (statements, proofs))
    ]


def enrichment_ratio(y_ref, n_ref, y_ctrl, n_ctrl):
    if n_ref == 0 or n_ctrl == 0 or (y_ref == 0 and y_ctrl == 0):
        return float("nan")
    if y_ctrl == 0:
        return float("inf")
    if y_ref == 0:
        return 0.0
    return (y_ref / n_ref) / (y_ctrl / n_ctrl)


def _extended_percentile(values, q):
    """Linear percentile over [0, +inf] avoiding NumPy's `inf + frac * (inf - inf) = nan`."""
    import math
    s = np.sort(np.asarray(values, dtype=float))
    idx = (q / 100.0) * (len(s) - 1)
    lo, hi = int(math.floor(idx)), int(math.ceil(idx))
    if s[lo] == s[hi]:
        return float(s[lo])
    if math.isinf(s[hi]):
        return float("inf")
    return float(s[lo] + (idx - lo) * (s[hi] - s[lo]))


def cluster_bootstrap_enrichment(clusters, n_boot=EHQ_BOOT, seed=EHQ_SEED):
    """95% cluster bootstrap over non-empty (project, parent) clusters [(y_ref, n_ref, y_ctrl, n_ctrl), ...]."""
    import math
    nonempty = [c for c in clusters if c[1] > 0 and c[3] > 0]
    yr_tot = sum(c[0] for c in nonempty)
    nr_tot = sum(c[1] for c in nonempty)
    yc_tot = sum(c[2] for c in nonempty)
    nc_tot = sum(c[3] for c in nonempty)
    p_ref = yr_tot / nr_tot if nr_tot else None
    p_ctrl = yc_tot / nc_tot if nc_tot else None
    ratio = enrichment_ratio(yr_tot, nr_tot, yc_tot, nc_tot)
    if not nonempty:
        return {"clusters": 0, "matched_referenced": 0, "matched_controls": 0,
                "referenced_positives": 0, "control_positives": 0,
                "p_referenced": None, "p_control": None, "enrichment_ratio": None,
                "ci95": [None, None], "raw_ci95": (float("nan"), float("nan")),
                "nan_draws": n_boot, "inf_draws": 0}
    rng = random.Random(seed)
    low_draws = np.empty(n_boot, dtype=float)
    high_draws = np.empty(n_boot, dtype=float)
    nan_draws, inf_draws = 0, 0
    k = len(nonempty)
    for idx in range(n_boot):
        sample = rng.choices(nonempty, k=k)
        r = enrichment_ratio(
            sum(c[0] for c in sample), sum(c[1] for c in sample),
            sum(c[2] for c in sample), sum(c[3] for c in sample),
        )
        if math.isnan(r):
            nan_draws += 1
            low_draws[idx] = 0.0
            high_draws[idx] = float("inf")
        else:
            if math.isinf(r):
                inf_draws += 1
            low_draws[idx] = r
            high_draws[idx] = r
    ci_low = _extended_percentile(low_draws, 2.5)
    ci_high = _extended_percentile(high_draws, 97.5)
    return {
        "clusters": k,
        "matched_referenced": int(nr_tot),
        "matched_controls": int(nc_tot),
        "referenced_positives": int(yr_tot),
        "control_positives": int(yc_tot),
        "p_referenced": p_ref,
        "p_control": p_ctrl,
        "enrichment_ratio": _json_num(ratio),
        "ci95": [_json_num(ci_low), _json_num(ci_high)],
        "raw_ci95": (ci_low, ci_high),
        "bootstrap_resamples": n_boot,
        "bootstrap_seed": seed,
        "nan_draws": nan_draws,
        "inf_draws": inf_draws,
    }


def decide_ehq_verdict(endpoint_coverage, pooled_ref_positives, per_project_raw_ci, pooled_raw_ci, errors):
    import math
    if errors or endpoint_coverage < EHQ_MIN_COVERAGE or pooled_ref_positives < EHQ_MIN_POSITIVES:
        return "INCONCLUSIVE"
    passing = sum(1 for low, _ in per_project_raw_ci.values() if not math.isnan(low) and low > EHQ_THRESHOLD)
    if passing >= 2:
        return "PASS"
    _, pooled_high = pooled_raw_ci
    if not math.isnan(pooled_high) and pooled_high < EHQ_THRESHOLD:
        return "KILL"
    return "INCONCLUSIVE"


def ehq_parent_cohort(data, juw28):
    """Return {project: {"tip": tip, "log": [(t, c), ...], "pos": {c: i}, "parents": [entry, ...]}}."""
    from ..replay import Repo
    cohort = {}
    for project in EHQ_PROJECTS:
        git_dir = history(data, project)
        tip = PROJECTS[project][1]
        repo = Repo(str(git_dir))
        if repo.git("rev-parse", "--is-shallow-repository").strip() != b"false":
            raise ValueError(f"shallow history: {project}")
        raw = repo.git("log", "--first-parent", "--reverse", "--format=%ct %H", tip).decode().splitlines()
        log = [(int(t), c) for t, c in (line.split() for line in raw)]
        if not log or log[-1][1] != tip:
            raise ValueError(f"tip mismatch in first-parent log: {project}")
        if any(log[i][0] < log[i - 1][0] for i in range(1, len(log))):
            raise ValueError(f"non-monotone first-parent timestamps: {project}")
        pos = {c: i for i, (_, c) in enumerate(log)}
        tip_t = log[-1][0]
        parents = []
        for k, rec in juw28["builds"].items():
            p_name, commit = k.rsplit("@", 1)
            if p_name != project:
                continue
            if commit not in pos:
                raise ValueError(f"parent {commit} missing from first-parent log of {project}")
            idx = pos[commit]
            parent_t = log[idx][0]
            if tip_t - parent_t >= EHQ_HORIZON:
                parents.append({
                    "project": project,
                    "parent": commit,
                    "pos": idx,
                    "time": parent_t,
                    "remaining_seconds": tip_t - parent_t,
                    "toolchain": rec["toolchain"],
                    "juw28": rec,
                })
        parents.sort(key=lambda e: (e["pos"], e["parent"]))
        cohort[project] = {"tip": tip, "tip_time": tip_t, "git_dir": git_dir, "log": log, "pos": pos, "parents": parents}
    return cohort


def _dump_uses_in_work(project, parent, tc, work, env, log, out_dir, deadline):
    """Compile root project modules at `parent` in `work` and run DumpUses."""
    from .lean_certified import uses_source
    _, _, roots = PROJECTS[project]
    sources = sorted(".".join(f.relative_to(work).with_suffix("").parts)
                     for r in roots for f in [*(work / r).rglob("*.lean"), work / f"{r}.lean"] if f.exists())
    subprocess.run(["lake", "build"], cwd=work, stdout=log, stderr=subprocess.STDOUT,
                   env=env, check=True, timeout=max(1, deadline - time.monotonic()))
    mods = built_modules(work, roots)
    if not mods:
        raise ValueError("no project modules built")
    peak = du(work)
    template_sha = hashlib.sha256((ROOT / "lean/DumpUses.lean").read_bytes()).hexdigest()
    (work / "DumpUses_ehq.lean").write_text(uses_source(roots)(mods))
    subprocess.run(["lake", "env", "lean", "DumpUses_ehq.lean"], cwd=work, stdout=log,
                   stderr=subprocess.STDOUT, env=env, check=True, timeout=max(1, deadline - time.monotonic()))
    peak = max(peak, du(work))
    dest = out_dir / f"{parent}-uses.jsonl"
    kept = 0
    with open(work / "uses.jsonl") as src, open(dest, "w") as fh:
        for line in src:
            if json.loads(line)["module"].split(".")[0] in roots:
                fh.write(line if line.endswith("\n") else line + "\n")
                kept += 1
    if not kept:
        raise ValueError("dump has no project declarations")
    return {
        "project": project, "parent": parent, "toolchain": tc, "status": "OK",
        "source_modules": len(sources), "built_modules": len(mods),
        "dumper_sha256": template_sha,
        "declarations": kept, "sha256": hashlib.sha256(dest.read_bytes()).hexdigest(),
        "peak_disk_bytes": peak,
    }


def build_uses_parents(data, uses_dir, retry_failed=False):
    """Build all juw.28-OK >=180d parents with DumpUses, grouping by (toolchain, project, lake-manifest)
    while keeping `data` strictly read-only."""
    from .lean_certified import uses_source
    juw28_path = ROOT / "results/mathgraph-juw.28.json"
    if hashlib.sha256(juw28_path.read_bytes()).hexdigest() != EHQ_DIGESTS["results/mathgraph-juw.28.json"]:
        raise SystemExit("juw.28 results digest mismatch")
    juw28 = json.loads(juw28_path.read_text())
    cohort = ehq_parent_cohort(data, juw28)

    uses_dir.mkdir(parents=True, exist_ok=True)
    work_root = Path(os.environ.get("JUW12_WORK", uses_dir / "_work"))
    work_root.mkdir(parents=True, exist_ok=True)
    cache = work_root / "cache"
    cache_cap = int(os.environ.get("JUW12_CACHE_CAP_GB", 5)) * 2**30
    env = mirror_env({**os.environ, "XDG_CACHE_HOME": str(cache), "MATHLIB_CACHE_DIR": str(cache / "mathlib")})

    state_path = uses_dir / "toolchains-before.json"
    if not state_path.exists():
        state_path.write_text(json.dumps(subprocess.check_output(["elan", "toolchain", "list"], text=True).split()))
    before = set(json.loads(state_path.read_text()))

    # Collect juw.28-OK >=180d parents and group by toolchain (in first-seen chronological order),
    # then by (project, lake-manifest sha256), then chronological order.
    items = []
    for project in EHQ_PROJECTS:
        git_dir = cohort[project]["git_dir"]
        for entry in cohort[project]["parents"]:
            if entry["juw28"]["status"] != "OK":
                continue
            man = subprocess.run(["git", "-C", str(git_dir), "show", f"{entry['parent']}:lake-manifest.json"],
                                 capture_output=True)
            man_sha = hashlib.sha256(man.stdout).hexdigest() if man.returncode == 0 else entry["parent"]
            items.append({**entry, "manifest_sha256": man_sha, "git_dir": git_dir})

    tc_order = list(dict.fromkeys(it["toolchain"] for it in sorted(items, key=lambda x: (x["time"], x["project"]))))
    stats_of = lambda p, c: uses_dir / key(p) / f"{c}-build.json"

    for tc_idx, tc in enumerate(tc_order):
        tc_items = [it for it in items if it["toolchain"] == tc]
        groups = {}
        for it in tc_items:
            groups.setdefault((it["project"], it["manifest_sha256"]), []).append(it)
        for (project, _), group in groups.items():
            group.sort(key=lambda x: (x["pos"], x["parent"]))
            out_dir = uses_dir / key(project)
            out_dir.mkdir(parents=True, exist_ok=True)
            todo = []
            for it in group:
                sp = stats_of(project, it["parent"])
                old = json.loads(sp.read_text()) if sp.exists() else None
                if old and (old["status"] == "OK" or not retry_failed):
                    continue
                todo.append(it)
            if not todo:
                continue

            spent = sum(json.loads(f.read_text()).get("wall_seconds", 0) for f in uses_dir.glob("*/*-build.json"))
            if spent >= EHQ_BUILD_BUDGET or shutil.disk_usage(work_root).free < 5 * 2**30 \
                    or shutil.disk_usage(uses_dir).free < 5 * 2**30:
                print("STOP: build budget or disk floor reached", spent, flush=True)
                (uses_dir / "ehq-stopped.json").write_text(json.dumps({
                    "spent_seconds": spent,
                    "work_free_bytes": shutil.disk_usage(work_root).free,
                    "out_free_bytes": shutil.disk_usage(uses_dir).free,
                }) + "\n")
                return

            work = work_root / f"ehq-{key(project)}"
            if work.exists():
                shutil.rmtree(work, ignore_errors=True)
            have_packages = False
            try:
                for it in todo:
                    parent = it["parent"]
                    log_path = out_dir / f"{parent}-build.log"
                    start = time.monotonic()
                    deadline = start + PARENT_BUDGET
                    stats = None
                    if have_packages and work.exists():
                        with open(log_path, "w") as log:
                            try:
                                log.write("# incremental-packages reuse (clean root .lake/build)\n")
                                shutil.rmtree(work / ".lake/build", ignore_errors=True)
                                shutil.rmtree(work / "build", ignore_errors=True)
                                for stale in ("DumpUses_ehq.lean", "uses.jsonl"):
                                    (work / stale).unlink(missing_ok=True)
                                run(["git", "clean", "-fdx", "-e", ".lake", "-e", "lake-packages"], work, deadline, log)
                                run(["git", "checkout", "--force", "--quiet", "--detach", parent], work, deadline, log)
                                stats = _dump_uses_in_work(project, parent, tc, work, env, log, out_dir, deadline)
                                stats["wall_seconds"] = round(time.monotonic() - start)
                                stats["reused_packages"] = True
                            except (OSError, ValueError, AssertionError, subprocess.CalledProcessError,
                                    subprocess.TimeoutExpired, TimeoutError) as exc:
                                log.write(f"\n# package-reuse attempt failed ({type(exc).__name__}: {exc}); retrying clean\n")
                                shutil.rmtree(work, ignore_errors=True)
                                have_packages = False
                    if stats is None:
                        start = time.monotonic()
                        deadline = start + PARENT_BUDGET
                        stats = {"project": project, "parent": parent, "toolchain": tc, "status": "FAILED"}
                        with open(log_path, "a" if log_path.exists() else "w") as log:
                            try:
                                if work.exists():
                                    shutil.rmtree(work)
                                run(["git", "clone", "--quiet", "--shared", "--no-checkout",
                                     str(it["git_dir"]), str(work)], work_root, deadline, log)
                                run(["git", "checkout", "--quiet", "--detach", parent], work, deadline, log)
                                subprocess.run(["lake", "exe", "cache", "get"], cwd=work, stdout=log,
                                               stderr=subprocess.STDOUT, env=env, check=True,
                                               timeout=max(1, deadline - time.monotonic()))
                                stats = _dump_uses_in_work(project, parent, tc, work, env, log, out_dir, deadline)
                                stats["reused_packages"] = False
                                have_packages = True
                            except (OSError, ValueError, AssertionError, subprocess.CalledProcessError,
                                    subprocess.TimeoutExpired, TimeoutError) as exc:
                                stats["error"] = f"{type(exc).__name__}: {exc}"
                                log.write(f"\n{stats['error']}\n")
                                shutil.rmtree(work, ignore_errors=True)
                                have_packages = False
                        stats["wall_seconds"] = round(time.monotonic() - start)
                        stats.setdefault("peak_disk_bytes", 0)
                        if stats["status"] != "OK":
                            # Fallback to exact build_parent if anything unexpected happened
                            _ = uses_source(PROJECTS[project][2])
                            stats["log_tail"] = log_path.read_text(errors="replace")[-3000:]
                    stats_of(project, parent).write_text(json.dumps(stats, indent=2) + "\n")
                    print(project, parent[:12], tc, stats["status"], stats.get("declarations"),
                          f"{stats['wall_seconds']}s", f"reuse={stats.get('reused_packages')}", flush=True)
            finally:
                shutil.rmtree(work, ignore_errors=True)

        if cache.exists() and du(cache) > cache_cap:
            shutil.rmtree(cache, ignore_errors=True)
        later_tcs = set(tc_order[tc_idx + 1:])
        if tc not in before and tc not in later_tcs:
            subprocess.run(["elan", "toolchain", "uninstall", tc], capture_output=True)
    shutil.rmtree(cache, ignore_errors=True)


def anticipate(data, out_path, uses_dir=None):
    """Score mathgraph-ehq: do Lean-only references at past parents anticipate authored edges within 180d?"""
    from collections import Counter, defaultdict
    import resource
    from tempfile import TemporaryDirectory
    from ..replay import Encoder, Repo
    from .lean_certified import is_aux
    from .temporal_audit import parse_mentions
    from .temporal_score import lean_index, signature, snapshot

    uses_dir = (uses_dir or default_ehq_uses_dir()).resolve()
    start = time.monotonic()
    deadline = start + EHQ_SCORE_BUDGET

    def check_time():
        if time.monotonic() >= deadline:
            raise TimeoutError("registered 1-hour scoring budget exhausted")

    rev = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
    dumper_sha = hashlib.sha256((ROOT / "lean/DumpUses.lean").read_bytes()).hexdigest()
    result = {
        "bead": "mathgraph-ehq",
        "source_revision": rev,
        "protocol_sha256": EHQ_PROTOCOL,
        # Legacy build manifests predate per-parent template hashes.
        "scoring_checkout_dumper_sha256": dumper_sha,
        "verdict": "INCONCLUSIVE",
        "errors": {},
    }

    observed_digests = {}
    for rel, expected in EHQ_DIGESTS.items():
        target = (ROOT if rel.startswith("results/") else data) / rel
        try:
            obs = hashlib.sha256(target.read_bytes()).hexdigest()
            observed_digests[rel] = obs
            if obs != expected:
                result["errors"][rel] = f"digest mismatch: expected {expected}, got {obs}"
        except OSError as exc:
            result["errors"][rel] = f"{type(exc).__name__}: {exc}"

    if result["errors"]:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
        print(result["verdict"], json.dumps(result["errors"]), flush=True)
        return

    juw28 = json.loads((ROOT / "results/mathgraph-juw.28.json").read_text())
    try:
        cohort = ehq_parent_cohort(data, juw28)
        encoder = Encoder(cache=str(data / "emb/bge-small-statements.npz"))

        toolchains = {}
        excluded_parents = []
        parent_builds = {}
        fallback_causes = Counter()
        cov_by_proj = {}

        # Primary and sensitivity cluster accumulators
        rng_match = random.Random(EHQ_SEED)
        rng_outdeg = random.Random(EHQ_SEED)
        rng_strict = random.Random(EHQ_SEED)

        clusters_by_proj = {p: [] for p in EHQ_PROJECTS}
        clusters_sorry_free = {p: [] for p in EHQ_PROJECTS}
        clusters_outdeg = {p: [] for p in EHQ_PROJECTS}
        clusters_strict = {p: [] for p in EHQ_PROJECTS}

        proj_counts = {}
        sorry_by_proj = {}
        sorry_positive_witnesses = []
        sample_positives = []
        equal_weight_by_proj = {p: {"ref_pos": 0.0, "ctrl_expected_pos": 0.0, "n_sets": 0} for p in EHQ_PROJECTS}
        all_ref_by_proj = {p: {"all_ref": 0, "all_ref_pos": 0, "ctrl": 0, "ctrl_pos": 0} for p in EHQ_PROJECTS}
        unique_pairs_by_proj = {p: {"referenced": {}, "control": {}} for p in EHQ_PROJECTS}

        for project in EHQ_PROJECTS:
            check_time()
            info = cohort[project]
            repo = Repo(str(info["git_dir"]))
            fp_log = info["log"]
            parents = info["parents"]

            # Replay distinct blueprint/src snapshots once across the first-parent commit history.
            bp_raw = repo.git("log", "--first-parent", "--reverse", "--format=%ct %H",
                              info["tip"], "--", "blueprint/src").decode().splitlines()
            bp_commits = [line.split()[1] for line in bp_raw]
            blob_cache = {}
            snap_edges = {}      # blobs_key -> set of directed edges (u, v)
            snap_first_time = {} # (u, v) -> earliest first-parent commit timestamp
            commit_to_snap = {}  # blueprint commit -> blobs_key
            with TemporaryDirectory() as tmp:
                tmp_path = Path(tmp)
                for idx_bp, c in enumerate(bp_commits):
                    check_time()
                    blobs = tuple(repo.blobs(c, ".tex", ("blueprint/src",)))
                    if blobs not in snap_edges:
                        missing_shas = sorted({sha for sha, _ in blobs if sha not in blob_cache})
                        if missing_shas:
                            blob_cache.update(repo.read(missing_shas))
                        g, _ = snapshot([(src, blob_cache[sha]) for sha, src in blobs], tmp_path / f"bp_{idx_bp}")
                        snap_edges[blobs] = set(g.edges())
                    commit_to_snap[c] = blobs

                # Map every first-parent commit index j to its active blueprint/src snapshot key.
                active_snaps = [None] * len(fp_log)
                cur_snap = None
                for j, (t_j, c_j) in enumerate(fp_log):
                    if c_j in commit_to_snap:
                        cur_snap = commit_to_snap[c_j]
                    active_snaps[j] = cur_snap
                    if cur_snap is not None:
                        for edge in snap_edges[cur_snap]:
                            snap_first_time.setdefault(edge, (j, t_j, c_j))

                p_cov = {
                    "eligible_parents_180d": len(parents),
                    "juw28_ok_parents_180d": 0,
                    "dump_uses_ok_parents_180d": 0,
                    "resolved_endpoints": 0,
                    "mapped_endpoints": 0,
                    "horizon_resolved_positive_endpoints": 0,
                    "horizon_mapped_positive_endpoints": 0,
                }
                p_counts = {
                    "referenced_total": 0,
                    "unmatched_referenced": 0,
                    "matched_referenced": 0,
                    "matched_controls": 0,
                    "referenced_positives": 0,
                    "control_positives": 0,
                    "skipped_shared_declaration": 0,
                    "skipped_existing_edge": 0,
                }
                p_sorry = {
                    "all_referenced": Counter(),
                    "matched_referenced": Counter(),
                    "referenced_positives": Counter(),
                    "matched_referenced_positives": Counter(),
                    "positives_with_direct_sorry": 0,
                    "positives_with_sorry_free_alt": 0,
                }

                for entry in parents:
                    check_time()
                    parent = entry["parent"]
                    pos_i = entry["pos"]
                    t_i = entry["time"]
                    tc = entry["toolchain"]
                    tc_rec = toolchains.setdefault(tc, {
                        "eligible_parents": 0, "juw28_ok_parents": 0,
                        "dump_uses_ok_parents": 0, "projects": [],
                    })
                    tc_rec["eligible_parents"] += 1
                    if project not in tc_rec["projects"]:
                        tc_rec["projects"].append(project)

                    # Reconstruct parent blueprint snapshot G_p and source-scanned S_resolved(p).
                    blobs_p = tuple(repo.blobs(parent, ".tex", ("blueprint/src",)))
                    missing_shas = sorted({sha for sha, _ in blobs_p if sha not in blob_cache})
                    if missing_shas:
                        blob_cache.update(repo.read(missing_shas))
                    g_p, blocks_p = snapshot([(src, blob_cache[sha]) for sha, src in blobs_p],
                                             tmp_path / f"parent_{parent[:12]}")
                    decls_p = repo.decls(parent)
                    resolve_p = lean_index(decls_p)
                    sigs_p = {n: s for n in g_p if (s := signature(blocks_p[n], decls_p, resolve_p))}
                    p_cov["resolved_endpoints"] += len(sigs_p)

                    # Future authored edges in (parent, parent + 180d] and past/current edges <= parent.
                    future_snap_keys = {
                        active_snaps[j] for j in range(pos_i + 1, len(fp_log))
                        if fp_log[j][0] <= t_i + EHQ_HORIZON and active_snaps[j] is not None
                    }
                    future_edges = set().union(*(snap_edges[k] for k in future_snap_keys)) if future_snap_keys else set()
                    past_snap_keys = {active_snaps[j] for j in range(0, pos_i + 1) if active_snaps[j] is not None}
                    past_edges = set().union(*(snap_edges[k] for k in past_snap_keys)) if past_snap_keys else set()

                    resolved_horizon_pos = [
                        (a, b) for a in sigs_p for b in sigs_p
                        if a != b and not g_p.has_edge(a, b) and (a, b) in future_edges
                    ]
                    p_cov["horizon_resolved_positive_endpoints"] += 2 * len(resolved_horizon_pos)

                    if entry["juw28"]["status"] != "OK":
                        excluded_parents.append({
                            "project": project, "parent": parent, "toolchain": tc,
                            "stage": "juw28", "status": entry["juw28"]["status"],
                            "error": entry["juw28"].get("error", ""),
                            "resolved_endpoints": len(sigs_p),
                        })
                        continue
                    p_cov["juw28_ok_parents_180d"] += 1
                    tc_rec["juw28_ok_parents"] += 1

                    b_path = uses_dir / key(project) / f"{parent}-build.json"
                    b_rec = json.loads(b_path.read_text()) if b_path.exists() else {"status": "NOT_RUN"}
                    if b_rec.get("status") != "OK":
                        excluded_parents.append({
                            "project": project, "parent": parent, "toolchain": tc,
                            "stage": "dump_uses", "status": b_rec.get("status", "NOT_RUN"),
                            "error": b_rec.get("error", "DumpUses build missing or failed"),
                            "resolved_endpoints": len(sigs_p),
                        })
                        parent_builds[f"{project}@{parent}"] = {k: v for k, v in b_rec.items() if k != "log_tail"}
                        continue

                    u_path = uses_dir / key(project) / f"{parent}-uses.jsonl"
                    if (b_rec["project"], b_rec["parent"], b_rec["toolchain"]) != (project, parent, tc):
                        raise ValueError(f"DumpUses build identity mismatch for {project}@{parent}")
                    if hashlib.sha256(u_path.read_bytes()).hexdigest() != b_rec["sha256"]:
                        raise ValueError(f"DumpUses SHA-256 mismatch for {project}@{parent}")

                    p_cov["dump_uses_ok_parents_180d"] += 1
                    tc_rec["dump_uses_ok_parents"] += 1

                    recs = [json.loads(line) for line in u_path.open()]
                    all_recs = {r["name"]: r for r in recs}
                    if len(recs) != b_rec["declarations"] or len(all_recs) != len(recs):
                        raise ValueError(f"DumpUses declaration count mismatch for {project}@{parent}")
                    uses_map = {r["name"]: r["uses"] for r in recs}
                    dump = {r["name"]: r for r in recs if not is_aux(r["name"])}
                    by_last = defaultdict(list)
                    for n in dump:
                        by_last[n.rsplit(".", 1)[-1]].append(n)

                    mapped = {}
                    for x, (names, _, _) in sigs_p.items():
                        mapped_names = set()
                        for nm in names:
                            m_name, cause = map_name(nm, dump, by_last)
                            if m_name is not None:
                                mapped_names.add(m_name)
                            elif cause:
                                fallback_causes[cause] += 1
                        if mapped_names:
                            mapped[x] = mapped_names

                    m_nodes = sorted(mapped)
                    p_cov["mapped_endpoints"] += len(m_nodes)
                    p_cov["horizon_mapped_positive_endpoints"] += sum(
                        (a in mapped) + (b in mapped) for a, b in resolved_horizon_pos
                    )

                    # Embeddings (read-only cache lookup, cache miss is a hard error).
                    vecs = {}
                    for u in m_nodes:
                        txt = f"{blocks_p[u].title} {blocks_p[u].text}"
                        sha1 = hashlib.sha1(txt.encode()).hexdigest()
                        if sha1 not in encoder.vec:
                            raise ValueError(f"embedding cache miss at {project}@{parent} node {u}")
                        vecs[u] = encoder.vec[sha1]

                    labeled_m, stmt_m, proof_m = parse_mentions(repo, parent, tmp_path / f"ment_{parent[:12]}")
                    if labeled_m != set(g_p):
                        raise ValueError(f"mention parser label mismatch at {project}@{parent}")

                    memo = {}
                    cand_pairs = []
                    cos_by_pair = {}
                    ref_by_b = defaultdict(list)
                    pool_by_b = defaultdict(list)
                    witness_info = {}
                    rev_ref_pairs = set()

                    for a in m_nodes:
                        va = vecs[a]
                        ma = mapped[a]
                        for b in m_nodes:
                            if a == b:
                                continue
                            mb = mapped[b]
                            if not ma.isdisjoint(mb):
                                p_counts["skipped_shared_declaration"] += 1
                                continue
                            if g_p.has_edge(a, b):
                                p_counts["skipped_existing_edge"] += 1
                                continue
                            pair = (a, b)
                            cand_pairs.append(pair)
                            cos_by_pair[pair] = float(va @ vecs[b])
                            wits = directed_reference_witnesses(ma, mb, uses_map, memo)
                            if wits:
                                ref_by_b[b].append(pair)
                                audit_w = classify_reference_axioms(wits, uses_map, all_recs)
                                witness_info[pair] = audit_w
                            else:
                                pool_by_b[b].append(pair)
                            if directed_reference_witnesses(mb, ma, uses_map, memo):
                                rev_ref_pairs.add(pair)

                    for b in ref_by_b:
                        ref_by_b[b].sort(key=lambda pair: pair[0])
                    for b in pool_by_b:
                        pool_by_b[b].sort(key=lambda pair: pair[0])

                    matched_sets, unmatched = match_parent_controls(
                        m_nodes, g_p, cand_pairs, cos_by_pair, ref_by_b, pool_by_b, rng_match
                    )

                    all_refs_parent = [pair for b in m_nodes for pair in ref_by_b.get(b, ())]
                    p_counts["referenced_total"] += len(all_refs_parent)
                    p_counts["unmatched_referenced"] += len(unmatched)

                    for pair in all_refs_parent:
                        st = witness_info[pair]["status"]
                        y = int(pair in future_edges)
                        p_sorry["all_referenced"][st] += 1
                        all_ref_by_proj[project]["all_ref"] += 1
                        all_ref_by_proj[project]["all_ref_pos"] += y
                        unique_pairs_by_proj[project]["referenced"][pair] = max(
                            unique_pairs_by_proj[project]["referenced"].get(pair, 0), y
                        )
                        if y:
                            p_sorry["referenced_positives"][st] += 1
                            if witness_info[pair]["direct_sorry"]:
                                p_sorry["positives_with_direct_sorry"] += 1
                            if st == "uses_sorry" and witness_info[pair]["has_sorry_free_witness"]:
                                p_sorry["positives_with_sorry_free_alt"] += 1
                            if st == "uses_sorry":
                                sorry_positive_witnesses.append({
                                    "project": project, "parent": parent, "a": pair[0], "b": pair[1],
                                    **witness_info[pair],
                                })
                            elif st == "standard_axioms_only" and sum(
                                    1 for s in sample_positives if s["project"] == project) < 5:
                                first_j = next(
                                    j for j in range(pos_i + 1, len(fp_log))
                                    if fp_log[j][0] <= t_i + EHQ_HORIZON
                                    and active_snaps[j] is not None
                                    and pair in snap_edges[active_snaps[j]]
                                )
                                sample_positives.append({
                                    "project": project, "parent": parent,
                                    "a": pair[0], "b": pair[1],
                                    "first_authored_commit": fp_log[first_j][1],
                                    "lag_days": round((fp_log[first_j][0] - t_i) / 86400.0, 2),
                                    "using_decl": witness_info[pair]["using_decl"],
                                    "used_decl": witness_info[pair]["used_decl"],
                                    "lean_path": witness_info[pair]["lean_path"],
                                })

                    yr, nr, yc, nc = 0, 0, 0, 0
                    yr_sf, nr_sf, yc_sf, nc_sf = 0, 0, 0, 0
                    for ref_pair, ctrls in matched_sets:
                        y_r = int(ref_pair in future_edges)
                        y_cs = [int(c in future_edges) for c in ctrls]
                        yr += y_r
                        nr += 1
                        yc += sum(y_cs)
                        nc += len(ctrls)
                        st = witness_info[ref_pair]["status"]
                        p_sorry["matched_referenced"][st] += 1
                        if y_r:
                            p_sorry["matched_referenced_positives"][st] += 1
                        if st == "standard_axioms_only":
                            yr_sf += y_r
                            nr_sf += 1
                            yc_sf += sum(y_cs)
                            nc_sf += len(ctrls)
                        equal_weight_by_proj[project]["ref_pos"] += y_r
                        equal_weight_by_proj[project]["ctrl_expected_pos"] += sum(y_cs) / len(ctrls)
                        equal_weight_by_proj[project]["n_sets"] += 1
                        for c_pair, y_c in zip(ctrls, y_cs):
                            unique_pairs_by_proj[project]["control"][c_pair] = max(
                                unique_pairs_by_proj[project]["control"].get(c_pair, 0), y_c
                            )

                    p_counts["matched_referenced"] += nr
                    p_counts["matched_controls"] += nc
                    p_counts["referenced_positives"] += yr
                    p_counts["control_positives"] += yc
                    all_ref_by_proj[project]["ctrl"] += nc
                    all_ref_by_proj[project]["ctrl_pos"] += yc

                    if nr > 0 and nc > 0:
                        clusters_by_proj[project].append((yr, nr, yc, nc))
                    if nr_sf > 0 and nc_sf > 0:
                        clusters_sorry_free[project].append((yr_sf, nr_sf, yc_sf, nc_sf))

                    # Sensitivity 1: G_p.out_degree tercile matching.
                    od_sets, _ = match_parent_controls(
                        m_nodes, g_p, cand_pairs, cos_by_pair, ref_by_b, pool_by_b,
                        rng_outdeg, degree_fn=g_p.out_degree,
                    )
                    if od_sets:
                        clusters_outdeg[project].append((
                            sum(int(rp in future_edges) for rp, _ in od_sets),
                            len(od_sets),
                            sum(int(cp in future_edges) for _, cs in od_sets for cp in cs),
                            sum(len(cs) for _, cs in od_sets),
                        ))

                    # Sensitivity 2: strictly novel, one-way, mention-free candidates.
                    s_cands = strict_candidates(cand_pairs, g_p, past_edges, rev_ref_pairs, stmt_m, proof_m)
                    s_ref, s_pool = defaultdict(list), defaultdict(list)
                    for pair in s_cands:  # cand_pairs is already sorted by source then target
                        arm = s_ref if pair in witness_info else s_pool
                        arm[pair[1]].append(pair)
                    st_sets, _ = match_parent_controls(
                        m_nodes, g_p, s_cands, cos_by_pair, s_ref, s_pool, rng_strict
                    )
                    if st_sets:
                        clusters_strict[project].append((
                            sum(int(rp in future_edges) for rp, _ in st_sets),
                            len(st_sets),
                            sum(int(cp in future_edges) for _, cs in st_sets for cp in cs),
                            sum(len(cs) for _, cs in st_sets),
                        ))

                    parent_builds[f"{project}@{parent}"] = {
                        **{k: v for k, v in b_rec.items() if k != "log_tail"},
                        "resolved_statements": len(sigs_p),
                        "mapped_statements": len(m_nodes),
                        "candidates": len(cand_pairs),
                        "referenced_total": len(all_refs_parent),
                        "unmatched_referenced": len(unmatched),
                        "matched_referenced": nr,
                        "matched_controls": nc,
                        "referenced_positives": yr,
                        "control_positives": yc,
                    }

                cov_by_proj[project] = p_cov
                proj_counts[project] = p_counts
                sorry_by_proj[project] = {
                    k: (dict(v) if isinstance(v, Counter) else v) for k, v in p_sorry.items()
                }
    except (OSError, ValueError, KeyError, TimeoutError, subprocess.CalledProcessError) as exc:
        result["errors"]["scoring"] = f"{type(exc).__name__}: {exc}"

    if not result["errors"]:
        tot_elig = sum(c["eligible_parents_180d"] for c in cov_by_proj.values())
        tot_j28 = sum(c["juw28_ok_parents_180d"] for c in cov_by_proj.values())
        tot_ok = sum(c["dump_uses_ok_parents_180d"] for c in cov_by_proj.values())
        tot_res = sum(c["resolved_endpoints"] for c in cov_by_proj.values())
        tot_map = sum(c["mapped_endpoints"] for c in cov_by_proj.values())
        endpoint_cov = tot_map / tot_res if tot_res else 0.0
        tot_hres = sum(c["horizon_resolved_positive_endpoints"] for c in cov_by_proj.values())
        tot_hmap = sum(c["horizon_mapped_positive_endpoints"] for c in cov_by_proj.values())

        # Bootstrap order is (project, first-parent position, parent).
        # Matching uses a separately specified project traversal order.
        bootstrap_order = sorted(EHQ_PROJECTS)
        pooled_clusters = [c for p in bootstrap_order for c in clusters_by_proj[p]]
        pooled_boot = cluster_bootstrap_enrichment(pooled_clusters, EHQ_BOOT, EHQ_SEED)
        per_proj_boot = {p: cluster_bootstrap_enrichment(clusters_by_proj[p], EHQ_BOOT, EHQ_SEED)
                         for p in EHQ_PROJECTS}

        raw_proj_ci = {p: per_proj_boot[p].pop("raw_ci95") for p in EHQ_PROJECTS}
        raw_pooled_ci = pooled_boot.pop("raw_ci95")

        for p in EHQ_PROJECTS:
            per_proj_boot[p] = {
                **proj_counts[p],
                **per_proj_boot[p],
                "lower_exceeds_1_5": bool(raw_proj_ci[p][0] > EHQ_THRESHOLD),
            }
        pooled_summary = {
            "referenced_total": sum(proj_counts[p]["referenced_total"] for p in EHQ_PROJECTS),
            "unmatched_referenced": sum(proj_counts[p]["unmatched_referenced"] for p in EHQ_PROJECTS),
            **pooled_boot,
        }

        def summarize_boot(by_p):
            pl = cluster_bootstrap_enrichment([c for p in bootstrap_order for c in by_p[p]], EHQ_BOOT, EHQ_SEED)
            pl.pop("raw_ci95")
            pp = {}
            for p in EHQ_PROJECTS:
                b = cluster_bootstrap_enrichment(by_p[p], EHQ_BOOT, EHQ_SEED)
                b.pop("raw_ci95")
                pp[p] = b
            return {"pooled": pl, "per_project": pp}

        # Equal-weight (1/k_i) and all-referenced descriptive ratios
        eq_summary, all_ref_summary, uniq_summary = {}, {}, {}
        for p in EHQ_PROJECTS:
            ew = equal_weight_by_proj[p]
            eq_r = (ew["ref_pos"] / ew["ctrl_expected_pos"]) if ew["ctrl_expected_pos"] > 0 else (
                "inf" if ew["ref_pos"] > 0 else None)
            eq_summary[p] = {"matched_sets": ew["n_sets"], "ref_positives": int(ew["ref_pos"]),
                             "expected_control_positives": ew["ctrl_expected_pos"], "ratio": eq_r}
            ar = all_ref_by_proj[p]
            ar_r = _json_num(enrichment_ratio(ar["all_ref_pos"], ar["all_ref"], ar["ctrl_pos"], ar["ctrl"]))
            all_ref_summary[p] = {**ar, "enrichment_ratio": ar_r}
            ur = unique_pairs_by_proj[p]["referenced"]
            uc = unique_pairs_by_proj[p]["control"]
            uniq_summary[p] = {
                "unique_referenced_pairs": len(ur),
                "unique_referenced_positives": sum(ur.values()),
                "unique_referenced_rate": sum(ur.values()) / len(ur) if ur else None,
                "unique_control_pairs": len(uc),
                "unique_control_positives": sum(uc.values()),
                "unique_control_rate": sum(uc.values()) / len(uc) if uc else None,
            }
        tot_ew_ref = sum(equal_weight_by_proj[p]["ref_pos"] for p in EHQ_PROJECTS)
        tot_ew_ctrl = sum(equal_weight_by_proj[p]["ctrl_expected_pos"] for p in EHQ_PROJECTS)
        eq_summary["pooled"] = {
            "matched_sets": sum(equal_weight_by_proj[p]["n_sets"] for p in EHQ_PROJECTS),
            "ref_positives": int(tot_ew_ref),
            "expected_control_positives": tot_ew_ctrl,
            "ratio": (tot_ew_ref / tot_ew_ctrl) if tot_ew_ctrl > 0 else ("inf" if tot_ew_ref > 0 else None),
        }
        tot_ar = {k: sum(all_ref_by_proj[p][k] for p in EHQ_PROJECTS)
                  for k in ("all_ref", "all_ref_pos", "ctrl", "ctrl_pos")}
        all_ref_summary["pooled"] = {
            **tot_ar,
            "enrichment_ratio": _json_num(enrichment_ratio(
                tot_ar["all_ref_pos"], tot_ar["all_ref"], tot_ar["ctrl_pos"], tot_ar["ctrl"])),
        }

        pooled_sorry = {
            k: dict(sum((Counter(sorry_by_proj[p][k]) for p in EHQ_PROJECTS), Counter()))
            for k in ("all_referenced", "matched_referenced", "referenced_positives", "matched_referenced_positives")
        }
        pooled_sorry["positives_with_direct_sorry"] = sum(
            sorry_by_proj[p]["positives_with_direct_sorry"] for p in EHQ_PROJECTS)
        pooled_sorry["positives_with_sorry_free_alt"] = sum(
            sorry_by_proj[p]["positives_with_sorry_free_alt"] for p in EHQ_PROJECTS)

        build_wall = sum(parent_builds[k].get("wall_seconds", 0) for k in parent_builds)
        score_wall = time.monotonic() - start
        rss_raw = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        rss_bytes = rss_raw if sys.platform == "darwin" else rss_raw * 1024
        within_budgets = (build_wall <= EHQ_BUILD_BUDGET and score_wall <= EHQ_SCORE_BUDGET
                          and rss_bytes <= 16 * 2**30 and not (uses_dir / "ehq-stopped.json").exists())
        if not within_budgets:
            result["errors"]["budget"] = "registered build, scoring, or memory budget exceeded"

        verdict = decide_ehq_verdict(
            endpoint_cov, pooled_summary["referenced_positives"], raw_proj_ci, raw_pooled_ci, result["errors"]
        )
        passing_projects = [p for p in EHQ_PROJECTS if raw_proj_ci[p][0] > EHQ_THRESHOLD]

        result.update({
            "data_snapshot": {
                "digests": observed_digests,
                "tips": {p: cohort[p]["tip"] for p in EHQ_PROJECTS},
                "horizon_days": 180,
                "horizon_seconds": EHQ_HORIZON,
            },
            "toolchains": toolchains,
            "coverage": {
                "eligible_lean4_parents_180d": tot_elig,
                "juw28_ok_parents_180d": tot_j28,
                "dump_uses_ok_parents_180d": tot_ok,
                "parent_build_fraction": tot_ok / tot_elig if tot_elig else 0.0,
                "resolved_statement_endpoints": tot_res,
                "mapped_statement_endpoints": tot_map,
                "endpoint_coverage": endpoint_cov,
                "per_project": {
                    p: {
                        **cov_by_proj[p],
                        "endpoint_coverage": (cov_by_proj[p]["mapped_endpoints"] / cov_by_proj[p]["resolved_endpoints"]
                                              if cov_by_proj[p]["resolved_endpoints"] else 0.0),
                    } for p in EHQ_PROJECTS
                },
                "horizon_positive_endpoint_coverage": tot_hmap / tot_hres if tot_hres else None,
                "fallback_causes": dict(fallback_causes),
                "excluded_parents": excluded_parents,
                "parent_builds": parent_builds,
            },
            "pooled": pooled_summary,
            "per_project": per_proj_boot,
            "projects_passing_lower_1_5": passing_projects,
            "sorry_audit": {
                "pooled": pooled_sorry,
                "per_project": sorry_by_proj,
                "sorry_positive_witnesses": sorry_positive_witnesses,
                "sorry_free_enrichment": summarize_boot(clusters_sorry_free),
            },
            "sensitivities": {
                "equal_case_weighted": eq_summary,
                "all_referenced_numerator": all_ref_summary,
                "out_degree_tercile_matching": summarize_boot(clusters_outdeg),
                "strict_novel_mention_free": summarize_boot(clusters_strict),
                "unique_pairs_deduplicated": uniq_summary,
            },
            "sample_anticipated_positives": sample_positives,
            "bounds": {
                "total_build_seconds": build_wall,
                "scoring_wall_seconds": round(score_wall, 3),
                "peak_rss_bytes": rss_bytes,
                "within_budgets": within_budgets,
            },
            "gates": {
                "digests_ok": not bool(result["errors"]),
                "endpoint_coverage_ge_80pct": endpoint_cov >= EHQ_MIN_COVERAGE,
                "pooled_referenced_positives_ge_20": pooled_summary["referenced_positives"] >= EHQ_MIN_POSITIVES,
                "within_budgets": within_budgets,
            },
            "verdict": verdict,
        })

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(result["verdict"], json.dumps({
        "endpoint_coverage": result.get("coverage", {}).get("endpoint_coverage"),
        "pooled_ratio": result.get("pooled", {}).get("enrichment_ratio"),
        "pooled_ci95": result.get("pooled", {}).get("ci95"),
        "projects_passing": result.get("projects_passing_lower_1_5"),
        "errors": result["errors"],
    }), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--data", type=Path, default=ROOT / "mathgraph-data")
    b.add_argument("projects", nargs="*", default=list(PROJECTS))
    s = sub.add_parser("score")
    s.add_argument("--data", type=Path, default=ROOT / "mathgraph-data")
    s.add_argument("--out", type=Path, required=True)
    bp = sub.add_parser("build-parents")
    bp.add_argument("--data", type=Path, default=ROOT / "mathgraph-data")
    bp.add_argument("--retry-failed", action="store_true", help="rebuild FAILED parents after a mechanical fix")
    bp.add_argument("--network-failed-only", action="store_true", help="juw.28: retry only cache-get failures")
    bp.add_argument("--prereg", choices=("juw12", "juw28"), default="juw12")
    sp = sub.add_parser("score-parents")
    sp.add_argument("--data", type=Path, default=ROOT / "mathgraph-data")
    sp.add_argument("--out", type=Path, required=True)
    sp.add_argument("--prereg", choices=("juw12", "juw28"), default="juw12")
    bup = sub.add_parser("build-uses-parents")
    bup.add_argument("--data", type=Path, default=ROOT / "mathgraph-data")
    bup.add_argument("--uses-dir", type=Path, default=default_ehq_uses_dir())
    bup.add_argument("--retry-failed", action="store_true")
    ant = sub.add_parser("anticipate")
    ant.add_argument("--data", type=Path, default=ROOT / "mathgraph-data")
    ant.add_argument("--out", type=Path, required=True)
    ant.add_argument("--uses-dir", type=Path, default=default_ehq_uses_dir())
    args = parser.parse_args()
    if args.cmd in ("build-uses-parents", "anticipate"):
        prereg, protocol = EHQ_PREREG, EHQ_PROTOCOL
    elif args.cmd.endswith("-parents"):
        prereg, protocol = PARENT_PREREG, PARENT_PROTOCOL
    else:
        prereg, protocol = PREREG, PROTOCOL
    if getattr(args, "prereg", None) == "juw28":
        prereg, protocol = JUW28_PREREG, JUW28_PROTOCOL
    if hashlib.sha256(prereg.read_bytes()).hexdigest() != protocol:
        parser.error("registered protocol digest mismatch")
    if args.cmd == "build-uses-parents":
        build_uses_parents(args.data.resolve(), args.uses_dir.resolve(), args.retry_failed)
    elif args.cmd == "anticipate":
        anticipate(args.data.resolve(), args.out, args.uses_dir)
    elif args.cmd == "build-parents":
        build_parents(args.data.resolve(), args.retry_failed, args.network_failed_only)
    elif args.cmd == "score-parents":
        score_parents(args.data.resolve(), args.out)
    elif args.cmd == "build":
        total = time.monotonic() + TOTAL_BUDGET
        for project in args.projects:
            build_one(project, args.data.resolve(), total)
    else:
        score(args.data.resolve(), args.out)


if __name__ == "__main__":
    sys.exit(main())

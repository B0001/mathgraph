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
    args = parser.parse_args()
    prereg, protocol = (PARENT_PREREG, PARENT_PROTOCOL) if args.cmd.endswith("-parents") else (PREREG, PROTOCOL)
    if getattr(args, "prereg", None) == "juw28":
        prereg, protocol = JUW28_PREREG, JUW28_PROTOCOL
    if hashlib.sha256(prereg.read_bytes()).hexdigest() != protocol:
        parser.error("registered protocol digest mismatch")
    if args.cmd == "build-parents":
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

"""Build, check and query the pinned SqDriftFormal exact-name index (mathgraph-lnkk)."""

import argparse
from collections import Counter
from contextlib import suppress
import hashlib
import io
import json
import os
from pathlib import Path
import shlex
import signal
import subprocess
import sys
import tempfile
import time
import zipfile

from .. import index, leanast
from .temporal_elab import ROOT, dumper

REVISION = "34dd0958162611467b5e3eaf5f36bbf78ed72fa2"
PROTOCOL = ROOT / "sandbox-handoffs/sqdrift-lookup-prereg.md"
PROTOCOL_SHA = "b59fe9d8e461af3e1c946af1b5e8e7a4f545c88386971b0518360229f5d1e635"
MANIFEST_SHA = "4bc7bf8f8d247fa81c03cb9b5df4d74804464a3edce74967f5e8735849f49d70"
DUMPER_SHA = "ed3b008926845ce65c4f9f99754a71b484f49aed37fef4506a1c4f4fc927acfc"
TOOLCHAIN = "leanprover/lean4:v4.37.0-rc2"
PROJECT = "SqDriftFormal"
HIT = "SqDriftFormal.Hybrid.sqdrift_reference_state_bound"
MISS = "SqDriftFormal.Hybrid.sqdrift_concrete_error_bound"
HIT_MODULE = "SqDriftFormal.Hybrid.ErrorBudget"
PARAMETERS = dict(holdout_frac=0.0, pmi_holdout_frac=0.0, seed=0)
LIMITS = dict(wall_seconds=10800, rss_bytes=16 * 2**30, scratch_bytes=20 * 2**30)


class Mismatch(ValueError):
    def __init__(self, check, expected, observed, **location):
        self.witness = dict(check=check, expected=expected, observed=observed, **location)
        super().__init__(check)


def distinct_fields(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate field")
    return obj


def filter_project(raw, dest, counts):
    """Validate even imported rows before the permissive leanast converter."""
    counts.update(exported=0, project=0)
    with raw.open("rb") as src, dest.open("wb") as out:
        for number, line in enumerate(src, 1):
            try:
                row = json.loads(line.decode("utf-8"), object_pairs_hook=distinct_fields)
                if (not isinstance(row, dict) or row.keys() != {"name", "module", "type", "kind"}
                        or not all(isinstance(v, str) and v.strip() for v in row.values())
                        or row["kind"] not in leanast.KIND_MAP):
                    raise ValueError("invalid declaration schema")
                for value in row.values():
                    value.encode("utf-8")  # reject unpaired surrogates in JSON escapes
            except ValueError as exc:
                raise Mismatch("raw declaration", "valid DumpDecls row", line.hex(),
                               line=number, encoding="hex", error=str(exc)) from exc
            counts["exported"] += 1
            if row["module"].partition(".")[0] == PROJECT:
                out.write(line)
                counts["project"] += 1


def by_name(rows, source):
    table = {}
    for row in rows:
        if not isinstance(row, dict) or not all(
                isinstance(row.get(k), str) and row[k].strip()
                for k in ("name", "kind", "module", "head")):
            raise Mismatch(source, "nonblank name, kind, module and head", row)
        name = row["name"]
        if name in table:
            raise Mismatch(f"duplicate in {source}", "one row", [table[name], row], name=name)
        table[name] = row
    return table


def load_index(directory):
    return by_name(index.load(directory)["rows"], "index")


def lookup(table, name):
    """Return the scanner declaration for this exact, case-sensitive name."""
    row = table.get(name)
    if row is not None:
        return {key: row[key] for key in ("name", "module", "kind", "head")}
    return None


def oracle(raw):
    # Separate pass over the unfiltered dump. Do not use the scanner or index rows.
    with raw.open(encoding="utf-8") as src:
        for line in src:
            d = json.loads(line)
            module, kind, name = d["module"], d["kind"], d["name"]
            if module != PROJECT and not module.startswith(PROJECT + "."):
                continue
            if kind in {"ctor", "rec", "quot"}:
                continue
            typ = " ".join(d["type"].split())
            head = f"{kind} {name.rpartition('.')[2]} : {typ}"
            yield dict(name=name, module=module, kind=kind, head=head)


def verify(raw, table, counts):
    expected = by_name(oracle(raw), "eligible export")
    counts.update(eligible=len(expected), indexed=len(table), verified=0,
                  modules=dict(Counter(d["module"] for d in expected.values())),
                  kinds=dict(Counter(d["kind"] for d in expected.values())))
    for name in sorted(expected.keys() | table.keys()):
        actual = lookup(table, name)
        if expected.get(name) != actual:
            raise Mismatch("exact lookup", expected.get(name), actual, name=name)
        counts["verified"] += 1

    hit, miss = lookup(table, HIT), lookup(table, MISS)
    if hit is None or (hit["kind"], hit["module"]) != ("theorem", HIT_MODULE):
        raise Mismatch("required theorem", dict(name=HIT, kind="theorem", module=HIT_MODULE), hit)
    if miss is not None:
        raise Mismatch("required miss", None, miss, name=MISS)
    return {HIT: dict(kind=hit["kind"], module=hit["module"]), MISS: None}


def build_index(raw, work, dest, counts):
    project, scanner = work / "project.jsonl", work / "scanner.jsonl"
    filter_project(raw, project, counts)
    counts["converted"] = leanast.to_index_rows(project, scanner)
    index.build(scanner, dest, **PARAMETERS)
    return verify(raw, load_index(dest), counts)


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(2**20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def output(cwd, *args):
    return subprocess.check_output(args, cwd=cwd, text=True).strip()


class Budget:
    """Sample the runner and each isolated command's entire process group."""

    def __init__(self, scratch, report):
        self.scratch = scratch
        self.start = time.monotonic()
        self.last_disk = None
        self.peak = report["sampled_peaks"] = dict(rss_bytes=0, scratch_bytes=0)
        self.commands = report["commands"]

    def check(self, group=None):
        processes = output(self.scratch, "ps", "-axo", "pid=,pgid=,rss=")
        rss = sum(int(kb) * 1024 for pid, pg, kb in map(str.split, processes.splitlines())
                  if int(pid) == os.getpid() or int(pg) == group)
        self.peak["rss_bytes"] = max(self.peak["rss_bytes"], rss)
        if group is None or self.last_disk is None or time.monotonic() - self.last_disk >= 10:
            # Temporary files can disappear during du. Require a clean reading at stage boundaries.
            du = subprocess.run(["du", "-sk", self.scratch], capture_output=True, text=True)
            if group is None or not du.stdout:
                du.check_returncode()
            disk = int(du.stdout.split()[0]) * 1024
            self.peak["scratch_bytes"] = max(self.peak["scratch_bytes"], disk)
            self.last_disk = time.monotonic()
        self.peak["wall_seconds"] = round(time.monotonic() - self.start, 3)
        for key, limit in LIMITS.items():
            if self.peak[key] >= limit:
                raise TimeoutError(f"{key} limit reached")

    def run(self, cwd, args):
        cmd = shlex.join(args).replace(str(ROOT), "$ROOT")
        self.commands.append(cmd)
        print(cmd, flush=True)
        log = self.scratch / "command.log"
        env = dict(os.environ, LEAN_NUM_THREADS="1", XDG_CACHE_HOME=str(self.scratch / "cache"))
        with log.open("wb") as stream, subprocess.Popen(
                args, cwd=cwd, env=env, stdout=stream, stderr=subprocess.STDOUT,
                start_new_session=True) as process:
            try:
                while process.poll() is None:
                    self.check(process.pid)
                    with suppress(subprocess.TimeoutExpired):
                        process.wait(timeout=1)
            finally:
                if process.poll() is None:
                    with suppress(ProcessLookupError):
                        os.killpg(process.pid, signal.SIGKILL)
        self.check()
        if process.returncode:
            tail = log.read_text(errors="replace")[-3000:]
            raise RuntimeError(f"{cmd} exited {process.returncode}: {tail}")


def check_packages(packages, pins):
    for name, revision in pins.items():
        path = packages / name
        if (output(path, "git", "rev-parse", "HEAD") != revision
                or output(path, "git", "status", "--porcelain")):
            raise ValueError(f"dirty or incorrectly pinned dependency: {name}")


def extract(scratch, budget, report):
    archive = ["git", "archive", "--format=zip", REVISION, "sqdrift"]
    report["commands"].append(shlex.join(archive))
    with zipfile.ZipFile(io.BytesIO(subprocess.check_output(archive, cwd=ROOT))) as src:
        src.extractall(scratch)
    work = scratch / "sqdrift"
    manifest = work / "lake-manifest.json"
    report["manifest_sha256"] = sha256(manifest)
    report["toolchain"] = (work / "lean-toolchain").read_text().strip()
    if report["manifest_sha256"] != MANIFEST_SHA or report["toolchain"] != TOOLCHAIN:
        raise ValueError("wrong manifest or Lean pin")
    report["lean_version"] = output(work, "lean", "--version")
    if "version 4.37.0-rc2," not in report["lean_version"]:
        raise ValueError("wrong Lean version")
    pins = {p["name"]: p["rev"] for p in json.loads(manifest.read_text())["packages"]}
    report["dependencies"] = pins
    packages = work / ".lake/packages"
    packages.parent.mkdir()
    flags = "-cRp" if sys.platform == "darwin" else "-a"
    budget.run(work, ["cp", flags, str(ROOT / "sqdrift/.lake/packages"), ".lake/packages"])
    check_packages(packages, pins)
    budget.run(work, ["lake", "build", PROJECT])
    script = work / "DumpLookup.lean"
    script.write_text(dumper([PROJECT]), encoding="utf-8")
    report["dumper_sha256"] = sha256(script)
    if report["dumper_sha256"] != DUMPER_SHA:
        raise ValueError("generated dumper drifted from the pinned revision")
    budget.run(work, ["lake", "env", "lean", script.name])
    if sha256(manifest) != MANIFEST_SHA:
        raise ValueError("manifest changed during build")
    check_packages(packages, pins)
    return work / "decls_elab.jsonl"


def build_verify(out, report_path):
    if out.exists():
        raise FileExistsError(f"choose a fresh index destination: {out}")
    out.parent.mkdir(parents=True, exist_ok=True)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report = dict(bead="mathgraph-lnkk", source_revision=REVISION,
                  runner_revision=output(ROOT, "git", "rev-parse", "HEAD"),
                  runner_sha256=sha256(Path(__file__)), parameters=PARAMETERS,
                  limits=LIMITS, lean_num_threads=1, counts={}, verdict="INCONCLUSIVE",
                  commands=[shlex.join(["uv", "run", "python", "-m", __spec__.name, *sys.argv[1:]])])
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        scratch = Path(tmp).resolve()
        budget = Budget(scratch, report)
        try:
            report["protocol_sha256"] = sha256(PROTOCOL)
            if report["protocol_sha256"] != PROTOCOL_SHA:
                raise ValueError("preregistration digest mismatch")
            raw = extract(scratch, budget, report)
            report["dump_sha256"] = sha256(raw)
            dest = scratch / "index"
            report["probes"] = build_index(raw, scratch, dest, report["counts"])
            report["index_sha256"] = sha256(dest / "index.pkl.gz")
            budget.check()
            raw.rename(dest / raw.name)
            dest.rename(out)
            report["verdict"] = "PASS"
        except Mismatch as exc:
            report.update(verdict="FAIL", witness=exc.witness)
        except (OSError, ValueError, RuntimeError, AssertionError, subprocess.CalledProcessError) as exc:
            report["error"] = str(exc)
        report["sampled_peaks"]["wall_seconds"] = round(time.monotonic() - budget.start, 3)
        report_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("build-verify")
    build.add_argument("--revision", choices=[REVISION], required=True)
    build.add_argument("--out", type=Path, required=True)
    build.add_argument("--report", type=Path, required=True)
    query = commands.add_parser("lookup")
    query.add_argument("--index", type=Path, required=True)
    query.add_argument("name")
    args = parser.parse_args()
    if args.command == "lookup":
        row = lookup(load_index(args.index), args.name)
        print(json.dumps(row, ensure_ascii=False))
        return int(row is None)
    report = build_verify(args.out, args.report)
    print(report["verdict"], args.report)
    return {"PASS": 0, "FAIL": 1, "INCONCLUSIVE": 2}[report["verdict"]]


if __name__ == "__main__":
    sys.exit(main())

"""Measure juw.30 recall only on the recorded paths that use standard axioms."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import resource
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

import numpy as np

from . import elab_sig_ablation as ablation
from . import witness_axioms
from .temporal_queue import queue_metrics

ROOT = ablation.ROOT
PROTOCOL = "157fad149891283de286eb6d99594430a64921da5251b57f1345231bab7e4d2a"
BASELINE_SHA256 = "22687aae26a9b032a246f3962edea99a1cb0ed91fe10c5e21992859b9e9b785a"
ARMS = {"M1_scan", "M1_elab", "M1_elab_proof"}
STATUSES = {"standard_axioms_only", "uses_sorry", "uses_other_axiom"}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def witness_keys(rows):
    keyed = {}
    for row in rows:
        pair = tuple(sorted((row["used"], row["user"])))
        if pair in keyed:
            raise ValueError(f"duplicate blueprint pair {pair}")
        keyed[pair] = row
    return keyed


def load_witness_status(path):
    audit = json.loads(path.read_text())
    if (audit["verdict"] != "VERIFIED" or audit["protocol_sha256"] != witness_axioms.PROTOCOL
            or audit["witness_paths_sha256"] != witness_axioms.PATHS):
        raise ValueError("complete juw.32 verification is required")
    selected = witness_axioms.select_paths()
    if set(r["project"] for r in audit["paths"]) != set(selected):
        raise ValueError("project mismatch in juw.32 paths")
    statuses = {}
    for project, rows in selected.items():
        expected = witness_keys(rows)
        actual = witness_keys(r for r in audit["paths"] if r["project"] == project)
        if actual.keys() != expected.keys():
            raise ValueError(f"juw.32 path coverage mismatch in {project}")
        if any(actual[k]["lean_path"] != expected[k]["lean_path"] or actual[k]["status"] not in STATUSES for k in actual):
            raise ValueError(f"witness or status mismatch in {project}")
        statuses[project] = {pair: r["status"] for pair, r in actual.items()}
    return statuses


def recall_for_eligible(scores, indices):
    if not len(indices):
        return None
    eligible = np.zeros(len(scores))
    eligible[indices] = 1
    return queue_metrics(scores, eligible)["recall@50"]


def contrast(metrics, a, b):
    deltas = {p: values[a] - values[b] for p, values in metrics.items() if values[a] is not None}
    return {"delta": float(np.mean(list(deltas.values()))), "ci": ablation.bootstrap_ci(deltas.values()),
            "per_project": deltas}


def study(data, audit_path, result):
    prereg = ROOT / "sandbox-handoffs/mathgraph-juw.33-prereg.md"
    baseline_path = ROOT / "results/mathgraph-juw.30.json"
    if (digest(prereg) != PROTOCOL or digest(baseline_path) != BASELINE_SHA256
            or digest(ablation.PREREG) != ablation.PREREG_SHA256):
        raise ValueError("preregistered input digest mismatch")
    baseline = json.loads(baseline_path.read_text())
    statuses = load_witness_status(audit_path)
    result["digests"] = {"protocol": PROTOCOL, "baseline": BASELINE_SHA256, "axiom_audit": digest(audit_path)}
    counts = {p: dict(Counter(states.values())) for p, states in statuses.items()}
    result["project_counts"] = counts
    eligible = [c.get("standard_axioms_only", 0) for c in counts.values()]
    if sum(eligible) < 50 or sum(n >= 10 for n in eligible) < 3:
        raise ValueError("eligible witness coverage is below the registered gate")

    metrics = {p: {} for p in statuses}

    def observe(project, arm, indices, pairs, scores):
        if arm not in ARMS:
            return
        if set(pairs) != statuses[project].keys():
            raise ValueError(f"held-out ranking does not match witness keys for {project}")
        eligible = np.array([statuses[project][pair] == "standard_axioms_only" for pair in pairs], dtype=bool)
        metrics[project][arm] = recall_for_eligible(scores, indices[eligible])

    with TemporaryDirectory() as tmp:
        reproduced = Path(tmp) / "juw.30.json"
        ablation.run_study(data, reproduced, observe_ranking=observe)
        replay = json.loads(reproduced.read_text())
    for field in ("digests", "projects", "audit", "verdict", "primary", "metrics", "reported"):
        if baseline[field] != replay.get(field):
            raise ValueError(f"juw.30 rerun disagreement in {field}")
    if any(set(values) != ARMS for values in metrics.values()):
        raise ValueError("ranking replay omitted a required arm")
    primary = contrast(metrics, "M1_elab", "M1_scan")
    result.update(baseline_reproduced=True, recall_at_50=metrics, primary=primary,
                  proof_contrast=contrast(metrics, "M1_elab_proof", "M1_elab"),
                  verdict="SURVIVE" if primary["delta"] >= 0.03 and primary["ci"][0] > 0 else "KILL")


def timeout(_number, _frame):
    raise TimeoutError("registered 120-second limit exhausted")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "mathgraph-data")
    parser.add_argument("--audit", type=Path, default=ROOT / "results/mathgraph-juw.32.json")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    start = time.monotonic()
    result = {"verdict": "INCONCLUSIVE", "protocol_sha256": PROTOCOL,
              "source_revision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()}
    signal.signal(signal.SIGALRM, timeout)
    signal.alarm(120)
    try:
        study(args.data.resolve(), args.audit, result)
    except (OSError, ValueError, KeyError, MemoryError, np.linalg.LinAlgError, subprocess.CalledProcessError) as exc:
        result.update(verdict="INCONCLUSIVE", error=f"{type(exc).__name__}: {exc}")
    finally:
        signal.alarm(0)
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == "darwin" else 1024)
    if rss > 4 * 2**30:
        result.update(verdict="INCONCLUSIVE", error="registered 4 GiB process RSS exceeded")
    result.update(wall_seconds=time.monotonic() - start, peak_rss_bytes=rss)
    args.out.write_text(json.dumps(result, indent=2) + "\n")
    print(result["verdict"], result.get("error", result.get("primary")))
    return result["verdict"] == "INCONCLUSIVE"


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Run the preregistered wkg.44 experiment from the frozen blueprint export."""
import hashlib
import json
import os
from pathlib import Path
import platform
import random
import resource
import signal
import subprocess
import sys
import time

import networkx as nx
import numpy as np

from mathgraph.discovery.ablation_bench import PROJECTS
from study import (COLUMNS, RATES, SEEDS, SIZE, UNITS, held_out, measure, minimized_pair,
                   neighborhoods, partial_correlation, rewire)
from test_oracle import run_checks

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
INPUT = "56c0388838ff83d3624ca31669d99452eebb195172133c1e7dbb35184d49cdb4"
PROTOCOL = "270a83f135ccf0dae28893829687e604f332f3913d4fe53def8340d174f1cb00"
MEMORY = 4 * 1024**3
SECONDS = 1500
COMMAND = ('MATHGRAPH_DATA="$PWD/mathgraph-data" '
           'MATHGRAPH_ARTIFACT_DIR="$PWD/.gc/artifacts/mathgraph-wkg.44/local" '
           'uv run python experiments/cloud50/wkg-44/run.py')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def peak_rss():
    size = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return size if sys.platform == "darwin" else size * 1024


def check_memory():
    if peak_rss() > MEMORY:
        raise MemoryError("4 GiB RSS budget exceeded")


def graph_from_record(record, n, m):
    nodes, edges = record["nodes"], record["edges"]
    graph = nx.DiGraph()
    graph.add_nodes_from(nodes)
    graph.add_edges_from(edges)
    if (len(nodes) != n or len(set(nodes)) != n or len(graph) != n or len(edges) != m
            or graph.number_of_edges() != m or not nx.is_directed_acyclic_graph(graph)):
        raise ValueError("invalid frozen graph counts, endpoints, uniqueness or acyclicity")
    return graph


def collect(graph, name, report, result, stream):
    rows = []
    for root, unit in neighborhoods(graph, name, report):
        null, swaps = rewire(unit, random.Random(f"wkg44/null/{name}/{root}"))
        observed, control = measure(unit), measure(null)
        row = dict(project=name, root=root, nodes=sorted(unit), authored=observed, control=control,
                   accepted_swaps=swaps)
        if result["reversal_witness"] is None:
            witness = minimized_pair(unit, null)
            if witness:
                result["reversal_witness"] = dict(project=name, root=root, **witness)
        stream.write(json.dumps(row, separators=(",", ":"), allow_nan=False) + "\n")
        rows.append(row)
        report["units"] += 1
        report["mask_evaluations"] += 2 * len(SEEDS) * len(RATES)
        check_memory()
    return rows


def summarize(rows):
    summary = {}
    for arm in ("authored", "control"):
        data = dict(partial=partial_correlation(rows, arm))
        if rows:
            data.update(mean_H=float(np.mean([r[arm]["H"] for r in rows])),
                        mean_F=float(np.mean([r[arm]["F"] for r in rows])),
                        mean_F_by_rate=np.mean([r[arm]["F_by_rate"] for r in rows], axis=0).tolist())
        summary[arm] = data
    if rows:
        summary["authored_minus_control"] = {
            key: summary["authored"][key] - summary["control"][key] for key in ("mean_H", "mean_F")}
    summary["changed_controls"] = sum(r["authored"]["edges"] != r["control"]["edges"] for r in rows)
    summary["accepted_swaps"] = sum(r["accepted_swaps"] for r in rows)
    summary["proposals"] = sum(20 * len(r["authored"]["edges"]) for r in rows)
    return summary


def score(result, output):
    result["protocol_sha256"] = digest(HERE / "preregistration.md")
    if result["protocol_sha256"] != PROTOCOL:
        raise ValueError("protocol checksum mismatch")
    if not __debug__:
        raise ValueError("oracle checks require assertions enabled")
    result["oracles"] = run_checks()
    path = Path(os.environ.get("MATHGRAPH_DATA", ROOT / "mathgraph-data")) / "cloud50-wkg/blueprints.json"
    result["input_sha256"] = digest(path)
    if result["input_sha256"] != INPUT:
        raise ValueError("frozen input checksum mismatch")
    records = json.loads(path.read_bytes())["projects"]
    if set(records) != set(result["projects"]):
        raise ValueError("frozen project set mismatch")

    units = {}
    with (output / "units.jsonl").open("w") as stream:
        for name, n, m in PROJECTS:
            report = result["projects"][name]
            record = records[name]
            graph = graph_from_record(record, n, m)
            report.update(nodes=n, arcs=m, commit=record["commit"], tex_sha256=record["tex_sha256"])
            units[name] = collect(graph, name, report, result, stream)
            report.update(summarize(units[name]))
            report["unvisited_roots"] = n - report["roots_visited"]
            report["complete"] = True
    result["units_sha256"] = digest(output / "units.jsonl")
    eligible = [name for name, p in result["projects"].items() if p["authored"]["partial"]["r"] is not None]
    positive = [name for name in eligible if result["projects"][name]["authored"]["partial"]["r"] > 0]
    result.update(eligible_projects=eligible, positive_projects=positive)
    if len(eligible) < 4:
        raise ValueError(f"only {len(eligible)} eligible projects")
    predictions = {}
    folds = {}
    for name in eligible:
        train = [r for other in eligible if other != name for r in units[other]]
        fold, pred = held_out(train, units[name])
        folds[name] = fold
        predictions[name] = dict(roots=[r["root"] for r in units[name]], **pred)
    result["folds"] = folds
    pred_path = output / "predictions.json"
    pred_path.write_text(json.dumps(predictions, allow_nan=False) + "\n")
    result["predictions_sha256"] = digest(pred_path)
    macro = {m: float(np.mean([f[m]["mae"] for f in folds.values()])) for m in ("baseline", "augmented")}
    result["macro_mae"] = macro
    if not macro["baseline"]:
        raise ValueError("zero macro baseline MAE")
    improvement = 1 - macro["augmented"] / macro["baseline"]
    result.update(relative_improvement=improvement, sign_gate=len(positive) >= 4,
                  mae_gate=improvement >= 0.10)
    result["verdict"] = "PASS" if result["sign_gate"] and result["mae_gate"] else "KILL"


def main():
    started = time.monotonic()
    out = Path(os.environ.get("MATHGRAPH_ARTIFACT_DIR", ROOT / ".gc/artifacts/mathgraph-wkg.44/local"))
    out.mkdir(parents=True, exist_ok=True)
    result = dict(verdict="INCONCLUSIVE", bead="mathgraph-wkg.44", command=COMMAND,
                  reversal_witness=None, projects={name: dict(units=0, short=0, duplicate=0,
                    roots_visited=0, mask_evaluations=0, complete=False) for name, _, _ in PROJECTS},
                  settings=dict(neighborhood_size=SIZE, max_units_per_project=UNITS, seeds=list(SEEDS),
                                rates_percent=RATES, proposals_per_arc=20, baseline_columns=COLUMNS,
                                required_positive_projects=4, required_mae_improvement=0.10,
                                wall_seconds=SECONDS, memory_bytes=MEMORY),
                  versions=dict(python=platform.python_version(), networkx=nx.__version__,
                                numpy=np.__version__, platform=platform.platform()))

    def timeout(*_):
        raise TimeoutError("25-minute budget exhausted")

    signal.signal(signal.SIGALRM, timeout)
    signal.alarm(SECONDS)
    try:
        _, hard = resource.getrlimit(resource.RLIMIT_AS)
        cap = MEMORY if hard == resource.RLIM_INFINITY else min(MEMORY, hard)
        try:
            resource.setrlimit(resource.RLIMIT_AS, (cap, hard))
            result["address_space_limit"] = cap
        except (OSError, ValueError) as exc:
            result["address_space_limit"] = f"peak RSS monitored: {exc}"
        result["checkout"] = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"],
                                                      text=True).strip()
        score(result, out)
        check_memory()
    except Exception as exc:
        import traceback
        result.update(verdict="INCONCLUSIVE", error=f"{type(exc).__name__}: {exc}")
        (out / "error.log").write_text(traceback.format_exc())
    finally:
        signal.alarm(0)
    result.update(seconds=round(time.monotonic() - started, 4), peak_rss_bytes=peak_rss())
    report = json.dumps(result, indent=2, allow_nan=False) + "\n"
    (out / "run.log").write_text(report)
    (HERE / "result.json").write_text(report)
    print(result["verdict"], result.get("error", ""), result.get("macro_mae", {}))
    return int(result["verdict"] == "INCONCLUSIVE")


if __name__ == "__main__":
    sys.exit(main())

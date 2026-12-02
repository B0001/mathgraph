"""Replay Lean certificates and audit their individual effect on blueprint reachability."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

import networkx as nx

from .lean_certified import PROTOCOL as LABEL_PROTOCOL, is_aux
from .proof_type_semantics import collect_project_inputs, witness_path
from .temporal_elab import PROJECTS

ROOT = Path(__file__).resolve().parents[2]
ID = "mathgraph-juw.29"
PROTOCOL = "34d215cbfc1f0aa97efd8040fa03eabc318c314912cc670d8c8c360400a81695"


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def impact(prerequisite, statement, predecessors, successors):
    """Classify adding prerequisite → statement in a DAG and count new strict relations."""
    if statement in successors[prerequisite]:
        return "already_reachable", 0
    if prerequisite in successors[statement]:
        return "cycle_forming", None
    upstream = predecessors[prerequisite] | {prerequisite}
    downstream = successors[statement] | {statement}
    return "extends_reachability", sum(len(downstream - successors[node]) for node in upstream)


def replay_row(row, info, predecessors, successors):
    user, used = row["user"], row["used"]
    source, target = row["using_decl"], row["used_decl"]
    graph, mapped, uses = info["graph"], info["mapped"], info["uses"]
    if (user == used or row["tip"] != info["tip"] or graph.has_edge(user, used) or graph.has_edge(used, user)
            or not mapped[user].isdisjoint(mapped[used]) or source not in mapped[user] or target not in mapped[used]):
        raise ValueError(f"invalid certificate endpoints: {row}")
    for references in (info["stmt"], info["proof"]):
        if used in references.get(user, ()) or user in references.get(used, ()):
            raise ValueError(f"certificate pair has an excluded mention: {row}")
    if (row["using_module"], row["used_module"]) != (info["dump"][source]["module"], info["dump"][target]["module"]):
        raise ValueError(f"certificate modules disagree with the dump: {row}")
    path = witness_path(source, target, uses)
    if (len(path) < 2 or path[0] != source or path[-1] != target or not all(is_aux(n) for n in path[1:-1])
            or not all(b in uses.get(a, ()) for a, b in zip(path, path[1:]))):
        raise ValueError(f"unverifiable Lean reference path: {row}")
    classification, gain = impact(used, user, predecessors, successors)
    verified = {**row, "lean_path": path, "class": classification, "new_ordered_pairs": gain,
                "exact_using_name": source in info["sigs"][user][0], "exact_used_name": target in info["sigs"][used][0],
                "using_title": info["blocks"][user].title, "used_title": info["blocks"][used].title}
    if classification == "cycle_forming":
        verified["opposing_blueprint_path"] = nx.shortest_path(graph, user, used)
    return verified


def audit(data, result):
    prereg = ROOT / f"sandbox-handoffs/{ID}-prereg.md"
    original = ROOT / "results/mathgraph-juw.24.json"
    certs = original.with_name("mathgraph-juw.24-certified.jsonl")
    if sha256(prereg) != PROTOCOL:
        raise ValueError("audit protocol digest mismatch")
    original_result = json.loads(original.read_text())
    if original_result["protocol_sha256"] != LABEL_PROTOCOL or set(original_result["projects"]) != set(PROJECTS):
        raise ValueError("expected complete juw.24 output for the original protocol")
    result["digests"] = {str(p.relative_to(ROOT)): sha256(p) for p in (prereg, original, certs)}
    with certs.open() as handle:
        rows = list(map(json.loads, handle))
    if set(r["project"] for r in rows) - PROJECTS.keys():
        raise ValueError("unexpected project in certificate list")

    graphs, replayed, projects = {}, [], {}
    for project, (_, tip, _) in PROJECTS.items():
        info = collect_project_inputs(data, project)
        original_project = original_result["projects"][project]
        if tip != info["tip"] or tip != original_project["tip"] or info["uses_sha256"] != original_result["builds"][project]["sha256"]:
            raise ValueError(f"tip or dump digest disagreement for {project}")
        graph = graphs[project] = info["graph"]
        if not nx.is_directed_acyclic_graph(graph):
            raise ValueError(f"authored uses graph is cyclic for {project}")
        predecessors = {n: nx.ancestors(graph, n) for n in graph}
        successors = {n: nx.descendants(graph, n) for n in graph}
        mine = [replay_row(row, info, predecessors, successors) for row in rows if row["project"] == project]
        keys = {frozenset((row["user"], row["used"])) for row in mine}
        if len(mine) != len(keys) or len(mine) != original_project["certified"]:
            raise ValueError(f"duplicate pair or certificate count disagreement for {project}")
        replayed.extend(mine)
        projects[project] = {"tip": tip, "dump_sha256": info["uses_sha256"],
                             "blueprint_nodes": len(graph), "blueprint_edges": graph.size(),
                             "reachable_pairs": sum(map(len, successors.values())), "certificates": len(mine),
                             "classes": dict(Counter(r["class"] for r in mine)),
                             "auxiliary_witnesses": sum(len(r["lean_path"]) > 2 for r in mine),
                             "exact_name_at_both_ends": sum(r["exact_using_name"] and r["exact_used_name"] for r in mine),
                             "extensions_in_top_50": {arm: sum(r["class"] == "extends_reachability" and r[f"rank_{arm}"] <= 50
                                                                for r in mine) for arm in ("M0", "MT", "M1")}}
    extensions = (r for r in replayed if r["class"] == "extends_reachability")
    top = sorted(extensions, key=lambda r: (-r["new_ordered_pairs"], r["project"], r["used"], r["user"]))[:5]
    for row in top:
        graph = graphs[row["project"]].copy()
        graph.add_edge(row["used"], row["user"])
        exact = nx.transitive_closure_dag(graph).size() - projects[row["project"]]["reachable_pairs"]
        if exact != row["new_ordered_pairs"]:
            raise ValueError(f"reachability oracle disagrees on {row}")
    result.update(projects=projects, certificates=replayed, checked_largest_extensions=top, verdict="VERIFIED")


def timeout(_number, _frame):
    raise TimeoutError("registered 15-minute budget exhausted")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "mathgraph-data")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    start = time.monotonic()
    result = {"verdict": "INCONCLUSIVE", "protocol_sha256": PROTOCOL,
              "source_revision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()}
    signal.signal(signal.SIGALRM, timeout)
    signal.alarm(15 * 60)
    try:
        audit(args.data.resolve(), result)
    except (OSError, ValueError, KeyError, MemoryError, subprocess.CalledProcessError) as exc:
        result.update(verdict="INCONCLUSIVE", error=f"{type(exc).__name__}: {exc}")
    finally:
        signal.alarm(0)
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == "darwin" else 1024)
    if rss > 4 * 2**30:
        result.update(verdict="INCONCLUSIVE", error="registered 4 GiB process RSS exceeded")
    result.update(wall_seconds=time.monotonic() - start, peak_rss_bytes=rss)
    args.out.write_text(json.dumps(result, indent=2) + "\n")
    print(result["verdict"], result.get("error", {p: x["classes"] for p, x in result.get("projects", {}).items()}))
    return result["verdict"] != "VERIFIED"


if __name__ == "__main__":
    raise SystemExit(main())

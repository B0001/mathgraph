#!/usr/bin/env python3
"""Run the preregistered frozen-blueprint diamond comparison."""
import gzip
import hashlib
import json
import os
import platform
import random
import resource
import signal
import statistics
import subprocess
import time
from collections import Counter
from importlib.metadata import version
from itertools import combinations
from pathlib import Path

HERE = Path(__file__).resolve().parent
INPUT = "cloud50-wkg/blueprints.json"
INPUT_SHA = "56c0388838ff83d3624ca31669d99452eebb195172133c1e7dbb35184d49cdb4"
PROTOCOL_SHA = "2ad2e52395aa0c36ac33a6192500c5265facf1b84ce008b0ea1d6a19a8dcce42"
COMMAND = "OPENBLAS_NUM_THREADS=1 uv run --locked python experiments/cloud50/wkg-21/run.py"
SETTINGS = {
    "chains": 64, "seed": "project:model:index, index 0..63",
    "proposals_per_edge": 50, "checkpoint_proposals_per_edge": 25,
    "minimum_swaps_per_edge": 2, "maximum_edge_retention": 0.6,
    "maximum_median_retention_drift": 0.05, "minimum_distinct": 32,
    "triangle_tolerance": "max(2, T // 20)", "wedge_tolerance": 0,
    "percentile": "nearest rank 95%", "projects_required": 4,
    "seconds": 1500, "address_space_bytes": 4 * 1024**3,
}


class Graph:
    def __init__(self, n, edges):
        self.edges = list(edges)
        self.out = [set() for _ in range(n)]
        self.inc = [set() for _ in range(n)]
        self.adj = [set() for _ in range(n)]
        for a, b in self.edges:
            self.add(a, b)
        self.triangles = sum(len(self.adj[a] & self.adj[b]) for a, b in self.edges) // 3

    def add(self, a, b):
        self.out[a].add(b)
        self.inc[b].add(a)
        self.adj[a].add(b)
        self.adj[b].add(a)

    def remove(self, a, b):
        self.out[a].remove(b)
        self.inc[b].remove(a)
        self.adj[a].remove(b)
        self.adj[b].remove(a)

    def reaches(self, start, target):
        todo = [start]
        seen = {start}
        while todo:
            node = todo.pop()
            if target in self.out[node]:
                return True
            for child in self.out[node] - seen:
                seen.add(child)
                todo.append(child)
        return False

    def swap(self, i, j, band):
        a, b = self.edges[i]
        c, d = self.edges[j]
        if a == c or b == d or a == d or c == b or d in self.out[a] or b in self.out[c]:
            return "invalid"

        triangles = self.triangles - len(self.adj[a] & self.adj[b])
        self.remove(a, b)
        triangles -= len(self.adj[c] & self.adj[d])
        self.remove(c, d)

        # A path from d to a would make the first new edge cyclic. Check the
        # second edge with the first present, so cycles using both are caught.
        if self.reaches(d, a):
            reason = "cycle"
        else:
            triangles += len(self.adj[a] & self.adj[d])
            self.add(a, d)
            if self.reaches(b, c):
                reason = "cycle"
            else:
                triangles += len(self.adj[c] & self.adj[b])
                if band is None or band[0] <= triangles <= band[1]:
                    self.add(c, b)
                    self.edges[i], self.edges[j] = (a, d), (c, b)
                    self.triangles = triangles
                    return "accepted"
                reason = "triangle"
            self.remove(a, d)

        self.add(a, b)
        self.add(c, d)
        return reason

    def degrees(self):
        return [(len(i), len(o)) for i, o in zip(self.inc, self.out)]

    def wedges(self):
        degrees = self.degrees()
        return {
            "in_stars": sum(i * (i - 1) // 2 for i, _ in degrees),
            "out_stars": sum(o * (o - 1) // 2 for _, o in degrees),
            "paths": sum(i * o for i, o in degrees),
        }

    def diamonds(self):
        count = 0
        for u, children in enumerate(self.out):
            for a, b in combinations(children, 2):
                ends = self.out[a] & self.out[b]
                if not ends or b in self.adj[a]:
                    continue
                if self.out[a] & self.inc[b] or self.out[b] & self.inc[a]:
                    continue
                count += len(ends)
        return count

    def snapshot(self, authored):
        return {"retained_edges": sum(edge in authored for edge in self.edges),
                "triangles": self.triangles, "diamonds": self.diamonds()}


def sample(project, model, names, edges, band, evidence):
    authored = set(edges)
    size = len(edges)
    unique = {}
    changes = []
    outcomes = Counter()
    qualified = 0
    checkpoints = []
    for seed in range(SETTINGS["chains"]):
        graph = Graph(len(names), edges)
        rng = random.Random(f"{project}:{model}:{seed}")
        counts = Counter()
        slots = range(size)
        for _ in range(SETTINGS["checkpoint_proposals_per_edge"] * size):
            i, j = rng.sample(slots, 2)
            counts[graph.swap(i, j, band)] += 1
        middle = graph.snapshot(authored)
        first_half_accepted = counts["accepted"]
        for _ in range((SETTINGS["proposals_per_edge"] -
                        SETTINGS["checkpoint_proposals_per_edge"]) * size):
            i, j = rng.sample(slots, 2)
            counts[graph.swap(i, j, band)] += 1
        end = graph.snapshot(authored)
        eligible = (
            counts["accepted"] >= SETTINGS["minimum_swaps_per_edge"] * size
            and max(middle["retained_edges"], end["retained_edges"])
            <= SETTINGS["maximum_edge_retention"] * size
        )
        if eligible:
            qualified += 1
            changes.append(end["retained_edges"] - middle["retained_edges"])
            unique.setdefault(frozenset(graph.edges), (end["diamonds"], seed))
        outcomes.update(counts)
        checkpoints.append([middle, end])
        record = {
            "project": project, "model": model, "seed": seed, "qualified": eligible,
            "midpoint": middle, "endpoint": end, "moves": counts,
            "first_half_accepted": first_half_accepted,
            "edges": [[names[a], names[b]] for a, b in sorted(graph.edges)],
        }
        evidence.write(json.dumps(record) + "\n")

    drift_edges = statistics.median(changes) if changes else None
    drift = drift_edges / size if changes else None
    errors = []
    if len(unique) < SETTINGS["minimum_distinct"]:
        errors.append("fewer than 32 distinct qualifying endpoints")
    if drift is not None and abs(drift) > SETTINGS["maximum_median_retention_drift"]:
        errors.append("median paired retention drift exceeds tolerance")
    ranked = sorted(unique.values())
    rank = (95 * len(ranked) + 99) // 100
    percentile, witness_seed = ranked[rank - 1] if rank else (None, None)
    diagnostics = {
        metric: {
            phase: statistics.median(pair[i][metric] for pair in checkpoints)
            for i, phase in enumerate(("midpoint", "endpoint"))
        }
        for metric in ("retained_edges", "triangles", "diamonds")
    }
    return {
        "chains": len(checkpoints), "qualified": qualified, "distinct": len(unique),
        "median_retention_drift": drift, "errors": errors, "valid": not errors,
        "moves": dict(outcomes), "all_chain_medians": diagnostics,
        "score_histogram": dict(sorted(Counter(score for score, _ in ranked).items())),
        "p95": percentile, "p95_seed": witness_seed,
    }


def evaluate(project, frozen, n, e, nx, evidence):
    names = sorted(frozen["nodes"])
    index = {name: i for i, name in enumerate(names)}
    edges = sorted((index[a], index[b]) for a, b in frozen["edges"])
    dag = nx.DiGraph()
    dag.add_nodes_from(range(len(names)))
    dag.add_edges_from(edges)
    if (len(names), len(edges), len(index), dag.number_of_edges()) != (n, e, n, e):
        raise ValueError(f"{project}: frozen graph differs from ablation sizes or has duplicates")
    if not nx.is_directed_acyclic_graph(dag):
        raise ValueError(f"{project}: frozen graph is cyclic")

    graph = Graph(n, edges)
    target = graph.triangles
    tol = max(2, target // 20)
    band = [max(0, target - tol), target + tol]
    observed = graph.diamonds()
    result = {
        "nodes": n, "edges": e, "commit": frozen["commit"],
        "tex_sha256": frozen["tex_sha256"], "wedges": graph.wedges(),
        "observed": observed, "triangles": target, "triangle_band": band,
    }
    result["matched"] = sample(project, "matched", names, edges, band, evidence)
    result["control"] = sample(project, "control", names, edges, None, evidence)
    result["valid"] = result["matched"]["valid"] and result["control"]["valid"]
    result["supports"] = result["valid"] and observed > result["matched"]["p95"]
    if result["valid"] and not result["supports"]:
        result["witness"] = {"file": "wkg-21-samples.jsonl.gz", "project": project,
                             "model": "matched", "seed": result["matched"]["p95_seed"]}
    return result


def deadline(_signum, _frame):
    raise TimeoutError("search reached the 1500-second wall-clock cap")


def main():
    started = time.monotonic()
    cap = SETTINGS["address_space_bytes"]
    projects = {}
    pending = ["pfr", "carleson", "FLT", "con-nf", "LeanAPAP", "equational_theories"]
    report = {
        "bead": "mathgraph-wkg.21", "checkout": subprocess.check_output(
            ["git", "-C", str(HERE), "rev-parse", "HEAD"], text=True).strip(),
        "command": COMMAND, "settings": SETTINGS, "projects": projects,
        "input": INPUT, "expected_input_sha256": INPUT_SHA,
        "protocol_sha256": PROTOCOL_SHA, "versions": {"python": platform.python_version()},
    }
    error = None
    try:
        soft, hard = resource.getrlimit(resource.RLIMIT_AS)
        try:
            resource.setrlimit(resource.RLIMIT_AS, (cap if soft < 0 else min(soft, cap), hard))
        except ValueError as exc:
            if platform.system() != "Darwin":
                raise
            report["address_space_limit_error"] = str(exc)
        signal.signal(signal.SIGALRM, deadline)
        signal.setitimer(signal.ITIMER_REAL, max(0.001, SETTINGS["seconds"] - (time.monotonic() - started)))
        import networkx as nx
        from mathgraph.discovery.ablation_bench import PROJECTS

        report["versions"].update({pkg: version(pkg) for pkg in ("mathgraph", "networkx", "numpy")})
        if hashlib.sha256((HERE / "prereg.md").read_bytes()).hexdigest() != PROTOCOL_SHA:
            raise ValueError("preregistration hash mismatch")
        frozen = (Path(os.environ["MATHGRAPH_DATA"]) / INPUT).read_bytes()
        report["input_sha256"] = hashlib.sha256(frozen).hexdigest()
        if report["input_sha256"] != INPUT_SHA:
            raise ValueError("frozen input hash mismatch")
        data = json.loads(frozen)["projects"]
        if set(data) != {project for project, _, _ in PROJECTS}:
            raise ValueError("frozen project set differs from ablation project set")
        artifacts = Path(os.environ["MATHGRAPH_ARTIFACT_DIR"])
        artifacts.mkdir(parents=True, exist_ok=True)
        with gzip.open(artifacts / "wkg-21-samples.jsonl.gz", "wt", encoding="utf-8") as evidence:
            for project, n, e in PROJECTS:
                projects[project] = evaluate(project, data[project], n, e, nx, evidence)
                pending.remove(project)
                row = projects[project]
                print(project, row["observed"], row["matched"]["p95"], row["control"]["p95"],
                      row["matched"]["distinct"], row["control"]["distinct"], flush=True)
    except (OSError, ValueError, KeyError, ImportError, MemoryError) as exc:
        error = f"{type(exc).__name__}: {exc}"
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
    elapsed = time.monotonic() - started
    if elapsed >= SETTINGS["seconds"] and error is None:
        error = "search reached the 1500-second wall-clock cap"
    valid = sum(row["valid"] for row in projects.values())
    supports = sum(row["supports"] for row in projects.values())
    if error or valid < SETTINGS["projects_required"]:
        verdict = "INCONCLUSIVE"
    elif supports >= SETTINGS["projects_required"]:
        verdict = "PASS"
    else:
        verdict = "FAIL"
    report.update(verdict=verdict, error=error, elapsed_seconds=elapsed,
                  max_rss_platform_units=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  valid_projects=valid, supporting_projects=supports,
                  expected_projects=len(projects) + len(pending), skipped_projects=pending,
                  invalid_projects=[name for name, row in projects.items() if not row["valid"]])
    (HERE / "result.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"{verdict}: {supports} supporting / {valid} valid / {report['expected_projects']} expected")
    if error:
        print(error)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

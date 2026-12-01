"""Preregistered juw.18 prediction of first authored edge direction."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import resource
import signal
import subprocess
from tempfile import TemporaryDirectory
import time

import networkx as nx
import numpy as np

from ..replay import Repo
from .temporal_audit import parse_mentions
from .temporal_cohort import histories
from .temporal_queue import DIGESTS, digest, jsonl, mention_flags, require, timeout
from .temporal_score import BUDGET, LAMBDA, ROOT, SEED, cluster_ci, fit, lean_index, replay, snapshot

BEAD = "mathgraph-juw.18"
CENSUS = "r3/fresh-census.json"
FROZEN = {
    **DIGESTS,
    f"sandbox-handoffs/{BEAD}-prereg.md": "af9a1a5bf6ddf40e80ccfe2a4fb24d4573236c5c6d8d29e282513a008a81a0e0",
    "results/mathgraph-juw.14-rows.jsonl": "625315957539dced98e2f1df11237b623bd1a4a2241da8394c06b884d498633a",
    CENSUS: "8a855ed647be4ae16aa2c08a5ed018478dd40947735baa2b8debe57a6688fc34",
}
FEATURES = ("in_degree", "out_degree", "depth", "descendants", "position",
            "definition", "text_tokens", "lean_resolved")
MIN_PROJECT, MIN_PROJECTS = 20, 4
WORD = re.compile(r"\w+")


def endpoint_features(graph, blocks, endpoints, resolve):
    """Compute snapshot-only features, preserving the parser's source order."""
    ranks = {label: i / max(1, len(blocks) - 1) for i, label in enumerate(blocks)}
    depths = {}
    if nx.is_directed_acyclic_graph(graph):
        for node in reversed(list(nx.topological_sort(graph))):
            depths[node] = max((depths[child] + 1 for child in graph[node]), default=0)
    sinks = {node for node, degree in graph.out_degree() if degree == 0}
    features = {}
    for node in sorted(endpoints):
        descendants = nx.descendants(graph, node)
        if node not in depths:
            # In a cyclic snapshot, path still means a simple path.
            targets = descendants & sinks
            require(node in sinks or targets, f"no sink reachable from {node!r}")
            depths[node] = max((len(path) - 1 for path in nx.all_simple_paths(graph, node, targets)),
                               default=0)
        block = blocks[node]
        features[node] = np.array([
            graph.in_degree(node), graph.out_degree(node), depths[node], len(descendants),
            ranks[node], block.kind == "definition", len(WORD.findall(block.text)),
            any(resolve(name) for name in block.declared_lean),
        ])
    return features


def first_direction(graph, a, b):
    forward, reverse = graph.has_edge(a, b), graph.has_edge(b, a)
    require(forward or reverse, f"missing replayed edge for {(a, b)}")
    return None if forward and reverse else int(forward)


def build_project(project, path, tip, frozen, deadline, stats):
    repo = Repo(str(path))
    require(repo.git("rev-parse", "--is-shallow-repository").strip() == b"false",
            f"shallow history: {project}")
    rows = []
    with TemporaryDirectory() as tmp:
        directory = Path(tmp)
        for commit, parent, origin, blocks, _, new in replay(path, tip, deadline):
            events = frozen.pop(commit, [])
            key = f"{project} at {commit}"
            require({tuple(e["pair"]) for e in events} == new, f"event replay mismatch: {key}")
            if not events:
                continue
            require({e["parent"] for e in events} == {parent}, f"origin mismatch: {key}")
            blobs = repo.blobs(commit, ".tex", ("blueprint/src",))
            texts = repo.read(sorted({sha for sha, _ in blobs}))
            prerequisite_graph, _ = snapshot(
                [(source, texts[sha]) for sha, source in blobs], directory / "target"
            )
            # The shared replay stores prerequisite -> dependent. The bead
            # defines degree, depth and labels in the authored uses direction.
            graph = prerequisite_graph.reverse(copy=False)
            directed = []
            for event in events:
                a, b = event["pair"]
                y = first_direction(graph, a, b)
                if y is None:
                    stats["both_directions"] += 1
                else:
                    directed.append((a, b, y))
            if not directed:
                continue
            endpoints = {node for a, b, _ in directed for node in (a, b)}
            labeled, stmt, proof = parse_mentions(repo, parent, directory / "mentions")
            require(endpoints <= labeled, f"mention replay mismatch: {key}")
            try:
                features = endpoint_features(
                    origin.reverse(copy=False), blocks, endpoints, lean_index(repo.decls(parent))
                )
            except ValueError as exc:
                raise ValueError(f"origin {parent} of {key}: {exc}") from exc
            for a, b, y in directed:
                difference = features[a] - features[b]
                baseline = int(difference[FEATURES.index("position")] > 0)
                mention = any(mention_flags(a, b, stmt, proof))
                stats["instances"] += 1
                stats["mention_flagged"] += mention
                stats["smaller_uses_larger"] += y
                rows.append((project, difference, y, baseline, mention))
    require(not frozen, f"unreplayed event commits in {project}: {sorted(frozen)}")
    require(stats["events"] == stats["instances"] + stats["both_directions"],
            f"event count mismatch: {project}")
    return rows


def accuracy(model_correct, baseline_correct):
    model, baseline = float(np.mean(model_correct)), float(np.mean(baseline_correct))
    return {"instances": len(model_correct), "model": model, "baseline": baseline, "delta": model - baseline}


def score(rows, projects):
    group, differences, labels, baselines, mentions = map(np.array, zip(*rows))
    folds = {}
    for held in projects:
        test = group == held
        train = ~test
        # Use training-fold standard deviations as in juw.6. Skip centering to
        # preserve sign reversal when the endpoints are swapped.
        scale = differences[train].std(axis=0)
        scale[scale == 0] = 1
        weights = fit(differences[train] / scale, labels[train], intercept=False) / scale
        logits = differences[test] @ weights
        y = labels[test]
        correct = np.where(logits == 0, 0.5, (logits > 0) == y)
        baseline_correct = baselines[test] == y
        free = ~mentions[test]
        folds[held] = {
            "all": accuracy(correct, baseline_correct),
            "mention_free": accuracy(correct[free], baseline_correct[free]) if free.any() else None,
            "model_ties": int(np.count_nonzero(logits == 0)),
            "coefficients": dict(zip(FEATURES, weights.tolist())),
            "coefficient_signs": dict(zip(FEATURES, np.sign(weights).astype(int).tolist())),
        }
    summary = {}
    for subset in ("all", "mention_free"):
        metrics = [fold[subset] for fold in folds.values() if fold[subset] is not None]
        if not metrics:
            summary[subset] = None
            continue
        summary[subset] = {
            "projects": len(metrics),
            "instances": sum(row["instances"] for row in metrics),
            **{metric: float(np.mean([row[metric] for row in metrics]))
               for metric in ("model", "baseline", "delta")},
        }
    summary["all"]["delta_ci95"] = cluster_ci(fold["all"]["delta"] for fold in folds.values())
    return folds, summary


def study(data, result, deadline):
    for name, expected in FROZEN.items():
        result["sha256"][name] = digest((data if name == CENSUS else ROOT) / name)
        require(result["sha256"][name] == expected, f"digest mismatch: {name}")
    events = jsonl("juw6-events.jsonl")
    require(len(events) == 1156, "unexpected frozen event count")
    by_project = defaultdict(lambda: defaultdict(list))
    for event in events:
        by_project[event["project"]][event["commit"]].append(event)
    require(len(by_project) == 12, "unexpected frozen project count")
    result["counts"]["frozen_events"] = len(events)
    rows = []
    for name, path, tip in histories(data):
        if name not in by_project:
            continue
        frozen = by_project.pop(name)
        stats = dict(events=sum(map(len, frozen.values())), instances=0, both_directions=0,
                     mention_flagged=0, smaller_uses_larger=0, tip=tip)
        result["counts"]["per_project"][name] = stats
        rows.extend(build_project(name, path, tip, frozen, deadline, stats))
        print(name, stats["instances"], stats["both_directions"], flush=True)
    require(not by_project, f"missing frozen histories: {sorted(by_project)}")
    counts = result["counts"]
    for field in ("instances", "both_directions", "mention_flagged", "smaller_uses_larger"):
        counts[field] = sum(row[field] for row in counts["per_project"].values())
    frequencies = Counter(row[0] for row in rows)
    projects = sorted(project for project in frequencies if frequencies[project] >= MIN_PROJECT)
    result["evaluation_projects"] = projects
    if len(projects) < MIN_PROJECTS:
        result["error"] = f"fewer than {MIN_PROJECTS} projects with {MIN_PROJECT} instances"
        return "INCONCLUSIVE"
    result["folds"], result["accuracy"] = score(rows, projects)
    primary = result["accuracy"]["all"]
    return "SURVIVE" if primary["delta"] >= 0.05 and primary["delta_ci95"][0] > 0 else "KILL"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    revision = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
    result = {
        "source_revision": revision,
        "harness_sha256": digest(Path(__file__)),
        "sha256": {},
        "counts": {"per_project": {}},
        "parameters": {"seed": SEED, "lambda": LAMBDA, "intercept": False, "bootstrap_draws": 10000,
                       "wall_budget_seconds": BUDGET, "min_project_instances": MIN_PROJECT,
                       "min_projects": MIN_PROJECTS},
    }
    start = time.monotonic()
    signal.signal(signal.SIGALRM, timeout)
    signal.alarm(BUDGET)
    try:
        result["verdict"] = study(args.data.resolve(), result, start + BUDGET)
    except (OSError, subprocess.CalledProcessError, ValueError, KeyError, AssertionError, nx.NetworkXException,
            MemoryError, np.linalg.LinAlgError) as exc:
        result.update(verdict="INCONCLUSIVE", error=f"{type(exc).__name__}: {exc}")
    finally:
        signal.alarm(0)
    result["elapsed_seconds"] = time.monotonic() - start
    result["peak_rss_kib_linux"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    args.out.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(result["verdict"], result.get("error", ""), flush=True)


if __name__ == "__main__":
    main()

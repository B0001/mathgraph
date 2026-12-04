#!/usr/bin/env python3
"""Run the preregistered blueprint role transfer experiment."""
import argparse
from collections import Counter
from fractions import Fraction
from functools import cache
from hashlib import sha256
from importlib.metadata import version
import json
from math import gcd
import os
from pathlib import Path
import platform
import resource
import signal
import subprocess
import time
import traceback

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BUDGET_SECONDS = 1500
BUDGET_BYTES = 4 * 1024**3
INPUT_SHA = "56c0388838ff83d3624ca31669d99452eebb195172133c1e7dbb35184d49cdb4"
PREREG_SHA = "1b4649edfba43b0efd3b6dd0021f35c1350bd76f30497a07b7da432055b91a51"
CLASSES = ("background", "bottleneck", "sink", "source")
ARMS = ("degree", "raw_wl", "normalized_wl")
MARGIN = Fraction(1, 20)


def role_labels(graph):
    """Count original source/sink pairs separated by each interior vertex."""
    import networkx as nx

    sources = [v for v in graph if graph.in_degree(v) == 0 and graph.out_degree(v)]
    sinks = {v for v in graph if graph.out_degree(v) == 0 and graph.in_degree(v)}
    reverse_order = list(reversed(list(nx.topological_sort(graph))))
    successors = {v: tuple(graph.successors(v)) for v in graph}
    bits = {v: 1 << index for index, v in enumerate(sinks)}

    def reach_without(deleted):
        reach = {deleted: 0}
        for v in reverse_order:
            if v != deleted:
                value = bits.get(v, 0)
                for neighbor in successors[v]:
                    value |= reach[neighbor]
                reach[v] = value
        return reach

    original = reach_without(None)
    roles = {}
    cuts = {}
    for v in graph:
        if v in sources:
            roles[v] = "source"
        elif v in sinks:
            roles[v] = "sink"
        elif graph.in_degree(v) and graph.out_degree(v):
            reach = reach_without(v)
            cuts[v] = sum((original[s] & ~reach[s]).bit_count() for s in sources)
            roles[v] = "bottleneck" if cuts[v] else "background"
        else:
            roles[v] = "background"
    return roles, cuts


def wl_features(graph, focal):
    neighbors = set(graph.predecessors(focal)) | set(graph.successors(focal))

    @cache
    def color(v, round_number):
        if round_number == 0:
            return "0"
        previous = round_number - 1
        signature = (
            color(v, previous),
            sorted(color(u, previous) for u in graph.predecessors(v) if u != focal),
            sorted(color(u, previous) for u in graph.successors(v) if u != focal),
        )
        return sha256(json.dumps(signature).encode("ascii")).hexdigest()

    histograms = tuple(
        tuple(sorted(Counter(color(v, depth) for v in neighbors).items()))
        for depth in (1, 2)
    )
    color.cache_clear()
    # Canonicalize equivalent probability histograms for exact-match voting.
    divisor = gcd(*(count for histogram in histograms for _, count in histogram)) or 1
    return len(neighbors) // divisor, tuple(
        tuple((key, count // divisor) for key, count in histogram)
        for histogram in histograms
    )


def wl_distance(left, right):
    """Exact L1 distance using integer counts before normalization."""
    n, left_rounds = left
    m, right_rounds = right
    if not n or not m:
        return 2 * bool(n or m)
    overlap = 0
    for counts, other_counts in zip(left_rounds, right_rounds):
        lookup = dict(other_counts)
        overlap += sum(min(count * m, lookup.get(key, 0) * n) for key, count in counts)
    return 4 - Fraction(2 * overlap, n * m)


def predict(test_rows, training_rows, distance):
    grouped = {}
    for value, label in training_rows:
        grouped.setdefault(value, Counter())[label] += 1

    @cache
    def classify(value):
        # An exact signature match can still have conflicting training labels.
        if value in grouped:
            votes = grouped[value]
        else:
            best = None
            votes = Counter()
            for training, labels in grouped.items():
                gap = distance(value, training)
                if best is None or gap < best:
                    best = gap
                    votes = labels.copy()
                elif gap == best:
                    votes.update(labels)
        return min(votes, key=lambda label: (-votes[label], label))

    predictions = [classify(value) for value in test_rows]
    classify.cache_clear()
    return predictions


def score(truth, predictions):
    confusion = {label: dict.fromkeys(CLASSES, 0) for label in CLASSES}
    for actual, predicted in zip(truth, predictions, strict=True):
        confusion[actual][predicted] += 1
    terms = {}
    for label in CLASSES:
        denominator = sum(confusion[label].values()) + sum(row[label] for row in confusion.values())
        terms[label] = Fraction(2 * confusion[label][label], denominator) if denominator else Fraction()
    macro = sum(terms.values()) / len(CLASSES)
    return macro, {
        "confusion": confusion,
        "f1": {label: float(value) for label, value in terms.items()},
        "macro_f1": float(macro),
        "macro_f1_exact": str(macro),
    }


def evaluate(result, evidence):
    import networkx as nx
    from mathgraph.discovery.ablation_bench import PROJECTS
    from test_roles import run_checks

    result["versions"].update({name: version(name) for name in ("mathgraph", "networkx", "numpy")})
    if sha256((HERE / "prereg.md").read_bytes()).hexdigest() != PREREG_SHA:
        raise ValueError("preregistration digest mismatch")
    frozen = (Path(os.environ["MATHGRAPH_DATA"]) / "cloud50-wkg/blueprints.json").read_bytes()
    actual_sha = sha256(frozen).hexdigest()
    result["input_sha256"] = actual_sha
    if actual_sha != INPUT_SHA:
        raise ValueError("frozen input digest mismatch")
    snapshots = json.loads(frozen)["projects"]
    if set(snapshots) != {project for project, _, _ in PROJECTS}:
        raise ValueError("frozen project names differ from ablation_bench.PROJECTS")
    result["exact_checks"] = run_checks()
    prepared = {}
    for project, nodes, edges in PROJECTS:
        snapshot = snapshots[project]
        graph = nx.DiGraph(snapshot["edges"])
        if (len(graph), graph.number_of_edges()) != (nodes, edges) or set(graph) != set(snapshot["nodes"]):
            raise ValueError(f"{project}: snapshot differs from canonical graph domain")
        if not nx.is_directed_acyclic_graph(graph):
            raise ValueError(f"{project}: expected a DAG")
        reduced = nx.transitive_reduction(graph)
        labels, cuts = role_labels(reduced)
        raw = {v: wl_features(graph, v) for v in graph}
        normalized = {v: wl_features(reduced, v) for v in graph}
        degrees = dict(graph.degree())
        features = {"degree": degrees, "raw_wl": raw, "normalized_wl": normalized}
        prepared[project] = (labels, features)
        result["projects"][project] = {
            "revision": snapshot["commit"],
            "tex_sha256": snapshot["tex_sha256"],
            "nodes": nodes,
            "edges": edges,
            "reduced_edges": reduced.number_of_edges(),
            "labels": dict(Counter(labels.values())),
            "identical_histograms": sum(wl_distance(raw[v], normalized[v]) == 0 for v in graph),
            "status": "pending",
        }
        evidence[project] = {v: {"role": labels[v], "cut_pairs": cuts.get(v, 0)} for v in graph}

    for project, (labels, features) in prepared.items():
        row = result["projects"][project]
        others = [data for name, data in prepared.items() if name != project]
        train_counts = Counter(label for roles, _ in others for label in roles.values())
        row["train_labels"] = dict(train_counts)
        row["train_nodes"] = train_counts.total()
        row["absent_roles"] = {
            "train": [role for role in CLASSES if not train_counts[role]],
            "test": [role for role in CLASSES if role not in row["labels"]],
        }
        if any(row["absent_roles"].values()):
            row["status"] = "role_absent"
            continue
        nodes = sorted(labels)
        truth = [labels[v] for v in nodes]
        scores = {}
        row["metrics"] = {}
        for arm in ARMS:
            training = [(x[arm][v], role) for roles, x in others for v, role in roles.items()]
            distance = degree_distance if arm == "degree" else wl_distance
            predictions = predict([features[arm][v] for v in nodes], training, distance)
            scores[arm], row["metrics"][arm] = score(truth, predictions)
            for v, prediction in zip(nodes, predictions, strict=True):
                evidence[project][v][arm] = prediction
        deltas = {arm: scores["normalized_wl"] - scores[arm] for arm in ("degree", "raw_wl")}
        row["deltas"] = {arm: {"value": float(delta), "exact": str(delta)} for arm, delta in deltas.items()}
        row["status"] = "qualifies" if all(delta >= MARGIN for delta in deltas.values()) else "below_margin"

    qualifying = sum(row["status"] == "qualifies" for row in result["projects"].values())
    absent = sum(row["status"] == "role_absent" for row in result["projects"].values())
    if qualifying >= 4:
        result["verdict"] = "PASS"
    elif qualifying + absent < 4:
        result["verdict"] = "KILL"
    else:
        result["verdict"] = "INCONCLUSIVE"


def degree_distance(left, right):
    return abs(left - right)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=HERE / "result.json")
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    started = time.monotonic()
    result = {
        "verdict": "INCONCLUSIVE",
        "scope": "empirical, leave one complete project out",
        "projects": {},
        "versions": {"python": platform.python_version()},
        "settings": {
            "margin": str(MARGIN), "required_projects": 4, "wl_rounds": 2,
            "budget_seconds": BUDGET_SECONDS, "address_space_bytes": BUDGET_BYTES,
            "training": "1-NN with all equally close observations voting",
            "tie_order": CLASSES, "arms": ARMS, "generated_random_instances": 0,
        },
        "expected_input_sha256": INPUT_SHA,
        "prereg_sha256": PREREG_SHA,
        "errors": [],
    }
    evidence = {}
    status = 0

    def timed_out(*_):
        raise TimeoutError("25-minute wall-clock cap reached")

    def cap_memory():
        soft, hard = resource.getrlimit(resource.RLIMIT_AS)
        cap = BUDGET_BYTES if soft == resource.RLIM_INFINITY else min(soft, BUDGET_BYTES)
        resource.setrlimit(resource.RLIMIT_AS, (cap, hard))

    signal.signal(signal.SIGALRM, timed_out)
    signal.alarm(BUDGET_SECONDS)
    try:
        cap_memory()
        result["enforced_address_space_bytes"] = resource.getrlimit(resource.RLIMIT_AS)[0]
        for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
            os.environ[key] = "1"
        result["checkout_sha"] = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, timeout=5,
        ).strip()
        evaluate(result, evidence)
    except Exception as error:
        result["verdict"] = "INCONCLUSIVE"
        result["errors"].append(f"{type(error).__name__}: {error}")
        traceback.print_exc()
        status = 2
    finally:
        signal.alarm(0)

    rows = result["projects"].values()
    scored = {"qualifies", "below_margin"}
    result["denominators"] = {
        "expected_projects": 6,
        "prepared_projects": len(result["projects"]),
        "scored_projects": sum(row["status"] in scored for row in rows),
        "qualifying_projects": sum(row["status"] == "qualifies" for row in rows),
        "skipped_role_absent_projects": sum(row["status"] == "role_absent" for row in rows),
        "uncompleted_projects": 6 - sum(row["status"] != "pending" for row in rows),
        "scored_nodes": sum(row["nodes"] for row in rows if row["status"] in scored),
        "unscored_prepared_nodes": sum(row["nodes"] for row in rows if row["status"] not in scored),
    }
    result["elapsed_seconds"] = round(time.monotonic() - started, 3)
    args.evidence.write_text(json.dumps(evidence, indent=2, sort_keys=True) + "\n")
    result["evidence_sha256"] = sha256(args.evidence.read_bytes()).hexdigest()
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(result["verdict"], json.dumps(result["denominators"], sort_keys=True))
    return status


if __name__ == "__main__":
    raise SystemExit(main())

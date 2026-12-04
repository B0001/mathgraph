"""Audit recorded roles and scores against the snapshot and per-vertex predictions."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json
import os
from pathlib import Path

import networkx as nx


def audit_roles(graph, rows):
    # For each reachable terminal pair, each interior dominator of the sink
    # lies on every path from this source to this sink.
    sources = {v for v in graph if graph.in_degree(v) == 0 and graph.out_degree(v)}
    sinks = {v for v in graph if graph.out_degree(v) == 0 and graph.in_degree(v)}
    cuts = Counter()
    for source in sources:
        parent = nx.immediate_dominators(graph, source)
        for sink in sinks.intersection(parent):
            ancestor = parent[sink]
            while ancestor != source:
                cuts[ancestor] += 1
                ancestor = parent[ancestor]

    assert set(rows) == set(graph)
    for v, row in rows.items():
        assert cuts[v] == row["cut_pairs"]
        if v in sources:
            role = "source"
        elif v in sinks:
            role = "sink"
        elif cuts[v]:
            role = "bottleneck"
        else:
            role = "background"
        assert row["role"] == role


def audit_scores(rows, project):
    actual = Counter(row["role"] for row in rows.values())
    assert actual == project["labels"]
    assert set(actual) == {"background", "source", "bottleneck", "sink"}
    scores = {}
    for arm in ("raw_wl", "degree", "normalized_wl"):
        pairs = Counter((row["role"], row[arm]) for row in rows.values())
        predicted = Counter(row[arm] for row in rows.values())
        assert predicted.keys() <= actual.keys()
        metrics = project["metrics"][arm]
        assert metrics["confusion"] == {
            a: {b: pairs[a, b] for b in actual} for a in actual
        }
        f1 = {a: Fraction(2 * pairs[a, a], actual[a] + predicted[a]) for a in actual}
        assert metrics["f1"] == {a: float(value) for a, value in f1.items()}
        scores[arm] = sum(f1.values()) / len(actual)
        assert scores[arm] == Fraction(metrics["macro_f1_exact"])
        assert float(scores[arm]) == metrics["macro_f1"]
    deltas = [scores["normalized_wl"] - scores[arm] for arm in ("degree", "raw_wl")]
    for arm, delta in zip(("degree", "raw_wl"), deltas, strict=True):
        assert project["deltas"][arm] == {"exact": str(delta), "value": float(delta)}
    qualifies = min(deltas) >= Fraction(1, 20)
    assert project["status"] == ("qualifies" if qualifies else "below_margin")
    return qualifies


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("result", nargs="?", type=Path,
                        default=Path(__file__).with_name("result.json"))
    result = json.loads(parser.parse_args().result.read_bytes())
    input_path = Path(os.environ["MATHGRAPH_DATA"]) / "cloud50-wkg/blueprints.json"
    evidence_path = Path(os.environ["MATHGRAPH_ARTIFACT_DIR"]) / "predictions.json"
    frozen, evidence = input_path.read_bytes(), evidence_path.read_bytes()
    assert sha256(frozen).hexdigest() == result["input_sha256"]
    assert sha256(evidence).hexdigest() == result["evidence_sha256"]
    snapshots, predictions = json.loads(frozen)["projects"], json.loads(evidence)
    assert predictions.keys() == snapshots.keys() == result["projects"].keys()
    wins = nodes = 0
    for name, snapshot in snapshots.items():
        graph = nx.transitive_reduction(nx.DiGraph(snapshot["edges"]))
        rows, project = predictions[name], result["projects"][name]
        audit_roles(graph, rows)
        wins += audit_scores(rows, project)
        nodes += len(rows)
    totals = result["denominators"]
    assert len(predictions) == totals["scored_projects"] == totals["expected_projects"] == 6
    assert nodes == totals["scored_nodes"] and wins == totals["qualifying_projects"]
    assert result["verdict"] == ("PASS" if wins >= 4 else "KILL")
    print(f"Verified {nodes} roles and cut counts, {3 * len(predictions)} confusion matrices, "
          f"and {wins}/{len(predictions)} qualifying projects.")


if __name__ == "__main__":
    main()

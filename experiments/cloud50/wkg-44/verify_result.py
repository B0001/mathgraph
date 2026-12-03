"""Independently replay the deletion evidence and regressions in result.json."""
from collections import defaultdict
from fractions import Fraction
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import random

import networkx as nx
import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def count_pairs(graph, removed):
    """Union descendant bitsets in reverse topological order."""
    bits = {v: 1 << i for i, v in enumerate(graph)}
    reached = {}
    for u in reversed(list(nx.topological_sort(graph))):
        targets = 0
        for v in graph[u]:
            if (u, v) not in removed:
                targets |= bits[v] | reached[v]
        reached[u] = targets
    return sum(mask.bit_count() for mask in reached.values())


def replay(row, arm, graph):
    saved = row[arm]
    edges = sorted(graph.edges)
    base = count_pairs(graph, set())
    assert base == saved["R"]
    f = []
    for seed in range(20):
        order = edges.copy()
        random.Random(seed).shuffle(order)
        for j, pct in enumerate((5, 10, 20)):
            k = math.floor(Fraction(pct * len(edges), 100) + Fraction(1, 2))
            after = count_pairs(graph, set(order[:k]))
            assert k == saved["masked_counts"][j] and after == saved["remaining_pairs"][seed][j]
            f.append(1 - after / base)
    assert math.isclose(np.mean(f), saved["F"])
    levels = {}
    for v in nx.topological_sort(graph):
        levels[v] = max((levels[u] + 1 for u in graph.predecessors(v)), default=0)
    counts = np.bincount(list(levels.values()))
    probs = counts / len(graph)
    h = -probs @ np.log(probs) / np.log(len(graph))
    assert counts.tolist() == saved["layers"] and math.isclose(h, saved["H"])
    deg = np.array(list(zip(*[(graph.in_degree(v), graph.out_degree(v)) for v in graph])))
    design = [1, len(graph), len(edges), *np.std(deg, axis=1), *np.mean(deg == 0, axis=1)]
    np.testing.assert_allclose(design, saved["design"])
    return [*design, h, np.mean(f)]


def main():
    out = Path(os.getenv("MATHGRAPH_ARTIFACT_DIR", ROOT / ".gc/artifacts/mathgraph-wkg.44/local"))
    data = Path(os.getenv("MATHGRAPH_DATA", ROOT / "mathgraph-data")) / "cloud50-wkg/blueprints.json"
    result = json.loads((HERE / "result.json").read_bytes())
    assert sha256(data.read_bytes()).hexdigest() == result["input_sha256"]
    frozen = json.loads(data.read_bytes())["projects"]
    units = out / "units.jsonl"
    predictions = out / "predictions.json"
    for path in (units, predictions):
        assert sha256(path.read_bytes()).hexdigest() == result[path.stem + "_sha256"]
    records = defaultdict(lambda: defaultdict(list))
    roots = defaultdict(list)
    for line in units.read_text().splitlines():
        row = json.loads(line)
        project = row["project"]
        roots[project].append(row["root"])
        nodes = set(row["nodes"])
        assert len(nodes) == 12 and row["root"] in nodes
        induced = {tuple(e) for e in frozen[project]["edges"] if nodes.issuperset(e)}
        assert set(map(tuple, row["authored"]["edges"])) == induced
        for arm in ("authored", "control"):
            graph = nx.DiGraph()
            graph.add_nodes_from(nodes)
            graph.add_edges_from(row[arm]["edges"])
            assert set(graph) == nodes and nx.is_weakly_connected(graph)
            degrees = sorted(graph.in_degree), sorted(graph.out_degree)
            if arm == "authored":
                authored_degrees = degrees
            else:
                assert degrees == authored_degrees
            records[project][arm].append(replay(row, arm, graph))

    predicted = json.loads(predictions.read_bytes())
    maes = []
    positive = 0
    assert records.keys() == frozen.keys() == predicted.keys()
    for project, arms in records.items():
        for arm, rows in arms.items():
            matrix = np.array(rows)
            x, targets = matrix[:, :-2], matrix[:, -2:]
            residuals = targets - x @ np.linalg.pinv(x) @ targets
            r = np.corrcoef(residuals.T)[0, 1]
            assert math.isclose(r, result["projects"][project][arm]["partial"]["r"])
            positive += int(arm == "authored" and r > 0)
        test = np.array(arms["authored"])
        train = np.array([row for p in records if p != project for row in records[p]["authored"]])
        assert predicted[project]["roots"] == roots[project]
        fold = []
        for method, end in (("baseline", -2), ("augmented", -1)):
            fitted = test[:, :end] @ np.linalg.pinv(train[:, :end]) @ train[:, -1]
            np.testing.assert_allclose(fitted, predicted[project][method], atol=1e-12)
            mae = np.mean(abs(test[:, -1] - fitted))
            assert math.isclose(mae, result["folds"][project][method]["mae"])
            fold.append(mae)
        maes.append(fold)
    a, b = np.mean(maes, axis=0)
    gain = 1 - b / a
    assert math.isclose(gain, result["relative_improvement"])
    assert result["verdict"] == ("PASS" if positive >= 4 and gain >= 0.10 else "KILL")

    witness = result["reversal_witness"]
    if witness:
        for arm in ("authored", "control"):
            graph = nx.DiGraph(witness[arm]["edges"])
            total = count_pairs(graph, set())
            lost = sum(total - count_pairs(graph, {e}) for e in graph.edges)
            assert Fraction(lost, total * len(graph.edges)) == Fraction(witness[arm]["expected_one_edge_loss"])
    n = sum(map(len, roots.values()))
    print(f"Replayed {n} units, {2 * n * 60} masks, {positive} positive correlations, "
          f"relative MAE improvement {gain:.8f}, {result['verdict']}")


if __name__ == "__main__":
    main()

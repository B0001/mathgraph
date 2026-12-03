"""Small exact width, matching, and decision checks. Executed before scoring."""
import importlib.util
from itertools import combinations
from pathlib import Path

import networkx as nx


def brute_width(graph):
    for size in reversed(range(len(graph) + 1)):
        for subset in combinations(graph, size):
            if all(not nx.has_path(graph, a, b) and not nx.has_path(graph, b, a)
                   for a, b in combinations(subset, 2)):
                return size


def check_oracles(runner):
    # Increasing edge count supplies the smallest failing four-vertex fixture.
    forward = tuple(combinations(range(4), 2))
    graphs = deletions = 0
    for size in range(len(forward) + 1):
        for edges in combinations(forward, size):
            graph = nx.DiGraph()
            graph.add_nodes_from(range(4))
            graph.add_edges_from(edges)
            assert runner.width(graph) == brute_width(graph), edges
            renamed = nx.relabel_nodes(graph, {v: str(3-v) for v in graph})
            assert runner.width(renamed) == runner.width(graph), edges
            graphs += 1
            for edge in edges:
                graph.remove_edge(*edge)
                assert runner.width(graph) == brute_width(graph), (edges, edge)
                graph.add_edge(*edge)
                deletions += 1

    graph = nx.DiGraph([("a", "v"), ("b", "w"), ("c", "x"), ("d", "y"),
                        ("v", "p"), ("w", "q"), ("x", "r")])
    covariates = runner.features(graph)
    depth, degree, between, load = covariates
    assert (depth["a"], depth["v"], depth["p"]) == (0, 1, 2)
    assert (load["a"], load["v"], load["y"]) == (3, 2, 1)
    assert degree["v"] > degree["y"] and between["v"] > between["y"]
    treated = [("a", "v"), ("v", "p")]
    controls = [("b", "w"), ("c", "x"), ("d", "y")]
    matched, skipped = runner.match(covariates, treated, controls)
    assert matched["controls"] == controls[:2] and matched["ratio"] == 1
    assert matched["distance"] == 0 and skipped["controls"] == []
    # Hand-computed positive distance and ratio in the same depth stratum.
    single, = runner.match(covariates, [treated[0]], [controls[2]])
    assert single["ratio"] == 2 and single["distance"] > 0
    rename = {v: len(graph) - i for i, v in enumerate(graph)}
    remap = lambda edge: tuple(rename[v] for v in edge)
    again = runner.match(runner.features(nx.relabel_nodes(graph, rename)),
                         list(map(remap, treated)), list(map(remap, controls)))
    by_edge = {r["edge"]: r for r in again}
    for original in (matched, skipped):
        row = by_edge[remap(original["edge"])]
        assert set(row["controls"]) == set(map(remap, original["controls"]))
        assert row.get("ratio") == original.get("ratio")
        assert row.get("distance") == original.get("distance")

    fixture = [dict(matched=m, median_ratio=r) for m, r in
               zip([4, 4, 3, 3, 3, 3], [1.25, 1.25, 1.25, 1.25, 1, 1])]
    assert runner.decision(fixture)["verdict"] == "SUPPORT"
    fixture[0]["median_ratio"] = 1
    assert runner.decision(fixture)["verdict"] == "KILL"
    fixture[0]["matched"] -= 1
    assert runner.decision(fixture)["verdict"] == "INCONCLUSIVE"
    fixture[0].update(matched=5, median_ratio=None)
    assert runner.decision(fixture)["verdict"] == "INCONCLUSIVE"
    return dict(forward_dags=graphs, deletion_widths=deletions, status="passed")


def test_oracles():
    spec = importlib.util.spec_from_file_location("width_change", Path(__file__).with_name("run.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert check_oracles(module)["forward_dags"] == 64

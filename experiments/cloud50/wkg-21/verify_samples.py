"""Verify saved terminal graphs and percentile witnesses without the swap code."""
import gzip
import hashlib
import json
import os
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
from statistics import median

import networkx as nx


def metrics(dag):
    paths = defaultdict(list)
    for middle in dag:
        for source in dag.predecessors(middle):
            for target in dag.successors(middle):
                paths[source, target].append(middle)
    short = set(dag.edges) | paths.keys()
    diamonds = sum(
        (a, b) not in short and (b, a) not in short
        for intermediates in paths.values()
        for a, b in combinations(intermediates, 2)
    )
    return {
        "triangles": sum(nx.triangles(dag.to_undirected()).values()) // 3,
        "diamonds": diamonds,
    }


def main():
    report = json.loads(Path(__file__).with_name("result.json").read_text())
    raw = (Path(os.environ["MATHGRAPH_DATA"]) / report["input"]).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == report["expected_input_sha256"]
    authored = json.loads(raw)["projects"]
    records = defaultdict(list)
    path = Path(os.environ["MATHGRAPH_ARTIFACT_DIR"]) / "wkg-21-samples.jsonl.gz"
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        for line in stream:
            record = json.loads(line)
            records[record["project"], record["model"]].append(record)

    settings = report["settings"]
    checked = 0
    for project, result in report["projects"].items():
        frozen = authored[project]
        original = nx.DiGraph(frozen["edges"])
        original.add_nodes_from(frozen["nodes"])
        assert metrics(original) == {"triangles": result["triangles"], "diamonds": result["observed"]}
        degrees = [(original.in_degree(node), original.out_degree(node)) for node in original]
        assert result["wedges"] == {
            "in_stars": sum(i * (i - 1) // 2 for i, _ in degrees),
            "out_stars": sum(o * (o - 1) // 2 for _, o in degrees),
            "paths": sum(i * o for i, o in degrees),
        }
        target = result["triangles"]
        tolerance = max(2, target // 20)
        assert result["triangle_band"] == [max(0, target - tolerance), target + tolerance]
        e = original.number_of_edges()
        for model in ("matched", "control"):
            summary = result[model]
            group = records.pop((project, model))
            assert [r["seed"] for r in group] == list(range(settings["chains"]))
            qualified = []
            distinct = {}
            for record in group:
                dag = nx.DiGraph(record["edges"])
                dag.add_nodes_from(frozen["nodes"])
                assert dag.nodes == original.nodes
                assert len(record["edges"]) == dag.number_of_edges() == e
                assert nx.is_directed_acyclic_graph(dag)
                assert dict(dag.in_degree) == dict(original.in_degree)
                assert dict(dag.out_degree) == dict(original.out_degree)
                edges = frozenset(dag.edges)
                midpoint = record["midpoint"]
                endpoint = record["endpoint"]
                expected = metrics(dag)
                expected["retained_edges"] = len(edges.intersection(original.edges))
                assert expected == endpoint, (project, model, record["seed"])
                if model == "matched":
                    lo, hi = result["triangle_band"]
                    assert lo <= endpoint["triangles"] <= hi
                    assert lo <= midpoint["triangles"] <= hi
                assert sum(record["moves"].values()) == e * settings["proposals_per_edge"]
                eligible = (
                    record["moves"].get("accepted", 0) >= e * settings["minimum_swaps_per_edge"]
                    and max(midpoint["retained_edges"], endpoint["retained_edges"])
                    <= e * settings["maximum_edge_retention"]
                )
                assert eligible == record["qualified"]
                if eligible:
                    qualified.append(endpoint["retained_edges"] - midpoint["retained_edges"])
                    distinct.setdefault(edges, (endpoint["diamonds"], record["seed"]))
                checked += 1
            assert len(qualified) == summary["qualified"]
            assert len(distinct) == summary["distinct"]
            drift = median(qualified) / e if qualified else None
            assert drift == summary["median_retention_drift"]
            valid = (len(distinct) >= settings["minimum_distinct"]
                     and abs(drift) <= settings["maximum_median_retention_drift"])
            assert valid == summary["valid"]
            scores = sorted(distinct.values())
            assert Counter(str(count) for count, _ in scores) == summary["score_histogram"]
            cutoff = scores[(95 * len(scores) - 1) // 100] if scores else (None, None)
            assert cutoff == (summary["p95"], summary["p95_seed"])
        valid = result["matched"]["valid"] and result["control"]["valid"]
        assert valid == result["valid"]
        assert result["supports"] == (valid and result["observed"] > result["matched"]["p95"])
        if valid and not result["supports"]:
            assert result["witness"] == {
                "file": path.name, "project": project, "model": "matched",
                "seed": result["matched"]["p95_seed"],
            }

    assert all(project in report["skipped_projects"] for project, _ in records)
    valid = sum(p["valid"] for p in report["projects"].values())
    support = sum(p["supports"] for p in report["projects"].values())
    assert valid == report["valid_projects"]
    assert support == report["supporting_projects"]
    threshold = settings["projects_required"]
    verdict = "INCONCLUSIVE" if report["error"] or valid < threshold else (
        "PASS" if support >= threshold else "FAIL"
    )
    assert verdict == report["verdict"]
    print(f"Verified {checked} terminal graphs, percentile witnesses and verdict {verdict}")


if __name__ == "__main__":
    main()

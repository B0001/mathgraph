"""Audit a replay against the frozen corpus and the recorded cloud result."""
import argparse
from collections import Counter, defaultdict
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import random

HERE = Path(__file__).resolve().parent


def check_seed(snapshot, row, detail):
    labels = sorted(snapshot["nodes"])
    edges = sorted(tuple(edge) for edge in snapshot["edges"])
    mask = set(random.Random(row["seed"]).sample(edges, (len(edges) + 2) // 5))
    assert row["seed"] == detail["seed"]
    assert row["masked"] == len(mask)
    assert detail["mask"] == [list(edge) for edge in sorted(mask)]

    degrees = Counter(node for edge in edges if edge not in mask for node in edge)
    hubs = sorted(labels, key=lambda node: (-degrees[node], node))[:(len(labels) + 9) // 10]
    assert hubs == detail["deleted_hubs"] and len(hubs) == row["hubs"]
    survivors = set(labels).difference(hubs)
    retained = [(u, v) for u, v in edges if u in survivors and v in survivors]
    training = [(u, v) for u, v in retained if (u, v) not in mask]
    assert detail["training_edges"] == [list(edge) for edge in training]

    # The source-depth recurrence characterizes depth uniquely on a DAG.
    strata = detail["strata"]
    labels_by_node = detail["communities"]
    assert set(strata) == set(labels_by_node) == survivors
    parents = defaultdict(list)
    out_degree = Counter()
    for u, v in training:
        parents[v].append(u)
        out_degree[u] += 1
    donors = defaultdict(list)
    for node, (depth, in_bin, out_bin) in strata.items():
        assert depth == max((strata[u][0] + 1 for u in parents[node]), default=0)
        assert (in_bin, out_bin) == (len(parents[node]).bit_length(), out_degree[node].bit_length())
        donors[tuple(strata[node])].append(node)
    assert sorted(Counter(labels_by_node.values()).values()) == row["community_sizes"]

    held = [edge for edge in retained if edge in mask]
    assert row["held"] == len(held)
    observed = variable = 0
    expected = Fraction()
    for (u, v), outcome in zip(held, detail["outcomes"], strict=True):
        # Enumerate all distinct donor pairs for these endpoints. Each pair
        # has equal probability under a uniform within-stratum permutation.
        different = total = 0
        for left in donors[tuple(strata[u])]:
            for right in donors[tuple(strata[v])]:
                if left != right:
                    total += 1
                    different += labels_by_node[left] != labels_by_node[right]
        probability = Fraction(different, total)
        crossing = labels_by_node[u] != labels_by_node[v]
        assert outcome == {"edge": [u, v], "crossing": crossing, "null": str(probability)}
        expected += probability
        observed += crossing
        variable += 0 < probability < 1
    assert (observed, expected, variable) == (
        row["observed_cuts"], Fraction(row["expected_cuts"]), row["variable_edges"]
    )
    return observed, expected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifact_dir", type=Path)
    args = parser.parse_args()
    recorded = json.loads((HERE / "result.json").read_bytes())
    replay = json.loads((args.artifact_dir / "result.json").read_bytes())
    details = json.loads((args.artifact_dir / "wkg-48-details.json").read_bytes())
    data = Path(os.environ.get("MATHGRAPH_DATA", HERE.parents[2] / "mathgraph-data"))
    raw = (data / "cloud50-wkg/blueprints.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == recorded["input_sha256"]
    corpus = json.loads(raw)["projects"]
    for key in recorded.keys() | replay.keys():
        if key not in {"revision", "versions"}:
            assert recorded[key] == replay[key], key
    projects = replay["projects"]
    assert projects.keys() == details.keys() == corpus.keys()
    passed = fits = held = 0
    for name, project in projects.items():
        rows = project["seeds"]
        assert [row["seed"] for row in rows] == list(range(16))
        observed = 0
        expected = Fraction()
        for row, detail in zip(rows, details[name], strict=True):
            cuts, null = check_seed(corpus[name], row, detail)
            observed += cuts
            expected += null
        n = sum(row["held"] for row in rows)
        assert (n, observed, expected) == (
            project["held"], project["observed_cuts"], Fraction(project["expected_cuts"])
        )
        assert all(row["held"] for row in rows) and any(row["variable_edges"] for row in rows)
        assert project["eligible"] and project["meets_margin"] == (10 * observed <= 9 * expected)
        if not project["meets_margin"]:
            witness = project["adverse_edge"]
            assert witness["crossing"] and Fraction(witness["null"]) < 1
            assert {k: v for k, v in witness.items() if k != "seed"} in details[name][witness["seed"]]["outcomes"]
        passed += project["meets_margin"]
        fits += len(rows)
        held += n
    assert passed == replay["passing_projects"] == 3
    assert len(projects) == replay["eligible_projects"] == 6 and replay["verdict"] == "FAIL"
    print(f"Verified {fits} fits, {held} held-out edge occurrences, and {passed}/{len(projects)} passes.")


if __name__ == "__main__":
    main()

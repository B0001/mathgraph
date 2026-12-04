"""Check a replay against the archived scores and reconstruct the saved twin pairs."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

import networkx as nx


def check_pair(graph, pair):
    # Topological generations give longest-path depths independently of the runner.
    depths = {node: depth for depth, layer in enumerate(nx.topological_generations(graph))
              for node in layer}
    reverse = graph.reverse(copy=False)
    locals_ = []
    for witness in pair:
        root = witness["root"]
        assert graph.in_degree(root) > 0
        nodes = nx.single_source_shortest_path_length(reverse, root, cutoff=2)
        local = graph.subgraph(nodes).copy()
        assert {node: depths[node] for node in local} == witness["node_depths"]
        assert sorted(map(list, local.edges)) == witness["edges"]
        nx.set_node_attributes(local, {v: (depths[v], v == root) for v in local}, "color")
        locals_.append(local)
    assert len(pair) == 2 and pair[0]["root"] != pair[1]["root"]
    assert nx.is_isomorphic(*locals_, node_match=lambda a, b: a["color"] == b["color"])
    counts = Counter(depths[node] for node in graph if graph.in_degree(node))
    return sum(n * (n - 1) // 2 for n in counts.values())


def verify(frozen, replay_dir):
    directory = Path(__file__).resolve().parent
    archived = json.loads((directory / "result.json").read_bytes())
    replay = json.loads((replay_dir / "result.json").read_bytes())
    # The current checkout and interpreter patch version can differ from the worker.
    for record in (archived, replay):
        record.pop("source_revision")
        record["packages"].pop("python")
    assert archived == replay
    raw = frozen.read_bytes()
    assert sha256(raw).hexdigest() == archived["input_sha256"] == archived["expected_input_sha256"]
    assert sha256((directory / "run.py").read_bytes()).hexdigest() == archived["script_sha256"]
    snapshots = json.loads(raw)["projects"]
    nulls = json.loads((replay_dir / "wkg-47-null-witness-edges.json").read_bytes())
    assert snapshots.keys() == nulls.keys() == archived["projects"].keys()
    qualifying = 0
    for name, row in archived["projects"].items():
        snapshot = snapshots[name]
        observed = nx.DiGraph()
        observed.add_nodes_from(snapshot["nodes"])
        observed.add_edges_from(snapshot["edges"])
        denominator = check_pair(observed, row["observed"]["witness"])
        assert denominator == row["observed"]["eligible_pairs"]
        null = nx.DiGraph()
        null.add_nodes_from(observed)
        null.add_edges_from(nulls[name]["edges"])
        assert nulls[name]["seed"] == row["null_witness"]["seed"]
        assert check_pair(null, row["null_witness"]["pair"]) == denominator
        scores = row["null_scores"]
        assert len(scores) == len({draw["seed"] for draw in scores}) == 32
        threshold = sorted(draw["pairs"] for draw in scores)[30]
        assert threshold == row["null_p95"]
        assert row["qualifies"] == (row["observed"]["pairs"] > threshold)
        qualifying += row["qualifies"]
    assert len(snapshots) == archived["completed_projects"] == 6
    assert qualifying == archived["qualifying_projects"]
    assert archived["verdict"] == ("SUPPORTED" if qualifying >= 4 else "UNSUPPORTED")
    print(f"192 scores matched, 12 witness pairs verified, {qualifying}/6 projects qualified.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frozen", type=Path)
    parser.add_argument("replay_dir", type=Path)
    args = parser.parse_args()
    verify(args.frozen, args.replay_dir)

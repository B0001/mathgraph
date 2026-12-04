"""Count exact rooted prerequisite twins under a depth-preserving DAG null."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
from importlib.metadata import version
from itertools import combinations
import json
import math
import os
from pathlib import Path
import platform
import random
import resource
import signal
import subprocess
import time

PIN = "56c0388838ff83d3624ca31669d99452eebb195172133c1e7dbb35184d49cdb4"
SETTINGS = {
    "radius": 2,
    "minimum_indegree": 1,
    "depth_color": "exact longest-path depth",
    "proposals_per_edge": 20,
    "unique_draws": 32,
    "seed_range_inclusive": [0, 127],
    "percentile": 0.95,
    "minimum_qualifying_projects": 4,
    "seconds": 1500,
    "address_space_bytes": 4 * 1024**3,
}


def depths(graph):
    import networkx as nx

    depth = {}
    for node in nx.topological_sort(graph):
        depth[node] = 1 + max((depth[parent] for parent in graph.predecessors(node)), default=-1)
    return depth


def neighborhood(graph, depth, root):
    parents = set(graph.predecessors(root))
    nodes = parents | {root}
    for parent in parents:
        nodes.update(graph.predecessors(parent))
    local = graph.subgraph(nodes).copy()
    for node in local:
        local.nodes[node]["color"] = (depth[node], node == root)
    return local


def signature(local):
    return frozenset(Counter(
        (attrs["color"], local.in_degree(node), local.out_degree(node))
        for node, attrs in local.nodes(data=True)
    ).items())


def witness(root, graph):
    return {
        "root": root,
        "node_depths": {node: graph.nodes[node]["color"][0] for node in sorted(graph)},
        "edges": sorted(graph.edges()),
    }


def score(graph, depth):
    import networkx as nx

    buckets = defaultdict(list)
    root_counts = Counter()
    pairs = 0
    first_pair = None
    for root in sorted(graph):
        if not graph.in_degree(root):
            continue
        root_counts[depth[root]] += 1
        local = neighborhood(graph, depth, root)
        groups = buckets[signature(local)]
        for group in groups:
            other, representative, count = group
            if nx.is_isomorphic(local, representative, node_match=lambda a, b: a["color"] == b["color"]):
                pairs += count
                group[2] += 1
                if first_pair is None:
                    first_pair = [witness(other, representative), witness(root, local)]
                break
        else:
            groups.append([root, local, 1])
    return {
        "pairs": pairs,
        "eligible_pairs": sum(math.comb(count, 2) for count in root_counts.values()),
        "witness": first_pair,
    }


def rewire(edges, depth, seed, proposals):
    rng = random.Random(seed)
    groups = defaultdict(list)
    for source, target in sorted(edges):
        groups[depth[source]].append((source, target))
    mutable = [group for group in groups.values() if len(group) >= 2]
    weights = [math.comb(len(group), 2) for group in mutable]
    current = set(edges)
    accepted = 0
    for _ in range(proposals if mutable else 0):
        group = rng.choices(mutable, weights=weights)[0]
        i, j = rng.sample(range(len(group)), 2)
        a, b = group[i]
        c, d = group[j]
        if a == c or b == d or (a, d) in current or (c, b) in current:
            continue
        current.remove((a, b))
        current.remove((c, d))
        group[i], group[j] = (a, d), (c, b)
        current.update((group[i], group[j]))
        accepted += 1
    return frozenset(current), accepted, proposals if mutable else 0


def load_graph(snapshot, expected):
    import networkx as nx

    nodes, edges = snapshot["nodes"], [tuple(edge) for edge in snapshot["edges"]]
    if len(set(nodes)) != len(nodes) or len(set(edges)) != len(edges):
        raise ValueError("duplicate nodes or edges in frozen export")
    node_set = set(nodes)
    if any(u not in node_set or v not in node_set for u, v in edges):
        raise ValueError("edge endpoint missing from frozen nodes")
    if (len(nodes), len(edges)) != expected:
        raise ValueError(f"observed {(len(nodes), len(edges))}, expected {expected}")
    graph = nx.DiGraph()
    graph.add_nodes_from(nodes)
    graph.add_edges_from(edges)
    return graph


def save(path, record):
    scratch = path.with_suffix(".tmp")
    scratch.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")
    scratch.replace(path)


class SearchTimeout(Exception):
    pass


def expire(_signal, _frame):
    raise SearchTimeout("1500-second search ceiling exhausted")


def evaluate(snapshot, expected, row, checkpoint, terminal_witnesses):
    import networkx as nx

    graph = load_graph(snapshot, expected)
    depth = depths(graph)
    row["observed"] = score(graph, depth)
    original = frozenset(graph.edges)
    seen = {original}
    for seed in range(128):
        edges, accepted, proposals = rewire(
            original, depth, seed, SETTINGS["proposals_per_edge"] * len(original)
        )
        trial = {"seed": seed, "accepted": accepted, "proposals": proposals}
        if edges in seen:
            trial["status"] = "observed" if edges == original else "duplicate"
        else:
            null = nx.DiGraph()
            null.add_nodes_from(graph)
            null.add_edges_from(sorted(edges))
            if (dict(null.in_degree()) != dict(graph.in_degree())
                    or dict(null.out_degree()) != dict(graph.out_degree())
                    or depths(null) != depth):
                raise ValueError(f"invalid null graph for seed {seed}")
            result = score(null, depth)
            if result["eligible_pairs"] != row["observed"]["eligible_pairs"]:
                raise ValueError(f"eligible root-pair denominator changed at seed {seed}")
            if row["null_witness"] is None and result["witness"] is not None:
                row["null_witness"] = {"seed": seed, "pair": result["witness"]}
                terminal_witnesses[row["project"]] = {"seed": seed, "edges": sorted(edges)}
            seen.add(edges)
            row["null_scores"].append({"seed": seed, "pairs": result["pairs"]})
            trial["status"] = "unique"
        row["trials"].append(trial)
        checkpoint()
        if len(row["null_scores"]) == SETTINGS["unique_draws"]:
            scores = sorted(draw["pairs"] for draw in row["null_scores"])
            rank = math.ceil(SETTINGS["percentile"] * len(scores))
            row["null_p95"] = scores[rank - 1]
            row["excess_over_p95"] = row["observed"]["pairs"] - row["null_p95"]
            row["qualifies"] = row["excess_over_p95"] > 0
            return
    raise ValueError("seed budget exhausted before 32 unique null draws")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--artifact-dir", required=True, type=Path)
    args = parser.parse_args()
    started = time.monotonic()
    rows = {}
    record = {
        "settings": SETTINGS,
        "expected_input_sha256": PIN,
        "input_relative_path": "cloud50-wkg/blueprints.json",
        "verdict": "INCONCLUSIVE",
        "projects": rows,
        "errors": [],
        "expected_projects": 6,
        "packages": {"python": platform.python_version()},
        "source_revision": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        "script_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    args.artifact_dir.mkdir(parents=True, exist_ok=True)
    terminal_witnesses = {}

    def checkpoint():
        record["completed_projects"] = sum("qualifies" in row for row in rows.values())
        record["unique_draws"] = sum(len(row["null_scores"]) for row in rows.values())
        record["qualifying_projects"] = sum(row.get("qualifies", False) for row in rows.values())
        save(args.output, record)

    signal.signal(signal.SIGALRM, expire)
    signal.setitimer(signal.ITIMER_REAL, SETTINGS["seconds"])
    try:
        soft, hard = resource.getrlimit(resource.RLIMIT_AS)
        limit = min(value for value in (soft, SETTINGS["address_space_bytes"]) if value >= 0)
        resource.setrlimit(resource.RLIMIT_AS, (limit, hard))
        record["applied_address_space_bytes"] = limit
        for package in ("mathgraph", "numpy", "networkx"):
            record["packages"][package] = version(package)
        from mathgraph.discovery.ablation_bench import PROJECTS

        for project, nodes, edges in PROJECTS:
            rows[project] = {
                "project": project,
                "nodes": nodes,
                "edges": edges,
                "null_scores": [],
                "trials": [],
                "null_witness": None,
            }
        checkpoint()
        data_path = Path(os.environ["MATHGRAPH_DATA"]) / record["input_relative_path"]
        raw = data_path.read_bytes()
        record["input_sha256"] = sha256(raw).hexdigest()
        if record["input_sha256"] != PIN:
            raise ValueError(f"frozen input SHA-256 differs from {PIN}")
        export = json.loads(raw)
        snapshots = export["projects"]
        if set(snapshots) != set(rows) or export["export"] != "authored uses edges, prerequisite to dependent":
            raise ValueError("frozen export projects or edge orientation differ")
        for project, row in rows.items():
            print(f"Scoring {project}", flush=True)
            try:
                snapshot = snapshots[project]
                row["source"] = {key: snapshot[key] for key in ("commit", "tex_sha256")}
                evaluate(snapshot, (row["nodes"], row["edges"]), row, checkpoint, terminal_witnesses)
            except (MemoryError, SearchTimeout):
                raise
            except Exception as error:
                row["error"] = f"{type(error).__name__}: {error}"
            checkpoint()
    except Exception as error:
        record["errors"].append(f"{type(error).__name__}: {error}")
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)

    for row in rows.values():
        trials = row.pop("trials")
        counts = Counter(trial["status"] for trial in trials)
        row["accepted_proposals"] = sum(trial["accepted"] for trial in trials)
        row["proposals"] = sum(trial["proposals"] for trial in trials)
        row["attempts"] = sum(counts.values())
        row["duplicates"] = counts["duplicate"]
        row["returned_observed"] = counts["observed"]
        if "qualifies" not in row:
            row.setdefault("error", "project did not complete")
    if len(rows) == 6 and all("qualifies" in row for row in rows.values()) and not record["errors"]:
        qualifying = sum(row["qualifies"] for row in rows.values())
        record["verdict"] = "SUPPORTED" if qualifying >= SETTINGS["minimum_qualifying_projects"] else "UNSUPPORTED"
    record["skipped_projects"] = record["expected_projects"] - sum("observed" in row for row in rows.values())
    save(args.artifact_dir / "wkg-47-null-witness-edges.json", terminal_witnesses)
    checkpoint()
    print(f'{record["verdict"]}: {record["completed_projects"]}/6 complete, '
          f'{record["qualifying_projects"]}/6 qualify, {record["unique_draws"]} unique draws')
    print(f"Search wall seconds: {time.monotonic() - started:.3f}", flush=True)
    return int(record["verdict"] == "INCONCLUSIVE")


if __name__ == "__main__":
    raise SystemExit(main())

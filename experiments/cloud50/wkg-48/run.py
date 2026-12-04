#!/usr/bin/env python3
"""Score held-out cuts against the exact degree/depth-conditioned null."""
import hashlib
import json
import os
import platform
import random
import resource
import signal
import subprocess
import time
from collections import Counter, defaultdict
from fractions import Fraction
from importlib.metadata import version
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
INPUT_HASH = "56c0388838ff83d3624ca31669d99452eebb195172133c1e7dbb35184d49cdb4"
PREREG_HASH = "300cbd5aaa96055b84ced0c89cf450ebcabea5f009344959f75d71b8bad25587"
SEEDS = range(16)
LIMIT_SECONDS = 1500
LIMIT_BYTES = 4 * 1024**3


def reachability_graph(dag):
    import networkx as nx

    graph = nx.Graph()
    graph.add_nodes_from(sorted(dag))
    for source in graph:
        graph.add_edges_from((source, target) for target in sorted(nx.descendants(dag, source)))
    return graph


def fit(dag):
    import networkx as nx

    graph = reachability_graph(dag)
    communities = (
        nx.community.greedy_modularity_communities(graph, resolution=1)
        if graph.number_of_edges()
        else [{node} for node in graph]
    )
    return {node: label for label, group in enumerate(sorted(communities, key=min))
            for node in group}


def strata_for(dag):
    import networkx as nx

    depth = {}
    for node in nx.topological_sort(dag):
        depth[node] = max((depth[parent] + 1 for parent in dag.predecessors(node)), default=0)
    return {node: (depth[node], dag.in_degree(node).bit_length(), dag.out_degree(node).bit_length())
            for node in dag}


def cut_probabilities(edges, groups, strata):
    counts = defaultdict(Counter)
    for node, label in groups.items():
        counts[strata[node]][label] += 1
    sizes = {key: sum(hist.values()) for key, hist in counts.items()}
    for u, v in edges:
        left, right = strata[u], strata[v]
        same = left == right
        within = sum(count * (counts[right][label] - same)
                     for label, count in counts[left].items())
        yield 1 - Fraction(within, sizes[left] * (sizes[right] - same))


def score(labels, edges, seed):
    import networkx as nx

    test = set(random.Random(seed).sample(edges, (len(edges) + 2) // 5))
    dag = nx.DiGraph()
    dag.add_nodes_from(range(len(labels)))
    dag.add_edges_from(edge for edge in edges if edge not in test)
    hub_order = sorted(dag, key=lambda node: (-dag.degree(node), node))
    hubs = hub_order[:(len(labels) + 9) // 10]
    dag.remove_nodes_from(hubs)
    held = sorted((u, v) for u, v in test if u in dag and v in dag)
    groups = fit(dag)
    strata = strata_for(dag)
    outcomes = []
    witness = None
    expected = Fraction()
    observed = 0
    variable = 0
    for (u, v), probability in zip(held, cut_probabilities(held, groups, strata)):
        crossing = groups[u] != groups[v]
        observed += crossing
        expected += probability
        variable += 0 < probability < 1
        local = {"edge": [labels[u], labels[v]], "crossing": crossing, "null": str(probability)}
        outcomes.append(local)
        if witness is None and crossing and probability < 1:
            witness = local
    summary = {
        "seed": seed, "held": len(held), "masked": len(test), "hubs": len(hubs),
        "community_sizes": sorted(Counter(groups.values()).values()),
        "observed_cuts": observed, "expected_cuts": str(expected), "variable_edges": variable,
    }
    if not held:
        summary["skip"] = "no held-out edge survived hub deletion"
    details = {
        "seed": seed, "deleted_hubs": [labels[node] for node in hubs],
        "mask": [[labels[u], labels[v]] for u, v in sorted(test)],
        "training_edges": [[labels[u], labels[v]] for u, v in sorted(dag.edges)],
        "communities": {labels[node]: groups[node] for node in sorted(groups)},
        "strata": {labels[node]: strata[node] for node in sorted(strata)},
        "outcomes": outcomes,
    }
    return summary, details, witness


def validate(snapshot, nodes, edge_count):
    import networkx as nx

    labels = sorted(snapshot["nodes"])
    indices = {label: node for node, label in enumerate(labels)}
    edges = sorted((indices[u], indices[v]) for u, v in snapshot["edges"])
    if (len(labels), len(indices), len(edges), len(set(edges))) != (
        nodes, nodes, edge_count, edge_count
    ):
        raise ValueError("snapshot differs from the pinned simple graph counts")
    if {node for edge in edges for node in edge} != set(indices.values()):
        raise ValueError("snapshot contains original isolates")
    if not nx.is_directed_acyclic_graph(nx.DiGraph(edges)):
        raise ValueError("snapshot contains a directed cycle or loop")
    return labels, edges


def evaluate(snapshot, nodes, edge_count):
    labels, edges = validate(snapshot, nodes, edge_count)
    rows, details, witnesses = zip(*(score(labels, edges, seed) for seed in SEEDS))
    held = sum(row["held"] for row in rows)
    observed = sum(row["observed_cuts"] for row in rows)
    expected = sum(Fraction(row["expected_cuts"]) for row in rows)
    variable = sum(row["variable_edges"] for row in rows)
    eligible = all(row["held"] for row in rows) and expected > 0 and variable > 0
    result = {
        "commit": snapshot["commit"], "tex_sha256": snapshot["tex_sha256"],
        "nodes": nodes, "edges": edge_count, "seeds": rows,
        "held": held, "observed_cuts": observed, "expected_cuts": str(expected),
        "observed_leakage": observed / held if held else None,
        "matched_leakage": float(expected / held) if held else None,
        "relative_reduction": float(1 - observed / expected) if expected else None,
        "eligible": eligible, "meets_margin": eligible and observed <= Fraction(9, 10) * expected,
    }
    if not eligible:
        result["skip"] = "requires surviving test edges in every seed and a variable positive null"
    if eligible and not result["meets_margin"]:
        result["adverse_edge"] = next(
            ({"seed": seed, **witness} for seed, witness in zip(SEEDS, witnesses) if witness),
            None,
        )
    return result, details


def timeout(_signum, _frame):
    raise TimeoutError(f"scoring exceeded {LIMIT_SECONDS} seconds")


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def main():
    start = time.monotonic()
    results = {
        "verdict": "INCONCLUSIVE", "projects": {}, "planned_projects": 6,
        "settings": {"seeds": list(SEEDS), "holdout": "(E + 2) // 5", "hub_count": "(n + 9) // 10",
                     "resolution": 1, "margin": "1/10", "required_projects": 4,
                     "wall_seconds": LIMIT_SECONDS, "address_space_bytes": LIMIT_BYTES},
        "chapter_analysis": False,
    }
    evidence = {}
    try:
        _, hard = resource.getrlimit(resource.RLIMIT_AS)
        cap = LIMIT_BYTES if hard == resource.RLIM_INFINITY else min(hard, LIMIT_BYTES)
        resource.setrlimit(resource.RLIMIT_AS, (cap, hard))
        signal.signal(signal.SIGALRM, timeout)
        signal.setitimer(signal.ITIMER_REAL, max(0.001, LIMIT_SECONDS - (time.monotonic() - start)))

        from mathgraph.discovery.ablation_bench import PROJECTS

        results["revision"] = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, timeout=5
        ).strip()
        results["versions"] = {"python": platform.python_version(),
                               **{pkg: version(pkg) for pkg in ("mathgraph", "networkx", "numpy")}}
        results["prereg_sha256"] = hashlib.sha256((HERE / "prereg.md").read_bytes()).hexdigest()
        if results["prereg_sha256"] != PREREG_HASH:
            raise ValueError("preregistration checksum mismatch")
        data = Path(os.environ.get("MATHGRAPH_DATA", ROOT / "mathgraph-data"))
        raw = (data / "cloud50-wkg/blueprints.json").read_bytes()
        results["input_sha256"] = hashlib.sha256(raw).hexdigest()
        if results["input_sha256"] != INPUT_HASH:
            raise ValueError("frozen input checksum mismatch")
        corpus = json.loads(raw)
        if (corpus["export"] != "authored uses edges, prerequisite to dependent"
                or set(corpus["projects"]) != {name for name, *_ in PROJECTS}):
            raise ValueError("unexpected export declaration or project set")
        for name, nodes, edges in PROJECTS:
            results["projects"][name], evidence[name] = evaluate(corpus["projects"][name], nodes, edges)
        eligible = sum(project["eligible"] for project in results["projects"].values())
        passes = sum(project["meets_margin"] for project in results["projects"].values())
        if eligible >= 4:
            results["verdict"] = "PASS" if passes >= 4 else "FAIL"
        else:
            results["error"] = "fewer than four eligible projects"
    except (OSError, ValueError, KeyError, ImportError, MemoryError, RuntimeError,
            subprocess.SubprocessError) as error:
        results["error"] = f"{type(error).__name__}: {error}"
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)

    results["scored_projects"] = len(results["projects"])
    results["eligible_projects"] = sum(p["eligible"] for p in results["projects"].values())
    results["passing_projects"] = sum(p["meets_margin"] for p in results["projects"].values())
    write_json(HERE / "result.json", results)
    artifact_dir = os.environ.get("MATHGRAPH_ARTIFACT_DIR")
    if artifact_dir:
        directory = Path(artifact_dir)
        directory.mkdir(parents=True, exist_ok=True)
        write_json(directory / "wkg-48-details.json", evidence)
    print(f'{results["verdict"]}: {results["passing_projects"]}/{results["eligible_projects"]} '
          f'eligible projects met the margin ({results["scored_projects"]}/6 scored)')
    if "error" in results:
        print(results["error"])
    print(f"Search wall time: {time.monotonic() - start:.3f} seconds")
    return int(results["verdict"] == "INCONCLUSIVE")


if __name__ == "__main__":
    raise SystemExit(main())

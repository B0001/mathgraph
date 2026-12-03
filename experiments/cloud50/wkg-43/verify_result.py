"""Post-run audit of tied real nominations and witnesses on the frozen export."""
from collections import Counter
from fractions import Fraction
from itertools import combinations, product
import json
import os
from pathlib import Path

import networkx as nx

from run import HERE, ROOT, NAMES, INPUT, digest, load_blinded


def exact_signatures(graph):
    """Exact equality classes for zero distance, without floating point."""
    degrees = {v: (graph.in_degree(v), graph.out_degree(v)) for v in graph}
    bins = {v: (min(3, i), min(3, o)) for v, (i, o) in degrees.items()}

    def distribution(neighbors):
        counts = Counter(bins[x] for x in neighbors)
        n = sum(counts.values())
        return sorted((k, Fraction(v, n)) for k, v in counts.items())

    return {v: (degree, distribution(graph.predecessors(v)), distribution(graph.successors(v)))
            for v, degree in degrees.items() if degree[0] >= 2}


def main():
    result = json.loads((HERE / "result.json").read_text())
    path = Path(os.environ.get("MATHGRAPH_DATA", ROOT / "mathgraph-data")) / "cloud50-wkg/blueprints.json"
    assert result["input_sha256"] == INPUT
    graphs, labels = load_blinded(path, {"inputs": {}})
    sigs = [exact_signatures(g) for g in graphs]
    ties = {"degree": [], "role": []}
    total = 0
    for i, j in combinations(range(len(graphs)), 2):
        for (u, a), (v, b) in product(sigs[i].items(), sigs[j].items()):
            total += 1
            if a[0] == b[0]:
                pair = [i, u, j, v]
                rank = (digest("/".join(map(str, pair)).encode("ascii")), pair)
                ties["degree"].append(rank)
                if a == b:
                    ties["role"].append(rank)

    # Every diamond ending at the root lies within two upstream edges.
    pattern = nx.DiGraph([(0, 1), (0, 2), (1, 3), (2, 3)])
    for method, candidates in result["nominees"].items():
        top = sorted(ties[method])[:2]
        assert top == [(c["tie_sha256"], c["opaque_pair"]) for c in candidates]
        for c in candidates:
            i, u, j, v = c["opaque_pair"]
            flags = []
            for (k, r), side in zip(((i, u), (j, v)), c["sides"]):
                graph = graphs[k]
                assert side["project"] == NAMES[k] and side["root"] == labels[k][r]
                ancestors = nx.single_source_shortest_path_length(graph.reverse(copy=False), r, cutoff=2)
                matches = []
                for others in combinations(set(ancestors) - {r}, 3):
                    sub = graph.subgraph((*others, r))
                    if sub.out_degree(r) == 0 and nx.is_isomorphic(sub, pattern):
                        matches.append({(labels[k][a], labels[k][b]) for a, b in sub.edges})
                flags.append(bool(matches))
                saved = set(map(tuple, side["edges"]))
                if matches:
                    assert saved in matches
                else:
                    assert not saved
            assert all(flags) == c["shared_diamond"]
    assert total == result["progress"]["real_pairs_scored"] == result["real_pairs_planned"]
    print("Audited", total, "real pairs. Zero-distance ties", {m: len(v) for m, v in ties.items()})


if __name__ == "__main__":
    main()

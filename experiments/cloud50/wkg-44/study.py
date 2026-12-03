"""Neighborhoods, paired deletions and project-level analyses for wkg.44."""
from collections import deque
from fractions import Fraction
from math import fsum, log, prod
import random

import networkx as nx
import numpy as np

SIZE = 12
UNITS = 20
SEEDS = range(20)
RATES = (5, 10, 20)
COLUMNS = ("intercept", "nodes", "arcs", "sd_in", "sd_out", "source_fraction", "sink_fraction")


def neighborhoods(graph, project, counts):
    roots = sorted(graph)
    random.Random("wkg44/roots/" + project).shuffle(roots)
    weak = graph.to_undirected(as_view=True)
    seen = set()
    for root in roots:
        counts["roots_visited"] += 1
        queue = deque([root])
        nodes = {root}
        while queue and len(nodes) < SIZE:
            for v in sorted(weak[queue.popleft()]):
                if v not in nodes:
                    nodes.add(v)
                    queue.append(v)
                    if len(nodes) == SIZE:
                        break
        key = frozenset(nodes)
        if len(nodes) < SIZE:
            counts["short"] += 1
        elif key in seen:
            counts["duplicate"] += 1
        else:
            seen.add(key)
            yield root, graph.subgraph(nodes).copy()
            if len(seen) == UNITS:
                break


def rewire(graph, rng):
    control = graph.copy()
    position = {v: i for i, v in enumerate(nx.lexicographical_topological_sort(graph))}
    accepted = 0
    for _ in range(20 * graph.number_of_edges()):
        (a, b), (c, d) = rng.sample(sorted(control.edges), 2)
        if (a == c or b == d or position[a] >= position[d] or position[c] >= position[b]
                or control.has_edge(a, d) or control.has_edge(c, b)):
            continue
        old, new = [(a, b), (c, d)], [(a, d), (c, b)]
        control.remove_edges_from(old)
        control.add_edges_from(new)
        if nx.is_weakly_connected(control):
            accepted += 1
        else:
            control.remove_edges_from(new)
            control.add_edges_from(old)
    return control, accepted


def reach(graph):
    return sum(len(nx.descendants(graph, v)) for v in graph)


def layers(graph):
    return [len(generation) for generation in nx.topological_generations(graph)]


def entropy(graph):
    n = len(graph)
    return -fsum(k / n * log(k / n) for k in layers(graph)) / log(n)


def baseline(graph):
    degrees = np.array([(graph.in_degree(v), graph.out_degree(v)) for v in sorted(graph)])
    return [1, len(graph), graph.number_of_edges(), *degrees.std(axis=0).tolist(),
            *(degrees == 0).mean(axis=0).tolist()]


def measure(graph):
    edges = sorted(graph.edges)
    m = len(edges)
    counts = [(m * q + 50) // 100 for q in RATES]
    before = reach(graph)
    after = []
    for seed in SEEDS:
        indices = list(range(m))
        random.Random(seed).shuffle(indices)
        masked = graph.copy()
        row = []
        start = 0
        for stop in counts:
            masked.remove_edges_from(edges[i] for i in indices[start:stop])
            row.append(reach(masked))
            start = stop
        after.append(row)
    losses = 1 - np.array(after) / before
    return dict(edges=edges, design=baseline(graph), layers=layers(graph), H=entropy(graph),
                R=before, masked_counts=counts, remaining_pairs=after,
                F_by_rate=losses.mean(axis=0).tolist(), F=float(losses.mean()))


def fit_arrays(units, kind):
    return tuple(np.array([row[kind][key] for row in units], dtype=float)
                 for key in ("design", "H", "F"))


def partial_correlation(units, kind):
    if not units:
        return dict(r=None, rank=0, reason="no units")
    x, h, f = fit_arrays(units, kind)
    both = np.column_stack([h, f])
    beta, _, rank, _ = np.linalg.lstsq(x, both, rcond=None)
    residual = both - x @ beta
    norms = np.linalg.norm(residual, axis=0)
    info = dict(rank=int(rank), residual_norms=norms.tolist(), r=None)
    if len(units) < rank + 3:
        info["reason"] = "fewer than rank + 3 units"
    elif min(norms) <= 1e-10:
        info["reason"] = "degenerate residual"
    else:
        info["r"] = float(np.corrcoef(residual.T)[0, 1])
    return info


def held_out(train, test):
    x, h, f = fit_arrays(train, "authored")
    xt, ht, ft = fit_arrays(test, "authored")
    predictions = {}
    summary = dict(train_units=len(train), test_units=len(test))
    for method in ("baseline", "augmented"):
        if method == "augmented":
            x, xt = np.column_stack([x, h]), np.column_stack([xt, ht])
        beta = np.linalg.lstsq(x, f, rcond=None)[0]
        pred = xt @ beta
        errors = np.abs(pred - ft)
        summary[method] = dict(absolute_error_sum=float(errors.sum()), mae=float(errors.mean()))
        predictions[method] = pred.tolist()
    return summary, predictions


def exact_one_loss(graph):
    before = reach(graph)
    lost = 0
    for edge in graph.edges:
        residual = graph.copy()
        residual.remove_edge(*edge)
        lost += before - reach(residual)
    return Fraction(lost, before * graph.number_of_edges())


def reversal(left, right):
    """Exact strict opposite signs for H and expected single-deletion loss."""
    if len(left) < 2 or any(not nx.is_weakly_connected(g) for g in (left, right)):
        return False
    for v in left:
        if (left.in_degree(v), left.out_degree(v)) != (right.in_degree(v), right.out_degree(v)):
            return False
    # At fixed n, a larger product of k**k implies smaller entropy.
    a, b = (prod(k**k for k in layers(g)) for g in (left, right))
    return a != b and (a - b) * (exact_one_loss(left) - exact_one_loss(right)) > 0


def minimized_pair(left, right):
    if not reversal(left, right):
        return None
    while True:
        for v in sorted(left):
            nodes = set(left) - {v}
            a, b = (g.subgraph(nodes).copy() for g in (left, right))
            if reversal(a, b):
                left, right = a, b
                break
        else:
            break

    def describe(g):
        return dict(edges=sorted(g.edges), layers=layers(g), H=entropy(g),
                    expected_one_edge_loss=str(exact_one_loss(g)))

    return dict(nodes=sorted(left), authored=describe(left), control=describe(right))

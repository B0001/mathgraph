"""Independent enumeration checks for the exact subroutines."""

from itertools import combinations, permutations
import json
from pathlib import Path
import unittest

from run import (
    adjacency, evaluate, exact_peak, generate, minimum_separator, misses, schedules,
    weighted_width,
)


class ExperimentTest(unittest.TestCase):
    def test_oracle_against_exhaustive_schedules(self):
        for regime in ("small_sp", "small_layered"):
            for seed in range(10):
                with self.subTest(regime=regime, seed=seed):
                    vertices, edges, _ = generate(regime, seed)
                    optimum = len(vertices)
                    for order in permutations(vertices):
                        position = {v: i for i, v in enumerate(order)}
                        if any(position[u] > position[v] for u, v in edges):
                            continue
                        frontier_peak = max(
                            len({u for u, v in edges if position[u] < t <= position[v]})
                            for t in range(len(vertices) + 1)
                        )
                        optimum = min(optimum, frontier_peak)
                    self.assertEqual(exact_peak(vertices, edges), optimum)

    def test_weighted_antichain_and_separator_against_subsets(self):
        for regime in ("small_sp", "small_layered"):
            for seed in range(10):
                with self.subTest(regime=regime, seed=seed):
                    vertices, edges, _ = generate(regime, seed)
                    pred, succ = adjacency(vertices, edges)

                    def paths(v):
                        if not succ[v]:
                            yield (v,)
                        for w in succ[v]:
                            for suffix in paths(w):
                                yield (v,) + suffix

                    all_paths = [path for v in vertices if not pred[v] for path in paths(v)]
                    ancestors = {v: set() for v in vertices}
                    for path in all_paths:
                        for i, v in enumerate(path):
                            ancestors[v].update(path[:i])
                    weights = {v: 1 + len(succ[v]) for v in vertices}
                    antichains = []
                    for size in range(len(vertices) + 1):
                        for subset in combinations(vertices, size):
                            if all(ancestors[v].isdisjoint(subset) for v in subset):
                                antichains.append(set(subset))
                    costs = [(sum(weights[v] for v in s), s) for s in antichains]
                    self.assertEqual(weighted_width(vertices, ancestors, weights),
                                     max(cost for cost, _ in costs))
                    optimum = min(cost for cost, s in costs
                                  if all(s.intersection(path) for path in all_paths))
                    before, at, after = minimum_separator(vertices, pred, succ, weights)
                    self.assertIn(set(at), antichains)
                    self.assertTrue(all(set(at).intersection(path) for path in all_paths))
                    self.assertEqual(sum(weights[v] for v in at), optimum)
                    part = {v: i for i, block in enumerate((before, at, after)) for v in block}
                    self.assertTrue(all(part[u] <= part[v] for u, v in edges))

    def test_singletons_and_disconnected_components(self):
        vertices = (7, 5, 4, 2)
        edges = [(7, 5), (5, 4)]
        pred, succ = adjacency(vertices, edges)
        _, at, _ = minimum_separator(vertices, pred, succ, {7: 3, 5: 1, 4: 3, 2: 4})
        self.assertEqual(set(at), {5, 2})
        self.assertEqual(exact_peak(vertices, edges), 1)
        self.assertEqual(schedules((2,), [])["separator"], [2])

    def test_saved_witness(self):
        report = json.loads(Path(__file__).with_name("results.json").read_text())
        for regime, witness in report["witnesses"].items():
            with self.subTest(regime=regime):
                for graph in (witness["original"], witness):
                    vertices = tuple(graph["vertices"])
                    edges = [tuple(edge) for edge in graph["edges"]]
                    orders = schedules(vertices, edges)
                    values = evaluate(regime, vertices, edges, orders)
                    self.assertEqual(values, graph["peaks"])
                    self.assertTrue(misses(regime, values))
                self.assertEqual(orders, witness["orders"])

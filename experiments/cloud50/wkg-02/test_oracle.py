"""Exact four-vertex checks, runnable with standard-library unittest."""

import itertools
import unittest
from fractions import Fraction

from run import (average_precision, chain_paths, closure, forced_by_exclusion,
                 longest_path_counts, maximum_matchings)


def subsets(items):
    for length in range(len(items) + 1):
        yield from itertools.combinations(items, length)


def brute_matchings(edges):
    valid = [subset for subset in subsets(edges)
             if len({i for i, _ in subset}) == len(subset)
             and len({j for _, j in subset}) == len(subset)]
    optimum = max(map(len, valid))
    return {matching for matching in valid if len(matching) == optimum}


def brute_baseline(n, edges):
    relation = set(edges)
    for length in range(n, 0, -1):
        paths = [tuple(zip(path, path[1:]))
                 for path in itertools.permutations(range(n), length)
                 if all((i, j) in relation for i, j in zip(path, path[1:]))]
        if paths:
            return [sum(edge in path for path in paths) for edge in edges]
    return []


def verify():
    n = 4
    permutation = (2, 0, 3, 1)

    def relabel(edges):
        return sorted((permutation[i], permutation[j]) for i, j in edges)

    count = 0
    for raw in subsets(list(itertools.combinations(range(n), 2))):
        edges = closure(n, raw)
        matchings = maximum_matchings(n, edges)
        paths = list(map(chain_paths, matchings))
        oracle = brute_matchings(edges)
        if set(matchings) != oracle or len(matchings) != len(oracle):
            raise AssertionError(f"matching enumeration mismatch for {raw}")
        forced = forced_by_exclusion(matchings, paths)
        independent = set.intersection(*(set(closure(n, matching)) for matching in oracle))
        if forced != independent:
            raise AssertionError(f"forced label mismatch for {raw}")
        mapped_edges = relabel(edges)
        if closure(n, relabel(raw)) != mapped_edges:
            raise AssertionError(f"closure relabeling mismatch for {raw}")
        mapped_matchings = maximum_matchings(n, mapped_edges)
        if set(mapped_matchings) != {tuple(relabel(matching)) for matching in oracle}:
            raise AssertionError(f"matching relabeling mismatch for {raw}")
        mapped_forced = forced_by_exclusion(mapped_matchings, list(map(chain_paths, mapped_matchings)))
        if sorted(mapped_forced) != relabel(forced):
            raise AssertionError(f"label relabeling mismatch for {raw}")
        for relation in (edges, mapped_edges):
            baseline = longest_path_counts(n, relation)
            if [baseline[edge] for edge in relation] != brute_baseline(n, relation):
                raise AssertionError(f"longest path mismatch for {relation}")
        count += 1
    if average_precision([True, False, True], [2, 2, 1]) != Fraction(7, 12):
        raise AssertionError("AP tie handling mismatch")
    return {"forward_edge_subsets": count, "relabelings": count, "status": "PASS"}


class OracleTest(unittest.TestCase):
    def test_all_four_vertex_cases(self):
        self.assertEqual(verify()["forward_edge_subsets"], 64)

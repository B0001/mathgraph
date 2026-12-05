"""Independent, set-valued checks of the bitset oracle and local rule."""

from itertools import combinations, product
import unittest

from run import (
    classify_graph,
    contraction_relations,
    neighborhood_rows,
    ordered_graphs,
    strict_reachability,
    vertices,
)


def floyd_warshall(labels, edges):
    reach = set(edges)
    for k in labels:
        for i, j in product(labels, repeat=2):
            if (i, k) in reach and (k, j) in reach:
                reach.add((i, j))
    return reach


def as_edge_set(rows):
    return {(i, j) for i, row in enumerate(rows) for j in vertices(row)}


class ContractionTest(unittest.TestCase):
    def test_redundant_edge_breaks_immediate_twins(self):
        edges = ((0, 1), (0, 2), (1, 2), (1, 3))
        self.assertEqual(classify_graph(4, edges)[2, 3], (True, False, True))

    def test_tied_layer_can_introduce_a_path(self):
        edges = ((0, 2), (1, 3), (3, 4))
        _, outgoing = neighborhood_rows(5, edges)
        before, after = contraction_relations(outgoing, strict_reachability(outgoing), (2, 3))
        self.assertEqual(as_edge_set(after) - as_edge_set(before), {(0, 4)})
        self.assertEqual(classify_graph(5, edges)[2, 3], (False, False, False))

    def test_safe_pair_can_have_different_two_hop_neighborhoods(self):
        edges = ((0, 1), (0, 2), (1, 3))
        self.assertEqual(classify_graph(4, edges)[1, 2], (False, False, True))

    def test_complete_relations_against_set_oracle(self):
        for n in range(5):
            for edges in ordered_graphs(n):
                _, outgoing = neighborhood_rows(n, edges)
                closure = strict_reachability(outgoing)
                original = floyd_warshall(range(n), edges)
                self.assertEqual(as_edge_set(closure), original, (n, edges))
                for keep, drop in combinations(range(n), 2):
                    if (keep, drop) in original or (drop, keep) in original:
                        continue
                    mapping = {i: keep if i == drop else i for i in range(n)}
                    projected = {(mapping[i], mapping[j]) for i, j in original}
                    quotient_edges = {(mapping[i], mapping[j]) for i, j in edges}
                    quotient = floyd_warshall(sorted(set(mapping.values())), quotient_edges)
                    actual_projected, actual_quotient = contraction_relations(
                        outgoing, closure, (keep, drop)
                    )
                    self.assertEqual(as_edge_set(actual_projected), projected, (n, edges, keep, drop))
                    self.assertEqual(as_edge_set(actual_quotient), quotient, (n, edges, keep, drop))

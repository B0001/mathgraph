"""Brute-force checks of run.py, independent of its own oracle_checks."""

import itertools
import unittest
from fractions import Fraction

from run import assess, average_precision

# Every adjacent-layer DAG on these shapes. 2x2x2 is run.py's own oracle
# domain; 1x3x2 reaches detour count 2; 1x2x2x1 has longer chains.
SHAPES = [((0, 1), (2, 3), (4, 5)), ((0,), (1, 2, 3), (4, 5)),
          ((0,), (1, 2), (3, 4), (5,))]


def subsets(items):
    for size in range(len(items) + 1):
        yield from itertools.combinations(items, size)


def paths_from(source, edges):
    """Enumerate nonempty directed paths in a DAG."""
    for start, end in edges:
        if start == source:
            yield (source, end)
            for tail in paths_from(end, edges):
                yield (source,) + tail


def brute_width(nodes, edges):
    comparable = {frozenset((source, path[-1]))
                  for source in nodes for path in paths_from(source, edges)}
    return max(len(vertices) for vertices in subsets(nodes)
               if all(frozenset(pair) not in comparable
                      for pair in itertools.combinations(vertices, 2)))


def brute_detours(edges, candidate):
    """Largest fan in G - uv from u to successors of v: paths sharing only u."""
    u, v = candidate
    targets = {b for a, b in edges if a == v}
    paths = [path for path in paths_from(u, set(edges) - {candidate})
             if path[-1] in targets]
    return max(len(choice) for choice in subsets(paths)
               if len({x for path in choice for x in path[1:]})
               == sum(len(path) - 1 for path in choice))


class SmallOracleTest(unittest.TestCase):
    def test_layered_graphs(self):
        for layers in SHAPES:
            nodes = tuple(itertools.chain.from_iterable(layers))
            possible = [edge for first, second in itertools.pairwise(layers)
                        for edge in itertools.product(first, second)]
            for edges in map(set, subsets(possible)):
                before = brute_width(nodes, edges)
                expected = {(u, v): (before, brute_width(nodes, edges - {(u, v)}),
                                     brute_detours(edges, (u, v)),
                                     sum(a == u for a, _ in edges)
                                     * sum(b == v for _, b in edges))
                            for u, v in edges}
                for names in (nodes, nodes[::-1]):
                    rename = dict(zip(nodes, names))
                    got = assess([tuple(map(rename.get, layer)) for layer in layers],
                                 {(rename[u], rename[v]) for u, v in edges})
                    with self.subTest(layers=layers, edges=sorted(edges), names=names):
                        self.assertEqual({(u, v): got[rename[u], rename[v]]
                                          for u, v in edges}, expected)

    def test_high_detour_cover_can_change_width(self):
        # Constructed, not sampled. Without 0->3, {0, 1, 2, 3} is an antichain,
        # although 0->4->6 and 0->5->7 remain two detours to successors of 3.
        layers = [(0, 1, 2), (3, 4, 5), (6, 7)]
        edges = {(0, 3), (0, 4), (0, 5), (3, 6), (3, 7), (4, 6), (5, 7), (1, 4), (2, 5)}
        self.assertEqual(assess(layers, edges)[(0, 3)][:3], (3, 4, 2))
        self.assertEqual((brute_width(range(8), edges),
                          brute_width(range(8), edges - {(0, 3)}),
                          brute_detours(edges, (0, 3))), (3, 4, 2))

    def test_average_precision(self):
        # AP equals the mean, over positives, of precision at each one's
        # inclusive score threshold. Exhaust every four-item binary ranking.
        for labels in itertools.product((False, True), repeat=4):
            if not any(labels):
                continue
            for scores in itertools.product(range(3), repeat=4):
                precisions = []
                for label, score in zip(labels, scores):
                    if label:
                        selected = [hit for hit, value in zip(labels, scores) if value >= score]
                        precisions.append(Fraction(sum(selected), len(selected)))
                with self.subTest(labels=labels, scores=scores):
                    self.assertEqual(average_precision(list(zip(scores, labels))),
                                     sum(precisions) / len(precisions))


if __name__ == "__main__":
    unittest.main()

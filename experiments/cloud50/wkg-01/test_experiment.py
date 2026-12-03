import itertools
import json
import random
import unittest
from pathlib import Path

from experiment import (FAMILIES, antichain, capacity, conflict, decode, evaluate,
                        generate, graph, hybrid, inclusive_paths, vertices)


def check_oracle():
    checked = 0
    for n in range(1, 6):
        possible = list(itertools.combinations(range(n), 2))
        for edge_mask in range(1 << len(possible)):
            edges = [possible[i] for i in vertices(edge_mask)]
            comparable = set(edges)
            for k in range(n):
                comparable |= {(u, v) for u in range(n) for v in range(n)
                               if (u, k) in comparable and (k, v) in comparable}
            width = max(
                len(subset)
                for size in range(n + 1)
                for subset in itertools.combinations(range(n), size)
                if all(pair not in comparable for pair in itertools.combinations(subset, 2))
            )
            order, _, children = graph(n, edges)
            rows = [row ^ (1 << u) for u, row in
                    enumerate(inclusive_paths(order[::-1], children))]
            assert comparable == {(u, v) for u, row in enumerate(rows) for v in vertices(row)}
            subset, cover = antichain(rows)
            assert len(subset) == cover == width
            assert conflict(rows, subset) is None
            checked += 1
    return checked


def check_relabeling():
    n = 32
    for family in FAMILIES:
        edges = generate(family, n, 1234)
        permutation = list(range(n))
        priority = list(range(n))
        random.Random(49).shuffle(permutation)
        random.Random(142).shuffle(priority)
        original = graph(n, edges)
        renamed = graph(n, [(permutation[u], permutation[v]) for u, v in edges])
        renamed_priority = [permutation[u] for u in priority]
        k = capacity(n)
        assert k > 0
        chosen = hybrid(*original, priority, k)
        renamed_chosen = hybrid(*renamed, renamed_priority, k)
        assert renamed_chosen == [permutation[u] for u in chosen]
        for landmarks, renamed_landmarks in ((chosen, renamed_chosen),
                                             (priority[:k], renamed_priority[:k])):
            rows = decode(*original, landmarks)
            new_rows = decode(*renamed, renamed_landmarks)
            for u, row in enumerate(rows):
                assert new_rows[permutation[u]] == sum(1 << permutation[v] for v in vertices(row))
            assert antichain(rows)[1] == antichain(new_rows)[1]
    return len(FAMILIES)


class ExperimentTest(unittest.TestCase):
    def test_small_exact_oracle(self):
        self.assertEqual(check_oracle(), 1099)

    def test_relabeling(self):
        self.assertEqual(check_relabeling(), len(FAMILIES))

    def test_saved_witnesses(self):
        report = json.loads(Path(__file__).with_name("results.json").read_text())
        self.assertEqual(set(report["witnesses"]), {"original", "reduced"})
        for name, witness in report["witnesses"].items():
            with self.subTest(name=name):
                n, edges = witness["n"], witness["edges"]
                trial = evaluate(n, edges, witness["priority"], include_uniform=False)
                self.assertEqual(trial["width"], witness["width"])
                self.assertEqual(trial["hybrid"], witness["hybrid"])
                self.assertLessEqual(2 * trial["sketch_bits"], trial["exact_bits"])
                u, v = trial["hybrid"]["comparable_pair"]
                reachable = {u}
                for _ in range(n - 1):
                    reachable.update(y for x, y in edges if x in reachable)
                self.assertIn(v, reachable)


if __name__ == "__main__":
    unittest.main()

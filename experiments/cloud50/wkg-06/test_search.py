"""Independent small checks for the interval oracle and feature counts."""

import gzip
from itertools import combinations, permutations
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from replay import ExtensionPairs, replay
from search import Family, average_precision, bit, relations, relabel, three_realizer, verify


def extension_pair_exists(n, mask):
    edges = {(a, n + b) for a in range(n) for b in range(n)
             if mask & bit(n, a, b)}
    pair_sets = []
    for order in permutations(range(2 * n)):
        pairs = {(a, b) for i, a in enumerate(order) for b in order[i + 1:]}
        if edges <= pairs:
            pair_sets.append(pairs)
    return any(first & second == edges
               for first, second in combinations(pair_sets, 2))


def explicit_cycle_counts(n, mask):
    missing = [(a, b) for a in range(n) for b in range(n)
               if not mask & bit(n, a, b)]
    return tuple(
        sum(all(mask & bit(n, pair[0], cycle[(i + 1) % k][1])
                for i, pair in enumerate(cycle))
            for cycle in permutations(missing, k) if cycle[0] == min(cycle))
        for k in (2, 3)
    )


class SearchTest(unittest.TestCase):
    def test_oracle_against_exhaustive_extension_pairs(self):
        samples = {
            2: range(16),
            3: [0, 1, 0b011101110, 0b001010100, 0b111111111],
        }
        for n, masks in samples.items():
            family = Family(n)
            extension_pairs = ExtensionPairs(n)
            for mask in masks:
                with self.subTest(n=n, mask=mask):
                    expected = not extension_pair_exists(n, mask)
                    self.assertEqual(extension_pairs.realizes(mask), not expected)
                    actual, certificate = family.oracle(mask)
                    self.assertEqual(actual, expected)
                    if actual:
                        self.assertEqual(sum(certificate.values()), len(family.orders))
                    else:
                        self.assertTrue(verify(n, mask, certificate["realizer"]))
                    self.assertEqual(family.oracle(relabel(n, mask))[0], expected)
                    self.assertEqual(family.scores(mask)[0], explicit_cycle_counts(n, mask))
                    self.assertEqual(family.scores(mask), family.scores(relabel(n, mask)))

    def test_crowns_and_standard_example(self):
        s3 = 0b011101110
        self.assertEqual(Family(3).scores(s3), ((3, 2), 1))
        self.assertEqual(three_realizer(3, s3)["status"], "certified")
        c8 = sum(bit(4, a, a) | bit(4, a, (a + 1) % 4) for a in range(4))
        self.assertEqual(Family(4).scores(c8)[1], 1)
        two_squares = sum(bit(4, a, b) for a in range(4) for b in range(4)
                          if a // 2 == b // 2)
        self.assertEqual(Family(4).scores(two_squares)[1], 0)

    def test_ap_groups_ties(self):
        self.assertEqual(average_precision({1: {True: 1, False: 1},
                                            0: {True: 1, False: 1}}), 0.5)

    def test_replay_requires_two_orders_for_a_negative_label(self):
        order = list(range(8))
        row = {"n": 4, "seed": None, "mask": 0, "signature": [0, 0], "crowns": 0,
               "dimension_gt_two": False, "realizer": [order, order[::-1], order]}
        with TemporaryDirectory() as directory:
            path = Path(directory) / "bad.jsonl.gz"
            with gzip.open(path, "wt") as stream:
                stream.write(json.dumps(row) + "\n")
            with self.assertRaisesRegex(ValueError, "Invalid realizer"):
                replay(path)

    def test_saved_collision_certificates(self):
        results = json.loads(Path(__file__).with_name("results.json").read_text())
        for n in (4, 5):
            family = Family(n)
            collision = results["families"][str(n)]["collision"]
            low, high = collision["ordered_witnesses"]
            for positive, witness in ((False, low), (True, high)):
                mask = witness["mask"]
                self.assertEqual(list(map(tuple, witness["relations"])), relations(n, mask))
                self.assertEqual(witness["relabeled_mask"], relabel(n, mask))
                for variant in (mask, witness["relabeled_mask"]):
                    self.assertEqual(family.oracle(variant)[0], positive)
                    self.assertEqual(family.scores(variant)[0], tuple(collision["signature"]))
            self.assertEqual(len(low["realizer"]), 2)
            self.assertTrue(verify(n, low["mask"], low["realizer"]))
            check = high["dimension_three_check"]
            if n == 4:
                self.assertEqual(len(check["realizer"]), 3)
                self.assertTrue(verify(n, high["mask"], check["realizer"]))
            else:
                self.assertEqual(check["status"], "call_limit")
                self.assertEqual(check["cover_calls"], results["settings"]["collision_cover_call_limit"])
                self.assertIsNone(check["realizer"])


if __name__ == "__main__":
    unittest.main()

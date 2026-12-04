"""Solver-free checks of the realizer encoding, decoder and DRUP checker."""

from itertools import product
import unittest

from dimension3 import check_drup, decode, encode, standard_mask
from search import relations, verify


def models(clauses, count):
    for bits in product((False, True), repeat=count):
        model = [v if bits[v - 1] else -v for v in range(1, count + 1)]
        if all(any((lit > 0) == bits[abs(lit) - 1] for lit in c) for c in clauses):
            yield model


class EncodingTest(unittest.TestCase):
    def test_standard_two_needs_exactly_two_orders(self):
        n, mask = 2, standard_mask(2)
        edges = set(relations(n, mask))
        var, clauses = encode(2 * n, edges, 1)
        self.assertEqual(list(models(clauses, len(var))), [])
        var, clauses = encode(2 * n, edges, 2)
        found = list(models(clauses, len(var)))
        self.assertTrue(found)
        for model in found:
            self.assertTrue(verify(n, mask, decode(2 * n, var, model, 2)))


class DrupTest(unittest.TestCase):
    UNSAT = [[1, 2], [1, -2], [-1, 2], [-1, -2]]

    def test_accepts_valid_proof(self):
        self.assertTrue(check_drup(self.UNSAT, ["1 0", "d 1 2 0", "0"]))
        self.assertTrue(check_drup(self.UNSAT, ["1 0"]))

    def test_rejects_invalid_proofs(self):
        self.assertFalse(check_drup(self.UNSAT[:3], ["1 0"]))
        self.assertFalse(check_drup(self.UNSAT, ["3 0", "0"]))
        self.assertFalse(check_drup(self.UNSAT, ["d 1 2 0", "d 1 -2 0", "1 0"]))


if __name__ == "__main__":
    unittest.main()

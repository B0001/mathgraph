"""Explicit paths and dense matrices for the single-swap coverage bound."""
import itertools
import math
import unittest
from decimal import Decimal, localcontext

import numpy as np

from mathgraph.discovery import fermionic_coverage as fc


class CoverageTests(unittest.TestCase):
    def test_short_circuits(self):
        # F=001, D=010. Opposite swaps, phase on F, phase on D, zero,
        # and two disallowed swaps which can deliver extra coverage via 100.
        x = np.array([[0., 1, 0], [1, 0, 0], [0, 0, 0]])
        terms = [((0,), (1,), 2.), ((0,), (1,), -1.), ((0,), (0,), 3.),
                 ((1,), (1,), -1.), ((2,), (2,), 2.), ((0,), (2,), 1.), ((1,), (2,), 2.)]
        matrices = [x, -x, np.diag([1., 0, 0]), np.diag([0., -1, 0]), np.diag([0., 0, 1]),
                    x[::-1, ::-1][[1, 0, 2]][:, [1, 0, 2]], x[::-1, ::-1]]
        lam, j, t, fixed = fc.masses(np.array([1, 2, 4]), 1, terms)
        self.assertEqual((lam, j[1], t[1]), (12., .25, .5))
        np.testing.assert_allclose(fixed[:2], [8/12, 7/12])
        p = np.array([abs(c)/lam for _, _, c in terms])
        theta = .63
        gates = []
        for h in matrices:
            e, V = np.linalg.eigh(h)
            gates.append((V * np.exp(-1j*theta*e)) @ V.T)
        np.testing.assert_allclose(gates[0] @ gates[1], np.eye(3), atol=1e-14)
        for n in range(1, 5):
            total = event = relaxed = 0.
            for path in itertools.product(range(len(terms)), repeat=n):
                v = np.eye(3)[0]
                for i in path:
                    v = gates[i] @ v
                mass = math.prod(p[i] for i in path) * abs(v[1])**2
                total += mass
                if any(i < 2 and all(x in (2, 3, 4, 6) for x in path[:k])
                       and all(x in (2, 3, 4, 5) for x in path[k+1:]) for k, i in enumerate(path)):
                    self.assertAlmostEqual(abs(v[1])**2, math.sin(theta)**2)
                    relaxed += mass
                if max(path) < 5 and sum(i < 2 for i in path) == 1:
                    self.assertAlmostEqual(abs(v[1])**2, math.sin(theta)**2)
                    event += mass
            self.assertAlmostEqual(relaxed, float(fc.relaxed_bound(j[1], *fixed[:2], n, theta)))
            self.assertLessEqual(relaxed, total + 1e-14)
            expected = float(fc.bound(j[1], t[1], n, theta))
            self.assertAlmostEqual(event, expected)
            if n == 1:
                self.assertAlmostEqual(total, expected)
            else:
                self.assertGreater(total, expected)

    def test_union_and_limits(self):
        self.assertEqual(fc.bound(1., 0., 1, math.pi/2), 1)
        self.assertEqual(fc.bound(1., 0., 2, math.pi/2), 0)
        self.assertIsNone(fc.repetitions(Decimal(0), 20))
        self.assertEqual(fc.repetitions(Decimal(1), 20), 1)
        # Normal N2, r=1/4, determinant 845. Subtracting q from 1 at
        # the default Decimal precision undercounts this budget by one.
        self.assertEqual(fc.repetitions(Decimal("1.3933289876556286e-14"), 139),
                         684665588933869)
        for q in (.0025, .00011, .9):
            n = fc.repetitions(Decimal(q), 20)
            self.assertLessEqual(20*(1-q)**n, .01)
            self.assertGreater(20*(1-q)**(n-1), .01)
        qs = [Decimal(".005"), Decimal(".002")]
        n = fc.direct_union(qs)
        self.assertLessEqual(sum((1-q)**n for q in qs), .01)
        self.assertGreater(sum((1-q)**(n-1) for q in qs), .01)
        tiny = fc.bound(.1, .5, 2000, .4)
        self.assertGreater(tiny, 0)
        with localcontext() as ctx:
            ctx.prec = 1300
            n = fc.repetitions(tiny, 20)
            self.assertLessEqual(20*(1-tiny)**n, Decimal(".01"))
            self.assertGreater(20*(1-tiny)**(n-1), Decimal(".01"))
            small = Decimal("1e-40")
            self.assertEqual(fc.direct_union([small]*2), fc.repetitions(small, 2))
            self.assertEqual(fc.direct_union([Decimal(1)]), 1)
            self.assertIsNone(fc.direct_union([small, Decimal(0)]))

    def test_best_time_and_outside_shell(self):
        d1 = fc.cell([[2, .01, .97, .98, .98]], 2, 5., 1., 10)
        self.assertEqual(d1["rows"][0][0], 3)
        self.assertIsNone(d1["all_targets_Nr"])
        paper = fc.cell([[2, .01, .97, .98, .98]], 1, 5., 1., 10, paper=True)
        self.assertEqual(paper["draws"], [10]*3)
        self.assertEqual(paper["rows"][0][0], 3)
        self.assertEqual(paper["all_targets_Nr"], paper["rows"][0][2])

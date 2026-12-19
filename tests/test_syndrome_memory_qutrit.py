import subprocess
import sys
import unittest

import numpy as np

from mathgraph.discovery.syndrome_memory import qutrit as q


class TestQutrit(unittest.TestCase):
    def test_sign_split(self):
        self.assertEqual(q.sign_cases(), {"invertible": 192, "singular": 320, "extensions": 3072})
        self.assertEqual(q.finite_bounds()["cutoff"], "138376/303601")

    def test_signed_redundancy(self):
        self.assertEqual(q.raw_check(), 512)

    def test_complex_pair_and_permutations(self):
        fourier = 1j ** np.outer(range(4), range(4))
        s = np.array([1, -1j, 1j, -1])[:, None] * fourier[[3, 2, 0, 1]]
        self.assertEqual(q.basis_check(s[:, [1, 3, 2, 0]]), 32)

    def test_reject_broken_basis(self):
        s = q.WALSH.copy()
        s[2, 3] *= -1
        with self.assertRaises(AssertionError):
            q.instrument(s)

    def test_event_check_rejects_hidden_coherence(self):
        z, _, scale = q.instrument(q.WALSH)
        target = scale*np.einsum("ij,ik->ijk", q.I4, q.I4)
        z[0, 0, 1] += 1j
        z[1, 0, 1] -= 1j
        z[:, 1, 0] = z[:, 0, 1].conj()
        with self.assertRaises(AssertionError):
            q.events(z, target, q.I4, scale)

    def test_frozen(self):
        subprocess.run([sys.executable, "-m", q.__name__, "--verify"], cwd=q.ROOT, check=True)

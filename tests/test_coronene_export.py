"""Integrity of the coronene CAS(24,24) export (mathgraph-c1lh); needs only numpy."""
import json
import os
import unittest
from pathlib import Path

import numpy as np

from mathgraph.discovery import fermionic_floor as ff, naphthalene_floor as nf

PATH = Path(os.environ.get("MATHGRAPH_DATA") or "mathgraph-data") / "qchem/coronene_cas2424.json"


class CoroneneExportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not PATH.exists():
            if os.environ.get("MATHGRAPH_DATA"):
                raise AssertionError(f"{PATH} missing on an explicit corpus run")
            raise unittest.SkipTest(f"{PATH} not staged")
        cls.d = json.loads(PATH.read_text())

    def test_shape_and_symmetry(self):
        d = self.d
        h1, eri = np.array(d["h1"]), np.array(d["eri"])
        self.assertEqual((d["n_qubits"], d["num_particles"]), (48, [12, 12]))
        self.assertEqual(d["hf_index"], 4095 | 4095 << 24)
        self.assertEqual(h1.shape, (24, 24))
        np.testing.assert_allclose(h1, h1.T, atol=1e-12)
        for perm in ((1, 0, 2, 3), (2, 3, 0, 1), (0, 1, 3, 2)):
            np.testing.assert_allclose(eri, eri.transpose(perm), atol=1e-12)

    def test_energies(self):
        d = self.d
        self.assertAlmostEqual(d["active_hf_total_energy"], d["hf_total_energy"], delta=1e-8)
        self.assertLess(abs(d["hf_total_energy"] - d["paper"]["hf"]), 1e-3)
        self.assertGreater(d["hf_total_energy"], d["cisd_total_energy"])
        self.assertGreater(d["cisd_total_energy"], d["ccsd_total_energy"])

    def test_lambdas(self):
        d = self.d
        terms = list(nf.coefficients(np.array(d["h1"]), np.array(d["eri"])))
        self.assertEqual(len(terms), d["terms_V"])
        self.assertAlmostEqual(sum(abs(c) for *_, c in terms), d["lambda_V"], places=9)
        _, normal = ff.normal_order(terms, d["hf_index"])
        self.assertAlmostEqual(sum(abs(t[2]) for t in normal), d["lambda_NO"], places=9)


if __name__ == "__main__":
    unittest.main()

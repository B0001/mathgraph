import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("g14", Path(__file__).with_name("verify.py"))
g14 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g14)


class G14(unittest.TestCase):
    def test_witnesses(self):
        for name in g14.TABLE1:
            self.assertTrue(g14.check(name)["homology"]["acyclic"], name)

    def test_breaking_one_edge_fails(self):
        # drop 0-4 from G14a: chi becomes 2 - so the reduced-class check must reject it
        rows = list(g14.TABLE1["G14a"])
        rows[0] = "5 8 10 12 13"
        g14.TABLE1["G14x"], g14.EDGES["G14x"] = rows, 43
        try:
            with self.assertRaises(ValueError):
                g14.check("G14x")
        finally:
            del g14.TABLE1["G14x"], g14.EDGES["G14x"]


if __name__ == "__main__":
    unittest.main()

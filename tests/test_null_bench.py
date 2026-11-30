"""mathgraph.discovery.null_bench on synthetic graphs only (mathgraph-juw.4)."""

import hashlib
import random
import unittest

import networkx as nx

from mathgraph.discovery import ablation_bench as ab
from mathgraph.discovery import null_bench as nb


def random_dag(n=40, p=0.12, seed=0):
    rng = random.Random(seed)
    G = nx.DiGraph()
    names = [f"n{i:02d}" for i in range(n)]
    G.add_nodes_from(names)
    for i in range(n):
        for j in range(i + 1, n):
            if rng.random() < p:
                G.add_edge(names[i], names[j])
    return G


class Rewire(unittest.TestCase):
    def test_preserves_degrees_names_acyclicity(self):
        G = random_dag()
        H, done, tries = nb.rewire(G, 7)
        self.assertTrue(nx.is_directed_acyclic_graph(H))
        self.assertEqual(set(H), set(G))
        self.assertEqual(dict(H.in_degree()), dict(G.in_degree()))
        self.assertEqual(dict(H.out_degree()), dict(G.out_degree()))
        self.assertEqual(H.number_of_edges(), G.number_of_edges())
        self.assertNotEqual(set(H.edges()), set(G.edges()))
        self.assertLessEqual(done, nb.SWAP_FACTOR * G.number_of_edges())
        self.assertGreater(done, 0)

    def test_deterministic_and_input_untouched(self):
        G = random_dag()
        before = sorted(G.edges())
        a, b = nb.rewire(G, 3)[0], nb.rewire(G, 3)[0]
        self.assertEqual(sorted(a.edges()), sorted(b.edges()))
        self.assertEqual(sorted(G.edges()), before)

    def test_unswappable_graph_stops_at_try_cap(self):
        G = nx.DiGraph([("a", "b"), ("b", "c")])   # every swap is a self-loop or a cycle
        H, done, tries = nb.rewire(G, 0)
        self.assertEqual(done, 0)
        self.assertEqual(tries, nb.TRY_FACTOR * 2)
        self.assertEqual(set(H.edges()), set(G.edges()))


class Compare(unittest.TestCase):
    def test_inside_is_inclusive_and_degenerate_is_inside(self):
        self.assertTrue(nb.compare(0, [0] * 50)["inside"])
        c = nb.compare(100, list(range(100)))
        self.assertFalse(c["inside"])
        self.assertEqual(c["direction"], "above")
        self.assertEqual(nb.compare(-5, list(range(100)))["direction"], "below")
        self.assertTrue(nb.compare(50, list(range(100)))["inside"])


class Evaluate(unittest.TestCase):
    def test_kill_rule_and_runtime_rule(self):
        graphs = {f"g{i}": random_dag(seed=i) for i in range(6)}
        # a detector that only sees degrees is inside everywhere -> KILL;
        # one that sees an authored edge (absent after rewiring w.h.p.) is outside -> SURVIVE
        dets = {"edges": lambda G: {"count": G.number_of_edges()},
                "first_edge": lambda G: {"count": 100 * int(G.has_edge(*sorted(graphs_edges[G.name])[0]))
                                         if G.name in graphs_edges else 0}}
        graphs_edges = {}
        for name, G in graphs.items():
            G.name = name
            graphs_edges[name] = list(G.edges())
        res = nb.evaluate(graphs, dets, r_full=20, r_reduced=8, budget_s=1e9)
        self.assertEqual(res["verdicts"]["edges"]["verdict"], "KILL")
        self.assertEqual(res["verdicts"]["edges"]["n_inside"], 6)
        self.assertEqual(res["projects"]["g0"]["detectors"]["edges"]["R"], 20)
        self.assertEqual(res["verdicts"]["first_edge"]["verdict"], "SURVIVE")
        # zero budget forces the reduced replicate count
        res = nb.evaluate({"g0": graphs["g0"]}, {"edges": dets["edges"]}, r_full=20, r_reduced=8, budget_s=0)
        self.assertEqual(res["projects"]["g0"]["detectors"]["edges"]["R"], 8)

    def test_real_detectors_run_on_synthetic(self):
        G = random_dag(n=25, p=0.2)
        res = nb.evaluate({"g": G}, r_full=6, r_reduced=6)
        for det in nb.DETECTORS:
            self.assertIn(det, res["projects"]["g"]["detectors"])
            self.assertEqual(res["projects"]["g"]["detectors"][det]["R"], 6)


class Prereg(unittest.TestCase):
    def test_pinned_sha_matches_committed_prereg(self):
        with open(nb.PREREG, "rb") as fh:
            self.assertEqual(hashlib.sha256(fh.read()).hexdigest(), nb.PREREG_SHA256)
        self.assertEqual(ab.check_prereg(nb.PREREG, nb.PREREG_SHA256)["sha256"], nb.PREREG_SHA256)

    def test_prereg_table_matches_pinned_counts(self):
        text = open(nb.PREREG, encoding="utf-8").read()
        for p, n, e in ab.PROJECTS:
            row = next(l for l in text.splitlines() if l.startswith(f"| {p} |"))
            self.assertTrue(row.rstrip().endswith(f"| {n} | {e} |"), row)


if __name__ == "__main__":
    unittest.main()

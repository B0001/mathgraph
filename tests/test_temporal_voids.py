import random
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import networkx as nx

from mathgraph.discovery.temporal_voids import WINDOW, decide, match_snapshot


class TemporalVoidsTests(unittest.TestCase):
    def test_case_matches_control_and_excludes_prior_edge(self):
        graph = nx.DiGraph([
            ("source", middle) for middle in "abc"
        ] + [(middle, "sink") for middle in "abc"])
        detector = [SimpleNamespace(source_node="b", target_node="a")]
        with patch("mathgraph.discovery.temporal_voids.detect_topological_voids",
                   return_value=detector):
            counts, events = match_snapshot(
                graph, {("a", "b"): 1, ("b", "c"): WINDOW + 1, ("a", "c"): 0},
                0, random.Random(0),
            )
        self.assertEqual(events, {("a", "b")})
        self.assertEqual(counts["matched"], 1)
        self.assertEqual(counts["void_events"], 1)
        self.assertEqual(counts["control_events"], 0)

    def test_sample_size_gate_precedes_effect_gate(self):
        projects = {
            str(i): {"matched": 100, "void_events": 10, "control_events": 0,
                     "distinct_at_risk_events": 33}
            for i in range(3)
        }
        self.assertEqual(decide(projects, {})["verdict"], "INCONCLUSIVE")
        projects["0"]["distinct_at_risk_events"] += 1
        self.assertEqual(decide(projects, {})["verdict"], "SURVIVE")
        for project in projects.values():
            project["control_events"] = project["void_events"]
        self.assertEqual(decide(projects, {})["verdict"], "KILL")

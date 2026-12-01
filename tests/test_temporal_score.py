import random

import networkx as nx
import numpy as np

from mathgraph.discovery.temporal_score import Origin, average_precision, fit, lean_features, match


def test_average_precision_handles_ties_and_order():
    assert average_precision(np.array([3.0, 2, 1]), np.array([1.0, 0, 0])) == 1.0
    assert abs(average_precision(np.array([3.0, 2, 1]), np.array([0.0, 1, 0])) - 0.5) < 1e-12
    # a tie between one positive and one negative counts as precision 1/2
    assert abs(average_precision(np.array([1.0, 1.0]), np.array([1.0, 0])) - 0.5) < 1e-12


def test_fit_separates_and_is_shrunk():
    X = np.array([[-2.0], [-1], [1], [2]])
    y = np.array([0.0, 0, 1, 1])
    w = fit(X, y)
    assert w[1] > 0 and abs(w[0]) < 1e-6 and np.isfinite(w).all()


def test_match_draws_same_stratum_without_reuse():
    g = nx.DiGraph([("a", "b"), ("c", "d"), ("e", "f")])
    origin = Origin(g)
    pool = [("a", "c"), ("a", "e"), ("b", "d"), ("c", "e")]
    rows, dropped = match(origin, [("a", "d"), ("b", "c")], pool, random.Random(0))
    controls = [p for p, label in rows if label == 0]
    assert len(controls) == len(set(controls)) == 4 and dropped == 1  # one stratum; pool exhausted by the first
    current = None
    for p, label in rows:  # each control follows its own positive and shares its stratum
        if label:
            current = origin.stratum(*p)
        else:
            assert origin.stratum(*p) == current


def test_lean_features_cross_reference_and_jaccard():
    x = (["Foo.bar"], "theorem bar (s : Finset Nat) : Foo.baz s", {"M"})
    y = (["Foo.baz"], "def baz (s : Finset Nat) : Nat", {"N"})
    f = lean_features(x, y)
    assert f["sig_xref"] == 1.0 and f["same_module"] == 0.0 and 0 < f["sig_jaccard"] < 1

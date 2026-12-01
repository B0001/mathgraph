from types import SimpleNamespace

import networkx as nx
import numpy as np

from mathgraph.discovery.temporal_direction import endpoint_features, first_direction
from mathgraph.discovery.temporal_score import fit


def test_edge_direction_and_antisymmetric_origin_features():
    # Source order disagrees with lexicographic order.
    origin = nx.DiGraph([("z", "x"), ("x", "sink")])
    origin.add_node("a")
    blocks = {
        node: SimpleNamespace(kind="definition" if node == "z" else "theorem",
                              text="one two" if node == "z" else "one",
                              declared_lean=["Known"] if node == "z" else [])
        for node in ("z", "x", "sink", "a")
    }
    features = endpoint_features(origin, blocks, {"a", "z"}, {"Known": True}.get)
    np.testing.assert_array_equal(features["a"] - features["z"], [0, -1, -2, -2, 1, -1, -1, -1])
    graph = nx.DiGraph([("z", "a")])
    assert first_direction(graph, "a", "z") == 0
    assert first_direction(graph, "z", "a") == 1
    graph.add_edge("a", "z")
    assert first_direction(graph, "a", "z") is None

    X = np.array([[1.0], [2.0], [-3.0]])
    weights = fit(X, np.array([1, 1, 0]), intercept=False)
    assert weights.shape == (1,)
    assert (X @ weights > 0).tolist() == [True, True, False]
    np.testing.assert_array_equal(-X @ weights, -(X @ weights))

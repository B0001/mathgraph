"""Tests for mathgraph.discovery.temporal_horizon_queue."""
import math
from pathlib import Path
import random

import networkx as nx
import numpy as np
import pytest

from mathgraph.discovery import temporal_horizon_queue as thq
from mathgraph.discovery.temporal_audit import expected_ap
from mathgraph.discovery.temporal_queue import queue_metrics
from mathgraph.discovery.temporal_score import S, Origin


def test_pair_features_text_matches_scalar_origin():
    rng = random.Random(7)
    G = nx.DiGraph()
    nodes = [f"n{i}" for i in range(8)]
    G.add_nodes_from(nodes)
    edges = [(0, 2), (0, 3), (1, 2), (1, 4), (2, 5), (3, 5), (3, 6), (4, 6), (5, 7)]
    G.add_edges_from((nodes[u], nodes[v]) for u, v in edges)

    origin = Origin(G)
    np_rng = np.random.default_rng(7)
    vectors = {}
    for n in nodes:
        v = np_rng.normal(size=16)
        vectors[n] = v / np.linalg.norm(v)

    sorted_nodes = sorted(nodes)
    ii, jj = np.triu_indices(len(sorted_nodes), k=1)
    keep = np.array([not origin.undirected.has_edge(sorted_nodes[a], sorted_nodes[b]) for a, b in zip(ii, jj)])
    ci, cj = ii[keep], jj[keep]
    mat = thq.pair_features_text(origin, sorted_nodes, vectors, ci, cj)

    for row_idx, (a_idx, b_idx) in enumerate(zip(ci, cj)):
        a, b = sorted_nodes[a_idx], sorted_nodes[b_idx]
        scalar = origin.features(a, b)
        expected = [scalar[f] for f in S] + [float(vectors[a] @ vectors[b])]
        for col_idx, (exp, obs) in enumerate(zip(expected, mat[row_idx])):
            assert math.isclose(exp, float(obs), abs_tol=1e-12, rel_tol=1e-12), (row_idx, col_idx, exp, obs)


def test_queue_metrics_ap_star_matches_expected_ap():
    scores = np.array([2.0, 2.0, 1.0, 1.0, 1.0, 0.0, 0.0])
    labels = np.array([1, 0, 1, 0, 1, 0, 1])
    qm = queue_metrics(scores, labels)
    assert math.isclose(qm["ap_star"], expected_ap(scores, labels), abs_tol=1e-12)


def test_digest_mismatch_refuses(tmp_path, monkeypatch):
    bad = tmp_path / "bad_prereg.md"
    bad.write_text("tampered\n")
    monkeypatch.setattr(thq, "PREREG", str(bad))
    monkeypatch.setattr(thq, "ROOT", tmp_path)
    result = {"sha256": {}, "history_tips": {}, "frozen_audit": {"rows_checked": {}, "failure_counts": {}, "examples": []}}
    with pytest.raises(ValueError, match="digest mismatch"):
        thq.study(tmp_path, result, 1e18)

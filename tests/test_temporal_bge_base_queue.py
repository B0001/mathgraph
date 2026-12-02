"""Tests for bge-base encoder-scale review queue features and juw.23 prereg pin."""
import hashlib
from pathlib import Path
import numpy as np

from mathgraph.discovery import temporal_bge_base_queue as tbq


def test_prereg_sha256_matches():
    digest = hashlib.sha256(Path(tbq.PREREG).read_bytes()).hexdigest()
    assert digest == tbq.PREREG_SHA256


def test_cosine_pairs_matches_scalar_float32():
    rng = np.random.default_rng(7)
    nodes = [f"s_{i}" for i in range(15)]
    vecs = rng.normal(size=(15, 768)).astype(np.float32)
    vecs /= np.linalg.norm(vecs, axis=1, keepdims=True)
    vec_map = {n: vecs[i] for i, n in enumerate(nodes)}
    ii, jj = np.triu_indices(len(nodes), k=1)
    cos_vec = tbq.cosine_pairs(vec_map, nodes, ii, jj)
    for k, (a, b) in enumerate(zip(ii, jj)):
        ref = float(vec_map[nodes[int(a)]] @ vec_map[nodes[int(b)]])
        assert abs(float(cos_vec[k]) - ref) < 2e-6

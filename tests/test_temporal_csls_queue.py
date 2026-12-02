"""Tests for CSLS hubness local-scaling features and juw.22 preregistration pin."""
import hashlib
from pathlib import Path
import numpy as np

from mathgraph.discovery import temporal_csls_queue as tcq


def test_prereg_sha256_matches():
    digest = hashlib.sha256(Path(tcq.PREREG).read_bytes()).hexdigest()
    assert digest == tcq.PREREG_SHA256


def test_vectorized_csls_matches_scalar_exact():
    rng = np.random.default_rng(12345)
    for n in (2, 5, 25):
        nodes = [f"stmt_{i}" for i in range(n)]
        vecs = rng.normal(size=(n, 16))
        vecs /= np.linalg.norm(vecs, axis=1, keepdims=True)
        vectors = {name: vecs[i] for i, name in enumerate(nodes)}
        hub_means = tcq.node_hub_means(nodes, vectors, k=10)
        ii, jj = np.triu_indices(n, k=1)
        cos_vals = np.array([float(vectors[nodes[a]] @ vectors[nodes[b]]) for a, b in zip(ii, jj)])
        csls_vec = tcq.csls_pair_values(cos_vals, hub_means, ii, jj)
        for idx, (a, b) in enumerate(zip(ii, jj)):
            ref = tcq.scalar_csls(nodes, vectors, nodes[int(a)], nodes[int(b)], k=10)
            assert abs(float(csls_vec[idx]) - ref) < 1e-12
    # Float32 vectors match within 1e-6 (cache storage dtype)
    vecs32 = {k: v.astype(np.float32) for k, v in vectors.items()}
    hub32 = tcq.node_hub_means(nodes, vecs32, k=10)
    ii, jj = np.triu_indices(len(nodes), k=1)
    cos32 = np.array([float(vecs32[nodes[a]] @ vecs32[nodes[b]]) for a, b in zip(ii, jj)])
    csls32 = tcq.csls_pair_values(cos32, hub32, ii, jj)
    for idx, (a, b) in enumerate(zip(ii, jj)):
        ref = tcq.scalar_csls(nodes, vecs32, nodes[int(a)], nodes[int(b)], k=10)
        assert abs(float(csls32[idx]) - ref) < 1e-6

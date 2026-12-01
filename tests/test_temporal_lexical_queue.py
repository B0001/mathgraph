"""Tests for mathgraph.discovery.temporal_lexical_queue."""
from dataclasses import dataclass
import math

import pytest

from mathgraph.discovery import temporal_lexical as tl
from mathgraph.discovery import temporal_lexical_queue as tlq


@dataclass
class _Stmt:
    title: str
    text: str


def test_origin_tfidf_matrix_matches_scalar_juw16():
    nodes = ["a", "b", "c", "d"]
    statements = {
        "a": _Stmt(title="Additive group", text="sum of finite terms REF"),
        "b": _Stmt(title="Finite sum", text="group additive congruence"),
        "c": _Stmt(title="Topology", text="open compact hausdorff space"),
        "d": _Stmt(title="Formula only", text="REF x"),
    }
    mat, texts = tlq.origin_tfidf_matrix(nodes, statements)
    scalar = tl.tfidf(texts)
    for i, u in enumerate(nodes):
        for j in range(i + 1, len(nodes)):
            v = nodes[j]
            assert math.isclose(tl.cosine(scalar[u], scalar[v]), float(mat[i, j]), abs_tol=1e-12, rel_tol=1e-12)


def test_digest_mismatch_refuses(tmp_path, monkeypatch):
    bad = tmp_path / "bad_prereg.md"
    bad.write_text("tampered\n")
    monkeypatch.setattr(tlq, "PREREG", str(bad))
    monkeypatch.setattr(tlq, "ROOT", tmp_path)
    result = {"sha256": {}, "history_tips": {}, "frozen_audit": {"rows_checked": {}, "failure_counts": {}, "examples": []}}
    with pytest.raises(ValueError, match="digest mismatch"):
        tlq.study(tmp_path, result, 1e18)

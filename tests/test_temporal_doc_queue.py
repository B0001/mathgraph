"""Tests for mathgraph.discovery.temporal_doc_queue."""
from dataclasses import dataclass
import math

import numpy as np
import pytest

from mathgraph.discovery import temporal_doc_queue as tdq


@dataclass
class _Stmt:
    file: str
    section: str


def test_doc_pair_features_matches_scalar():
    nodes = ["b", "a", "c"]  # sorted order differs from doc order
    statements = {
        "a": _Stmt(file="ch1.tex", section="Intro"),
        "b": _Stmt(file="ch1.tex", section="Intro"),
        "c": _Stmt(file="ch2.tex", section=""),
    }
    file_ids, sec_ids, doc_pos, denom, pos_map = tdq.origin_doc_arrays(nodes, statements)
    ii, jj = np.triu_indices(len(nodes), k=1)
    mat = tdq.doc_pair_features(file_ids, sec_ids, doc_pos, denom, ii, jj)
    for row_idx, (a_idx, b_idx) in enumerate(zip(ii, jj)):
        scalar = tdq.scalar_doc_features(statements, pos_map, (nodes[a_idx], nodes[b_idx]))
        for col_idx, fname in enumerate(tdq.D):
            assert math.isclose(scalar[fname], float(mat[row_idx, col_idx]), abs_tol=1e-12, rel_tol=1e-12)


def test_digest_mismatch_refuses(tmp_path, monkeypatch):
    bad = tmp_path / "bad_prereg.md"
    bad.write_text("tampered\n")
    monkeypatch.setattr(tdq, "PREREG", str(bad))
    monkeypatch.setattr(tdq, "ROOT", tmp_path)
    result = {"sha256": {}, "history_tips": {}, "frozen_audit": {"rows_checked": {}, "failure_counts": {}, "examples": []}}
    with pytest.raises(ValueError, match="digest mismatch"):
        tdq.study(tmp_path, result, 1e18)

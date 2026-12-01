"""Tests for mathgraph.discovery.temporal_proof_queue."""
from dataclasses import dataclass
import math

import numpy as np
import pytest

from mathgraph.discovery import temporal_proof_queue as tpq


@dataclass
class _Block:
    kind: str
    label: str = ""
    title: str = ""
    text: str = ""
    proof_of: str = ""


def test_origin_proof_data_matches_scalar_proof_features():
    nodes = ["a", "b", "c", "d"]
    statements = {
        "a": _Block(kind="theorem", label="a", title="Sum theorem", text="additive finset sum"),
        "b": _Block(kind="lemma", label="b", title="Product lemma", text="multiplicative group product"),
        "c": _Block(kind="lemma", label="c", title="Additive helper", text="sum congruence lemma"),
        "d": _Block(kind="definition", label="d", title="Empty def", text="REF"),
    }
    blocks = list(statements.values()) + [
        _Block(kind="proof", proof_of="a", text="By additive finset sum congruence."),
        _Block(kind="proof", proof_of="a", text="Also uses group product."),
        _Block(kind="proof", proof_of="c", text="   "),
    ]
    proof_to_stmt, has_proof, _ = tpq.origin_proof_data(nodes, statements, blocks)
    for i, u in enumerate(nodes):
        for j in range(i + 1, len(nodes)):
            v = nodes[j]
            scalar = tpq.scalar_proof_features(statements, blocks, (u, v))
            obs_px = float(max(proof_to_stmt[i, j], proof_to_stmt[j, i]))
            obs_hp = int(has_proof[i] + has_proof[j])
            assert math.isclose(scalar["proof_x"], obs_px, abs_tol=1e-12, rel_tol=1e-12)
            assert scalar["has_proof"] == obs_hp


def test_digest_mismatch_refuses(tmp_path, monkeypatch):
    bad = tmp_path / "bad_prereg.md"
    bad.write_text("tampered\n")
    monkeypatch.setattr(tpq, "PREREG", str(bad))
    monkeypatch.setattr(tpq, "ROOT", tmp_path)
    result = {"sha256": {}, "history_tips": {}, "frozen_audit": {"rows_checked": {}, "failure_counts": {}, "examples": []}}
    with pytest.raises(ValueError, match="digest mismatch"):
        tpq.study(tmp_path, result, 1e18)

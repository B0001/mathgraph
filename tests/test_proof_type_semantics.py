"""Unit tests for juw.27 proof-to-elaborated-type semantics harness and prereg pin."""
import hashlib
from pathlib import Path
from types import SimpleNamespace
import numpy as np

from mathgraph.discovery import proof_type_semantics as pts


def test_prereg_sha256_matches():
    assert hashlib.sha256(Path(pts.PREREG).read_bytes()).hexdigest() == pts.PREREG_SHA256


def test_extract_proof_texts_and_raw_types():
    blocks = [
        SimpleNamespace(kind="proof", proof_of="thm_a", text="  First step. "),
        SimpleNamespace(kind="proof", proof_of="thm_a", text="   "),
        SimpleNamespace(kind="proof", proof_of="thm_a", text="Second step."),
        SimpleNamespace(kind="proof", proof_of="other", text="Ignored."),
    ]
    extracted = pts.extract_proof_texts(blocks, ["thm_a", "thm_b"])
    assert extracted == {"thm_a": "First step. Second step."}
    dump = {
        "Mod.b": {"type": "Type_B"},
        "Mod.a": {"type": "Type_A"},
    }
    assert pts.format_raw_type_text({"Mod.b", "Mod.a"}, dump) == "Type_A\nType_B"


def test_directional_max_handles_negative_and_absent_proofs():
    has = np.array([True, False, True])
    src = np.array([[1.0, 0.0], [0.0, 0.0], [0.0, 1.0]], dtype=float)
    tgt = np.array([[1.0, 0.0], [-0.5, 0.5], [0.0, 1.0]], dtype=float)
    ci = np.array([0, 1, 0])
    cj = np.array([1, 1, 2])
    # (0, 1): a has proof, b absent -> cos(src[0], tgt[1]) = -0.5 (negative preserved!)
    # (1, 1): both absent (note index 1 has False) -> 0.0
    # (0, 2): both present -> max(src[0]@tgt[2]=0, src[2]@tgt[0]=0) = 0.0
    vec = pts.vectorized_directional_max(has, src, tgt, ci, cj)
    assert abs(vec[0] - (-0.5)) < 1e-12
    assert vec[1] == 0.0
    assert vec[2] == 0.0
    assert abs(pts.directional_max_cos(True, False, src[0], tgt[1], src[1], tgt[0]) - (-0.5)) < 1e-12


def test_witness_path_through_auxiliaries():
    uses = {
        "A.thm": ["A.thm._aux_1", "B.other"],
        "A.thm._aux_1": ["A.thm.proof_2"],
        "A.thm.proof_2": ["C.lemma"],
    }
    assert pts.witness_path("A.thm", "C.lemma", uses) == [
        "A.thm", "A.thm._aux_1", "A.thm.proof_2", "C.lemma"
    ]
    assert pts.witness_path("A.thm", "B.other", uses) == ["A.thm", "B.other"]

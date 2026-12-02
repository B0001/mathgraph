"""Unit tests for juw.30 elaborated signature ablation and prereg pin."""
import hashlib
from pathlib import Path
import numpy as np

from mathgraph.discovery import elab_sig_ablation as esa
from mathgraph.discovery.temporal_score import L, lean_features


def test_prereg_sha256_matches():
    assert hashlib.sha256(Path(esa.PREREG).read_bytes()).hexdigest() == esa.PREREG_SHA256


def test_vectorized_lean_features_matches_scalar():
    dump = {
        "Mod.def_x": {"kind": "def", "type": "Type", "module": "Proj.Core"},
        "Mod.thm_y": {"kind": "theorem", "type": "∀ x : Mod.def_x, x = x", "module": "Proj.Main"},
        "Mod.thm_z": {"kind": "theorem", "type": "Nat = Nat", "module": "Proj.Main"},
    }
    nodes = ["a", "b", "c"]
    sigs = {
        "a": esa.elab_signature({"Mod.def_x"}, dump),
        "b": esa.elab_signature({"Mod.thm_y"}, dump),
        "c": esa.elab_signature({"Mod.thm_z"}, dump),
    }
    ii, jj = np.triu_indices(len(nodes), k=1)
    vec = esa.vectorized_lean_features(sigs, nodes, ii, jj)
    for idx, (a, b) in enumerate(zip(ii, jj)):
        ref = lean_features(sigs[nodes[int(a)]], sigs[nodes[int(b)]])
        for col, name in enumerate(L):
            assert abs(float(vec[idx, col]) - ref[name]) < 1e-12
    # Pair (a, b) has sig_xref = 1.0 because Mod.thm_y's elaborated type mentions Mod.def_x
    assert vec[0, 1] == 1.0
    # Pair (b, c) shares Proj.Main module -> sig_mod = 1.0
    assert vec[2, 2] == 1.0

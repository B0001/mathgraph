"""Unit tests for juw.25 elaborated-type feature assembly and prereg pin."""
import hashlib
from pathlib import Path
import numpy as np
import pytest

from mathgraph.discovery import type_semantics as ts


def test_prereg_sha256_matches():
    assert hashlib.sha256(Path(ts.PREREG).read_bytes()).hexdigest() == ts.PREREG_SHA256
    assert hashlib.sha256(Path(ts.JUW34_PREREG).read_bytes()).hexdigest() == ts.JUW34_PREREG_SHA256


def test_historical_dumps_obey_frozen_parent_records(tmp_path):
    directory = tmp_path / "elab" / "pfr"
    directory.mkdir(parents=True)
    dump = directory / "a-decls.jsonl"
    dump.write_text('{}\n')
    summary = {"builds": {"pfr@a": {"status": "OK", "sha256": hashlib.sha256(dump.read_bytes()).hexdigest()},
                          "pfr@b": {"status": "FAILED"}}}
    (directory / "b-decls.jsonl").write_text('{}\n')
    assert ts.historical_dumps(tmp_path, summary) == {("pfr", "a"): dump}
    dump.write_text('changed\n')
    with pytest.raises(ValueError, match="digest mismatch for pfr@a"):
        ts.historical_dumps(tmp_path, summary)


def test_format_type_text_sorted_and_cross_modal():
    dump = {
        "B.foo": {"kind": "theorem", "type": "forall n : Nat, n = n"},
        "A.bar": {"kind": "def", "type": "Nat -> Nat"},
    }
    txt = ts.format_type_text({"B.foo", "A.bar"}, dump)
    assert txt == "def A.bar : Nat -> Nat\ntheorem B.foo : forall n : Nat, n = n"
    ta = np.array([1.0, 0.0], dtype=np.float32)
    tb = np.array([0.0, 1.0], dtype=np.float32)
    ea = np.array([0.8, 0.6], dtype=np.float32)
    eb = np.array([0.6, 0.8], dtype=np.float32)
    e_cross, e_type = ts.cross_modal_features(ta, tb, ea, eb)
    assert abs(e_cross - 0.6) < 1e-6
    assert abs(e_type - 0.96) < 1e-6


def test_spearman_and_bootstrap_ci():
    r = ts.spearman_corr([1.0, 2.0, 2.0, 4.0], [10.0, 20.0, 20.0, 40.0])
    assert abs(r - 1.0) < 1e-12
    ci = ts.bootstrap_ci([0.02, 0.04, 0.06], n=500)
    assert ci[0] >= 0.02 and ci[1] <= 0.06

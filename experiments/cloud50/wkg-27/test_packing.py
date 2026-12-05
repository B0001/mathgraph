"""Exact-oracle checks for run.py on controls and instances outside the scored domain.

uv run --offline --with scipy==1.18.1 --with pytest python -m pytest experiments/cloud50/wkg-27/test_packing.py
"""
import itertools
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run  # noqa: E402


def test_controls_match_expectations():
    for name, edges, cyc, expect in run.controls():
        r = run.evaluate(edges, cyc, brute=True)
        assert not r["validity_errors"], (name, r["validity_errors"])
        for k, v in expect.items():
            assert r.get(k) == v, (name, k, r.get(k), v)
        if r["fillable"]:
            assert r["B_len"] <= r["B_coc"] <= r["OPT"] and r["B_star"] <= r["OPT"], name
        else:
            assert "infeas_cert" in r, name


def test_k4_family_matches_brute_force():
    # graphs on {0..3} containing 0-1-2-3-0 (outside the 1,632-instance scored domain)
    for chords in itertools.product([0, 1], repeat=2):
        edges = [(0, 1), (1, 2), (2, 3), (0, 3)] + [e for e, c in zip([(0, 2), (1, 3)], chords) if c]
        r = run.evaluate(edges, [0, 1, 2, 3], brute=True)
        assert not r["validity_errors"], (chords, r)
        assert r["fillable"] == any(chords)
        if r["fillable"]:
            assert r["OPT"] == 2 and r["B_coc"] == 2


def test_relabel_preserves_opt_and_lp():
    name, edges, cyc, _ = run.controls()[4]  # hexagon R=2
    a = run.evaluate(edges, cyc)
    b = run.evaluate(*run.relabel(edges, cyc, 999))
    assert (a["OPT"], round(a["LP"], 6)) == (b["OPT"], round(b["LP"], 6))
    assert b["B_coc"] <= b["OPT"]


def test_planted_bad_certificate_rejected():
    _, edges, cyc, _ = run.controls()[1]  # octahedron
    E, eidx, T, tm = run.flag_complex(edges)
    cm = run.cycle_mask(eidx, cyc)
    assert not run.verify_infeasibility_certificate(cm, tm, cm)  # C itself is not a cocycle here
    phi = run.infeasibility_certificate(len(E), tm, cm)
    assert phi is None

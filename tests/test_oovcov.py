import copy

from mathgraph.oovcov import SET_N, decide


def _run(p, set_n_status="unmatched", recall1=32 / 177, absent_fp=0, correct=11, tau=0.2526):
    return {
        "p": p,
        "thresholds": {"tau_cov": tau, "delta_margin": 0.2658},
        "shipped_thresholds": {"tau_cov": 0.2526, "delta_margin": 0.2658},
        "fit_arm_validated": {"answered": 16, "correct": correct, "false": 0, "n_pos": 439, "n_neg": 400},
        "nonsense_idx_mathlib": {q: {"status": set_n_status} for q in SET_N},
        "pfr_absent_at_shipped_thresholds": {"n": 170, "false_match_count": 0},
        "pfr_absent_at_refit_thresholds": {"n": 170, "false_match_count": absent_fp},
        "bench": {"lexical": {"recall@1": recall1, "n": 177}},
        "bench_lexical_r1": {"k": 32, "n": 177},
        "verify_bench": {"x": 1}, "verify_bench_patterns": {"x": 2},
        "bench_pfr_readme_cmd": {"present": {"r": 1, "answered": 0.03}, "lexical_pool": {"q": 1}},
    }


def test_adopt_rule_needs_every_condition():
    base = _run(0.0, set_n_status="ambiguous")
    good = decide([base, _run(1.0)])
    assert good["adopt_rule"]["verdict"] == "ADOPT" and good["baseline_reproduces_shipped"]
    assert all(all(v.values()) for v in good["ranking_identical"].values())
    for bad in (_run(1.0, set_n_status="ambiguous"), _run(1.0, recall1=0.05),
                _run(1.0, absent_fp=10), _run(1.0, correct=1)):
        assert decide([base, bad])["adopt_rule"]["verdict"] == "NEGATIVE"
    moved = _run(1.0)
    moved["bench"] = copy.deepcopy(moved["bench"]) | {"extra": 1}
    assert decide([base, moved])["ranking_identical"]["p=1.0"]["bench"] is False
    assert not decide([_run(0.0, tau=0.3), _run(1.0)])["baseline_reproduces_shipped"]
    shifted = _run(1.0)                     # a coverage count moving is not a ranking change
    shifted["bench_pfr_readme_cmd"] = {"present": {"r": 1, "answered": 0.02}, "lexical_pool": {"q": 1}}
    assert decide([base, shifted])["ranking_identical"]["p=1.0"]["bench_pfr_present_recall"] is True

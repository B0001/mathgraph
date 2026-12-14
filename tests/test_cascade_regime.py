"""mathgraph-tggn regime table: thresholds, coronene beta rule and citations (numpy only, synthetic weights)."""
import json
import math
from decimal import Decimal, localcontext

import numpy as np

from mathgraph.discovery import cascade_regime as rg


def test_n_guar_is_the_first_depth_with_a_positive_floor():
    # float boundary checks need N_guar << 1e16 (the floor's margin shrinks like 1/N)
    for lam, g0, beta, n in ((100., 0.9, 1e-2, 20), (24.4, 0.97, 3e-3, 8), (2.0, 1.0, 0.5, 4)):
        g = rg.n_guar(lam, g0, beta, n)
        for i, key in enumerate(("thm1prime", "thm1")):
            assert rg.floors(g[key], lam, g0, beta, n)[i] > 0
            assert rg.floors(g[key] - 1, lam, g0, beta, n)[i] == 0
        assert g["thm1prime"] < g["thm1"] and g["thm1_fluctuation_only"] <= g["thm1"]


def test_large_threshold_straddles_the_strict_inequality():
    # Check the original inequality directly at adjacent integers beyond float resolution.
    N = rg.n_guar(750., 0.87, 7e-10, 48)["thm1"]
    assert N > 2**53
    with localcontext() as ctx:
        ctx.prec = 50
        a = Decimal("0.87") * Decimal("7e-10").sqrt() / 3
        c = 11 * Decimal(100 * 2**49).ln()
        for j in (N - 1, N):
            bias = Decimal(2250**2) / j
            assert (bias + (bias * c).sqrt() < a) == (j == N)


def test_first_n_and_sector_cap():
    assert rg.first_n(lambda N: math.log(N)) == math.ceil(1e12)  # N * 1 >= 1e12
    fit = dict(log_support_fit=dict(intercept=0., slope=10.), log_seconds_fit=dict(intercept=0., slope=1.))
    cl = rg.n_cl(fit, cap=1e6)
    assert cl["support"] == 10**6                              # cap-limited: N * 1e6 >= 1e12
    assert cl["timing"] == math.ceil(math.log(1e3))            # 1e9 e^N >= 1e12


def test_coronene_beta_cases(tmp_path):
    w = np.linspace(1, 0.01, 20000)
    w /= w.sum() * 1.01
    path, sqd = tmp_path / "weights-P-N20.npy", tmp_path / "sqd.jsonl"
    assert rg.coronene_beta(path, sqd)["status"] == "pending mathgraph-gfml"
    np.save(path, w)
    assert rg.coronene_beta(path, sqd)["status"].startswith("pending")
    def write(passing_from):
        E = {str(D): rg.DMRG + (0 if D >= passing_from else 0.01) for D in rg.HW_D}
        sqd.write_text(json.dumps(dict(arm="P", N=20, readoff=E)) + "\n")
        return rg.coronene_beta(path, sqd)
    r = write(5000)                       # M* in (1000, 5000]: rank 1001 bounds beta
    assert r["M_star_grid"] == 5000 and r["beta"] == w[1000] and r["beta_rank"] == 1001
    r = write(10**8)                      # never within 1.6 mHa: last stored weight
    assert r["M_star_grid"] is None and r["beta"] == w[-1] and r["case"].startswith("M* > 20000")
    assert r["g0"] == math.sqrt(w[0])


def test_hardware_citations_match_9bx0():
    rg.check_citations()

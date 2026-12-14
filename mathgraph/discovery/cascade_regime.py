"""Regime and guarantee-gap table for published SqDRIFT hardware runs (mathgraph-tggn).

One row per system or published hardware configuration: the circuit depth N_hw, the path-mask support
bound 2^N_hw, measured supports and cascade gaps (mathgraph-1qqh, mathgraph-p7qx), the sign-awareness
onset N_pm (1qqh), the smallest N at which Theorem 1' or SqDRIFT Theorem 1 gives a nonzero coverage
floor (N_guar), and the depth N_cl at which an extrapolated exact replay would cost 1e12 operations.
Notes and decision rule: sandbox-handoffs/mathgraph-tggn-regime.md.

Naphthalene's ground state needs SciPy and PySCF, so run it in the qins isolated environment:

    uv run --no-project --python 3.13 --with numpy==2.4.6 --with scipy==1.15.3 --with pyscf==2.13.1 \\
        --with networkx==3.7 python -m mathgraph.discovery.cascade regime --out results/mathgraph-tggn.json

The command is deterministic. Until mathgraph-gfml lands its coronene weights, the coronene beta and
N_guar are null with status 'pending mathgraph-gfml'; rerun the same command afterwards.
"""
import argparse
import hashlib
import json
import math
import re
import subprocess
from collections import Counter
from decimal import Decimal, localcontext
from pathlib import Path

import numpy as np

from . import coherent_floor as cf
from .coronene_sqd import DMRG, HW_D

ROOT, QCHEM = cf.ROOT, cf.DATA
GFML = QCHEM.parent / "gfml"
D_VEC, T_MAX, DELTA = 3, 3., 0.01   # d = 3 Krylov states at t = 1, 2, 3 (SqDRIFT Sec. IV); T = largest time
CHEM_ACC = cf.CHEM_ACC
OPS = 1e12                  # N_cl threshold, replay operations per circuit
OPS_PER_CPU_SECOND = 1e9    # converts the timing-based variant only
MUCH_LESS = 10              # "N_cl << N_guar" means N_guar >= 10 N_cl (fixed before the first run)
SMALL = ("h2o_cas44", "h4_chain_r1.5", "h2o", "beh2", "h6_chain_r2.0", "n2_cas66_r1.6")
NAPH, COR = "naphthalene_cas1010", "coronene_cas2424"
SOURCE = "results/mathgraph-9bx0.json"

# (row, system, paper, qubits, N_hw, replay rule, citations as (field, line in SOURCE, token on that line)).
# Small exports have no hardware run: they take SqDRIFT's largest hardware depth.
NAPH_N = ("N_hw", 40, "25")
CONFIGS = [(s, s, "none (SqDRIFT protocol at its largest hardware depth)", None, 25, "plain", [NAPH_N])
           for s in SMALL] + [
    ("naphthalene hardware", NAPH, "arXiv:2508.02578", 20, 25, "plain",
     [("paper", 12, "2508.02578"), NAPH_N, ("rule", 44, "plain drawing inferred")]),
    ("coronene r3 (ibm_boston)", COR, "arXiv:2508.02578", 48, 20, "eff",
     [("paper", 12, "2508.02578"), ("qubits", 48, "48"), ("N_hw", 53, "20"), ("rule", 57, "effective")]),
    ("coronene r2 (ibm_aachen)", COR, "arXiv:2508.02578", 48, 25, "plain",
     [("paper", 12, "2508.02578"), ("N_hw", 61, "5-25"), ("rule", 63, "none")]),
    ("Mn-salen", None, "arXiv:2611.18071", 48, 15, "eff",
     [("paper", 118, "2611.18071"), ("qubits", 120, "48"), ("N_hw", 126, "15"), ("rule", 132, "resampled")]),
    ("nuclear shell model (48Ca, 28Si, 60Zn)", None, "arXiv:2611.35955", 44, 20, "eff",
     [("paper", 136, "2611.35955"), ("qubits", 141, "44"), ("N_hw", 146, "20"), ("rule", 152, "removed")]),
    ("Zundel 40q", None, "arXiv:2611.11084", 40, 2, "plain",
     [("paper", 156, "2611.11084"), ("qubits", 159, "40"), ("N_hw", 164, "2 (40q)"), ("rule", 169, "not stated")]),
    ("Zundel 52q", None, "arXiv:2611.11084", 52, 3, "plain",
     [("paper", 156, "2611.11084"), ("qubits", 160, "52"), ("N_hw", 164, "3 (52q)"), ("rule", 169, "not stated")]),
]


def _floor_parameters(lam, g0, beta, n, d, T, delta):
    a = Decimal(str(g0)) * Decimal(str(beta)).sqrt() / d
    LT = Decimal(str(lam)) * Decimal(str(T))
    c = 11 * ((n + 1) * Decimal(2).ln() - Decimal(str(delta)).ln())
    return a, LT, c


def n_guar(lam, g0, beta, n, d=D_VEC, T=T_MAX, delta=DELTA):
    """Smallest N with a nonzero coverage floor, with a = |g0| sqrt(beta)/d and x = lam T / sqrt(N).
    Theorem 1': pbar = [a - x^2]_+^2 > 0. SqDRIFT Theorem 1 (Eqs. 17-18, 52-58): p = [a - x^2 - x sqrt(c)]_+^2 > 0,
    c = 11 ln(2^(n+1)/delta). The fluctuation-only threshold c (lam T / a)^2 is f5t6 Table 3's column."""
    # The coronene threshold exceeds 2^53. Resolve the strict integer
    # boundary for the decimal inputs recorded in the result file.
    with localcontext() as ctx:
        ctx.prec = 60
        a, LT, c = _floor_parameters(lam, g0, beta, n, d, T, delta)
        x = 2 * a / ((c + 4 * a).sqrt() + c.sqrt())
        return dict(a=float(a), c=float(c), thm1prime=int(LT ** 2 / a) + 1, thm1=int((LT / x) ** 2) + 1,
                    thm1_fluctuation_only=int(c * (LT / a) ** 2) + 1)


def floors(N, lam, g0, beta, n, d=D_VEC, T=T_MAX, delta=DELTA):
    """(pbar of Theorem 1', p of SqDRIFT Theorem 1) at depth N: the floors n_guar thresholds."""
    with localcontext() as ctx:
        ctx.prec = 60
        a, LT, c = _floor_parameters(lam, g0, beta, n, d, T, delta)
        x2 = LT ** 2 / N
        return float(max(0, a - x2) ** 2), float(max(0, a - x2 - (x2 * c).sqrt()) ** 2)


def first_n(log_cost, target=math.log(OPS)):
    """Smallest integer N >= 1 with log_cost(N) >= target; log_cost must be nondecreasing."""
    hi = 1
    while log_cost(hi) < target:
        hi *= 2
    lo = hi // 2 + 1 if hi > 1 else 1
    while lo < hi:
        mid = (lo + hi) // 2
        lo, hi = (lo, mid) if log_cost(mid) >= target else (mid + 1, hi)
    return lo


def cost_fits(p7):
    """Per replay rule: log-linear least-squares fits of p7qx mean support and CPU seconds per circuit in N."""
    out = {}
    for rule in ("eff", "plain"):
        Ns = sorted(p7["N"])
        cells = [[c for c in p7["cells"] if c["rule"] == rule and c["N"] == N] for N in Ns]
        S = [float(np.mean([c["support_mean"] for c in cs])) for cs in cells]   # equal circuits per k
        sec = [sum(c["cpu_seconds"] for c in cs) / sum(c["circuits"] for c in cs) for cs in cells]
        b, a = np.polyfit(Ns, np.log(S), 1)
        bt, at = np.polyfit(Ns, np.log(sec), 1)
        out[rule] = dict(N=Ns, support_mean=S, cpu_seconds_per_circuit=sec,
                         log_support_fit=dict(intercept=float(a), slope=float(b)),
                         log_seconds_fit=dict(intercept=float(at), slope=float(bt)))
    return out


def n_cl(fit, cap):
    """Primary: replay operations N * S(N), S = min(fitted mean support, 2^N, cap). Secondary: fitted CPU
    seconds per circuit at OPS_PER_CPU_SECOND. Both return the first N whose cost reaches OPS."""
    s, t = fit["log_support_fit"], fit["log_seconds_fit"]
    support = first_n(lambda N: math.log(N) + min(s["intercept"] + s["slope"] * N, N * math.log(2), math.log(cap)))
    timing = first_n(lambda N: math.log(OPS_PER_CPU_SECOND) + t["intercept"] + t["slope"] * N)
    return dict(support=support, timing=timing, cap=cap)


def ground(name):
    """(descending sector ground-state weights, |<HF|phi_0>|) from the exact ground state."""
    if name == NAPH:
        from . import naphthalene_floor as nf   # SciPy and PySCF
        pi = nf.setup(json.loads((QCHEM / f"{name}.json").read_text())).pi
        return np.sort(pi)[::-1], math.sqrt(pi[0])   # the reachable component starts at HF
    s = cf.load(name)
    se = cf.sector_setup(s)
    return np.sort(se["pi"])[::-1], math.sqrt(se["pi"][se["h0"]])


def coronene_beta(weights, sqd):
    """Coronene beta from mathgraph-gfml's top-1e6 |c|^2 of the D = 1e7 arm-P SQD state (sorted, descending).
    M* is the first Fig. 5a grid D whose read-off energy of the same solution is within CHEM_ACC of DMRG.
    For M* in (D_prev, D] the weight at rank D_prev + 1 bounds beta_M* from above; past the stored weights
    the last (1e6-th) weight is used. |g0| <= sqrt(largest weight)."""
    weights, sqd = Path(weights), Path(sqd)
    if not weights.exists():
        return dict(status="pending mathgraph-gfml", beta=None, g0=None, weights=str(weights))
    N = int(re.search(r"N(\d+)", weights.name).group(1))
    rec = [r for r in (map(json.loads, sqd.read_text().splitlines()) if sqd.exists() else [])
           if r["arm"] == "P" and r["N"] == N and "readoff" in r]
    if not rec:
        return dict(status="pending mathgraph-gfml read-off energies", beta=None, g0=None, weights=str(weights))
    w, E = np.load(weights), rec[-1]["readoff"]
    if np.any(np.diff(w) > 0) or w.sum() > 1 + 1e-9:
        raise ValueError("weights must be sorted descending and normalized")
    passing = [D for D in HW_D if E[str(D)] <= DMRG + CHEM_ACC]
    M = min(passing) if passing else None
    prev = max([0] + [D for D in HW_D if M is None or D < M])
    i = min(prev, len(w) - 1)
    case = (f"M* > {len(w)}: the {len(w)}-th weight bounds later ranks in this SQD state" if prev >= len(w)
            else f"M* in ({prev}, {M}]: the weight at rank {i + 1} is an upper bound on beta")
    if M is None:
        case += ". No grid point reaches chemical accuracy. The weight is a proxy, not an exact-state bound."
    return dict(status="computed", beta=float(w[i]), beta_rank=i + 1, g0=math.sqrt(float(w[0])), M_star_grid=M,
                case=case, N=N, readoff=E, dmrg=DMRG, weights=str(weights), sqd=str(sqd))


def check_citations():
    lines = (ROOT / SOURCE).read_text().splitlines()
    for row, *_, cites in CONFIGS:
        for field, line, token in cites:
            if token not in lines[line - 1]:
                raise ValueError(f"{row}: {field} citation {SOURCE}:{line} lacks {token!r}")


def sha(path):
    path = Path(path)
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


def regime(out, weights, sqd):
    check_citations()
    q = json.loads((ROOT / "results/mathgraph-1qqh.json").read_text())
    p7 = json.loads((ROOT / "results/mathgraph-p7qx.json").read_text())
    fits = cost_fits(p7)
    systems = {}
    for name in SMALL + (NAPH,):
        info, S1 = q["systems"][name]["info"], q["systems"][name]["S1"]
        w, g0 = ground(name)
        M = S1["M_star"]
        pm = q["decisions"]["N_pm"][name]
        systems[name] = dict(n=info["n"], lam=info["lam"]["V"], sector_dim=info["sector_dim"], M_star=M,
                             beta=float(w[M - 1]), g0=g0, status="computed",
                             N_pm=pm if pm == "not reached" else pm["L"], N_pm_grid=None if pm == "not reached" else pm["grid"],
                             source="exact sector ground state; M* = results/mathgraph-1qqh.json systems.NAME.S1.M_star")
    cb = coronene_beta(weights, sqd)
    systems[COR] = dict(n=48, lam=p7["lambda_by_rule"]["eff"], sector_dim=math.comb(24, 12) ** 2, N_pm=None,
                        N_pm_grid=None, **cb, source="mathgraph-gfml weights; lam = results/mathgraph-p7qx.json lambda_by_rule.eff")
    for s in systems.values():
        s["N_guar"] = n_guar(s["lam"], s["g0"], s["beta"], s["n"]) if s["beta"] is not None else None
    rows = []
    for row, name, paper, qubits, N, rule, cites in CONFIGS:
        sy = systems.get(name)
        if name == COR:
            cs = [c for c in p7["cells"] if c["rule"] == rule and c["N"] == N]
            hist = sum((Counter({int(k): v for k, v in c["nu_histogram"].items()}) for c in cs), Counter())
            measured = dict(source=f"results/mathgraph-p7qx.json cells rule={rule} N={N} k=1,2,3",
                            support_mean=float(np.mean([c["support_mean"] for c in cs])),
                            support_max=max(c["support_max"] for c in cs),
                            E_2nu=sum(2 ** k * v for k, v in hist.items()) / sum(hist.values()),
                            tv_P_C=max(c["tv_P_C"] for c in cs),
                            pr_nu_positive=float(np.mean([c["pr_nu_positive"] for c in cs])))
        elif name:
            c = next(c for c in q["systems"][name]["S1"]["cells"]
                     if c["partition"] == "V" and c["rule"] == rule and c["N"] == N)
            measured = dict(source=f"results/mathgraph-1qqh.json systems.{name}.S1 V {rule} N={N} (E1, pooled k)",
                            support_mean=None, support_max=None, E_2nu=None, tv_P_C=c["E1"],
                            pr_nu_positive=c["pr_nu_positive"])
        else:
            measured = None
        cl = n_cl(fits[rule], sy["sector_dim"] if sy else 2 ** qubits)
        g = sy["N_guar"] if sy else None
        rec = dict(row=row, system=name, paper=paper, qubits=qubits or (sy and sy["n"]), N_hw=N,
                   support_bound=2 ** N, replay_rule=rule, citations=[dict(field=f, source=f"{SOURCE}:{line}")
                                                                      for f, line, _ in cites],
                   measured=measured, N_pm=sy and sy["N_pm"], N_cl=cl,
                   N_guar=None if g is None else dict(thm1prime=g["thm1prime"], thm1=g["thm1"]),
                   status=sy["status"] if sy else "no Hamiltonian staged")
        if g is not None:
            rec["ratio_N_guar_over_N_hw"] = {k: g[k] / N for k in ("thm1prime", "thm1")}
            rec["claim"] = {f"{k}/{v}": N < cl[v] and g[k] >= MUCH_LESS * cl[v]
                            for k in ("thm1prime", "thm1")
                            for v in (("support", "timing") if name == COR else ("support",))}  # timings are coronene's
        rows.append(rec)
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    dirty = bool(subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True).stdout)
    files = [QCHEM / f"{s}.json" for s in systems] + [ROOT / f"results/mathgraph-{b}.json" for b in ("1qqh", "p7qx", "9bx0")]
    rec = dict(
        bead="mathgraph-tggn", source_revision=head, dirty_worktree=dirty, numpy=np.__version__,
        command="python -m mathgraph.discovery.cascade regime --out results/mathgraph-tggn.json",
        inputs={str(p.relative_to(p.parents[1])): sha(p) for p in files} | {"coronene_weights": sha(weights),
                                                                             "coronene_sqd": sha(sqd)},
        parameters=dict(d=D_VEC, t=1., times=[1, 2, 3], T=T_MAX, delta=DELTA, chem_acc=CHEM_ACC, ops=OPS,
                        ops_per_cpu_second=OPS_PER_CPU_SECOND, much_less_factor=MUCH_LESS, dmrg=DMRG),
        cost_fits=fits, systems=systems, rows=rows,
        summary={r["row"]: dict(N_hw=r["N_hw"], N_cl=r["N_cl"]["support"], N_guar=r["N_guar"],
                                ratio=r.get("ratio_N_guar_over_N_hw"), claim=r.get("claim"), status=r["status"])
                 for r in rows})
    Path(out).write_text(json.dumps(rec, indent=1, allow_nan=False) + "\n")
    return rec


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=str(ROOT / "results/mathgraph-tggn.json"))
    ap.add_argument("--coronene-weights", default=str(GFML / "weights-P-N20.npy"))
    ap.add_argument("--coronene-sqd", default=str(GFML / "sqd.jsonl"), help="gfml solves with read-off energies")
    a = ap.parse_args(argv)
    rec = regime(a.out, a.coronene_weights, a.coronene_sqd)
    print(json.dumps(rec["summary"], indent=1))

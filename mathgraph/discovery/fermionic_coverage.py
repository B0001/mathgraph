"""Single-swap qDRIFT coverage certificates (mathgraph-i1ok). No walk sampling."""
import hashlib
import json
import math
import statistics
import subprocess
from decimal import Decimal, localcontext
from functools import lru_cache
from pathlib import Path

import numpy as np

from . import coherent_floor as cf, fermionic_floor as ff, naphthalene_floor as nf

DELTA = .01


def masses(basis, hf, terms):
    """Return lambda, p(J_D) and p(T_FD), plus individual fixed-line probabilities.

    A non-diagonal excitation is a disjoint matching. If it moves HF,
    it contributes to exactly one J and no T. Otherwise only its endpoints
    disqualify it from T. Loops and inactive terms always qualify.
    """
    pos = np.full(1 << int(basis.max()).bit_length(), -1, dtype=np.int32)
    pos[basis] = np.arange(len(basis))
    h0 = pos[hf]
    if h0 < 0:
        raise ValueError("HF outside sector")
    lam = math.fsum(abs(t[2]) for t in terms)
    kick = np.zeros(len(basis))
    trivial = np.zeros(len(basis))
    alone = np.zeros(len(basis))
    for I, J, c, *masks in terms:
        if I == J:
            alone += abs(c)
            trivial += abs(c)
            continue
        t = ff.excitation(I, J, c, basis, pos, *masks)
        fixed = np.ones(len(basis), dtype=bool)
        fixed[t.src] = fixed[t.dst] = False
        alone[fixed] += abs(c)
        if h0 in t.src:
            kick[t.dst[t.src == h0]] += abs(c)
        elif h0 in t.dst:
            kick[t.src[t.dst == h0]] += abs(c)
        else:
            trivial[fixed] += abs(c)
    return lam, kick / lam, np.minimum(trivial / lam, 1.), np.minimum(alone / lam, 1.)


def bound(j, t, n, theta):
    """Use a wide exponent range even when t**(n-1) underflows binary64."""
    q = Decimal(math.sin(theta)**2) * n * Decimal(float(j))
    return q if n == 1 else q * Decimal(float(t))**(n - 1)


def relaxed_bound(j, f, d, n, theta):
    """First draw moving HF hits D. Later draws need only preserve the D line."""
    if f == d or n == 1:
        return bound(j, f, n, theta)
    with localcontext() as ctx:
        ctx.prec = 48  # protect the divided difference even for adjacent floats
        a, b = Decimal(float(f)), Decimal(float(d))
        return Decimal(math.sin(theta)**2) * Decimal(float(j)) * (a**n - b**n) / (a - b)


@lru_cache(maxsize=128)
def log_budget(count, delta, precision):
    with localcontext() as ctx:
        ctx.prec = precision
        return (Decimal(count) / delta).ln()


def repetitions(q, count):
    """Least integer meeting the equal allocation for the numerical bound q."""
    if not q:
        return None
    if q == 1:
        return 1
    # Leave guard digits beyond the units place even for 1000-digit answers.
    # Form 1-q without cancellation before taking the logarithm.
    with localcontext() as ctx:
        digits = max(32, len(q.as_tuple().digits)) - q.adjusted()
        ctx.prec = 64 * math.ceil(digits / 64)  # reuse log budgets in blocks
        cost = log_budget(count, Decimal(str(DELTA)), ctx.prec)
        return math.ceil(cost / -(1 - q).ln())


def direct_union(best):
    """Bisect the sum of miss bounds without imposing equal allocation."""
    if not min(best):
        return None
    lo, hi = 0, repetitions(min(best), len(best))
    with localcontext() as ctx:
        ctx.prec = len(str(hi)) + 64
        miss = [1-q for q in best if q < 1]
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if sum(p**mid for p in miss) <= Decimal(str(DELTA)):
                hi = mid
            else:
                lo = mid
    return hi


def display(q):
    return float(q) if q >= Decimal("1e-14") or not q else str(q)


def cell(shell, count, lam, dt, length, paper=False, r=None):
    d = 4 if paper else cf.D
    theta = nf.angles(lam, dt, length, paper)
    draws = [length if paper else length*k for k in range(1, d)]
    # Maximal Taylor bias across the schedule. Even beta=|gamma|=1 fails.
    bias = ((d-1) * lam * dt)**2 / draws[-1]
    if bias < 1/d:
        raise ValueError("need a target-specific Theorem 1' comparison")
    original, relaxed = [], []
    for _, j, t, f, g in shell:
        values = [bound(j, t, n, a) for n, a in zip(draws, theta, strict=True)]
        extra = [relaxed_bound(j, f, g, n, a) for n, a in zip(draws, theta, strict=True)]
        if any(y < x*Decimal("0.999999999999") for x, y in zip(values, extra)):
            raise ArithmeticError("relaxed event lost probability")
        original.append(values)
        relaxed.append(extra)
    return dict(r=r, length=length, draws=draws, theta=theta, theorem1_prime="vacuous",
                bias=bias, amplitude_ceiling=1/d, **summarize(original, count),
                relaxed=summarize(relaxed, count))


def summarize(by_time, count):
    rows, best = [], []
    for values in by_time:
        k = values.index(max(values)) + 1
        shown = display(values[k-1])
        q = Decimal(str(shown))
        best.append(q)
        rows.append([k, shown, repetitions(q, count)])
    certified = sum(n is not None and n <= cf.R for _, _, n in rows)
    return dict(certified=certified, median_shell=display(statistics.median(best)) if best else None,
                all_targets_Nr=repetitions(min(best), count) if len(best) == count else None,
                direct_union_Nr=direct_union(best) if len(best) == count else None, rows=rows)


def evaluate(targets, dt, basis, hf, terms, reference, *, schedule=None):
    """Keys are full determinant integers, independent of sector compression."""
    count = len(targets)
    target_set = set(targets)
    if len(target_set) != count or hf in target_set or not count:
        raise ValueError("invalid target set")
    out = dict(M_star=count+1, hf=hf, dt=dt, targets=targets, miss_budget=DELTA/count)
    for arm, specs in (("vacuum", terms), ("normal", ff.normal_order(terms, hf)[1])):
        lam, j, t, fixed = masses(basis, hf, specs)
        if abs(lam - reference[arm]["lam"]) > 1e-9:
            raise ValueError("v0uf lambda mismatch")
        f = fixed[np.flatnonzero(basis == hf)[0]]
        shell = [[int(b), j[i], t[i], f, fixed[i]]
                 for i, b in enumerate(basis) if j[i] and b in target_set]
        if schedule:
            cells = [cell(shell, count, lam, dt, n, paper=schedule == "paper") for n in nf.GRID]
        else:
            cells = [cell(shell, count, lam, dt, math.ceil(r*(cf.D-1)*(lam*dt)**2), r=r)
                     for r in cf.GRID]
        out[arm] = dict(lam=lam, first_shell=len(shell), masses=shell, cells=cells)
    return out


def main_system(name, baseline, reference):
    s = cf.load(name)
    if not s["sha256"] == baseline["sha256"] == reference["sha256"]:
        raise ValueError(f"{name} input mismatch")
    se, dt = cf.sector_setup(s), baseline["dt"]
    states = cf.sector_states(se, np.exp(-1j*np.outer(np.arange(cf.D)*dt, se["e"])))
    exact = np.mean(np.abs(states)**2, axis=0)
    m = cf.m_star(se, exact)
    ref = baseline["cells"][0]
    err = cf.top_m_error(se, exact, m)
    if m != ref["M_star"] or abs(err - ref["E_Mstar_error"]["exact"]) > 1e-9:
        raise ValueError(f"{name} zn2s prefix mismatch")
    basis, hf = s["sector"], s["hf_index"]
    targets = [int(basis[i]) for i in cf.top_indices(exact, m) if i != se["h0"]]
    result = evaluate(targets, dt, basis, hf, ff.recover(s)[1], reference)
    if len(targets) != m-1 or [c["length"] for c in result["vacuum"]["cells"]] != [
            c["L"] for c in baseline["cells"]]:
        raise ValueError(f"{name} zn2s schedule mismatch")
    return dict(result, sha256=s["sha256"], exact_error=err)


def naphthalene(qins, reference):
    raw = (cf.DATA / "naphthalene_cas1010.json").read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if not digest == qins["input_sha256"] == reference["sha256"]:
        raise ValueError("qins input mismatch")
    s = json.loads(raw)
    terms = list(nf.coefficients(np.array(s["h1"]), np.array(s["eri"])))
    strings = np.flatnonzero(np.bitwise_count(np.arange(1024)) == 5)
    basis = ((strings[:, None] << 10) | strings).ravel()
    hf = s["hf_index"]
    keep = nf.SparsePartition(terms, basis, 20).reachable(0)
    if basis[0] != hf or len(keep) != qins["system"]["reachable"]:
        raise ValueError("qins component mismatch")
    H = nf.SparsePartition(terms, basis[keep], 20).H
    energy = qins["system"]["fci_total_energy"] - s["energy_offset"]
    out = dict(sha256=digest)
    for schedule in ("D1", "paper"):
        ref = qins[schedule]
        dt, m = ref["dt"], ref["M_star"]
        exact, _ = nf.exact_probabilities(H, dt, schedule == "paper")
        prefix = cf.top_indices(exact, m)
        err = nf.lowest(H[prefix][:, prefix])[0] - energy
        if abs(err - ref["exact_error"]) > 1e-9 or len(prefix) != m or 0 not in prefix:
            raise ValueError(f"qins {schedule} prefix mismatch")
        targets = [int(basis[keep[i]]) for i in prefix if i != 0]
        out[schedule] = evaluate(targets, dt, basis, hf, terms, reference, schedule=schedule)
        out[schedule]["exact_error"] = err
    return out


def run(out_path, include_naphthalene=False):
    hashes = {}

    def prior(bead):
        raw = (cf.ROOT / f"results/mathgraph-{bead}.json").read_bytes()
        hashes[bead] = hashlib.sha256(raw).hexdigest()
        return json.loads(raw)

    zn, structure = prior("zn2s")["systems"], prior("v0uf")["systems"]
    systems = {s: main_system(s, zn[s], structure[s]) for s in cf.MAIN}
    arms = [s[a] for s in systems.values() for a in ("vacuum", "normal")]
    passed = any(2*a["cells"][0]["certified"] >= a["first_shell"] > 0 for a in arms)
    any_hit = any(c["certified"] for a in arms for c in a["cells"])
    command = "uv run" + (" --with scipy==1.15.3" if include_naphthalene else "")
    command += " python -m mathgraph.discovery.coherent_floor coverage"
    if include_naphthalene:
        command += " --naphthalene"
    result = dict(bead="mathgraph-i1ok", revision=subprocess.check_output(
        ["git", "-C", str(cf.ROOT), "rev-parse", "HEAD"], text=True).strip(),
        command=f"{command} --out {out_path}", numpy=np.__version__, baseline_sha256=hashes,
        delta=DELTA, R=cf.R, systems=systems,
        schema="masses lists [determinant,pJ,pT,pFixHF,pFixD]. rows in masses order are [best k, bound, Nr]. "
               "Other targets have [1,0,null]. null Nr means infinity. Tiny bounds are decimal "
               "strings. Nr uses the displayed decimal bound. Theorem 1' status applies to all targets.",
        verdict="PASS" if passed else "INCONCLUSIVE" if any_hit else "KILL")
    if include_naphthalene:
        import scipy
        result.update(scipy=scipy.__version__,
                      naphthalene=naphthalene(prior("qins"), structure["naphthalene_cas1010"]))
    Path(out_path).write_text(json.dumps(result, allow_nan=False, separators=(",", ":"))+"\n")
    return result

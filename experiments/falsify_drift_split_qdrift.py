"""Seeded numerical witnesses for SqDriftFormal.Hybrid.DriftSplit (mathgraph-1l5p).

Run from the repository root with uv run python experiments/falsify_drift_split_qdrift.py.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import resource
import sys
import time
from itertools import product
from pathlib import Path

if __name__ == "__main__":
    for var in ("OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[var] = "1"

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = ROOT / "sandbox-handoffs/drift-split-qdrift-prereg.md"
OUTPUT = ROOT / "results/drift_split_qdrift.json"
SEED = 1515
TOL = 1e-9
SCALES = ((1, 1), (1, 0.001), (0.001, 1))
DEPTHS = (1, 8, 32)


def require(ok, message):
    if not ok:
        raise ValueError(f"inconclusive: {message}")


def check_budget(start):
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    if sys.platform != "darwin":
        peak *= 1024
    elapsed = time.monotonic() - start
    require(elapsed <= 120 and peak <= 1.5 * 2**30, f"{elapsed}s, {peak} bytes")
    return {"wall_seconds": elapsed, "peak_rss_bytes": peak}


def op(x):
    return float(np.linalg.norm(x, ord=2))


def trace_norm(x):
    return float(np.linalg.norm(x, ord="nuc"))


def comm(a, b):
    return a @ b - b @ a


def propagator(h):
    """Return U(h,s) as a function of s, diagonalizing h only once."""
    values, vectors = np.linalg.eigh(h)
    return lambda s: (vectors * np.exp(-1j * s * values)) @ vectors.conj().T


def gue(rng, d):
    z = rng.standard_normal((d, d)) + 1j * rng.standard_normal((d, d))
    h = z + z.conj().T
    return h / op(h)


def strang_cost(a, b):
    ab = comm(a, b)
    return op(comm(a, ab)) / 24 + op(comm(b, -ab)) / 12


def peano_integral(a, b, s):
    """Integrate the signed matrix defect, before taking any norms."""
    ua, ub, uh = map(propagator, (a, b, a + b))
    nodes, weights = np.polynomial.legendre.leggauss(10)

    def integrate(f, h):
        return h / 2 * sum(w * f(h * (x + 1) / 2) for x, w in zip(nodes, weights))

    def remainder(u_d, d, z, h, c):
        x = -1j * d
        w = comm(comm(-1j * z, x), x)
        return integrate(lambda u: (u - c) * (u_d(h - u) @ w @ u_d(u)), h)

    def integrand(r):
        half = ua(r / 2)
        ra = remainder(ua, a, b, r / 2, r / 2)
        rb = remainder(ub, b, a, r, 0)
        return uh(s - r) @ (ra @ ub(r) + half @ rb / 2) @ half

    return integrate(integrand, s)


def operator_grid():
    for d, i in product((2, 4, 8), range(12)):
        rng = np.random.Generator(np.random.PCG64([SEED, d, i]))
        x, y = gue(rng, d), gue(rng, d)
        for (alpha, beta), s in product(SCALES, (0.04, 0.4)):
            a, b = alpha * x, beta * y
            ua, ub, uh = map(propagator, (a, b, a + b))
            diff = ua(s / 2) @ ub(s) @ ua(s / 2) - uh(s)
            error = op(diff)
            bound = s**3 * strang_cost(a, b)
            row = {
                "d": d,
                "i": i,
                "a": alpha,
                "b": beta,
                "s": s,
                "strang": error,
                "peano": bound,
                "ratio": error / bound,
                "lie": op(ub(s) @ ua(s) - uh(s)),
                "lie_bound": s**2 * op(comm(a, b)) / 2,
            }
            if i == 0:
                row["quadrature_error"] = op(diff - peano_integral(a, b, s))
                require(row["quadrature_error"] <= TOL, f"Peano oracle {row}")
            yield row


def hubbard(sites, interaction):
    """Spin blocks, most significant bit first. Adjacent hops exchange 01 and 10."""
    dim = 1 << (2 * sites)
    bits = (np.arange(dim)[:, None] >> np.arange(2 * sites - 1, -1, -1)) & 1
    up, down = np.hsplit(bits, 2)
    sector = (up.sum(1) == sites // 2) & (down.sum(1) == sites // 2)
    neel = np.r_[np.arange(sites) % 2 == 0, np.arange(sites) % 2 == 1]
    psi = (bits == neel).all(1).astype(complex)
    drift = np.diag(interaction * (up * down).sum(1))
    terms = []
    for spin, bond in product((0, sites), range(sites - 1)):
        q = spin + bond
        cols = np.flatnonzero(bits[:, q] != bits[:, q + 1])
        rows = cols ^ (3 << (2 * sites - q - 2))
        hop = np.zeros((dim, dim))
        hop[rows, cols] = -1
        terms.append(hop)

    require(not psi[~sector].any(), "unsupported reference")
    for h in [drift, *terms]:
        require(
            not h[sector][:, ~sector].any() and not h[~sector][:, sector].any(),
            "generator changes spin populations",
        )
    if sites == 4:
        require(sector.sum() == 36, "wrong four-site sector")
        return (
            drift[sector][:, sector],
            np.array(terms)[:, sector][:, :, sector],
            psi[sector],
            None,
        )

    u = interaction
    gap = np.sqrt(u**2 + 16)
    energies = np.linalg.eigvalsh((drift + sum(terms))[sector][:, sector])
    expected = [(u - gap) / 2, 0, u, (u + gap) / 2]
    require(np.max(abs(energies - expected)) <= TOL, "dimer spectrum")
    return drift, np.array(terms), psi, sector


def density(psi):
    return np.outer(psi, psi.conj())


def check_density(rho):
    require(
        np.isfinite(rho).all()
        and abs(np.trace(rho) - 1) <= TOL
        and op(rho - rho.conj().T) <= TOL
        and np.linalg.eigvalsh(rho)[0] >= -TOL,
        "invalid density",
    )


def moments(b, jumps, probs, sigma):
    """Return the variance trace norm and expected cubic trace norms separately."""

    def powers(h):
        second = -comm(h, comm(h, sigma))
        return second, trace_norm(-1j * comm(h, second))

    variance, cubic = powers(b)
    for p, j in zip(probs, jumps):
        second, third = powers(j)
        variance -= p * second
        cubic += p * third
    return trace_norm(variance), float(cubic)


def trajectory(a, terms, weights, psi, t, n, sector=None):
    require(t >= 0 and n >= 1, "time and depth")
    require(np.all(weights > 0) and len(weights) == len(terms) > 0, "residual weights")
    require(abs(np.linalg.norm(psi) - 1) <= TOL, "reference norm")
    require(all(op(h - h.conj().T) <= TOL for h in [a, *terms]), "Hermiticity")
    require(all(op(h) <= 1 + TOL for h in terms), "residual norm")
    lam = float(weights.sum())
    probs, jumps = weights / lam, lam * terms
    b = np.einsum("j,jkl->kl", weights, terms)
    tau = t / n
    exact = propagator(a + b)
    half = propagator(a)(tau / 2)
    rotations = np.array([propagator(j)(tau) for j in jumps])
    symmetric = half @ rotations @ half
    one_sided = rotations @ (half @ half)

    def step(us, rho):
        result = sum(p * (u @ rho @ u.conj().T) for p, u in zip(probs, us))
        check_density(result)
        return result

    rho = lie = density(psi)
    variance = cubic = leakage = unsupported = 0.0
    for r in range(n):
        sigma = density(half @ (exact(r * tau) @ psi))
        check_density(sigma)
        v, c = moments(b, jumps, probs, sigma)
        variance += v
        cubic += c
        rho = step(symmetric, rho)
        lie = step(one_sided, lie)
        if sector is not None:
            leakage = max(leakage, float(abs(np.trace(rho[~sector][:, ~sector]))))
            unsupported = max(unsupported, op(rho[~sector]))

    target = density(exact(t) @ psi)
    check_density(target)
    split = n * tau**3 * strang_cost(a, b)
    variance *= tau**2 / 4
    cubic *= tau**3 / 12
    common = split + variance
    b_norm = op(b)
    row = {
        "t": t,
        "N": n,
        "lambda": lam,
        "b_norm": b_norm,
        "distance": trace_norm(rho - target) / 2,
        "lie_distance": trace_norm(lie - target) / 2,
        "split": split,
        "variance": variance,
        "cubic": cubic,
        "state_bound": common + cubic,
        "asymmetric_bound": common + (2 / 3) * n * tau**3 * (b_norm**3 + lam**3),
        "mass_bound": common + (4 / 3) * n * tau**3 * lam**3,
    }
    if sector is not None:
        row.update(max_leakage=leakage, max_unsupported=unsupported)
    return row


def channel_grid():
    for i in range(4):
        rng = np.random.Generator(np.random.PCG64([SEED, 0, i]))
        a = 4 * gue(rng, 4)
        terms = np.array([gue(rng, 4) for _ in range(3)])
        psi = rng.standard_normal(4) + 1j * rng.standard_normal(4)
        psi /= np.linalg.norm(psi)
        for n in DEPTHS:
            row = trajectory(a, terms, np.array([1, 0.5, 0.125]), psi, 0.5, n)
            yield {"family": "dense", "i": i, **row}

    for sites, u in product((2, 4), (8, 16)):
        a, terms, psi, sector = hubbard(sites, u)
        for t, n in product((0.125, 0.5), DEPTHS):
            row = trajectory(a, terms, np.ones(len(terms)), psi, t, n, sector)
            yield {"family": "Hubbard", "sites": sites, "U": u, **row}


def summarize(operators, channels):
    require(len(operators) == 216 and len(channels) == 36, "incomplete grid")
    require(
        sum("quadrature_error" in row for row in operators) == 18, "quadrature count"
    )
    violations = []

    def check(index, lhs, rhs, row):
        excess = row[lhs] - (row[rhs] if rhs else 0)
        if excess > TOL:
            violations.append({"row": index, "lhs": lhs, "rhs": rhs, "excess": excess})

    for i, row in enumerate(operators):
        check(i, "strang", "peano", row)
        check(i, "lie", "lie_bound", row)
    for i, row in enumerate(channels):
        check(i, "distance", "state_bound", row)
        check(i, "distance", "asymmetric_bound", row)
        check(i, "state_bound", "asymmetric_bound", row)
        check(i, "asymmetric_bound", "mass_bound", row)
        if row.get("sites") == 2:
            check(i, "max_leakage", None, row)
            check(i, "max_unsupported", None, row)

    peaks = {}
    for label, scales in zip(("balanced", "A_dominant", "B_dominant"), SCALES):
        peaks[label] = max(
            row["ratio"] for row in operators if (row["a"], row["b"]) == scales
        )
    sensitive = sum(row["lie"] > row["peano"] + TOL for row in operators)
    controls = sensitive > 0 and min(peaks["A_dominant"], peaks["B_dominant"]) >= 0.99
    verdict = "no violation observed" if controls else "inconclusive"
    return {
        "verdict": "falsified" if violations else verdict,
        "total_violations": len(violations),
        "violations": violations,
        "peak_peano_ratio": peaks,
        "lie_above_strang_budget": sensitive,
        "operator_cases": len(operators),
        "channel_cases": len(channels),
        "nonvacuous_state_bounds": sum(row["state_bound"] < 1 for row in channels),
        "strang_closer_than_lie": sum(
            row["distance"] + TOL < row["lie_distance"] for row in channels
        ),
    }


def seal(payload):
    data = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(data.encode()).hexdigest()


def run():
    start = time.monotonic()
    report = {
        "bead": "mathgraph-1l5p",
        "base_revision": "7c210e8332c4881bb8a782076f48c3ac797d182b",
        "command": "uv run python experiments/falsify_drift_split_qdrift.py",
        "protocol": str(PROTOCOL.relative_to(ROOT)),
        "protocol_sha256": hashlib.sha256(PROTOCOL.read_bytes()).hexdigest(),
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "python": platform.python_version(),
        "numpy": np.__version__,
        "seed": SEED,
        "tolerance": TOL,
    }
    try:
        for key, grid in (("operators", operator_grid()), ("channels", channel_grid())):
            report[key] = []
            for row in grid:
                check_budget(start)
                json.dumps(row, allow_nan=False)
                report[key].append(row)
        report["summary"] = summarize(report["operators"], report["channels"])
        print(check_budget(start))
    except (ValueError, ArithmeticError, np.linalg.LinAlgError) as exc:
        report["summary"] = {"verdict": "inconclusive", "reason": str(exc)}
    report["sha256"] = seal(report)
    return report


if __name__ == "__main__":
    result = run()
    OUTPUT.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps(result["summary"], indent=2))
    sys.exit(0 if result["summary"]["verdict"] == "no violation observed" else 1)

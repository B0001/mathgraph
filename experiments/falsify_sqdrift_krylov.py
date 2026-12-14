"""Finite qDRIFT channel and SQDrift energy checks. Run with uv run python
experiments/falsify_sqdrift_krylov.py. See sandbox-handoffs/sqdrift-krylov-prereg.md.
"""

import hashlib
import json
import os
import resource
import sys
import time
from pathlib import Path

if __name__ == "__main__":
    for var in ("OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[var] = "1"

import itertools

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = ROOT / "sandbox-handoffs/sqdrift-krylov-prereg.md"
OUTPUT = ROOT / "results/sqdrift_krylov_falsification.json"
MODELS = ("Heisenberg", "TFIM")
SIZES, DEPTHS, DIMS = (4, 5, 6), (8, 32, 128), (2, 4, 6)
SEED, TRIALS, SHOTS = 43702, 32, 16
TOL, RCOND = 1e-9, 1e-10


def chain(model, n):
    """Signed real Pauli permutations. YY flips both bits and negates equal bits."""
    labels = np.arange(2**n)
    bits = 1 << np.arange(n - 1, -1, -1)
    terms = []
    for a, b in itertools.pairwise(bits):
        zz = np.where(((labels & a) != 0) == ((labels & b) != 0), 1, -1)
        if model == "Heisenberg":
            terms.extend(
                [
                    (1, labels ^ (a | b), np.ones_like(labels)),
                    (1, labels ^ (a | b), -zz),
                    (1, labels, zz),
                ]
            )
        elif model == "TFIM":
            terms.append((1, labels, -zz))
        else:
            raise ValueError(model)
    if model == "TFIM":
        terms.extend((0.8, labels ^ a, -np.ones_like(labels)) for a in bits)
    weights, perm, signs = map(np.array, zip(*terms))
    paulis = signs[:, :, None] * np.eye(len(labels))[perm]
    H = np.einsum("i,ijk->jk", weights, paulis)
    ref = sum(bits[1::2]) if model == "Heisenberg" else 0
    return H, np.eye(len(labels))[ref], weights, perm, signs, paulis


def commutator(H, rho):
    return H @ rho - rho @ H


def variance(H, paulis, weights, psi):
    """E ad_(λP-H)^2 on a pure state, using P² = I."""
    rho = np.outer(psi, psi.conj())
    states = paulis @ psi
    lam = weights.sum()
    mixed = (states.T * weights) @ states.conj() / lam
    return 2 * lam**2 * (rho - mixed) - commutator(H, commutator(H, rho))


def trace_norm(X):
    return np.abs(np.linalg.eigvalsh(X)).sum()


def averaged_step(H, perm, signs, weights, tau):
    """Precompute the signed gather for E[PρP] and use the exact sine/cosine step."""
    lam = weights.sum()
    c, s = np.cos(lam * tau), np.sin(lam * tau)
    index = perm[:, :, None] * len(H) + perm[:, None, :]
    coeff = (weights / lam)[:, None, None] * signs[:, :, None] * signs[:, None, :]

    def step(rho):
        mixed = np.einsum("ijk,ijk->jk", coeff, np.take(rho, index))
        return c * c * rho + s * s * mixed - (1j * c * s / lam) * commutator(H, rho)

    return step


def check_oracle(H, psi, weights, perm, signs, paulis):
    """Check the optimized formulas against dense conjugation and centered commutators."""
    tau = 0.037
    x = psi + 1j * np.roll(psi, 1)
    x /= np.linalg.norm(x)
    rho = np.outer(x, x.conj())
    lam = weights.sum()
    U = np.cos(lam * tau) * np.eye(len(H)) - 1j * np.sin(lam * tau) * paulis
    direct = sum(p * u @ rho @ u.conj().T for p, u in zip(weights / lam, U))
    centered = sum(
        p * commutator(A, commutator(A, rho))
        for p, A in zip(weights / lam, lam * paulis - H)
    )
    np.testing.assert_allclose(
        averaged_step(H, perm, signs, weights, tau)(rho), direct, atol=1e-12, rtol=0
    )
    np.testing.assert_allclose(
        variance(H, paulis, weights, x), centered, atol=1e-11, rtol=0
    )


def channel_case(system, exact, t, N, pair_coeff, frozen):
    H, psi, weights, perm, signs, paulis = system
    lam = weights.sum()
    tau = t / N
    step = averaged_step(H, perm, signs, weights, tau)
    rho = np.outer(psi, psi)
    trajectory = 0.0
    for r in range(N):
        trajectory += trace_norm(variance(H, paulis, weights, exact(r * tau)))
        rho = step(rho)
    if (
        not np.isfinite(rho).all()
        or abs(np.trace(rho) - 1) > TOL
        or np.max(abs(rho - rho.conj().T)) > TOL
        or np.linalg.eigvalsh(rho)[0] < -TOL
    ):
        raise ArithmeticError("invalid averaged density")
    x = exact(t)
    distance = trace_norm(rho - np.outer(x, x.conj())) / 2
    bounds = {
        "pairwise": pair_coeff * t * t / N,
        "frozen_variance": frozen * t * t / (4 * N),
        "trajectory_variance": tau**2 * trajectory / 4
        + (4 / 3) * (lam * t) ** 3 / N**2,
        "lean_reference": 2 * (lam * t) ** 2 * np.exp(2 * lam * t / N) / N,
    }
    return rho.diagonal().real, {"t": t, "distance": distance, "bounds": bounds}


def noisy_states(system, t, draws):
    """Apply independent length-N circuits in parallel across replicates."""
    _, psi, weights, perm, signs, _ = system
    theta = weights.sum() * t / draws.shape[1]
    c, s = np.cos(theta), -1j * np.sin(theta)
    x = np.broadcast_to(psi, (len(draws), len(psi)))
    for j in draws.T:
        x = c * x + s * signs[j] * np.take_along_axis(x, perm[j], axis=1)
    np.testing.assert_allclose(np.linalg.norm(x, axis=1), 1, atol=TOL, rtol=0)
    return x


def ritz(H, columns):
    u, s, _ = np.linalg.svd(columns, full_matrices=False)
    q = u[:, s > s[0] * RCOND]
    return np.linalg.eigvalsh(q.conj().T @ H @ q)[0], q @ q.conj().T


def stats(values):
    return {
        "mean": np.mean(values),
        "median": np.median(values),
        "max": np.max(values),
        "worst_trial": int(np.argmax(values)),
    }


def sampled(H, samples, E0):
    supports = [np.unique(row) for row in samples]
    energies = np.array(
        [np.linalg.eigvalsh(H[np.ix_(idx, idx)])[0] for idx in supports]
    )
    metrics = stats(abs(energies - E0))
    metrics["worst_labels"] = supports[metrics["worst_trial"]].tolist()
    return metrics, energies


def energy_grid(system, exact_states, probabilities, E0, width, N, rng):
    H, psi, weights, *_ = system
    shots, baseline, states, circuits = [], [], [], []
    for k, (x, probs) in enumerate(zip(exact_states, probabilities)):
        for dest, p in ((shots, probs), (baseline, abs(x) ** 2)):
            p = np.maximum(0, p)
            dest.append(rng.choice(len(H), (TRIALS, SHOTS), p=p / p.sum()))
        if k:
            draws = rng.choice(len(weights), (TRIALS, N), p=weights / weights.sum())
            circuits.append(draws)
            states.append(noisy_states(system, k * np.pi / width, draws))
        else:
            states.append(np.tile(psi, (TRIALS, 1)))
        m = k + 1
        if m not in DIMS:
            continue
        ideal, projector = ritz(H, exact_states[:m].T)
        noisy, gaps = [], []
        for cols in np.stack(states, axis=2):
            energy, proj = ritz(H, cols)
            noisy.append(energy)
            gaps.append(np.max(abs(np.linalg.eigvalsh(proj - projector))))
        errors = abs(np.array(noisy) - E0)
        span = stats(errors)
        # Hex digits are zero-based indices into the ordered list of at most 15 terms.
        span["worst_circuits_hex"] = [
            "".join(format(j, "x") for j in draws[span["worst_trial"]])
            for draws in circuits
        ]
        sq, energies = sampled(H, np.hstack(shots), E0)
        base, controls = sampled(H, np.hstack(baseline), E0)
        excess = errors - (abs(ideal - E0) + width * np.array(gaps))
        floor = E0 - np.r_[ideal, noisy, energies, controls]
        yield {
            "m": m,
            "sqdrift_abs_error": sq,
            "exact_sampling_abs_error": base,
            "noisy_span_abs_error": span,
            "exact_span_abs_error": abs(ideal - E0),
            "span_max_excess": np.max(excess),
            "span_violations": int(sum(excess > TOL)),
            "floor_max_excess": np.max(floor),
            "floor_violations": int(sum(floor > TOL)),
        }


def verdict(count):
    return "falsified" if count else "no violation observed"


def summarize(channels, energies):
    checks = {}
    for key in channels[0]["bounds"]:
        delta = np.array([r["distance"] - r["bounds"][key] for r in channels])
        count = int(sum(delta > TOL))
        checks[key] = {
            "verdict": verdict(count),
            "violations": count,
            "nonvacuous": sum(int(r["bounds"][key] < 1) for r in channels),
            "max_excess": delta.max(),
            "worst_channel_index": int(delta.argmax()),
        }
    for key in ("floor", "span"):
        count = sum(r[key + "_violations"] for r in energies)
        checks[key] = {
            "verdict": verdict(count),
            "violations": count,
            "max_excess": max(r[key + "_max_excess"] for r in energies),
        }
    checks["energy_by_model"] = {}
    for model in MODELS:
        rows = [r for r in energies if r["model"] == model]
        checks["energy_by_model"][model] = {
            key: {
                "mean": np.mean([r[key]["mean"] for r in rows]),
                "max": max(r[key]["max"] for r in rows),
            }
            for key in (
                "sqdrift_abs_error",
                "exact_sampling_abs_error",
                "noisy_span_abs_error",
            )
        }
    return checks


def check_budget(start):
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    if sys.platform != "darwin":
        peak *= 1024
    if time.monotonic() - start > 120 or peak > 2**30:
        raise RuntimeError("inconclusive: budget exhausted")


def run():
    start = time.monotonic()
    channels, energies = [], []
    for model in MODELS:
        for n in SIZES:
            system = chain(model, n)
            check_oracle(*system)
            H, psi, weights, _, _, paulis = system
            eig, basis = np.linalg.eigh(H)
            width = eig[-1] - eig[0]
            coeff = basis.T @ psi

            def exact(t, basis=basis, coeff=coeff, eig=eig):
                return basis @ (coeff * np.exp(-1j * t * eig))

            states = np.array([exact(k * np.pi / width) for k in range(max(DIMS))])
            # For Pauli words, ||[P,Q]||op / 2 is 1 iff they anticommute.
            pair_coeff = sum(
                w * v
                for w, P in zip(weights, paulis)
                for v, Q in zip(weights, paulis)
                if not np.array_equal(P @ Q, Q @ P)
            )
            frozen = trace_norm(variance(H, paulis, weights, psi))
            for N in DEPTHS:
                rng = np.random.Generator(
                    np.random.PCG64([SEED, MODELS.index(model), n, N])
                )
                case = {"model": model, "n": n, "N": N}
                probabilities = [psi**2]
                for k in range(1, max(DIMS)):
                    check_budget(start)
                    probs, row = channel_case(
                        system, exact, k * np.pi / width, N, pair_coeff, frozen
                    )
                    probabilities.append(probs)
                    channels.append({**case, "k": k, **row})
                for row in energy_grid(
                    system, states, probabilities, eig[0], width, N, rng
                ):
                    energies.append({**case, "E0": eig[0], "width": width, **row})
    check_budget(start)
    return {
        "base_revision": "9614ed32b1d43f29f2d58d558411988d26ef54fc",
        "command": "uv run python experiments/falsify_sqdrift_krylov.py",
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "protocol": str(PROTOCOL.relative_to(ROOT)),
        "protocol_sha256": hashlib.sha256(PROTOCOL.read_bytes()).hexdigest(),
        "numpy": np.__version__,
        "python": sys.version.split()[0],
        "parameters": {
            "models": MODELS,
            "qubits": SIZES,
            "m": DIMS,
            "N": DEPTHS,
            "times": "k*pi/width for 0 <= k < m",
            "rng": "PCG64",
            "seed": SEED,
            "trials": TRIALS,
            "shots_per_time": SHOTS,
            "rtol_svd": RCOND,
            "tol": TOL,
        },
        "evidence": "empirical, random compilation only",
        "summary": summarize(channels, energies),
        "channels": channels,
        "energies": energies,
    }


if __name__ == "__main__":
    result = run()
    OUTPUT.parent.mkdir(exist_ok=True, parents=True)
    OUTPUT.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps(result["summary"], indent=2))

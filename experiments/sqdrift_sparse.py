"""Sparse worker for sqdrift-cloud.sh, following the mathgraph-8dip protocol.

Each trial measures 16 independently compiled circuits per time. One per trial
also enters the vector span. Infidelity is a lower bound on half trace distance.
Use a one-sided Hoeffding limit with 1% family-wise error across 150 tests.
"""

import hashlib
import json
from pathlib import Path

import falsify_sqdrift_krylov as small
import numpy as np
import scipy
from scipy.sparse import csr_matrix
from scipy.sparse.linalg import eigsh, expm_multiply

TRIALS = 8
COUNT = TRIALS * small.SHOTS
MARGIN = np.sqrt(np.log(150 / 0.01) / (2 * COUNT))


def chain(model, n):
    """Signed Pauli permutations and sparse sum, in the small sweep's order."""
    i = np.arange(1 << n)
    terms = []
    for k in range(n - 1):
        mask = 3 << (n - 2 - k)
        zz = 1 - 2 * (((i ^ (i >> 1)) >> (n - 2 - k)) & 1)
        if model == "Heisenberg":
            terms.extend(
                [(1, i ^ mask, np.ones_like(i)), (1, i ^ mask, -zz), (1, i, zz)]
            )
        else:
            terms.append((1, i, -zz))
    if model == "TFIM":
        terms.extend((0.8, i ^ (1 << k), -np.ones_like(i)) for k in reversed(range(n)))
    w, perm, signs = map(np.array, zip(*terms))
    H = csr_matrix(
        (
            (w[:, None] * signs).astype(float).ravel(),
            (np.tile(i, len(w)), perm.ravel()),
        ),
        shape=(len(i), len(i)),
    )
    H.eliminate_zeros()
    ref = int(("01" * n)[:n], 2) if model == "Heisenberg" else 0
    # Ordered anticommuting pairs weighted by h_i h_j.
    pair = 12 * (n - 2) if model == "Heisenberg" else 4 * 0.8 * (n - 1)
    return H, (i == ref).astype(float), w, perm, signs, pair


def variance_norm(system, x):
    """V = b x† + x b† − 2 E[(Δ x)(Δ x)†], b = (λ² − H²)x."""
    H, _, w, perm, signs, _ = system
    lam = w.sum()
    y = H @ x
    z = (lam * signs * x[perm] - y) * np.sqrt(2 * w[:, None] / lam)
    cols = np.column_stack((x, lam**2 * x - H @ y, z.T))
    r = np.linalg.qr(cols[np.any(cols != 0, axis=1)], mode="r")
    a = np.outer(r[:, 0], r[:, 1].conj())
    return small.trace_norm(a + a.conj().T - r[:, 2:] @ r[:, 2:].conj().T)


def ritz(H, states):
    u, s, _ = np.linalg.svd(np.column_stack(states), full_matrices=False)
    q = u[:, s > small.RCOND * s[0]]
    return np.linalg.eigvalsh(q.conj().T @ (H @ q))[0], q


def sweep(model, n, depths=small.DEPTHS):
    system = chain(model, n)
    H, psi, w, _, _, pair = system
    lam = w.sum()
    v0 = np.random.default_rng(small.SEED).normal(size=len(psi))
    E0, top = eigsh(H, k=2, which="BE", v0=v0, tol=1e-12, return_eigenvectors=False)
    width = top - E0
    dt = np.pi / width
    exact = expm_multiply(-1j * H, psi, start=0, stop=5 * dt, num=6)
    frozen = variance_norm(system, psi)
    for N in depths:
        rng = np.random.default_rng([small.SEED, small.MODELS.index(model), n, N])
        shots = [np.full((TRIALS, 1), psi.argmax())]
        spans = [np.tile(psi, (TRIALS, 1))]
        channels, energies = [], []
        for k in range(1, 6):
            t = k * dt
            draws = rng.choice(len(w), (COUNT, N), p=w / lam)
            x = small.noisy_states(system, t, draws)
            spans.append(x[:: small.SHOTS].copy())
            cdf = np.cumsum(abs(x) ** 2, axis=1)
            cdf[:, -1] = 1
            labels = (cdf < rng.random((COUNT, 1))).sum(axis=1)
            shots.append(labels.reshape(TRIALS, -1))
            loss = 1 - np.mean(abs(x @ exact[k].conj()) ** 2)
            lower = max(0.0, loss - MARGIN)
            bounds = {
                "pairwise": pair * t * t / N,
                "frozen_variance": frozen * t * t / (4 * N),
                "lean_reference": 2 * (lam * t) ** 2 * np.exp(2 * lam * t / N) / N,
            }
            # The unseen terms are nonnegative. Stop once a violation is impossible.
            partial = 4 * (lam * t) ** 3 / (3 * N**2)
            r = 0
            while r < N and partial < lower:
                v = (
                    frozen
                    if not r
                    else variance_norm(system, expm_multiply(-1j * r * t / N * H, psi))
                )
                partial += (t / N) ** 2 * v / 4
                r += 1
            if r == N:
                bounds["trajectory_variance"] = partial
            channels.append(
                {
                    "k": k,
                    "infidelity": loss,
                    "distance_lower": lower,
                    "bounds": bounds,
                    "trajectory_partial": partial,
                    "terms_used": r,
                    "violations": [
                        key for key, b in bounds.items() if lower > b + small.TOL
                    ],
                }
            )
            if k + 1 not in small.DIMS:
                continue
            sampled = []
            for row in np.hstack(shots):
                idx = np.unique(row)
                sampled.append(np.linalg.eigvalsh(H[idx][:, idx].toarray())[0])
            ideal, q = ritz(H, exact[: k + 1])
            noisy, excess = [], []
            for cols in zip(*spans):
                e, p = ritz(H, cols)
                gap = (
                    1.0
                    if p.shape != q.shape
                    else np.linalg.norm(q - p @ (p.conj().T @ q), ord=2)
                )
                noisy.append(e)
                excess.append(abs(e - E0) - abs(ideal - E0) - width * gap)
            energies.append(
                {
                    "m": k + 1,
                    "sqdrift_abs_error": small.stats(abs(np.array(sampled) - E0)),
                    "noisy_span_abs_error": small.stats(abs(np.array(noisy) - E0)),
                    "exact_span_abs_error": abs(ideal - E0),
                    "span_violations": int(np.sum(np.array(excess) > small.TOL)),
                    "floor_violations": int(
                        np.sum(np.r_[sampled, noisy, ideal] < E0 - small.TOL)
                    ),
                }
            )
        yield {
            "model": model,
            "n": n,
            "N": N,
            "E0": E0,
            "width": width,
            "channels": channels,
            "energies": energies,
        }


if __name__ == "__main__":
    cases = []
    for model in small.MODELS:
        for n in range(10, 15):
            for case in sweep(model, n):
                print(model, n, case["N"], flush=True)
                cases.append(case)
    report = {
        "command": "experiments/sqdrift-cloud.sh --run",
        "bead": "mathgraph-8dip",
        "base": "9614ed32b1d43f29f2d58d558411988d26ef54fc",
        "sha256": {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in map(Path, (__file__, small.__file__))
        },
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "seed": small.SEED,
        "trials": TRIALS,
        "shots": small.SHOTS,
        "hoeffding_margin": MARGIN,
        "evidence": "Empirical lower bounds only. No violation is inconclusive.",
        "cases": cases,
    }
    Path("sweep.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")

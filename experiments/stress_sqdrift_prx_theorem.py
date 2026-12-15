"""Adversarial & higher-scale stress test for the PRX trajectory commutator-variance
and hybrid SqDRIFT-Krylov formalization (mathgraph-orqn.1).

Run from repository root:
    uv run python experiments/stress_sqdrift_prx_theorem.py
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import resource
import sys
import time
from functools import reduce
from pathlib import Path

if __name__ == "__main__":
    for var in ("OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[var] = "1"

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = ROOT / "sandbox-handoffs/sqdrift-prx-stress-prereg.md"
OUTPUT = ROOT / "results/sqdrift_prx_stress.json"
SEED = 43703
TOL = 1e-9
RCOND = 1e-10
WALL_LIMIT_S = 120.0
RSS_LIMIT_B = int(1.5 * (2**30))


def check_budget(start: float) -> dict[str, float]:
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    if sys.platform != "darwin":
        peak *= 1024
    elapsed = time.monotonic() - start
    if elapsed > WALL_LIMIT_S or peak > RSS_LIMIT_B:
        raise RuntimeError(
            f"inconclusive: budget exhausted (wall={elapsed:.2f}s, rss={peak}B)"
        )
    return {"wall_seconds": round(elapsed, 4), "peak_rss_bytes": int(peak)}


def trace_norm_hermitian(X: np.ndarray) -> float:
    return float(np.abs(np.linalg.eigvalsh(0.5 * (X + X.conj().T))).sum())


def liouvillian(A: np.ndarray, X: np.ndarray) -> np.ndarray:
    return -1j * (A @ X - X @ A)


def majorana_clique(n: int) -> np.ndarray:
    """Build L = 2n + 1 mutually anticommuting Hermitian Jordan-Wigner involutions."""
    i2 = np.eye(2, dtype=complex)
    x = np.array([[0, 1], [1, 0]], dtype=complex)
    y = np.array([[0, -1j], [1j, 0]], dtype=complex)
    z = np.array([[1, 0], [0, -1]], dtype=complex)
    ops = []
    for k in range(n):
        ops.append(reduce(np.kron, [z] * k + [x] + [i2] * (n - 1 - k)))
        ops.append(reduce(np.kron, [z] * k + [y] + [i2] * (n - 1 - k)))
    ops.append(reduce(np.kron, [z] * n))
    return np.asarray(ops, dtype=complex)


def hubbard_jw_terms(n_sites: int, u_val: float, t_hop: float = 1.0):
    """Spinful 1D open Hubbard chain under Jordan-Wigner (matching chem's layout:
    0..n_sites-1 alpha, n_sites..2*n_sites-1 beta). Drops global identity offset.
    """
    n_qubits = 2 * n_sites
    i2 = np.eye(2, dtype=complex)
    x = np.array([[0, 1], [1, 0]], dtype=complex)
    y = np.array([[0, -1j], [1j, 0]], dtype=complex)
    z = np.array([[1, 0], [0, -1]], dtype=complex)

    def embed(mapping: dict[int, np.ndarray]) -> np.ndarray:
        return reduce(np.kron, [mapping.get(q, i2) for q in range(n_qubits)])

    weights = []
    paulis = []
    # Nearest-neighbor hopping within each spin block: -(t/2)(X_q X_{q+1} + Y_q Y_{q+1})
    for spin_offset in (0, n_sites):
        for site in range(n_sites - 1):
            q = spin_offset + site
            for p_mat in (x, y):
                weights.append(0.5 * abs(t_hop))
                sgn = -1.0 if t_hop >= 0 else 1.0
                paulis.append(sgn * embed({q: p_mat, q + 1: p_mat}))
    # On-site U n_{i,a} n_{i,b} = (U/4)(I - Z_{i,a} - Z_{i,b} + Z_{i,a} Z_{i,b})
    if u_val != 0.0:
        w_u = 0.25 * abs(u_val)
        s_u = 1.0 if u_val >= 0 else -1.0
        for site in range(n_sites):
            qa, qb = site, n_sites + site
            weights.append(w_u)
            paulis.append(-s_u * embed({qa: z}))
            weights.append(w_u)
            paulis.append(-s_u * embed({qb: z}))
            weights.append(w_u)
            paulis.append(s_u * embed({qa: z, qb: z}))

    w_arr = np.asarray(weights, dtype=float)
    p_arr = np.asarray(paulis, dtype=complex)
    H = np.einsum("i,ijk->jk", w_arr, p_arr)
    offset = 0.25 * n_sites * u_val
    return H, w_arr, p_arr, offset


def pure_variance_norm_fast(
    Hx: np.ndarray,
    H2x: np.ndarray,
    x: np.ndarray,
    weights: np.ndarray,
    perm: np.ndarray,
    signs: np.ndarray,
) -> float:
    """Exact Schatten-1 norm ||V(|x><x|)||_1 via (L + 2)-column QR reduction."""
    lam = float(weights.sum())
    px = signs * x[perm]
    z = (lam * px - Hx) * np.sqrt(2.0 * weights[:, None] / lam)
    b = (lam**2) * x - H2x
    cols = np.column_stack((x, b, z.T))
    active = cols[np.any(cols != 0, axis=1)]
    if active.size == 0:
        return 0.0
    r = np.linalg.qr(active, mode="r")
    a = np.outer(r[:, 0], r[:, 1].conj())
    small_mat = a + a.conj().T - r[:, 2:] @ r[:, 2:].conj().T
    return trace_norm_hermitian(small_mat)


def pure_l3_norms_fast(
    x0: np.ndarray,
    x1: np.ndarray,
    x2: np.ndarray,
    x3: np.ndarray,
    weights: np.ndarray,
    perm: np.ndarray,
    signs: np.ndarray,
) -> tuple[float, float]:
    """Exact ||L_H^3(|x><x|)||_1 via 4x4 QR and E_j ||L_{lam P_j}^3(|x><x|)||_1."""
    lam = float(weights.sum())
    cols = np.column_stack((x0, x1, x2, x3))
    r = np.linalg.qr(cols, mode="r")
    r0, r1, r2, r3 = r[:, 0], r[:, 1], r[:, 2], r[:, 3]
    # L_H^3(|x><x|) = i(|x3><x0| - 3|x2><x1| + 3|x1><x2| - |x0><x3|)
    m4 = 1j * (
        np.outer(r3, r0.conj())
        - 3.0 * np.outer(r2, r1.conj())
        + 3.0 * np.outer(r1, r2.conj())
        - np.outer(r0, r3.conj())
    )
    l3_h = trace_norm_hermitian(m4)
    # For Hermitian involution P_j^2 = I: L_{lam P_j}^3 = -4 lam^3 L_{P_j},
    # and ||[P_j, |x><x|]||_1 = 2 sqrt(1 - <x|P_j|x>^2).
    px = signs * x0[perm]
    overlaps = np.real(np.sum(x0.conj() * px, axis=1))
    l3_a = float(
        np.sum(
            (weights / lam)
            * 8.0
            * (lam**3)
            * np.sqrt(np.maximum(0.0, 1.0 - overlaps**2))
        )
    )
    return l3_h, l3_a


def check_oracles() -> dict[str, float]:
    """Verify 3rd-order Bochner Taylor remainder, Hubbard dimer energy, and QR fast norms."""
    # 1. Exact 3rd-order Taylor integral identity on Majorana clique n=3
    paulis = majorana_clique(3)
    rng = np.random.Generator(np.random.PCG64(SEED))
    A = sum((k + 1) * 0.31 * paulis[k] for k in range(len(paulis)))
    psi = rng.normal(size=8) + 1j * rng.normal(size=8)
    psi /= np.linalg.norm(psi)
    rho = np.outer(psi, psi.conj())
    tau = 0.19
    eig, vecs = np.linalg.eigh(A)
    u_tau = vecs @ np.diag(np.exp(-1j * tau * eig)) @ vecs.conj().T
    lhs = (
        u_tau @ rho @ u_tau.conj().T
        - rho
        - tau * liouvillian(A, rho)
        - 0.5 * (tau**2) * liouvillian(A, liouvillian(A, rho))
    )
    l3_rho = liouvillian(A, liouvillian(A, liouvillian(A, rho)))
    # Simpson / Gauss-Legendre 64-point quadrature on [0, tau]
    nodes, gl_w = np.polynomial.legendre.leggauss(64)
    s_grid = 0.5 * tau * (nodes + 1.0)
    w_grid = 0.5 * tau * gl_w
    rhs = np.zeros_like(rho)
    for s_val, w_val in zip(s_grid, w_grid):
        u_s = vecs @ np.diag(np.exp(-1j * s_val * eig)) @ vecs.conj().T
        rhs += w_val * (0.5 * (tau - s_val) ** 2) * (u_s @ l3_rho @ u_s.conj().T)
    taylor_err = float(np.max(np.abs(lhs - rhs)))
    if taylor_err > 1e-12:
        raise AssertionError(f"3rd-order Taylor oracle mismatch: {taylor_err}")

    # 2. Hubbard dimer exact singlet ground-state energy in (1, 1) sector
    H_dim, _, _, offset = hubbard_jw_terms(2, u_val=8.0, t_hop=1.0)
    idx_11 = [
        b
        for b in range(16)
        if (b & 0b11).bit_count() == 1 and ((b >> 2) & 0b11).bit_count() == 1
    ]
    e0_num = float(np.linalg.eigvalsh(H_dim[np.ix_(idx_11, idx_11)])[0]) + offset
    e0_exact = 0.5 * (8.0 - math.sqrt(64.0 + 16.0))
    hubbard_err = abs(e0_num - e0_exact)
    if hubbard_err > 1e-12:
        raise AssertionError(f"Hubbard dimer oracle mismatch: {hubbard_err}")

    # 3. Fast QR trace norms vs dense nuclear norms on skewed 4-qubit chain
    H_sp, _, w_sp, perm_sp, signs_sp = skewed_spin_chain("TFIM_skew", 4)
    x = rng.normal(size=16) + 1j * rng.normal(size=16)
    x /= np.linalg.norm(x)
    rho_x = np.outer(x, x.conj())
    p_dense = signs_sp[:, :, None] * np.eye(16)[perm_sp]
    H_dense = H_sp(np.eye(16)).T  # column-wise action -> H^T = H (real symmetric)
    lam = float(w_sp.sum())
    var_dense = sum(
        (w / lam)
        * liouvillian(lam * P - H_dense, liouvillian(lam * P - H_dense, rho_x))
        for w, P in zip(w_sp, p_dense)
    )
    # Note L_Delta^2 = -[Delta, [Delta, rho]], same singular values
    x1 = H_sp(x)
    x2 = H_sp(x1)
    x3 = H_sp(x2)
    v_fast = pure_variance_norm_fast(x1, x2, x, w_sp, perm_sp, signs_sp)
    v_err = abs(v_fast - float(np.linalg.norm(var_dense, ord="nuc")))
    l3_h_fast, l3_a_fast = pure_l3_norms_fast(x, x1, x2, x3, w_sp, perm_sp, signs_sp)
    l3_h_dense = float(
        np.linalg.norm(
            liouvillian(H_dense, liouvillian(H_dense, liouvillian(H_dense, rho_x))),
            ord="nuc",
        )
    )
    l3_a_dense = float(
        sum(
            (w / lam)
            * np.linalg.norm(
                liouvillian(lam * P, liouvillian(lam * P, liouvillian(lam * P, rho_x))),
                ord="nuc",
            )
            for w, P in zip(w_sp, p_dense)
        )
    )
    qr_err = max(v_err, abs(l3_h_fast - l3_h_dense), abs(l3_a_fast - l3_a_dense))
    if qr_err > 1e-10:
        raise AssertionError(f"Fast QR trace-norm oracle mismatch: {qr_err}")

    return {
        "taylor_quadrature_max_err": taylor_err,
        "hubbard_dimer_abs_err": hubbard_err,
        "fast_qr_trace_norm_max_err": qr_err,
    }


def certified_lanczos_tail_M(Hm: np.ndarray, t: float, n_grid: int = 1025) -> float:
    """Rigorous upper bound on max_{s in [0, t]} |<e_m, exp(-i s Hm) e_1>| using
    local derivative |d/ds <e_m, u(s)>| = |<Hm e_m, u(s)>| on a grid, tightened by
    the analytic tridiagonal degree-(m-1) power-series tail when Hm is tridiagonal.
    """
    m = Hm.shape[0]
    if m <= 1 or t == 0.0:
        return 1.0
    eig_m, vecs_m = np.linalg.eigh(Hm)
    e1 = np.zeros(m, dtype=complex)
    e1[0] = 1.0
    c_m = vecs_m.conj().T @ e1
    s_grid = np.linspace(0.0, t, n_grid)
    ds = t / (n_grid - 1)
    u_grid = vecs_m @ (c_m[:, None] * np.exp(-1j * eig_m[:, None] * s_grid[None, :]))
    em_vals = np.abs(u_grid[-1])
    df_vals = np.abs(Hm[-1, :] @ u_grid)
    d2_bound = float(np.linalg.norm(Hm @ Hm[:, -1]))
    seg_f = np.maximum(em_vals[:-1], em_vals[1:])
    seg_df = np.maximum(df_vals[:-1], df_vals[1:])
    certified = float(np.max(seg_f + 0.5 * ds * seg_df + 0.125 * (ds**2) * d2_bound))
    if np.max(np.abs(np.triu(Hm, 2))) < 1e-11:
        hm_norm = float(np.max(np.abs(eig_m)))
        x = t * hm_norm
        log_tail = (m - 1) * math.log(max(x, 1e-300)) - math.lgamma(m) + x
        if log_tail < 0.0:
            certified = min(certified, math.exp(log_tail))
    return min(1.0, certified)


def dense_channel_metrics(
    H: np.ndarray,
    paulis: np.ndarray,
    weights: np.ndarray,
    psi0: np.ndarray,
    t: float,
    N: int,
) -> tuple[np.ndarray, dict]:
    lam = float(weights.sum())
    probs = weights / lam
    H_norm = float(np.linalg.norm(H, ord=2))
    eig, vecs = np.linalg.eigh(H)
    c0 = vecs.conj().T @ psi0
    tau = t / N
    theta = lam * tau
    eye = np.eye(len(H), dtype=complex)
    u_terms = np.cos(theta) * eye - 1j * np.sin(theta) * paulis

    rho = np.outer(psi0, psi0.conj())
    v_sum = 0.0
    l3_sum = 0.0
    for r in range(N):
        xr = vecs @ (c0 * np.exp(-1j * (r * tau) * eig))
        rhor = np.outer(xr, xr.conj())
        # V(rhor) = sum_j p_j [A_j, [A_j, rhor]] - [H, [H, rhor]]; for P_j^2 = I:
        pxr = paulis @ xr
        mixed_r = (pxr.T * probs) @ pxr.conj()
        var_r = 2.0 * (lam**2) * (rhor - mixed_r) + liouvillian(
            H, liouvillian(H, rhor)
        )
        v_sum += trace_norm_hermitian(var_r)

        hx1 = H @ xr
        hx2 = H @ hx1
        hx3 = H @ hx2
        cols4 = np.column_stack((xr, hx1, hx2, hx3))
        rmat = np.linalg.qr(cols4, mode="r")
        r0, r1, r2, r3 = rmat[:, 0], rmat[:, 1], rmat[:, 2], rmat[:, 3]
        m4 = 1j * (
            np.outer(r3, r0.conj())
            - 3.0 * np.outer(r2, r1.conj())
            + 3.0 * np.outer(r1, r2.conj())
            - np.outer(r0, r3.conj())
        )
        l3_h = trace_norm_hermitian(m4)
        overlaps = np.real(pxr @ xr.conj())
        l3_a = float(
            np.sum(probs * 8.0 * (lam**3) * np.sqrt(np.maximum(0.0, 1.0 - overlaps**2)))
        )
        l3_sum += l3_h + l3_a

        rho = sum(pj * (Uj @ rho @ Uj.conj().T) for pj, Uj in zip(probs, u_terms))

    if (
        not np.isfinite(rho).all()
        or abs(np.trace(rho) - 1.0) > TOL
        or np.max(np.abs(rho - rho.conj().T)) > TOL
        or np.linalg.eigvalsh(0.5 * (rho + rho.conj().T))[0] < -TOL
    ):
        raise ArithmeticError("invalid averaged density")

    xt = vecs @ (c0 * np.exp(-1j * t * eig))
    rho_ex = np.outer(xt, xt.conj())
    dist = 0.5 * trace_norm_hermitian(rho - rho_ex)
    tv = 0.5 * float(np.sum(np.abs(rho.diagonal().real - rho_ex.diagonal().real)))

    quad = 0.25 * (tau**2) * v_sum
    b_state3 = quad + (tau**3 / 12.0) * l3_sum
    b_hnorm = quad + (2.0 / 3.0) * (H_norm**3 + lam**3) * (t**3) / (N**2)
    b_orig = quad + (4.0 / 3.0) * ((lam * t) ** 3) / (N**2)
    b_lean = 2.0 * ((lam * t) ** 2) * math.exp(2.0 * lam * t / N) / N

    return rho, {
        "t": t,
        "N": N,
        "lam": lam,
        "H_norm": H_norm,
        "distance": dist,
        "tv_distance": tv,
        "bounds": {
            "traj_state3": b_state3,
            "traj_Hnorm": b_hnorm,
            "traj_orig": b_orig,
            "lean_reference": b_lean,
        },
        "excess": {
            "traj_state3": dist - b_state3,
            "traj_Hnorm": dist - b_hnorm,
            "traj_orig": dist - b_orig,
            "tv_vs_distance": tv - dist,
            "state3_vs_Hnorm": b_state3 - b_hnorm,
            "Hnorm_vs_orig": b_hnorm - b_orig,
        },
    }


def lanczos_compression(H: np.ndarray, psi0: np.ndarray, m: int):
    """Exact m-step Lanczos with full reorthogonalization: H V_m - V_m H_m = r_m e_m^T."""
    d = len(H)
    v_cols = np.zeros((d, m), dtype=complex)
    v_cols[:, 0] = psi0 / np.linalg.norm(psi0)
    k_eff = 1
    r_vec = np.zeros(d, dtype=complex)
    for j in range(m):
        w = H @ v_cols[:, j]
        # Double Gram-Schmidt for machine-orthogonal V_m
        for _ in range(2):
            coeffs = v_cols[:, : j + 1].conj().T @ w
            w = w - v_cols[:, : j + 1] @ coeffs
        beta = float(np.linalg.norm(w))
        if j + 1 < m:
            if beta < 1e-13:
                k_eff = j + 1
                r_vec = np.zeros(d, dtype=complex)
                break
            v_cols[:, j + 1] = w / beta
            k_eff = j + 2
        else:
            r_vec = w
    Vm = v_cols[:, :k_eff]
    Hm = 0.5 * (Vm.conj().T @ H @ Vm + (Vm.conj().T @ H @ Vm).conj().T)
    # Exact residual identity check: (H Vm - Vm Hm) y = <e_{k_eff-1}, y> r_vec
    em = np.zeros(k_eff, dtype=complex)
    em[-1] = 1.0
    res_mat = H @ Vm - Vm @ Hm - np.outer(r_vec, em.conj())
    if np.linalg.norm(res_mat, ord=2) > 1e-10 * max(1.0, np.linalg.norm(H, ord=2)):
        raise AssertionError("Lanczos Arnoldi residual identity check failed")
    return Vm, Hm, float(np.linalg.norm(r_vec))


def run_arm_a(start: float) -> dict:
    """Arm A: Anticommuting Majorana cliques & skewed weight profiles."""
    rows = []
    skew_checks = []
    for n in (4, 6):
        paulis = majorana_clique(n)
        L = len(paulis)
        profiles = {
            "uniform": np.ones(L, dtype=float),
            "skew_50x": np.array([50.0] + [0.2] * (L - 1), dtype=float),
            "zipf_1p5": np.array([(j + 1) ** (-1.5) for j in range(L)], dtype=float),
        }
        for p_idx, (pname, weights) in enumerate(profiles.items()):
            rng = np.random.Generator(np.random.PCG64([SEED, 1, n, p_idx]))
            psi0 = rng.normal(size=2**n) + 1j * rng.normal(size=2**n)
            psi0 /= np.linalg.norm(psi0)
            H = np.einsum("i,ijk->jk", weights, paulis)
            lam = float(weights.sum())
            j0 = int(np.argmax(weights))
            h_dom = float(weights[j0])
            lam_rest = lam - h_dom
            rho0 = np.outer(psi0, psi0.conj())
            mixed0 = sum(
                (w / lam) * (P @ rho0 @ P.conj().T) for w, P in zip(weights, paulis)
            )
            var0 = 2.0 * (lam**2) * (rho0 - mixed0) + liouvillian(
                H, liouvillian(H, rho0)
            )
            v0_norm = trace_norm_hermitian(var0)
            skew_tight = 16.0 * lam_rest * (lam + h_dom * lam_rest / lam)
            skew_coarse = 32.0 * lam * lam_rest
            skew_checks.append(
                {
                    "n": n,
                    "profile": pname,
                    "lam": lam,
                    "lam_rest": lam_rest,
                    "v0_norm": v0_norm,
                    "skew_tight_bound": skew_tight,
                    "skew_coarse_bound": skew_coarse,
                    "excess_tight": v0_norm - skew_tight,
                }
            )
            for N in (16, 64, 256):
                check_budget(start)
                _, metrics = dense_channel_metrics(H, paulis, weights, psi0, 0.5, N)
                rows.append({"n": n, "profile": pname, **metrics})

    skew_256 = [
        r for r in rows if r["profile"] == "skew_50x" and r["N"] == 256
    ]
    min_skew_gain = min(
        r["bounds"]["lean_reference"] / r["bounds"]["traj_state3"] for r in skew_256
    )
    max_exc = max(
        max(
            r["excess"]["traj_state3"],
            r["excess"]["traj_Hnorm"],
            r["excess"]["traj_orig"],
            r["excess"]["tv_vs_distance"],
            r["excess"]["state3_vs_Hnorm"],
            r["excess"]["Hnorm_vs_orig"],
        )
        for r in rows
    )
    max_skew_exc = max(c["excess_tight"] for c in skew_checks)
    violations = sum(
        int(
            max(
                r["excess"]["traj_state3"],
                r["excess"]["traj_Hnorm"],
                r["excess"]["traj_orig"],
                r["excess"]["tv_vs_distance"],
            )
            > TOL
        )
        for r in rows
    ) + sum(int(c["excess_tight"] > TOL) for c in skew_checks)

    return {
        "rows": rows,
        "skew_variance_checks": skew_checks,
        "violations": violations,
        "max_excess": max(max_exc, max_skew_exc),
        "skew_50x_N256_min_gain_over_static": min_skew_gain,
        "min_slack_state3": min(
            r["bounds"]["traj_state3"] / r["distance"] for r in rows
        ),
    }


def ritz_subspace(H: np.ndarray, cols: np.ndarray) -> tuple[float, np.ndarray]:
    u, s, _ = np.linalg.svd(cols, full_matrices=False)
    q = u[:, s > s[0] * RCOND]
    e0 = float(np.linalg.eigvalsh(0.5 * (q.conj().T @ H @ q + (q.conj().T @ H @ q).conj().T))[0])
    return e0, q @ q.conj().T


def run_arm_b(start: float) -> dict:
    """Arm B: Near-degenerate Hubbard gaps, Lanczos a posteriori certificate, and m*(N) prefix envelope."""
    configs = [
        ("hubbard_dimer_U8", 2, 8.0, 1.0),
        ("hubbard_dimer_U16", 2, 16.0, 1.0),
        ("hubbard_chain4_U8", 4, 8.0, 1.0),
    ]
    channel_rows = []
    hybrid_rows = []
    prefix_rows = []

    for c_idx, (cname, n_sites, u_val, t_hop) in enumerate(configs):
        H, weights, paulis, _ = hubbard_jw_terms(n_sites, u_val, t_hop)
        n_qubits = 2 * n_sites
        lam = float(weights.sum())
        probs = weights / lam
        H_norm = float(np.linalg.norm(H, ord=2))
        eig, vecs = np.linalg.eigh(H)
        E0, Emax = float(eig[0]), float(eig[-1])
        width = Emax - E0
        dt = math.pi / width

        # Reference in half-filled (n_sites//2, n_sites//2) sector
        if n_sites == 2:
            # Superposition of Neel |01,10> and ionic |10,10> inside (1,1) sector
            idx_a = 0b01 | (0b10 << 2)
            idx_b = 0b10 | (0b01 << 2)
            idx_ion = 0b01 | (0b01 << 2)
            psi0 = np.zeros(16, dtype=complex)
            psi0[idx_a] = math.sqrt(0.75)
            psi0[idx_b] = math.sqrt(0.15)
            psi0[idx_ion] = math.sqrt(0.10)
        else:
            # 4-site open Hubbard chain (8 qubits): Neel + local hop inside (2,2) sector
            idx_neel = 0b0101 | (0b1010 << 4)
            idx_hop = 0b0110 | (0b1010 << 4)
            psi0 = np.zeros(2**n_qubits, dtype=complex)
            psi0[idx_neel] = math.sqrt(0.85)
            psi0[idx_hop] = math.sqrt(0.15)

        c0 = vecs.conj().T @ psi0
        def exact_fn(
            s: float,
            vecs: np.ndarray = vecs,
            c0: np.ndarray = c0,
            eig: np.ndarray = eig,
        ) -> np.ndarray:
            return vecs @ (c0 * np.exp(-1j * s * eig))

        # Channel & Hybrid Lanczos a posteriori certificate at t = dt (k=1) and 2*dt (k=2)
        for N in (32, 128):
            for k in (1, 2):
                check_budget(start)
                t = k * dt
                tau = t / N
                rho_q, ch_m = dense_channel_metrics(H, paulis, weights, psi0, t, N)
                channel_rows.append({"system": cname, "k": k, **ch_m})

                for m_lan in (2, 4, 6):
                    Vm, Hm, beta_m = lanczos_compression(H, psi0, m_lan)
                    eig_m, vecs_m = np.linalg.eigh(Hm)
                    e1 = np.zeros(Hm.shape[0], dtype=complex)
                    e1[0] = 1.0
                    c_m = vecs_m.conj().T @ e1
                    M_m = certified_lanczos_tail_M(Hm, t, n_grid=513)

                    psi_m_t = Vm @ (vecs_m @ (c_m * np.exp(-1j * t * eig_m)))
                    rho_m_t = np.outer(psi_m_t, psi_m_t.conj())
                    dist_hybrid = 0.5 * trace_norm_hermitian(rho_q - rho_m_t)
                    bnd_hybrid = ch_m["bounds"]["traj_state3"] + t * beta_m * M_m

                    # A posteriori variance sum evaluated ONLY on reducedPropagator states!
                    v_m_sum = 0.0
                    for r in range(N):
                        psi_mr = Vm @ (vecs_m @ (c_m * np.exp(-1j * (r * tau) * eig_m)))
                        rho_mr = np.outer(psi_mr, psi_mr.conj())
                        px_mr = paulis @ psi_mr
                        mixed_mr = (px_mr.T * probs) @ px_mr.conj()
                        var_mr = 2.0 * (lam**2) * (rho_mr - mixed_mr) + liouvillian(
                            H, liouvillian(H, rho_mr)
                        )
                        v_m_sum += trace_norm_hermitian(var_mr)
                    bnd_apost = (
                        0.25 * (tau**2) * v_m_sum
                        + (H_norm**2 + lam**2) * beta_m * M_m * (t**3) / N
                        + (2.0 / 3.0) * (H_norm**3 + lam**3) * (t**3) / (N**2)
                    )
                    hybrid_rows.append(
                        {
                            "system": cname,
                            "N": N,
                            "k": k,
                            "m_lanczos": m_lan,
                            "beta_m": beta_m,
                            "M_m": M_m,
                            "dist_to_krylov": dist_hybrid,
                            "hybrid_bound": bnd_hybrid,
                            "dist_to_exact": ch_m["distance"],
                            "aposteriori_bound": bnd_apost,
                            "excess_hybrid": dist_hybrid - bnd_hybrid,
                            "excess_aposteriori": ch_m["distance"] - bnd_apost,
                        }
                    )

            # Nested Rayleigh-Ritz noisy-span prefix envelope over k = 0..5 (m_max = 6)
            rng = np.random.Generator(np.random.PCG64([SEED, 2, c_idx, N]))
            m_max = 6
            ideal_cols = np.column_stack([exact_fn(k * dt) for k in range(m_max)])
            ideal_e = []
            ideal_proj = []
            for m0 in range(1, m_max + 1):
                e_id, p_id = ritz_subspace(H, ideal_cols[:, :m0])
                ideal_e.append(e_id)
                ideal_proj.append(p_id)

            n_trials = 16
            eye = np.eye(len(H), dtype=complex)
            trial_max_exc = -1e9
            trial_floor_exc = -1e9
            naive_slacks = []
            prefix_slacks = []
            best_m0_list = []

            for _ in range(n_trials):
                noisy_cols = [psi0]
                for k in range(1, m_max):
                    theta = lam * (k * dt) / N
                    u_step = np.cos(theta) * eye - 1j * np.sin(theta) * paulis
                    draws = rng.choice(len(weights), size=N, p=probs)
                    vec = psi0.copy()
                    for j in draws:
                        vec = u_step[j] @ vec
                    noisy_cols.append(vec)
                noisy_mat = np.column_stack(noisy_cols)
                e_top, _ = ritz_subspace(H, noisy_mat)
                err_top = e_top - E0
                trial_floor_exc = max(trial_floor_exc, E0 - e_top)

                prefix_bounds = []
                for m0 in range(1, m_max + 1):
                    _, p_noisy = ritz_subspace(H, noisy_mat[:, :m0])
                    gap_m0 = float(
                        np.max(np.abs(np.linalg.eigvalsh(p_noisy - ideal_proj[m0 - 1])))
                    )
                    prefix_bounds.append((ideal_e[m0 - 1] - E0) + width * gap_m0)

                best_idx = int(np.argmin(prefix_bounds))
                best_bnd = prefix_bounds[best_idx]
                naive_bnd = prefix_bounds[-1]
                trial_max_exc = max(trial_max_exc, err_top - best_bnd)
                naive_slacks.append(naive_bnd - err_top)
                prefix_slacks.append(best_bnd - err_top)
                best_m0_list.append(best_idx + 1)

            mean_naive = float(np.mean(naive_slacks))
            mean_pref = float(np.mean(prefix_slacks))
            red_factor = (
                1.0
                if max(mean_naive, mean_pref) < 1e-11
                else float(mean_naive / max(1e-15, mean_pref))
            )
            prefix_rows.append(
                {
                    "system": cname,
                    "N": N,
                    "m_max": m_max,
                    "mean_naive_slack": mean_naive,
                    "mean_prefix_slack": mean_pref,
                    "slack_reduction_factor": red_factor,
                    "median_optimal_m_star": float(np.median(best_m0_list)),
                    "max_prefix_excess": trial_max_exc,
                    "max_floor_excess": trial_floor_exc,
                }
            )

    ch_viols = sum(
        int(
            max(
                r["excess"]["traj_state3"],
                r["excess"]["traj_Hnorm"],
                r["excess"]["traj_orig"],
                r["excess"]["tv_vs_distance"],
            )
            > TOL
        )
        for r in channel_rows
    )
    hyb_viols = sum(
        int(max(r["excess_hybrid"], r["excess_aposteriori"]) > TOL)
        for r in hybrid_rows
    )
    pre_viols = sum(
        int(max(r["max_prefix_excess"], r["max_floor_excess"]) > TOL)
        for r in prefix_rows
    )
    return {
        "channel_rows": channel_rows,
        "hybrid_rows": hybrid_rows,
        "prefix_rows": prefix_rows,
        "violations": ch_viols + hyb_viols + pre_viols,
        "max_excess": max(
            max(r["excess"]["traj_state3"] for r in channel_rows),
            max(max(r["excess_hybrid"], r["excess_aposteriori"]) for r in hybrid_rows),
            max(max(r["max_prefix_excess"], r["max_floor_excess"]) for r in prefix_rows),
        ),
    }


def skewed_spin_chain(model: str, n: int):
    """Sparse Pauli-permutation open chain with strong inhomogeneity / dominant bond."""
    idx = np.arange(1 << n)
    terms = []
    for k in range(n - 1):
        mask = 3 << (n - 2 - k)
        zz = 1 - 2 * (((idx ^ (idx >> 1)) >> (n - 2 - k)) & 1)
        if model == "Heisenberg_skew":
            w_bond = 5.0 if k == 0 else 0.5
            terms.extend(
                [
                    (w_bond, idx ^ mask, np.ones_like(idx, dtype=float)),
                    (w_bond, idx ^ mask, -zz.astype(float)),
                    (w_bond, idx, zz.astype(float)),
                ]
            )
        elif model == "TFIM_skew":
            w_zz = 6.0 if k == 0 else 1.0
            terms.append((w_zz, idx, -zz.astype(float)))
        else:
            raise ValueError(model)
    if model == "TFIM_skew":
        for k in reversed(range(n)):
            terms.append((0.35, idx ^ (1 << k), -np.ones_like(idx, dtype=float)))

    weights, perm, signs = map(np.array, zip(*terms))
    weights = weights.astype(float)
    perm = perm.astype(np.int32)
    signs = signs.astype(float)

    def apply_h(v: np.ndarray) -> np.ndarray:
        out = np.zeros_like(v)
        for w, p, s in zip(weights, perm, signs):
            out = out + w * (s[..., None] * v[p] if v.ndim == 2 else s * v[p])
        return out

    ref_idx = int(("01" * n)[:n], 2) if model == "Heisenberg_skew" else 0
    psi0 = np.zeros(1 << n, dtype=complex)
    psi0[ref_idx] = 1.0
    # Mix in a coherent local flip so t=0 does not trivially commute with all ZZ terms
    flip_idx = ref_idx ^ 1
    psi0[ref_idx] = math.sqrt(0.8)
    psi0[flip_idx] = math.sqrt(0.2)
    return apply_h, psi0, weights, perm, signs


def sparse_lanczos_extremes_and_exp(
    apply_h, psi0: np.ndarray, m_steps: int = 72
) -> tuple[float, float, np.ndarray, np.ndarray, float]:
    """Pure-NumPy Lanczos on sparse operator: returns (E0, Emax, Vm, Hm, beta_m).
    Also runs a random-start Lanczos to bracket global [E0, Emax] accurately.
    """
    d = len(psi0)
    rng = np.random.Generator(np.random.PCG64([SEED, 99, d]))
    rand_v = rng.normal(size=d)
    rand_v /= np.linalg.norm(rand_v)

    def run_lan(v_start: np.ndarray, steps: int):
        v_cols = np.zeros((d, steps), dtype=complex)
        v_cols[:, 0] = v_start
        k_eff = 1
        beta_last = 0.0
        for j in range(steps):
            w = apply_h(v_cols[:, j])
            for _ in range(2):
                c = v_cols[:, : j + 1].conj().T @ w
                w = w - v_cols[:, : j + 1] @ c
            beta = float(np.linalg.norm(w))
            if j + 1 < steps:
                if beta < 1e-13:
                    k_eff = j + 1
                    beta_last = 0.0
                    break
                v_cols[:, j + 1] = w / beta
                k_eff = j + 2
            else:
                beta_last = beta
        Vm = v_cols[:, :k_eff]
        Hm_raw = Vm.conj().T @ apply_h(Vm)
        Hm = 0.5 * (Hm_raw + Hm_raw.conj().T)
        return Vm, Hm, beta_last

    _, Hm_ext, beta_ext = run_lan(rand_v, m_steps)
    eig_ext = np.linalg.eigvalsh(Hm_ext)
    e0_est = float(eig_ext[0]) - beta_ext
    emax_est = float(eig_ext[-1]) + beta_ext
    Vm, Hm, beta_m = run_lan(psi0, m_steps)
    return e0_est, emax_est, Vm, Hm, beta_m


def run_arm_c(start: float) -> dict:
    """Arm C: Complete un-short-circuited 10-12 qubit sparse skewed trajectories."""
    models = ("Heisenberg_skew", "TFIM_skew")
    sizes = (10, 12)
    depths = (128, 512)
    n_circuits = 4096
    n_tests = len(models) * len(sizes) * len(depths)
    # Simultaneous 99% family-wise one-sided Hoeffding margin across all Arm C checks
    margin = math.sqrt(math.log(n_tests / 0.01) / (2.0 * n_circuits))

    rows = []
    for m_idx, model in enumerate(models):
        for n in sizes:
            apply_h, psi0, weights, perm, signs = skewed_spin_chain(model, n)
            lam = float(weights.sum())
            e0, emax, Vm, Hm, beta_m = sparse_lanczos_extremes_and_exp(
                apply_h, psi0, m_steps=72
            )
            H_norm = max(abs(e0), abs(emax))
            width = emax - e0
            t = math.pi / width
            eig_m, vecs_m = np.linalg.eigh(Hm)
            e1 = np.zeros(Hm.shape[0], dtype=complex)
            e1[0] = 1.0
            c_m = vecs_m.conj().T @ e1
            # Verify certified Saad/Lanczos propagation error t * beta_m * M_m(t) < 1e-11
            M_m = certified_lanczos_tail_M(Hm, t, n_grid=2049)
            lan_err = t * beta_m * M_m
            if lan_err > 1e-11:
                raise RuntimeError(f"inconclusive: Lanczos propagation residual {lan_err}")

            xt = Vm @ (vecs_m @ (c_m * np.exp(-1j * t * eig_m)))

            for N in depths:
                check_budget(start)
                tau = t / N
                v_sum = 0.0
                l3_sum = 0.0
                # Evaluate ALL N trajectory points without short-circuiting
                s_vals = np.arange(N, dtype=float) * tau
                phases = np.exp(-1j * eig_m[:, None] * s_vals[None, :])
                coords = vecs_m @ (c_m[:, None] * phases)
                traj_states = Vm @ coords  # shape (d, N)
                traj_x1 = apply_h(traj_states)
                traj_x2 = apply_h(traj_x1)
                traj_x3 = apply_h(traj_x2)
                for r in range(N):
                    xr = traj_states[:, r]
                    x1 = traj_x1[:, r]
                    x2 = traj_x2[:, r]
                    x3 = traj_x3[:, r]
                    v_sum += pure_variance_norm_fast(x1, x2, xr, weights, perm, signs)
                    l3_h, l3_a = pure_l3_norms_fast(
                        xr, x1, x2, x3, weights, perm, signs
                    )
                    l3_sum += l3_h + l3_a

                # Sample 4096 independent compiled circuits in chunks of 512 using
                # L1-cache-resident 1D strided bit-reversal views (verified against perm)
                rng = np.random.Generator(np.random.PCG64([SEED, 3, m_idx, n, N]))
                theta = lam * tau
                c_th, s_th = math.cos(theta), -1j * math.sin(theta)
                d_dim = len(psi0)
                sf = (s_th * signs).astype(np.complex128)
                ops = []
                for tid in range(len(weights)):
                    m_xor = int(perm[tid, 0])
                    if m_xor == 0:
                        if not np.array_equal(perm[tid], np.arange(d_dim)):
                            raise AssertionError("expected identity permutation")
                        ops.append((0, c_th + sf[tid], None))
                    else:
                        low = (m_xor & -m_xor).bit_length() - 1
                        w_bits = m_xor.bit_length() - low
                        sh = (d_dim >> (low + w_bits), 1 << w_bits, 1 << low)
                        if not np.array_equal(
                            np.arange(d_dim).reshape(sh)[:, ::-1, :].reshape(d_dim),
                            perm[tid],
                        ):
                            raise AssertionError("strided flip mismatch with perm")
                        ops.append((1, sf[tid], sh))

                fidelities = []
                probs = weights / lam
                xt_conj = xt.conj()
                for chunk_start in range(0, n_circuits, 512):
                    bsz = min(512, n_circuits - chunk_start)
                    draws = rng.choice(len(weights), size=(bsz, N), p=probs)
                    chunk_fid = np.empty(bsz, dtype=float)
                    for row_i in range(bsz):
                        v = psi0.copy()
                        for tid in draws[row_i]:
                            kind, fac, sh = ops[tid]
                            if kind == 0:
                                v = v * fac
                            else:
                                vp = v.reshape(sh)[:, ::-1, :].reshape(d_dim)
                                v = c_th * v + fac * vp
                        ov = complex(v @ xt_conj)
                        chunk_fid[row_i] = (ov.real * ov.real) + (ov.imag * ov.imag)
                    fidelities.append(chunk_fid)
                mean_infid = 1.0 - float(np.mean(np.concatenate(fidelities)))
                dist_lower = max(0.0, mean_infid - margin)

                quad = 0.25 * (tau**2) * v_sum
                b_state3 = quad + (tau**3 / 12.0) * l3_sum
                b_hnorm = quad + (2.0 / 3.0) * (H_norm**3 + lam**3) * (t**3) / (N**2)
                b_orig = quad + (4.0 / 3.0) * ((lam * t) ** 3) / (N**2)
                b_lean = 2.0 * ((lam * t) ** 2) * math.exp(2.0 * lam * t / N) / N

                rows.append(
                    {
                        "model": model,
                        "n": n,
                        "N": N,
                        "t": t,
                        "lam": lam,
                        "H_norm": H_norm,
                        "terms_used": N,
                        "mean_infidelity": mean_infid,
                        "distance_lower_99pct": dist_lower,
                        "bounds": {
                            "traj_state3": b_state3,
                            "traj_Hnorm": b_hnorm,
                            "traj_orig": b_orig,
                            "lean_reference": b_lean,
                        },
                        "excess_vs_lower": dist_lower - b_state3,
                    }
                )

    violations = sum(int(r["excess_vs_lower"] > TOL) for r in rows)
    nonvac_512 = all(
        r["bounds"]["traj_state3"] < 1.0 for r in rows if r["N"] == 512
    )
    return {
        "hoeffding_margin_99pct": margin,
        "circuits_per_point": n_circuits,
        "rows": rows,
        "violations": violations,
        "all_N512_nonvacuous": nonvac_512,
        "max_excess_vs_lower": max(r["excess_vs_lower"] for r in rows),
    }


def run() -> dict:
    start = time.monotonic()
    oracles = check_oracles()
    arm_a = run_arm_a(start)
    arm_b = run_arm_b(start)
    arm_c = run_arm_c(start)
    usage = check_budget(start)

    total_violations = arm_a["violations"] + arm_b["violations"] + arm_c["violations"]
    passed_criteria = (
        total_violations == 0
        and arm_a["skew_50x_N256_min_gain_over_static"] > 10.0
        and arm_c["all_N512_nonvacuous"]
    )

    return {
        "bead": "mathgraph-orqn.1",
        "epic": "mathgraph-orqn",
        "base_revision": "fe003a4334225e8037d84583c2904234eba6f4e5",
        "command": "uv run python experiments/stress_sqdrift_prx_theorem.py",
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "protocol": str(PROTOCOL.relative_to(ROOT)),
        "protocol_sha256": hashlib.sha256(PROTOCOL.read_bytes()).hexdigest(),
        "numpy": np.__version__,
        "python": sys.version.split()[0],
        "seed": SEED,
        "tol": TOL,
        "resource_usage": usage,
        "oracles": oracles,
        "summary": {
            "verdict": "no violation observed" if passed_criteria else "falsified",
            "total_violations": total_violations,
            "arm_a_violations": arm_a["violations"],
            "arm_b_violations": arm_b["violations"],
            "arm_c_violations": arm_c["violations"],
            "arm_a_min_slack_state3": arm_a["min_slack_state3"],
            "arm_a_skew_50x_N256_gain_over_static": arm_a[
                "skew_50x_N256_min_gain_over_static"
            ],
            "arm_c_all_N512_nonvacuous": arm_c["all_N512_nonvacuous"],
        },
        "arm_a": arm_a,
        "arm_b": arm_b,
        "arm_c": arm_c,
    }


if __name__ == "__main__":
    report = run()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"summary": report["summary"], "usage": report["resource_usage"]}, indent=2))

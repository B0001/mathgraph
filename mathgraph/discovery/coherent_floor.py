"""Coherent floors of Pauli-qDRIFT sample-based Krylov diagonalization (mathgraph-f0ri).

One qDRIFT step draws term j with probability p_j = |c_j|/lam and applies
V_j = exp(-i theta sgn(c_j) P_j). With Ubar = E V_j = cos(theta) - i sin(theta) H/lam and
Q(X) = E V_j X V_j^dag, every circuit average splits exactly as

    Q^N(rho0) = Ubar^N rho0 Ubar^N^dag + C_N,   C_N >= 0,   Tr C_N = 1 - ||Ubar^N psi0||^2

(sqdrift/SqDriftFormal/Stochastic/CoherentFloor.lean). The coherent part is the spectral filter
g(H)^N psi0, g(E) = cos(theta) - i sin(theta) E/lam, so it stays in the symmetry sector of psi0.
This module measures the split on the chem repo's molecules (coherent_floor_export.py) with
numpy only. Protocol and decision rules: sandbox-handoffs/mathgraph-f0ri-coherent-floor-prereg.md.

  uv run python -m mathgraph.discovery.coherent_floor run --out results/mathgraph-f0ri.json

For the number-conserving excitation partition (mathgraph-zn2s), use
  uv run python -m mathgraph.discovery.coherent_floor fermionic --out results/mathgraph-zn2s.json
For single-swap coverage certificates (mathgraph-i1ok), use
  uv run python -m mathgraph.discovery.coherent_floor coverage --out results/mathgraph-i1ok.json
For the five-arm comparison (mathgraph-n1oc), use
  uv run python -m mathgraph.discovery.coherent_floor normal --out results/mathgraph-n1oc.json
For the HF normal-ordering checks (mathgraph-v0uf), use
  uv run python -m mathgraph.discovery.coherent_floor structure --out results/mathgraph-v0uf.json
"""
import argparse
import hashlib
import json
import math
import os
import subprocess
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get("MATHGRAPH_DATA", ROOT / "mathgraph-data")) / "qchem"
PREREG = ROOT / "sandbox-handoffs/mathgraph-f0ri-coherent-floor-prereg.md"
ORACLE = ("h2o_cas44", "h4_chain_r1.5")
MAIN = ("h2o", "beh2", "h6_chain_r2.0", "n2_cas66_r1.6")
GRID = (1 / 16, 1 / 4, 1, 4)  # r = N_total / (lam T)^2
D, R, SEED = 5, 4000, 20261212
CHEM_ACC, NEUTRAL = 1.6e-3, 0.5e-3
IPOW = np.array([1, 1j, -1, -1j])  # i^k, exact


def masks(labels):
    """qiskit little-endian labels -> X and Z bit masks (the string's first character is the top qubit)."""
    x = np.array([int(s.translate(str.maketrans("IXYZ", "0110")), 2) for s in labels])
    z = np.array([int(s.translate(str.maketrans("IXYZ", "0011")), 2) for s in labels])
    return x, z


def load(name, keep_identity=False):
    """A system dict; identity terms are dropped from H and lam unless keep_identity (chem's convention)."""
    d = json.loads((DATA / f"{name}.json").read_text())
    c = np.array(d["coeffs"])
    x, z = masks(d["labels"])
    ident = (x == 0) & (z == 0)
    keep = np.ones_like(ident) if keep_identity else ~ident
    n = d["n_qubits"]
    idx = np.arange(1 << n)
    norb, (na, nb) = d["num_spatial_orbitals"], d["num_particles"]
    sector = np.flatnonzero((np.bitwise_count(idx & ((1 << norb) - 1)) == na)
                            & (np.bitwise_count(idx >> norb) == nb))
    return dict(d, c=c[keep], x=x[keep], z=z[keep], iy=IPOW[np.bitwise_count(x[keep] & z[keep]) % 4],
                shift=float(c[ident & ~keep].sum()), idx=idx, sector=sector,
                sha256=hashlib.sha256((DATA / f"{name}.json").read_bytes()).hexdigest())


def signs(s):
    """(-1)^popcount((b ^ x_j) & z_j) for every term j and basis index b: P_j v = iy_j (signs * v[b ^ x])."""
    odd = np.bitwise_count((s["idx"][None, :] ^ s["x"][:, None]) & s["z"][:, None]) & 1
    return 1 - 2 * odd.astype(np.int8)  # bitwise_count is uint8: cast before subtracting


def block(s, rows, cols):
    """<rows| H |cols> for H = sum_j c_j P_j (identity excluded unless kept), dense."""
    pos = np.full(1 << s["n_qubits"], -1)
    pos[rows] = np.arange(len(rows))
    out = np.zeros((len(rows), len(cols)), complex)
    k = np.arange(len(cols))
    for c, x, z, iy in zip(s["c"], s["x"], s["z"], s["iy"]):
        r = pos[cols ^ x]
        ok = r >= 0  # P|b> = i^ny (-1)^popcount(b & z) |b ^ x>; one image per column, no repeats
        out[r[ok], k[ok]] += c * iy * (1 - 2 * (np.bitwise_count(cols[ok] & z) & 1).astype(int))
    return out


def spectrum_width(s):
    """Fock-space E_min, E_max of H from its (N_alpha, N_beta) blocks (H conserves both)."""
    norb, idx = s["num_spatial_orbitals"], s["idx"]
    a, b = np.bitwise_count(idx & ((1 << norb) - 1)), np.bitwise_count(idx >> norb)
    e = [np.linalg.eigvalsh(block(s, m, m))[[0, -1]]
         for na in range(norb + 1) for nb in range(norb + 1)
         for m in [np.flatnonzero((a == na) & (b == nb))]]
    return min(v[0] for v in e), max(v[1] for v in e)


def walks(s, sg, theta, L, d, n_walks, rng, visit):
    """chem qdrift_krylov's walk: L rotations per Krylov step, visit(r, k, state) at k = 1..d-1."""
    lam = np.abs(s["c"]).sum()
    p = np.abs(s["c"]) / lam
    coef = -1j * np.sign(s["c"]) * np.sin(theta) * s["iy"]  # np.sin/np.cos, as chem computes them
    cos, idx, x = np.cos(theta), s["idx"], s["x"]
    for r in range(n_walks):
        v = np.zeros(len(idx), complex)
        v[s["hf_index"]] = 1
        for k in range(1, d):
            for j in rng.choice(len(p), size=L, p=p):
                v = cos * v + coef[j] * (sg[j] * v[idx ^ x[j]])
            visit(r, k, v)


def channel(s, sg, theta, rho):
    """Exact Q(rho) = sum_j p_j V_j rho V_j^dag (dense; oracle systems only)."""
    lam = np.abs(s["c"]).sum()
    out = np.zeros(rho.shape, complex)
    for c, x, iy, g in zip(s["c"], s["x"], s["iy"], sg):
        w = -1j * np.sign(c) * math.sin(theta) * iy * g  # V = cos + diag(w) X^x
        perm = s["idx"] ^ x
        vr = math.cos(theta) * rho + w[:, None] * rho[perm, :]
        out += abs(c) / lam * (math.cos(theta) * vr + vr[:, perm] * w.conj()[None, :])
    return out


def sector_setup(s):
    """Sector Hamiltonian eigensystem, HF position, ground-state weights pi(b)."""
    S = s["sector"]
    H = block(s, S, S)
    e, V = np.linalg.eigh(H)
    h0 = int(np.flatnonzero(S == s["hf_index"])[0])
    return dict(H=H, e=e, V=V, gamma=V[h0].conj(), h0=h0, pi=np.abs(V[:, 0]) ** 2)


def sector_states(se, factors):
    """V diag(factors) V^dag e_HF for each row of factors (one row per Krylov index)."""
    return (se["V"] @ (factors * se["gamma"]).T).T


def top_indices(P, M):
    return np.lexsort((np.arange(len(P)), -P))[:min(M, int(np.count_nonzero(P > 1e-20)))]


def top_m_error(se, P, M):
    """E_M - E_0: lowest eigenvalue of H on the M most probable sector bitstrings (ties by index,
    zero-probability bitstrings never selected), relative to the sector ground energy."""
    keep = top_indices(P, M)
    return float(np.linalg.eigvalsh(se["H"][np.ix_(keep, keep)])[0] - se["e"][0])


def m_star(se, P):
    """Smallest M with top_m_error <= CHEM_ACC (E_M is non-increasing: the top-M sets are nested)."""
    lo, hi = 1, len(P)
    assert top_m_error(se, P, hi) <= CHEM_ACC
    while lo < hi:
        mid = (lo + hi) // 2
        lo, hi = (lo, mid) if top_m_error(se, P, mid) <= CHEM_ACC else (mid + 1, hi)
    return lo


def emp_bernstein(var, n, delta):
    """Maurer-Pontil one-sided deviation for the mean of n i.i.d. values in [0, 1]."""
    l = math.log(2 / delta)
    return np.sqrt(2 * var * l / n) + 7 * l / (3 * (n - 1))


def check_system(s, se):
    """The numpy conversion must reproduce chem's sector FCI, HF energy and Krylov dt."""
    lo, hi = spectrum_width(s)
    e_fci = se["e"][0] + s["shift"] + s["energy_offset"]
    hf = block(s, np.array([s["hf_index"]]), np.array([s["hf_index"]]))[0, 0].real
    got = dict(fci=e_fci, hf=hf + s["shift"] + s["energy_offset"], dt=math.pi / (hi - lo))
    want = dict(fci=s["sector_fci_total_energy"], hf=s["hf_total_energy"], dt=s["chem_default_dt"])
    for k in got:
        assert abs(got[k] - want[k]) <= 1e-8 * max(1, abs(want[k])), (s["name"], k, got[k], want[k])
    return got["dt"]


def cell(s, sg, se, dt, r, n_walks, seed, exact_dm):
    """One (system, r) cell: coherent/incoherent split, leakage, floor check, top-M selection."""
    lam = np.abs(s["c"]).sum()
    L = math.ceil(r * (D - 1) * (lam * dt) ** 2)
    theta = lam * dt / L
    Ns = np.arange(D) * L
    g = math.cos(theta) - 1j * math.sin(theta) * se["e"] / lam
    coh = sector_states(se, g[None, :] ** Ns[:, None])  # Ubar^{N_k} psi0, sector amplitudes
    ex = sector_states(se, np.exp(-1j * np.outer(np.arange(D) * dt, se["e"])))
    w_coh = np.sum(np.abs(coh) ** 2, axis=1)
    P_coh, P_ex = np.mean(np.abs(coh) ** 2, axis=0), np.mean(np.abs(ex) ** 2, axis=0)

    S, nS = s["sector"], len(s["sector"])
    outside = np.ones(len(s["idx"]), bool)
    outside[S] = False
    acc = dict(y=np.zeros((n_walks, nS)), leak=np.zeros((n_walks, D)), gs=np.zeros(n_walks))
    acc["y"][:, se["h0"]] += 1 / D  # k = 0 is psi0 itself

    def visit(i, k, v):
        p = np.abs(v) ** 2
        acc["y"][i] += p[S] / D
        acc["leak"][i, k] = p[outside].sum()
        acc["gs"][i] += se["pi"] @ p[S] / (D - 1)

    walks(s, sg, theta, L, D, n_walks, np.random.default_rng(seed), visit)
    y = acc["y"]
    P_mc, var = y.mean(axis=0), y.var(axis=0, ddof=1)
    out = dict(r=r, L=L, theta=theta, N=Ns.tolist(), actual_r=(D - 1) * L / ((D - 1) * lam * dt) ** 2,
               coherent_weight=w_coh.tolist(), incoherent_trace=(1 - w_coh).tolist(),
               leak_mean=acc["leak"].mean(axis=0).tolist(), leak_max=acc["leak"].max(axis=0).tolist())
    # E0 (Monte Carlo): P_coh(b) <= P_mc(b) + empirical-Bernstein deviation, Bonferroni over b
    tested = P_coh > 0
    slack = P_mc + emp_bernstein(var, n_walks, 1e-3 / nS) - P_coh
    out["floor_min_slack"] = float(slack[tested].min())
    out["floor_violations"] = int(np.sum(slack[tested] < 0))
    # H2: GS-weighted coherent share over the evolved states k >= 1, SE from per-walk values
    num, dr = float(np.mean(np.abs(coh[1:]) ** 2, axis=0) @ se["pi"]), acc["gs"]
    out["coherent_share"] = num / dr.mean()
    out["coherent_share_se"] = out["coherent_share"] * dr.std(ddof=1) / math.sqrt(n_walks) / dr.mean()
    # H3: top-M selection at M*, the smallest M where exact-evolution selection is within CHEM_ACC
    picks = dict(exact=P_ex, qdrift=P_mc, coherent=P_coh, ground_state=se["pi"])
    out["M_star"] = M = m_star(se, P_ex)
    out["E_Mstar_error"] = {k: top_m_error(se, P, M) for k, P in picks.items()}
    out["dE_Mstar"] = out["E_Mstar_error"]["qdrift"] - out["E_Mstar_error"]["exact"]
    out["support"] = {k: int(np.count_nonzero(P > 1e-20)) for k, P in picks.items()}
    if exact_dm:
        out["exact_dm"] = exact_checks(s, sg, se, theta, L, coh, P_mc, var, n_walks)
    return out


def exact_checks(s, sg, se, theta, L, coh, P_mc, var, n_walks):
    """E0 (exact): Q^N rho0 - Ubar^N rho0 Ubar^N^dag >= 0, its trace, leakage <= Tr C_N, MC agreement."""
    S, dim = s["sector"], 1 << s["n_qubits"]
    rho = np.zeros((dim, dim), complex)
    rho[s["hf_index"], s["hf_index"]] = 1
    phi = np.zeros(dim, complex)
    rows, diag = [], np.zeros(dim)
    diag[s["hf_index"]] += 1 / D
    for k in range(1, D):
        for _ in range(L):
            rho = channel(s, sg, theta, rho)
        phi[:] = 0
        phi[S] = coh[k]
        C = rho - np.outer(phi, phi.conj())
        inside = np.zeros(dim, bool)
        inside[S] = True
        leak = float(np.real(np.trace(rho)) - np.real(np.trace(rho[np.ix_(inside, inside)])))
        rows.append(dict(k=k, min_eig_C=float(np.linalg.eigvalsh((C + C.conj().T) / 2)[0]),
                         trace_C_minus_incoherent=float(np.real(np.trace(C)) - (1 - np.vdot(phi, phi).real)),
                         leak=leak, trace_C=float(np.real(np.trace(C))),
                         trace_rho_minus_1=float(np.real(np.trace(rho)) - 1)))
        diag += np.real(np.diag(rho)) / D
    dev = np.abs(P_mc - diag[S]) - emp_bernstein(var, n_walks, 1e-3 / (2 * len(S)))
    return dict(steps=rows, mc_vs_exact_max_excess=float(dev.max()))


def g4_replication():
    """Re-run chem's G4 walks (identity kept, chem dt, M=6, R=20, seeds 0-2) and compare max leakage."""
    s = load("h2o_cas44", keep_identity=True)
    ref = s["chem_g4"]
    sg = signs(s)
    lam = np.abs(s["c"]).sum()
    se = sector_setup(s)
    outside = np.ones(len(s["idx"]), bool)
    outside[s["sector"]] = False
    out = {}
    for L, want in ref["max_leakage"].items():
        L = int(L)
        theta = lam * ref["dt"] / L
        got, means = [], []
        for seed in ref["seeds"]:
            leak = np.zeros((ref["realizations"], ref["krylov_dim"]))

            def visit(i, k, v, leak=leak):
                leak[i, k] = np.sum(np.abs(v[outside]) ** 2)

            walks(s, sg, theta, L, ref["krylov_dim"], ref["realizations"],
                  np.random.default_rng(seed), visit)
            got.append(float(leak.max()))
            means.append(leak.mean(axis=0))
        g = math.cos(theta) - 1j * math.sin(theta) * (se["e"] + s["shift"]) / lam
        Ns = np.arange(ref["krylov_dim"]) * L
        w = np.sum(np.abs(sector_states(se, g[None, :] ** Ns[:, None])) ** 2, axis=1)
        out[str(L)] = dict(chem_max_leakage=want, max_leakage=got,
                           max_abs_diff=float(np.max(np.abs(np.array(got) - want))),
                           mean_leakage=np.mean(means, axis=0).tolist(), bound=(1 - w).tolist())
    return out


def run(out_path, n_walks=R):
    t0 = time.time()
    res = dict(bead="mathgraph-f0ri", revision=subprocess.run(
        ["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(),
        prereg_sha256=hashlib.sha256(PREREG.read_bytes()).hexdigest(),
        parameters=dict(D=D, R=n_walks, SEED=SEED, GRID=GRID, CHEM_ACC=CHEM_ACC, NEUTRAL=NEUTRAL),
        numpy=np.__version__, g4=g4_replication(), systems={})
    for i, name in enumerate(ORACLE + MAIN):
        s = load(name)
        se = sector_setup(s)
        dt = check_system(s, se)
        sg = signs(s)
        lam = float(np.abs(s["c"]).sum())
        res["systems"][name] = dict(
            sha256=s["sha256"], lam=lam, dt=dt, sector_dim=len(s["sector"]), n_terms=len(s["c"]),
            hf_overlap_sq=float(abs(se["gamma"][0]) ** 2), e_fci_electronic=float(se["e"][0]),
            cells=[cell(s, sg, se, dt, r, n_walks, [SEED, i, j], name in ORACLE)
                   for j, r in enumerate(GRID)])
        print(name, f"{time.time() - t0:.0f}s", flush=True)
    res["verdicts"] = verdicts(res)
    res["wall_seconds"] = time.time() - t0
    Path(out_path).write_text(json.dumps(res, indent=1) + "\n")
    return res


def selection_verdict(de):
    """H3 at the shallowest grid point, one energy difference in Ha per main system."""
    return ("neutral-or-helpful" if sum(x <= NEUTRAL for x in de) >= 3 else
            "harmful" if sum(x >= CHEM_ACC for x in de) >= 3 else "mixed")


def verdicts(res):
    """Apply the preregistered decision rules."""
    sy = res["systems"]
    e0 = all(abs(v["max_abs_diff"]) <= 1e-10 for v in res["g4"].values())
    for name in ORACLE:
        for c in sy[name]["cells"]:
            for st in c["exact_dm"]["steps"]:
                e0 &= (st["min_eig_C"] >= -1e-10 and abs(st["trace_C_minus_incoherent"]) <= 1e-10
                       and st["leak"] <= st["trace_C"] + 1e-10)
            e0 &= c["exact_dm"]["mc_vs_exact_max_excess"] <= 0
    e0 &= all(c["floor_violations"] == 0 for v in sy.values() for c in v["cells"])
    shallow = [sy[m]["cells"][0] for m in MAIN]
    rho = [c["coherent_share"] for c in shallow]
    h2 = ("incoherence-dominated" if sum(x < 0.2 for x in rho) >= 3 else
          "coherence-dominated" if sum(x > 0.5 for x in rho) >= 3 else "mixed")
    if any(c["coherent_share_se"] > 0.05 for c in shallow):
        h2 = "inconclusive"
    de = [c["dE_Mstar"] for c in shallow]
    h3 = selection_verdict(de)
    return dict(E0="pass" if e0 else "KILL", H2=h2, H3=h3, coherent_share=rho, dE_Mstar=de)


def explore(out_path, n_walks=R):
    """Post-hoc (not preregistered): why qDRIFT selection loses at matched M. Re-draws the scored
    walks (same seeds) for the main systems at r = 1/16 and 4; reports the subspace size qDRIFT needs
    for CHEM_ACC and what its top-M* adds: excitation level, coherent first-order amplitude
    |<b|H|HF>| and incoherent first-order weight sum_{j: P_j HF ~ b} |c_j|."""
    res = {}
    for i, name in enumerate(ORACLE + MAIN):
        if name not in MAIN:
            continue
        s = load(name)
        se = sector_setup(s)
        dt, sg, lam = check_system(s, se), signs(s), np.abs(s["c"]).sum()
        S, h0, hf = s["sector"], se["h0"], s["hf_index"]
        pos = np.full(len(s["idx"]), -1)
        pos[S] = np.arange(len(S))
        img = pos[hf ^ s["x"]]
        w1 = np.bincount(img[img >= 0], np.abs(s["c"])[img >= 0], len(S))  # incoherent first order
        amp1 = np.abs(se["H"][:, h0])  # coherent first order |<b|H|HF>|
        amp1[h0] = w1[h0] = 0
        level = np.bitwise_count(S ^ hf) // 2
        for j, r in enumerate(GRID):
            if r not in (GRID[0], GRID[-1]):
                continue
            L = math.ceil(r * (D - 1) * (lam * dt) ** 2)
            P = np.zeros(len(S))
            P[h0] = n_walks / D

            def visit(_, k, v):
                P[:] += np.abs(v[S]) ** 2 / D

            walks(s, sg, lam * dt / L, L, D, n_walks, np.random.default_rng([SEED, i, j]), visit)
            P /= n_walks
            P_ex = np.mean(np.abs(sector_states(se, np.exp(-1j * np.outer(np.arange(D) * dt, se["e"])))) ** 2, axis=0)
            M = m_star(se, P_ex)
            top = lambda Q, m: set(np.lexsort((np.arange(len(Q)), -Q))[:m].tolist())
            added, lost = sorted(top(P, M) - top(P_ex, M)), sorted(top(P_ex, M) - top(P, M))
            reach = top_m_error(se, P, len(S)) <= CHEM_ACC
            singles = level == 1
            res[f"{name}/r={r}"] = dict(
                M_star_exact=M, M_star_qdrift=m_star(se, P) if reach else None,
                support_qdrift=int(np.count_nonzero(P > 1e-20)),
                added=[dict(level=int(level[b]), amp1=float(amp1[b]), w1=float(w1[b]),
                            P=float(P[b]), P_ex=float(P_ex[b]), pi=float(se["pi"][b])) for b in added],
                lost=[dict(level=int(level[b]), amp1=float(amp1[b]), w1=float(w1[b]),
                           P=float(P[b]), P_ex=float(P_ex[b]), pi=float(se["pi"][b])) for b in lost],
                singles=dict(count=int(singles.sum()), P=float(P[singles].sum()),
                             P_ex=float(P_ex[singles].sum()), pi=float(se["pi"][singles].sum()),
                             max_amp1=float(amp1[singles].max(initial=0)),
                             w1=float(w1[singles].sum()), w1_all=float(w1.sum())))
            print(name, r, M, res[f"{name}/r={r}"]["M_star_qdrift"], flush=True)
    Path(out_path).write_text(json.dumps(res, indent=1) + "\n")
    return res


def requirements(results, delta=0.01):
    """mathgraph-l04h: qDRIFT length N needed for a nonvacuous coverage bound, in units of
    (lam T)^2 with T = (D-1) dt. SqDRIFT Theorem 1 (concentration) needs
    r > 11 ln(2^(n+1)/delta) D^2 / (|g0|^2 beta); the first-moment Theorem 1' needs
    r > D / (|g0| sqrt(beta)). beta is the L-th largest ground-state weight with L = M* of the
    scored run; that is the optimistic beta_L^(0), before any Krylov degradation, for both theorems."""
    sy = json.loads(Path(results).read_text())["systems"]
    out = {}
    for name in MAIN:
        s, c = load(name), sy[name]
        se = sector_setup(s)
        beta = float(np.sort(se["pi"])[::-1][c["cells"][0]["M_star"] - 1])
        g0 = math.sqrt(c["hf_overlap_sq"])
        old = 11 * math.log(2 ** (s["n_qubits"] + 1) / delta) * D**2 / (g0**2 * beta)
        new = D / (g0 * math.sqrt(beta))
        out[name] = dict(n=s["n_qubits"], L=c["cells"][0]["M_star"], beta=beta, g0=g0, delta=delta,
                         r_old=old, r_new=new, ratio=old / new,
                         N_old=old * (c["lam"] * (D - 1) * c["dt"]) ** 2,
                         N_new=new * (c["lam"] * (D - 1) * c["dt"]) ** 2)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("command", choices=["run", "explore", "requirements", "coverage", "fermionic", "normal", "structure"])
    ap.add_argument("--out", required=True)
    ap.add_argument("--walks", type=int, default=R)
    ap.add_argument("--naphthalene", action="store_true", help="include qins coverage (requires SciPy)")
    a = ap.parse_args()
    if a.command == "coverage":
        from .fermionic_coverage import run as coverage
        print(coverage(a.out, a.naphthalene)["verdict"])
        return
    if a.naphthalene:
        ap.error("--naphthalene requires coverage")
    if a.command == "structure":
        from .fermionic_structure import structure
        print(structure(a.out)["sector_checks"])
        return
    if a.command in ("fermionic", "normal"):
        from .fermionic_floor import NORMAL, VACUUM, run as run_fermionic
        if a.walks != R:
            ap.error(f"{a.command} requires the preregistered {R} walks")
        protocol = NORMAL if a.command == "normal" else VACUUM
        print(json.dumps(run_fermionic(a.out, protocol)["verdicts"], indent=1))
        return
    if a.command == "explore":
        explore(a.out, a.walks)
        return
    if a.command == "requirements":
        Path(a.out).write_text(json.dumps(requirements(ROOT / "results/mathgraph-f0ri.json"), indent=1) + "\n")
        return
    print(json.dumps(run(a.out, a.walks)["verdicts"], indent=1))


if __name__ == "__main__":
    main()

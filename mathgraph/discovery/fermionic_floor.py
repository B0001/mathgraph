"""Fermionic-excitation qDRIFT, mathgraph-zn2s. See sandbox-handoffs/mathgraph-zn2s-prereg.md."""
import ctypes
import hashlib
import itertools
import json
import math
import subprocess
import tempfile
import time
from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

from . import coherent_floor as cf

PREREG = cf.ROOT / "sandbox-handoffs/mathgraph-zn2s-prereg.md"
BASELINE = cf.ROOT / "results/mathgraph-f0ri.json"


@dataclass
class Excitation:
    """One Hermitian normal-ordered term, represented by disjoint signed edges."""
    creators: tuple
    annihilators: tuple
    coeff: float
    src: np.ndarray
    dst: np.ndarray
    sign: np.ndarray

    def entries(self):
        """All nonzero matrix entries (include the adjoint once)."""
        if self.creators == self.annihilators:
            return self.src, self.dst, self.sign
        return np.r_[self.src, self.dst], np.r_[self.dst, self.src], np.tile(self.sign, 2)


def excitation(I, J, coeff, basis, pos, n=(), h=()):
    """Apply A_I^dagger A_J with disjoint occupied (n) and empty (h) spectators."""
    occupied = sum(1 << j for j in (*J, *n))
    empty = sum(1 << i for i in I if i not in J) | sum(1 << i for i in h)
    src = np.flatnonzero((basis & (occupied | empty)) == occupied)
    bits = basis[src]
    parity = np.zeros_like(bits)
    for mode in (*J, *reversed(I)):
        parity ^= np.bitwise_count(bits & ((1 << mode) - 1))
        bits ^= 1 << mode
    dst = pos[bits]
    if np.any(dst < 0):
        raise ValueError(f"basis not closed under {I}, {J}")
    return Excitation(I, J, coeff, src, dst, 1 - 2 * (parity & 1))


def normal_order(coeffs, hf_index):
    """Return the HF scalar correction and (I, J, d, n, h) terms for excitation().

    Input labels are increasing as in recover(). Strip shared modes before
    expanding occupied spectators as n_m = 1 - h_m, then merge adjoint pairs.
    """
    merged = defaultdict(float)
    for I, J, c in coeffs:
        shared = tuple(i for i in I if i in J)
        left = tuple(i for i in I if i not in shared)
        right = tuple(j for j in J if j not in shared)
        # On source J the original JW sign is +1. The stripped hop sees
        # each lower shared mode once per exclusive ladder operator.
        if sum(m < k for m in shared for k in left + right) % 2:
            c = -c
        if left > right:
            left, right = right, left
        n = tuple(m for m in shared if not hf_index & (1 << m))
        occupied = tuple(m for m in shared if m not in n)
        for r in range(len(occupied) + 1):
            for h in itertools.combinations(occupied, r):
                merged[left, right, n, h] += (-1)**r * c
    scalar = merged.pop(((), (), (), ()), 0.)
    return scalar, [(I, J, d, n, h) for (I, J, n, h), d in merged.items() if abs(d) > 1e-12]


def positions(s, basis):
    pos = np.full(len(s["idx"]), -1)
    pos[basis] = np.arange(len(basis))
    return pos


def recover(s):
    """Read normal-ordered coefficients from the zero-, one- and two-particle restrictions."""
    vacuum = cf.block(s, s["idx"][:1], s["idx"][:1])[0, 0].real
    coeffs = []
    for rank in (1, 2):
        labels = list(itertools.combinations(range(s["n_qubits"]), rank))
        basis = np.array([sum(1 << j for j in I) for I in labels])
        pos = positions(s, basis)
        residual = cf.block(s, basis, basis) - vacuum * np.eye(len(labels))
        for I, J, c in coeffs:
            a, b, sign = excitation(I, J, c, basis, pos).entries()
            residual[a, b] -= c * sign
        if np.max(np.abs(residual.imag)) > 1e-12:
            raise ValueError("expected a real molecular Hamiltonian")
        for i, j in zip(*np.triu_indices(len(labels))):
            c = float(residual[i, j].real)
            if abs(c) > 1e-12:
                coeffs.append((labels[i], labels[j], c))
    return vacuum, coeffs


class Partition:
    def __init__(self, s, basis, normal=False):
        # vacuum is the excluded scalar (the HF diagonal when normal=True).
        self.vacuum, coeffs = recover(s)
        if normal:
            shift, coeffs = normal_order(coeffs, s["hf_index"])
            self.vacuum += shift
        pos = positions(s, basis)
        self.terms = [excitation(I, J, c, basis, pos, *masks) for I, J, c, *masks in coeffs]
        weights = np.abs([term.coeff for term in self.terms])
        self.lam = weights.sum()
        self.p = weights / self.lam
        self.H = np.zeros((len(basis), len(basis)))
        self.K = np.zeros(len(basis))
        edges = []
        for term, p in zip(self.terms, self.p):
            a, b, sign = term.entries()
            self.H[a, b] += term.coeff * sign
            self.K[a] += p
            edges.append(np.column_stack((term.src, term.dst, np.sign(term.coeff) * term.sign)))
        self.edges = np.concatenate(edges).astype(np.int32)
        self.offset = np.cumsum([0] + list(map(len, edges)), dtype=np.int32)

    def mean(self, theta):
        return np.diag(1 - (1 - math.cos(theta)) * self.K) - 1j * math.sin(theta) * self.H / self.lam

    def states(self, theta, draws, h0):
        """Return all step endpoints including HF for a (batch, steps, L) array of draws."""
        draws = np.ascontiguousarray(draws, dtype=np.int32)
        batch, steps, length = draws.shape
        if draws.min() < 0 or draws.max() >= len(self.terms):
            raise ValueError("invalid draw")
        dim = len(self.K)
        states = np.zeros((batch, steps + 1, dim), complex)
        states[:, 0, h0] = 1
        kernel()(batch, steps, length, dim, theta, self.offset, self.edges, draws, states)
        return states


@lru_cache(maxsize=1)
def kernel():
    """Compile the inner loop once, outside the checkout. NumPy owns every buffer."""
    with tempfile.TemporaryDirectory() as tmp:
        lib = Path(tmp) / "walk.so"
        subprocess.run(["cc", "-O3", "-std=c99", "-shared", "-fPIC",
                        str(Path(__file__).with_name("fermionic_walk.c")), "-o", str(lib), "-lm"],
                       check=True)
        evolve = ctypes.CDLL(str(lib)).evolve
        ints = np.ctypeslib.ndpointer(dtype=np.int32, flags="C_CONTIGUOUS")
        states = np.ctypeslib.ndpointer(dtype=np.complex128, flags=("C_CONTIGUOUS", "WRITEABLE"))
        evolve.argtypes = [ctypes.c_int] * 4 + [ctypes.c_double, ints, ints, ints, states]
        evolve.restype = None
        return evolve


def channel(part, theta):
    """Precompute the sparse sector superoperator for the two 36-state controls.

    With B_j = V_j - I, the only quadratic term is E[B_j rho B_j^dagger].
    Combine repeated output/input pairs across terms before iterating.
    """
    n = len(part.K)
    delta = part.mean(theta) - np.eye(n)
    indices, values = [], []
    for term, p in zip(part.terms, part.p):
        a, b, sign = term.entries()
        row, col = np.tile(a, 2), np.r_[a, b]
        w = np.r_[np.full(len(a), math.cos(theta) - 1),
                  -1j * math.sin(theta) * np.sign(term.coeff) * sign]
        indices.append((np.add.outer(row * n, row) * n**2 + np.add.outer(col * n, col)).ravel())
        values.append((p * np.outer(w, w.conj())).ravel())
    idx, inv = np.unique(np.concatenate(indices), return_inverse=True)
    weights = np.zeros(len(idx), complex)
    np.add.at(weights, inv, np.concatenate(values))
    dst, src = divmod(idx, n**2)

    def apply(rho):
        x = weights * rho.ravel()[src]
        quad = (np.bincount(dst, x.real, minlength=n*n)
                + 1j * np.bincount(dst, x.imag, minlength=n*n))
        return rho + delta @ rho + rho @ delta.conj().T + quad.reshape(n, n)

    return apply


def exact_checks(part, theta, L, coh, P_mc, var, n_walks):
    """Evolve the full mixed state within the invariant sector for the two controls."""
    apply = channel(part, theta)
    rho = np.outer(coh[0], coh[0].conj())
    diag = rho.diagonal().real.copy()
    steps = []
    for phi in coh[1:]:
        for _ in range(L):
            rho = apply(rho)
        diag += rho.diagonal().real
        C = rho - np.outer(phi, phi.conj())
        steps.append(dict(min_eig_C=float(np.linalg.eigvalsh((C + C.conj().T) / 2)[0]),
                          trace_error=float(abs(np.trace(C) - (1 - np.vdot(phi, phi).real)))))
    dev = np.abs(P_mc - diag / cf.D) - cf.emp_bernstein(var, n_walks, 1e-3 / (2 * len(diag)))
    return dict(steps=steps, mc_vs_exact_max_excess=float(dev.max()))


def cell(part, se, dt, r, seed, P_ex, M, level, oracle, n_walks=cf.R):
    """Compute the floor and the selection penalty with pooled walk probabilities."""
    L = math.ceil(r * (cf.D - 1) * (part.lam * dt)**2)
    theta = part.lam * dt / L
    U = part.mean(theta)
    coh = np.zeros((cf.D, len(level)), complex)
    coh[0, se["h0"]] = 1
    for k in range(1, cf.D):
        phi = coh[k-1]
        for _ in range(L):
            phi = U @ phi
        coh[k] = phi
    floor = (np.abs(coh)**2).mean(axis=0)

    rng = np.random.default_rng(seed)
    y = np.empty((n_walks, len(level)))
    norm_error = 0.
    for start in range(0, n_walks, 64):
        batch = y[start:start+64]
        draws = rng.choice(len(part.p), size=(len(batch), cf.D - 1, L), p=part.p)
        probs = np.abs(part.states(theta, draws, se["h0"]))**2
        norm_error = max(norm_error, np.max(np.abs(probs.sum(axis=2) - 1)))
        batch[:] = probs.mean(axis=1)
    P_mc, var = y.mean(axis=0), y.var(axis=0, ddof=1)
    slack = P_mc + cf.emp_bernstein(var, n_walks, 1e-3 / len(level)) - floor
    exact, sampled = cf.top_indices(P_ex, M), cf.top_indices(P_mc, M)
    added, lost = np.setdiff1d(sampled, exact), np.setdiff1d(exact, sampled)
    picks = dict(exact=P_ex, qdrift=P_mc)
    errors = {k: cf.top_m_error(se, p, M) for k, p in picks.items()}
    out = dict(r=r, seed=seed, L=L, theta=theta, N=(np.arange(cf.D) * L).tolist(),
               actual_r=L / ((cf.D - 1) * (part.lam * dt)**2),
               coherent_weight=(np.abs(coh)**2).sum(axis=1).tolist(),
               max_norm_error=norm_error, floor_min_slack=float(slack.min()),
               M_star=M, E_Mstar_error=errors, dE_Mstar=errors["qdrift"] - errors["exact"],
               support={k: int(np.count_nonzero(p > 1e-20)) for k, p in picks.items()},
               singles_mass={k: float(p[level == 1].sum()) for k, p in picks.items()},
               added=len(added), added_singles=int(np.sum(level[added] == 1)),
               lost=len(lost), lost_doubles=int(np.sum(level[lost] == 2)))
    if oracle:
        out["exact_dm"] = exact_checks(part, theta, L, coh, P_mc, var, n_walks)
    return out


def cell_passed(c):
    if not (c["max_norm_error"] <= 1e-9 and c["floor_min_slack"] >= 0):
        return False
    if "exact_dm" not in c:
        return True
    dm = c["exact_dm"]
    return (dm["mc_vs_exact_max_excess"] <= 0 and
            all(st["min_eig_C"] >= -1e-10 and st["trace_error"] <= 1e-10 for st in dm["steps"]))


def measure(s, i, baseline):
    """Verify the input, reconstruction, spin symmetry and common exact baseline before sampling."""
    if s["sha256"] != baseline["sha256"]:
        raise ValueError(f"input hash mismatch for {s['name']}")
    se = cf.sector_setup(s)
    dt = cf.check_system(s, se)
    S = s["sector"]
    part = Partition(s, S)
    norb = s["num_spatial_orbitals"]
    for t in part.terms:
        if sum(x < norb for x in t.creators) != sum(x < norb for x in t.annihilators):
            raise ValueError(f"spin-changing term {t.creators}, {t.annihilators}")
    err = np.max(np.abs(part.H + part.vacuum * np.eye(len(S)) - se["H"]))
    if not err <= 1e-9:
        raise ValueError(f"sector reconstruction error {err}")
    ex = cf.sector_states(se, np.exp(-1j * np.outer(np.arange(cf.D) * dt, se["e"])))
    P_ex = np.mean(np.abs(ex)**2, axis=0)
    M = cf.m_star(se, P_ex)
    ref = baseline["cells"][0]
    exact_diff = abs(cf.top_m_error(se, P_ex, M) - ref["E_Mstar_error"]["exact"])
    if M != ref["M_star"] or not exact_diff <= 1e-9 or abs(dt - baseline["dt"]) > 1e-10:
        raise ValueError("f0ri baseline mismatch")

    level = np.bitwise_count(S ^ s["hf_index"]) // 2
    h0 = se["h0"]
    kick = np.zeros(len(S))
    for term in part.terms:
        a, b, _ = term.entries()
        kick[b[a == h0]] += abs(term.coeff)
    kick[h0] = 0
    return dict(sha256=s["sha256"], chem_revision=s["chem_revision"], sector_dim=len(S),
                dt=dt, lam=part.lam, n_terms=len(part.terms), vacuum=part.vacuum,
                reconstruction_max_error=err, exact_error_diff=exact_diff,
                singles_max_amplitude=float(np.max(np.abs(part.H[level == 1, h0]))),
                singles_kick_fraction=kick[level == 1].sum() / kick.sum(),
                cells=[cell(part, se, dt, r, [cf.SEED, i, j], P_ex, M, level, s["name"] in cf.ORACLE)
                       for j, r in enumerate(cf.GRID)])


def run(out_path):
    start = time.monotonic()
    baseline = BASELINE.read_bytes()
    res = dict(bead="mathgraph-zn2s", revision=subprocess.check_output(
        ["git", "-C", str(cf.ROOT), "rev-parse", "HEAD"], text=True).strip(),
        prereg_sha256=hashlib.sha256(PREREG.read_bytes()).hexdigest(),
        baseline_sha256=hashlib.sha256(baseline).hexdigest(), numpy=np.__version__,
        command=f"uv run python -m mathgraph.discovery.coherent_floor fermionic --out {out_path}",
        parameters=dict(D=cf.D, R=cf.R, SEED=cf.SEED, GRID=cf.GRID,
                        CHEM_ACC=cf.CHEM_ACC, NEUTRAL=cf.NEUTRAL), systems={})
    systems = res["systems"]
    try:
        if res["baseline_sha256"] != "71cad7093cbc19b3e013b20fd024a69f3b9a68a74ea7c43d1136412361e1ebcd":
            raise ValueError("f0ri hash mismatch")
        old = json.loads(baseline)["systems"]
        for i, name in enumerate(cf.ORACLE + cf.MAIN):
            systems[name] = measure(cf.load(name), i, old[name])
            print(name, f"{time.monotonic() - start:.0f}s", flush=True)
            if not all(cell_passed(c) for c in systems[name]["cells"]):
                raise ValueError(f"failed cell gate on {name}")
    except (AssertionError, ValueError) as exc:
        res["verdicts"] = dict(E0="KILL", reason=str(exc))
    else:
        de = [systems[m]["cells"][0]["dE_Mstar"] for m in cf.MAIN]
        res["verdicts"] = dict(E0="pass", H3=cf.selection_verdict(de), dE_Mstar=de)
    res["wall_seconds"] = time.monotonic() - start
    Path(out_path).write_text(json.dumps(res, indent=1, allow_nan=False) + "\n")
    return res

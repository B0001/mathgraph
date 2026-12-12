"""Fermionic-excitation qDRIFT, vacuum and HF partitions (mathgraph-zn2s and mathgraph-n1oc)."""
import ctypes
import hashlib
import itertools
import json
import math
import subprocess
import tempfile
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

from . import coherent_floor as cf

PREREG = cf.ROOT / "sandbox-handoffs/mathgraph-zn2s-prereg.md"
BASELINE = cf.ROOT / "results/mathgraph-f0ri.json"


@dataclass(frozen=True)
class Protocol:
    bead: str
    command: str
    prereg: Path
    arms: tuple[str, ...]
    primary: str


VACUUM = Protocol("mathgraph-zn2s", "fermionic", PREREG, ("V",), "V")
NORMAL = Protocol("mathgraph-n1oc", "normal", PREREG.with_name("mathgraph-n1oc-prereg.md"),
                  ("V", "NO", "V-off", "NO-off", "NO-eqL"), "NO")
ZN2S = BASELINE.with_name("mathgraph-zn2s.json")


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
    def __init__(self, s, basis, normal=False, off=False):
        # vacuum is the excluded scalar (the HF diagonal when normal=True).
        self.vacuum, coeffs = recover(s)
        if normal:
            shift, coeffs = normal_order(coeffs, s["hf_index"])
            self.vacuum += shift
        if off:
            self.vacuum = 0.
            coeffs = [t for t in coeffs if t[0] != t[1]]
            if not coeffs:
                raise ValueError("empty off-diagonal partition")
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


def step_length(part, dt, r):
    return math.ceil(r * (cf.D - 1) * (part.lam * dt)**2)


def cell(part, se, dt, r, seed, P_ex, M, level, oracle, n_walks=cf.R, *, length=None):
    """Compute the floor and the selection penalty with pooled walk probabilities."""
    L = length if length is not None else step_length(part, dt, r)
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
               added_by_level=np.bincount(level[added], minlength=int(level.max()) + 1).tolist(),
               lost_by_level=np.bincount(level[lost], minlength=int(level.max()) + 1).tolist(),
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


def describe(part, target, norb, level, h0):
    for t in part.terms:
        if sum(x < norb for x in t.creators) != sum(x < norb for x in t.annihilators):
            raise ValueError(f"spin-changing term {t.creators}, {t.annihilators}")
    err = np.max(np.abs(part.H + part.vacuum * np.eye(len(level)) - target))
    if not err <= 1e-9:
        raise ValueError(f"sector reconstruction error {err}")
    kick = np.zeros(len(level))
    for term in part.terms:
        a, b, _ = term.entries()
        kick[b[a == h0]] += abs(term.coeff)
    kick[h0] = 0
    return dict(lam=part.lam, n_terms=len(part.terms), vacuum=part.vacuum,
                reconstruction_max_error=err,
                singles_max_amplitude=float(np.max(np.abs(part.H[level == 1, h0]))),
                singles_kick_fraction=kick[level == 1].sum() / kick.sum())


def measure(s, i, baseline, protocol=VACUUM):
    """Verify the input, reconstruction, spin symmetry and common exact baseline before sampling."""
    if s["sha256"] != baseline["sha256"]:
        raise ValueError(f"input hash mismatch for {s['name']}")
    se = cf.sector_setup(s)
    dt = cf.check_system(s, se)
    S = s["sector"]
    ex = cf.sector_states(se, np.exp(-1j * np.outer(np.arange(cf.D) * dt, se["e"])))
    P_ex = np.mean(np.abs(ex)**2, axis=0)
    M = cf.m_star(se, P_ex)
    ref = baseline["cells"][0]
    exact_diff = abs(cf.top_m_error(se, P_ex, M) - ref["E_Mstar_error"]["exact"])
    if M != ref["M_star"] or not exact_diff <= 1e-9 or abs(dt - baseline["dt"]) > 1e-10:
        raise ValueError("f0ri baseline mismatch")

    level = np.bitwise_count(S ^ s["hf_index"]) // 2
    row = dict(sha256=s["sha256"], chem_revision=s["chem_revision"], sector_dim=len(S),
               dt=dt, exact_error_diff=exact_diff)
    parts = {"V": Partition(s, S)}
    if "NO" in protocol.arms:
        parts["NO"] = Partition(s, S, normal=True)
        parts["NO-eqL"] = parts["NO"]
    if "V-off" in protocol.arms:
        parts["V-off"] = Partition(s, S, off=True)
        parts["NO-off"] = Partition(s, S, normal=True, off=True)
        row["off_max_diff"] = np.max(np.abs(parts["V-off"].H - parts["NO-off"].H))
        if not row["off_max_diff"] <= 1e-9:
            raise ValueError("off-diagonal partitions disagree")
    H = se["H"]
    O = H - np.diag(H.diagonal())
    arms = {a: describe(parts[a], O if a.endswith("-off") else H,
                        s["num_spatial_orbitals"], level, se["h0"]) for a in protocol.arms}

    def score(a):
        return [cell(parts[a], se, dt, r, [cf.SEED, i, j], P_ex, M, level,
                     s["name"] in cf.ORACLE,
                     length=step_length(parts["V"], dt, r) if a == "NO-eqL" else None)
                for j, r in enumerate(cf.GRID)]

    if protocol == VACUUM:
        return dict(row, **arms["V"], cells=score("V"))
    # Each arm has private RNGs and walk buffers. Share read-only sector arrays.
    kernel()
    with ThreadPoolExecutor(max_workers=5) as pool:
        for a, cells in zip(protocol.arms, pool.map(score, protocol.arms)):
            arms[a]["cells"] = cells
    for a, arm in arms.items():
        for j, c in enumerate(arm["cells"]):
            c["dE_minus_V"] = c["dE_Mstar"] - arms["V"]["cells"][j]["dE_Mstar"]
            if a == "NO-off":
                c["dE_minus_V_off"] = c["dE_Mstar"] - arms["V-off"]["cells"][j]["dE_Mstar"]
    return dict(row, arms=arms)


def check_replay(cells, reference):
    for c, ref in zip(cells, reference, strict=True):
        diff = max(abs(c["dE_Mstar"] - ref["dE_Mstar"]),
                   *(abs(c["E_Mstar_error"][k] - ref["E_Mstar_error"][k])
                     for k in ("exact", "qdrift")))
        c["replay_max_error"] = diff
        if c["r"] != ref["r"] or c["L"] != ref["L"] or not diff <= 1e-12:
            raise ValueError(f"zn2s replay mismatch at r={c['r']}")


def decisions(systems, protocol):
    def shallow(name, arm):
        row = systems[name]
        return (row if protocol == VACUUM else row["arms"][arm])["cells"][0]

    de = [shallow(m, protocol.primary)["dE_Mstar"] for m in cf.MAIN]
    out = dict(E0="pass", H3=cf.selection_verdict(de), dE_Mstar=de)
    if protocol == NORMAL:
        out["predictions"] = {"not_harmful": out["H3"] != "harmful"}
        for name in ("h2o", "beh2"):
            v, no = shallow(name, "V"), shallow(name, "NO")
            out["predictions"][name] = dict(
                energy=no["dE_Mstar"] <= cf.NEUTRAL,
                singles=no["singles_mass"]["qdrift"] <= .01 * v["singles_mass"]["qdrift"])
    return out


def run(out_path, protocol=VACUUM):
    start = time.monotonic()
    baseline = BASELINE.read_bytes()
    res = dict(bead=protocol.bead, revision=subprocess.check_output(
        ["git", "-C", str(cf.ROOT), "rev-parse", "HEAD"], text=True).strip(),
        prereg_sha256=hashlib.sha256(protocol.prereg.read_bytes()).hexdigest(),
        baseline_sha256=hashlib.sha256(baseline).hexdigest(), numpy=np.__version__,
        command=f"uv run python -m mathgraph.discovery.coherent_floor {protocol.command} --out {out_path}",
        parameters=dict(D=cf.D, R=cf.R, SEED=cf.SEED, GRID=list(cf.GRID),
                        CHEM_ACC=cf.CHEM_ACC, NEUTRAL=cf.NEUTRAL), systems={})
    systems = res["systems"]
    try:
        if res["baseline_sha256"] != "71cad7093cbc19b3e013b20fd024a69f3b9a68a74ea7c43d1136412361e1ebcd":
            raise ValueError("f0ri hash mismatch")
        old = json.loads(baseline)["systems"]
        if protocol == NORMAL:
            recovery = PREREG.with_name("mathgraph-33ir-prereg.md").read_bytes()
            res["recovery_bead"] = "mathgraph-33ir"
            res["recovery_prereg_sha256"] = hashlib.sha256(recovery).hexdigest()
            if res["recovery_prereg_sha256"] != "89066e419aa978667d393ca15c1b1612119ac3189aca191b6141e1dc08fefdfb":
                raise ValueError("33ir recovery protocol mismatch")
            replay = ZN2S.read_bytes()
            res["zn2s_sha256"] = hashlib.sha256(replay).hexdigest()
            if res["zn2s_sha256"] != "c6344142aac7d7d488376013ea795c16ba9cf4fa28242d5028bbc0f3e838e419":
                raise ValueError("zn2s hash mismatch")
            zn2s = json.loads(replay)
            if hashlib.sha256(PREREG.read_bytes()).hexdigest() != zn2s["prereg_sha256"]:
                raise ValueError("zn2s protocol mismatch")
            if res["prereg_sha256"] != "42cac3087a5369a086dfc126da0363ca115a278693bffbb8a1ece766e4908d87":
                raise ValueError("n1oc protocol mismatch")
            if res["parameters"] != zn2s["parameters"]:
                raise ValueError("zn2s parameters mismatch")
        for i, name in enumerate(cf.ORACLE + cf.MAIN):
            row = systems[name] = measure(cf.load(name), i, old[name], protocol)
            print(name, f"{time.monotonic() - start:.0f}s", flush=True)
            if protocol == NORMAL:
                check_replay(row["arms"]["V"]["cells"], zn2s["systems"][name]["cells"])
            for a, arm in row.get("arms", {"V": row}).items():
                for c in arm["cells"]:
                    if not cell_passed(c) or (name in cf.ORACLE and "exact_dm" not in c):
                        raise ValueError(f"failed cell gate on {name} {a} r={c['r']}")
    except (AssertionError, ValueError) as exc:
        res["verdicts"] = dict(E0="KILL", reason=str(exc))
    else:
        res["verdicts"] = decisions(systems, protocol)
    res["wall_seconds"] = time.monotonic() - start
    Path(out_path).write_text(json.dumps(res, indent=1, allow_nan=False) + "\n")
    return res

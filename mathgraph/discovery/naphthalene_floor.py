"""Sparse qDRIFT measurements for mathgraph-qins and --partition both (mathgraph-13ph)."""
import argparse
import hashlib
import itertools
import json
import math
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from . import coherent_floor as cf, fermionic_floor as ff

GRID = (10, 25, 50, 100, 200)
PREREG = cf.ROOT / "sandbox-handoffs/mathgraph-qins-prereg.md"
PROTOCOL_SHA = "43c13e4751f456235e1f39d5a795d9a93eb10ce8c77ba58b6fbb53bb53284e15"
COMPARISON = cf.ROOT / "sandbox-handoffs/mathgraph-13ph-prereg.md"
COMPARISON_SHA = "3af9e3f720bc6507b23cf6557fc5c2c482a90dea2ac5ee26a2c08e439fdd1dea"
QINS_SHA = "203c167b93918d424659ffafca4f6fa0ff964e10c4fe3438c4f447a0948d8ad0"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def coefficients(h1, eri):
    """Spin lift of spatial integrals in chemists' notation, alpha on low bits."""
    n = len(h1)

    def coulomb(i, k, j, l):
        if i // n == k // n and j // n == l // n:
            return eri[i % n, k % n, j % n, l % n]
        return 0.

    for rank in (1, 2):
        labels = itertools.combinations(range(2*n), rank)
        for I, J in itertools.combinations_with_replacement(labels, 2):
            if rank == 1:
                i, k = I[0], J[0]
                c = h1[i % n, k % n] if i // n == k // n else 0.
            else:
                (i, j), (k, l) = I, J
                c = coulomb(i, k, j, l) - coulomb(i, l, j, k)
            if abs(c) > 1e-12:
                yield I, J, c


class SparsePartition(ff.Partition):
    """Reuse the zn2s walk kernel, avoiding dense H, U and long-lived term copies."""

    def __init__(self, terms, basis, n_bits):
        from scipy import sparse

        self.terms = terms
        weights = np.abs([term[2] for term in terms])
        self.lam = weights.sum()
        self.p = weights / self.lam
        dim = len(basis)
        pos = np.full(1 << n_bits, -1, dtype=np.int32)
        pos[basis] = np.arange(dim)
        self.K = np.zeros(dim)
        edges = []
        for (I, J, c, *masks), p in zip(terms, self.p):
            t = ff.excitation(I, J, c, basis, pos, *masks)
            self.K[t.src] += p
            if I != J:
                self.K[t.dst] += p
            edges.append(np.column_stack((t.src, t.dst, np.sign(c)*t.sign)).astype(np.int32))
        self.offset = np.cumsum([0] + list(map(len, edges)), dtype=np.int32)
        self.edges = np.concatenate(edges)
        del edges
        a, b, sign = self.edges.T
        value = np.repeat(weights, np.diff(self.offset)) * sign
        value[a == b] *= .5
        half = sparse.csr_matrix((value, (a, b)), shape=(dim, dim))
        self.H = half + half.T

    def mean(self, theta):
        from scipy.sparse import diags

        return (diags(1 - (1 - math.cos(theta)) * self.K)
                - 1j * math.sin(theta) / self.lam * self.H)

    def reachable(self, h0):
        """Include edges even when different draws cancel in H."""
        from scipy.sparse import csr_matrix
        from scipy.sparse.csgraph import connected_components

        a, b, _ = self.edges.T
        graph = csr_matrix((np.ones(len(a), bool), (a, b)), shape=self.H.shape)
        _, labels = connected_components(graph, directed=False)
        return np.flatnonzero(labels == labels[h0])


def lowest(H):
    from scipy.sparse.linalg import eigsh

    if H.shape[0] <= 4:
        e, v = np.linalg.eigh(H.toarray())
    else:
        start = np.random.default_rng(cf.SEED).normal(size=H.shape[0])
        e, v = eigsh(H, k=1, which="SA", v0=start, tol=1e-13)
    residual = np.linalg.norm(H @ v[:, 0] - e[0] * v[:, 0])
    require(residual < 1e-8, f"eigenpair residual {residual}")
    return e[0], v[:, 0], residual


def normal_partition(terms, basis, keep, H, n_bits):
    """Check the whole sector before using the same walk coordinates for both arms."""
    shift, normal = ff.normal_order(terms, int(basis[0]))
    part = SparsePartition(normal, basis, n_bits)
    diff = part.H - H
    diff.setdiag(diff.diagonal() + shift)
    error = float(abs(diff).sum(axis=1).max())
    require(error <= 1e-9, f"NO Hamiltonian row sum error {error}")
    reachable = part.reachable(0)
    require(np.isin(reachable, keep).all(), "NO escapes V component")
    stats = dict(terms=len(normal), lam=part.lam, scalar_shift=shift,
                 max_abs_row_sum_error=error, reachable=len(reachable))
    if len(keep) < len(basis):
        del part
        part = SparsePartition(normal, basis[keep], n_bits)
    return part, stats


@dataclass
class Sector:
    vacuum: SparsePartition
    pi: np.ndarray
    energy: float
    system: dict
    normal: SparsePartition | None
    full_H: object
    keep: np.ndarray


def setup(record, both=False):
    from .naphthalene_export import operator

    h1, eri = np.array(record["h1"]), np.array(record["eri"])
    require(h1.shape == (10, 10) and record["num_particles"] == [5, 5]
            and record["n_qubits"] == 20 and record["hf_index"] == 31775, "system")
    strings = np.flatnonzero(np.bitwise_count(np.arange(1024)) == 5)
    basis = ((strings[:, None] << 10) | strings).ravel()
    require(len(basis) == record["sector_dim"] == 63504 and basis[0] == record["hf_index"],
            "spin sector")
    terms = list(coefficients(h1, eri))
    part = SparsePartition(terms, basis, 20)
    v = np.random.default_rng([cf.SEED, 6]).normal(size=len(basis))
    v /= np.linalg.norm(v)
    diff = np.linalg.norm(part.H @ v - operator(h1, eri, (5, 5)) @ v)
    require(diff <= 1e-9, f"sector action discrepancy {diff}")
    energy, ground, residual = lowest(part.H)
    hf_diff = abs(part.H[0, 0] + record["energy_offset"] - record["hf_total_energy"])
    fci_diff = abs(energy + record["energy_offset"] - record["fci_total_energy"])
    require(max(hf_diff, fci_diff) <= 1e-8 and record["davidson_residual"] < 1e-8,
            f"HF/FCI check {hf_diff}, {fci_diff}, {record['davidson_residual']}")
    spectrum = record["spectrum"]
    require([x["particles"] for x in spectrum] == list(range(21))
            and all(x["residual"] < 1e-8 for x in spectrum), "Fock spectrum")
    lo = min(x["low"] for x in spectrum)
    hi = max(x["high"] for x in spectrum)
    keep = part.reachable(0)
    pi = ground[keep]**2
    require(abs(pi.sum()-1) < 1e-10, "ground state outside reachable component")
    out = dict(sector_dim=len(basis), reachable=len(keep), terms=len(terms), lam=part.lam,
               fock_min=lo, fock_max=hi, energy_offset=record["energy_offset"],
               hf_total_energy=record["hf_total_energy"], fci_total_energy=record["fci_total_energy"],
               hf_overlap_squared=record["hf_overlap_squared"], sparse_overlap_squared=pi[0],
               davidson_residual=record["davidson_residual"], fci_residual=residual,
               action_error=diff, hf_diff=hf_diff, fci_diff=fci_diff,
               max_spectrum_residual=max(x["residual"] for x in spectrum))
    full_H = part.H if both else None
    if len(keep) < len(basis):
        del part
        part = SparsePartition(terms, basis[keep], 20)
    normal = None
    if both:
        normal, out["NO"] = normal_partition(terms, basis, keep, full_H, 20)
    return Sector(part, pi, energy, out, normal, full_H, keep)


def exact_probabilities(H, dt, paper):
    from scipy.sparse.linalg import expm_multiply

    last = 3 if paper else 4
    hf = np.zeros(H.shape[0])
    hf[0] = 1
    # Center H to avoid evolving an irrelevant large scalar phase.
    states = expm_multiply(-1j * H, hf, start=0, stop=last*dt, num=last+1)
    probs = np.abs(states[int(paper):])**2
    error = abs(probs.sum(axis=1)-1).max()
    require(error <= 1e-9, f"exact norm error {error}")
    return probs.mean(axis=0), error


class Selection:
    def __init__(self, H, energy, exact):
        self.H = H
        self.energy = energy
        self.max_residual = 0.
        self.order = cf.top_indices(exact, len(exact))
        lo, hi = 1, len(self.order)
        if not hi or self.error(self.order) > cf.CHEM_ACC:
            raise ArithmeticError("undefined M*")
        while lo < hi:
            mid = (lo + hi) // 2
            if self.error(self.order[:mid]) <= cf.CHEM_ACC:
                hi = mid
            else:
                lo = mid+1
        self.M = lo
        self.exact_error = self.error(self.order[:lo])
        self.previous = self.error(self.order[:lo-1]) if lo > 1 else None
        require(self.exact_error <= cf.CHEM_ACC and
                (lo == 1 or self.previous > cf.CHEM_ACC), "M* bracket")

    def error(self, keep):
        e, _, residual = lowest(self.H[keep][:, keep])
        self.max_residual = max(self.max_residual, residual)
        return e - self.energy


class CartesianSelection(Selection):
    """Rank spin strings on a component but solve on their full sector square."""

    def __init__(self, full_H, energy, exact, component):
        self.size = math.isqrt(full_H.shape[0])
        require(self.size**2 == full_H.shape[0], "unequal spin sectors")
        self.component = component
        super().__init__(full_H, energy, self.weights(exact))

    def weights(self, probabilities):
        # Full sector indices have beta on rows and alpha on columns.
        joint = np.zeros(self.size**2)
        joint[self.component] = probabilities
        joint = joint.reshape(self.size, self.size)
        return (joint.sum(axis=0) + joint.sum(axis=1)) / 2

    def error(self, keep):
        return super().error((keep[:, None] * self.size + keep).ravel())

    def score(self, probabilities):
        order = cf.top_indices(self.weights(probabilities), self.size)
        chosen = order[:self.M]
        error = self.error(chosen)
        return dict(support=len(order), selected=len(chosen), dimension=len(chosen)**2,
                    common_with_exact=len(np.intersect1d(chosen, self.order[:self.M])),
                    error=error, dE=error - self.exact_error)


def angles(lam, dt, N, paper):
    return [lam * dt * k / N for k in ((1, 2, 3) if paper else (1,)*4)]


def coherent(part, theta, N, paper):
    hf = np.zeros(len(part.K), complex)
    hf[0] = 1
    states = [hf]
    for angle in theta:
        U = part.mean(angle)
        v = hf if paper else states[-1]
        for _ in range(N):
            v = U @ v
        states.append(v)
    return np.abs(states[int(paper):])**2


def sample(part, theta, draws, paper, pi):
    """One batch. The C kernel advances entire trajectories for the D1 schedule."""
    if paper:
        probs = np.stack([np.abs(part.states(angle, draws[:, k:k+1], 0)[:, 1])**2
                          for k, angle in enumerate(theta)], axis=1)
    else:
        probs = np.abs(part.states(theta[0], draws, 0))**2
    norm_error = abs(probs.sum(axis=2)-1).max()
    denominator = probs[:, int(not paper):].mean(axis=1) @ pi
    return probs.mean(axis=1), denominator, norm_error


def moments(part, theta, N, paper, pi, seed, R):
    rng = np.random.default_rng(seed)
    draws = rng.choice(len(part.p), size=(R, len(theta), N), p=part.p).astype(np.int32)
    ff.kernel()
    total = np.zeros(len(pi))
    squares = np.zeros(len(pi))
    denominators = []
    worst = 0.
    # Only small per-batch arrays survive the walk. Reduce in fixed walk order.
    with ThreadPoolExecutor(max_workers=4) as pool:
        for start in range(0, R, 64):
            batches = [pool.submit(sample, part, theta, draws[i:i+16], paper, pi)
                       for i in range(start, min(start+64, R), 16)]
            for future in batches:
                y, d, error = future.result()
                require(error <= 1e-9, f"walk norm error {error}")
                worst = max(worst, error)
                total += y.sum(axis=0)
                squares += (y*y).sum(axis=0)
                denominators.append(d)
    mean = total / R
    variance = np.maximum(0., (squares - total*mean)/(R-1))
    return mean, variance, np.concatenate(denominators), worst


def cell(part, pi, sel, dt, paper, j, R):
    N = GRID[j]
    seed = [cf.SEED, 6, int(paper), j]
    theta = angles(part.lam, dt, N, paper)
    coh = coherent(part, theta, N, paper)
    floor = coh.mean(axis=0)
    mc, var, den, norm_error = moments(part, theta, N, paper, pi, seed, R)
    # Unreachable entries have zero floor, mean and variance.
    slack = mc + cf.emp_bernstein(var, R, 1e-3 / 63504) - floor
    minimum = slack.min()
    if len(pi) < 63504:
        minimum = min(minimum, cf.emp_bernstein(0., R, 1e-3 / 63504))
    require(minimum >= 0, f"floor violation at N={N}, slack={minimum}")
    share = (coh[int(not paper):].mean(axis=0) @ pi) / den.mean()
    se = share * den.std(ddof=1) / math.sqrt(R) / den.mean()
    chosen = cf.top_indices(mc, sel.M)
    coh_chosen = cf.top_indices(floor, sel.M)
    errors = dict(exact=sel.exact_error, qdrift=sel.error(chosen),
                  coherent=sel.error(coh_chosen) if len(coh_chosen) else None)
    return dict(N=N, R=R, seed=seed, angles=theta,
                rotations=[N]*3 if paper else [k*N for k in range(5)],
                coherent_weight=coh.sum(axis=1).tolist(), coherent_share=share,
                coherent_share_se=se, denominator_mean=den.mean(),
                max_norm_error=norm_error, floor_min_slack=minimum, leakage=0.,
                support=dict(qdrift=int((mc > 1e-20).sum()), coherent=int((floor > 1e-20).sum())),
                selected=dict(qdrift=len(chosen), coherent=len(coh_chosen)),
                common_with_exact=len(np.intersect1d(chosen, sel.order[:sel.M])),
                E_Mstar_error=errors, dE_Mstar=errors["qdrift"] - sel.exact_error), mc


def decisions(c):
    de, rho = c["dE_Mstar"], c["coherent_share"]
    return dict(H2=("inconclusive" if c["coherent_share_se"] > .05 else
                    "incoherence-dominated" if rho < .2 else
                    "coherence-dominated" if rho > .5 else "mixed"),
                H3=("harmful" if de >= cf.CHEM_ACC else
                    "neutral-or-helpful" if de <= cf.NEUTRAL else "mixed"))


def comparison(v, no):
    if no <= v - cf.CHEM_ACC or (no <= cf.NEUTRAL and v >= cf.CHEM_ACC):
        return "NO helps"
    if no >= v + cf.CHEM_ACC:
        return "NO hurts"
    return "no difference"


def schedule(sector, dt, paper, baseline=None):
    part, pi, energy = sector.vacuum, sector.pi, sector.energy
    exact, error = exact_probabilities(part.H, dt, paper)
    sel = Selection(part.H, energy, exact)
    oracle = cf.top_indices(pi, sel.M)
    result = dict(dt=dt, times=[k * dt for k in (range(1, 4) if paper else range(5))],
                  M_star=sel.M, preceding_error=sel.previous, exact_error=sel.exact_error,
                  exact_norm_error=error, exact_support=len(sel.order),
                  ground_error=sel.error(oracle), ground_selected=len(oracle))
    if sector.normal is not None:
        strings = CartesianSelection(sector.full_H, energy, exact, sector.keep)
        cells = []
        for j, N in enumerate(GRID):
            v, p_v = cell(part, pi, sel, dt, paper, j, cf.R)
            reference = baseline["cells"][j]
            require(v == reference, f"qins mismatch at N={N}, paper={paper}: "
                    f"{[k for k in v if v[k] != reference.get(k)]}")
            no, p_no = cell(sector.normal, pi, sel, dt, paper, j, cf.R)
            sv, sn = strings.score(p_v), strings.score(p_no)
            cells.append(dict(N=N, V=v, NO=no, strings=dict(V=sv, NO=sn),
                              H3_str=comparison(sv["dE"], sn["dE"]),
                              H3_det=comparison(v["dE_Mstar"], no["dE_Mstar"])))
            print("paper" if paper else "D1", N, "both checked", flush=True)
        result["strings"] = dict(m_star=strings.M, preceding_error=strings.previous,
                                 exact_error=strings.exact_error, exact_support=len(strings.order),
                                 max_selected_residual=strings.max_residual)
        return dict(result, cells=cells, max_selected_residual=sel.max_residual)
    for R in (cf.R, 2*cf.R):
        cells = []
        for j, N in enumerate(GRID):
            cells.append(cell(part, pi, sel, dt, paper, j, R)[0])
            print("paper" if paper else "D1", N, R, "checked", flush=True)
        if cells[0]["coherent_share_se"] <= .05 or R == 2*cf.R:
            break
        result["first_attempt"] = cells
    return dict(result, cells=cells, max_selected_residual=sel.max_residual)


def run(out, partition="V"):
    import scipy
    from .naphthalene_export import INPUT

    start = time.monotonic()
    raw = INPUT.read_bytes()
    result = dict(bead="mathgraph-qins", revision=subprocess.check_output(
        ["git", "-C", str(cf.ROOT), "rev-parse", "HEAD"], text=True).strip(),
        prereg_sha256=hashlib.sha256(PREREG.read_bytes()).hexdigest(),
        input_sha256=hashlib.sha256(raw).hexdigest(), numpy=np.__version__, scipy=scipy.__version__,
        command=f"python -m mathgraph.discovery.naphthalene_floor --out {out}",
        parameters=dict(grid=GRID, R=cf.R, delta=.001, chemical_accuracy=cf.CHEM_ACC,
                        neutral=cf.NEUTRAL, units="Ha", coefficient_cutoff=1e-12))
    require(result["prereg_sha256"] == PROTOCOL_SHA, "protocol changed")
    both = partition == "both"
    if both:
        raw_qins = (cf.ROOT / "results/mathgraph-qins.json").read_bytes()
        result.update(bead="mathgraph-13ph", qins_sha256=hashlib.sha256(raw_qins).hexdigest(),
                      qins_prereg_sha256=PROTOCOL_SHA,
                      prereg_sha256=hashlib.sha256(COMPARISON.read_bytes()).hexdigest(),
                      command=f"python -m mathgraph.discovery.naphthalene_floor --partition both --out {out}")
        require(result["prereg_sha256"] == COMPARISON_SHA, "comparison protocol changed")
        require(result["qins_sha256"] == QINS_SHA, "qins baseline changed")
        baseline = json.loads(raw_qins)
        require(result["input_sha256"] == baseline["input_sha256"], "qins input changed")
    record = json.loads(raw)
    result["export"] = {k: record[k] for k in ("revision", "name", "basis", "pyscf", "source")}
    try:
        sector = setup(record, both)
        system = result["system"] = sector.system
        dt = math.pi / (system["fock_max"] - system["fock_min"])
        print("sector checked", flush=True)
        for name, step in (("D1", dt), ("paper", 1.)):
            result[name] = schedule(sector, step, name == "paper", baseline[name] if both else None)
    except ValueError as exc:
        result["verdicts"] = dict(E0="KILL", reason=str(exc))
    except ArithmeticError as exc:
        result["verdicts"] = dict(E0="inconclusive", reason=str(exc))
    else:
        if both:
            shallow = {name: result[name]["cells"][0] for name in ("D1", "paper")}
            result["verdicts"] = dict(
                E0="pass", qins_cells_exact=2*len(GRID), H3_str=shallow["paper"]["H3_str"],
                determinant_predictions_met={k: bool(c["NO"]["dE_Mstar"] < c["V"]["dE_Mstar"])
                                             for k, c in shallow.items()})
        else:
            result["verdicts"] = dict(E0="pass", D1=decisions(result["D1"]["cells"][0]),
                                      paper=decisions(result["paper"]["cells"][0]))
    result["wall_seconds"] = time.monotonic() - start
    with out.open("x") as f:
        json.dump(result, f, indent=2, allow_nan=False)
        f.write("\n")
    print(result["verdicts"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--partition", choices=("V", "both"), default="V")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError(args.out)
    run(args.out, args.partition)

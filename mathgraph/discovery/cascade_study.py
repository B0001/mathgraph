"""Cascade equivalence and sign blindness of qDRIFT selection (mathgraph-1qqh).

Protocol: sandbox-handoffs/mathgraph-1qqh-prereg.md. Run in the qins isolated environment (scipy, pyscf)
and repeat until it prints COMPLETE; every simulated and scored cell is checkpointed under --cache:

    python -m mathgraph.discovery.cascade study --out results/mathgraph-1qqh.json
"""
import copy
import hashlib
import json
import math
import os
import resource
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Callable

import numpy as np

from . import cascade as cs, coherent_floor as cf, fermionic_floor as ff, naphthalene_floor as nf, verify_cascade as vc

SEED = 20261213
PREREG = cf.ROOT / "sandbox-handoffs/mathgraph-1qqh-prereg.md"
PREREG_SHA = "b8d807bb60e3cc32729a0f5f7b26bddf921d6e83918985f79cc7e3e461d69689"
SYSTEMS = {
    "naphthalene_cas1010": "ead68ac98c510ccdbea856ec58ff9a8feda0f18a6d5f749f44f60afa9e80646b",
    "h2o": "1f994d0ca2ef7b23c2ae15b82388adfe9fef825364e126ac2f2fd2bf7237fdd2",
    "beh2": "edff82430de069ce5c9243e5bc2c7ac411bab18fe7a8a4068171e0f693f20e71",
    "h6_chain_r2.0": "9115a13eacbbc1a3ec6e685616f55d6ffbdb41512e2083f7463b030705cf43ef",
    "n2_cas66_r1.6": "a11cf222b3f939922d0ee5ac4dba802959b0443a7aa227568c88504d0f56a6b2",
    "h2o_cas44": "bc5c5808ff518436a92e5f9454927f68a4d03ca6ffb6bdc233421f6be8ef830b",
    "h4_chain_r1.5": "5b3b9acd05261c02ddae1df7d31fbba3df0cb10d9c7a38bc778f9cfeddbf8cf5",
}
NAPH = "naphthalene_cas1010"
IBM, IBM_SHA = "naphthalene_cas1010_ibm_groups", "9cc4e3e758fe5dafae9527676ac738abe390d808520e785390d7b0bc98f1658f"
NS, KS, R1, R2 = (5, 10, 15, 20, 25), (1, 2, 3), 2000, 4000
D1_NAPH = (10, 25, 50, 100, 200)
FIG7, FIG7_R, SHOTS = (5, 20, 50), 500, 512
SCRAMBLES = (1, 2, 3)
TOL = 1e-12
BUDGET_SECONDS, BUDGET_RSS = 8 * 3600, 8e9
WORKERS = 6
QINS_PAPER = dict(M=2324, m=131)
QINS_D1 = dict(M=2625, m=131)


# Partitions (numpy only, so worker processes can rebuild them cheaply).

def rails_or_touched(term, creatable, annihilable):
    """cascade.rails; a term without rails (an NO projector) needs a touched spectator."""
    I, J, _, n, h = term
    if not I and not J:
        return bool(cs.bits((*n, *h)) & creatable & annihilable)
    return cs.rails(term, creatable, annihilable)


def intersects_both(term, creatable, annihilable):
    """The public qiskit-fermions rule: support meets the known-unoccupied and known-occupied sets."""
    support = cs.bits(term[0])
    return bool(support & creatable) and bool(support & annihilable)


def string_action(actions):
    """(mask, f) with f(x) = sign of the ladder string on |x> (0 if it annihilates x); rightmost acts first."""
    mask = 0
    for _, m in actions:
        mask ^= 1 << m

    def f(x):
        y = np.array(x, dtype=np.int64)
        ok = np.ones(y.shape, bool)
        parity = np.zeros(y.shape, np.int64)
        for dagger, m in reversed(actions):
            ok &= (y >> m & 1) == (0 if dagger else 1)
            parity ^= np.bitwise_count(y & ((1 << m) - 1)).astype(np.int64)
            y ^= 1 << m
        return np.where(ok, 1 - 2 * (parity & 1), 0)

    return mask, f


def group_term(strings, coeffs):
    """Single-mask Term for sum_t coeffs[t] * string_t."""
    acts = [(*string_action(a), c) for a, c in zip(strings, coeffs)]
    masks = {m for m, _, _ in acts} - {0}
    if len(masks) > 1:
        raise ValueError(f"group mixes masks {sorted(masks)}")
    mask = masks.pop() if masks else 0

    def part(diagonal):
        chosen = [(f, c) for m, f, c in acts if (m == 0) == diagonal]
        if not chosen:
            return cs._zero
        return lambda x: sum(c * f(x) for f, c in chosen).astype(complex)

    return cs.Term(mask, part(True), part(False))


@dataclass
class Part:
    terms: list          # (I, J, c, n, h); IBM groups as (support, (), weight, (), ())
    gens: list           # sign-reduced generators sigma_j g_j
    neg: list            # their negatives
    lam: float
    accept: Callable
    eps: dict            # scramble seed -> +-1 per term (1 on diagonal terms)


def make_part(i, q, terms, gens, accept):
    off = np.array([g.mask != 0 for g in gens])
    eps = {}
    for s in SCRAMBLES:
        u = np.random.default_rng([SEED, i, 0, 10 * q + s]).integers(0, 2, size=len(terms))
        eps[s] = np.where(off, 1 - 2 * u, 1)
    return Part(terms, gens, [-g for g in gens], float(np.abs([t[2] for t in terms]).sum()), accept, eps)


@lru_cache(maxsize=None)
def light(name):
    i = list(SYSTEMS).index(name)
    if name == NAPH:
        rec = json.loads((cf.DATA / f"{name}.json").read_text())
        strings = np.flatnonzero(np.bitwise_count(np.arange(1024)) == 5)
        basis = ((strings[:, None] << 10) | strings).ravel()   # the qins sector order, HF first
        n, F, vacuum = 20, int(rec["hf_index"]), 0.
        coeffs = list(nf.coefficients(np.array(rec["h1"]), np.array(rec["eri"])))
    else:
        s = cf.load(name)
        basis, n, F = s["sector"], int(s["n_qubits"]), int(s["hf_index"])
        vacuum, coeffs = ff.recover(s)
    v = [(I, J, c, (), ()) for I, J, c in coeffs]
    shift, no = ff.normal_order(coeffs, F)
    parts = {"V": make_part(i, 0, v, [cs.fermion(I, J, np.sign(c)) for I, J, c, *_ in v], rails_or_touched),
             "NO": make_part(i, 1, no, [cs.fermion(I, J, np.sign(c), a, b) for I, J, c, a, b in no],
                             rails_or_touched)}
    if name == NAPH:
        groups = json.loads((cf.DATA / f"{IBM}.json").read_text())["groups"]
        terms = [(tuple(sorted({m for a, _ in g["terms"] for _, m in a})), (), g["weight"], (), ())
                 for g in groups]
        gens = [group_term([a for a, _ in g["terms"]], [float(np.sign(c)) for _, c in g["terms"]])
                for g in groups]
        parts["IBM"] = make_part(i, 2, terms, gens, intersects_both)
    pos = np.full(1 << n, -1, np.int64)
    pos[basis] = np.arange(len(basis))
    return dict(i=i, n=n, F=F, basis=basis, pos=pos, parts=parts, vacuum=vacuum, coeffs=coeffs,
                no_shift=shift, level=np.bitwise_count(basis ^ F) // 2)


# Cells.

def cells():
    """Every cell in registered order: (kind, system, j, spec)."""
    out = []
    for name in SYSTEMS:
        j = 1
        for pname in ("V", "NO", "IBM") if name == NAPH else ("V", "NO"):
            for rule in ("plain", "effective"):
                for N in NS:
                    out.append(("S1", name, j, dict(partition=pname, rule=rule, N=N)))
                    j += 1
    for name in SYSTEMS:
        grid = D1_NAPH if name == NAPH else cf.GRID
        out += [("S2", name, 101 + g, dict(grid=x)) for g, x in enumerate(grid)]
    out += [("F7", NAPH, 201 + g, dict(N=N)) for g, N in enumerate(FIG7)]
    return out


def stem(kind, name, j):
    return f"{kind}-{list(SYSTEMS).index(name)}-{j}"


def circuit(steps, F, pos, law=False):
    x, v = cs.evolve(steps, F, law)
    idx = pos[x]
    if (idx < 0).any():
        raise ValueError("a circuit left the sector")
    return idx, (v if law else cs.abs2(v))


def save_npz(path, **arrays):
    tmp = path.with_name(path.stem + ".tmp.npz")
    np.savez(tmp, **arrays)
    tmp.replace(path)


def save_json(path, obj):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, indent=1, allow_nan=False) + "\n")
    tmp.replace(path)


def simulate_s1(name, j, spec, cache):
    """Exact P, C, P'_s on shared draws, then fresh-draw P2 (all pooled over k and circuits)."""
    t0 = time.monotonic()
    L = light(name)
    part, F, pos, i = L["parts"][spec["partition"]], L["F"], L["pos"], L["i"]
    accept = part.accept if spec["rule"] == "effective" else None
    N, dim = spec["N"], len(L["basis"])
    P, C, P2, S = np.zeros(dim), np.zeros(dim), np.zeros(dim), np.zeros((len(SCRAMBLES), dim))
    bad, norm, law = 0, 0., 0.
    rng = np.random.default_rng([SEED, i, j, 0])
    for _ in range(R1):
        for k in KS:
            d = cs.draw(part.terms, N, rng, F, accept)
            theta = k * part.lam / N
            steps = [(part.gens[q], theta) for q in d]
            idx, p = circuit(steps, F, pos)
            P[idx] += p
            norm = max(norm, abs(p.sum() - 1))
            idx, c = circuit(steps, F, pos, law=True)
            C[idx] += c
            law = max(law, abs(c.sum() - 1))
            bad += cs.structure(steps, F)[2] > 0
            for a, s in enumerate(SCRAMBLES):
                e = part.eps[s]
                idx, p = circuit([(part.neg[q] if e[q] < 0 else part.gens[q], theta) for q in d], F, pos)
                S[a, idx] += p
                norm = max(norm, abs(p.sum() - 1))
    rng = np.random.default_rng([SEED, i, j, 4])
    for _ in range(R1):
        for k in KS:
            d = cs.draw(part.terms, N, rng, F, accept)
            idx, p = circuit([(part.gens[q], k * part.lam / N) for q in d], F, pos)
            P2[idx] += p
            norm = max(norm, abs(p.sum() - 1))
    n = len(KS) * R1
    meta = dict(pr_nu_positive=bad / n, max_norm_error=norm, max_law_error=law, lam=part.lam,
                theta=[k * part.lam / N for k in KS], seconds=time.monotonic() - t0)
    save_npz(cache / f"{stem('S1', name, j)}.npz", P=P / n, C=C / n, S=S / n, P2=P2 / n,
             meta=json.dumps(meta))
    return stem("S1", name, j), meta["seconds"]


def simulate_f7(name, j, spec, cache):
    """Fig. 7 arm: exact pooled laws and 512 shots per circuit and arm (P, C, P'_1..3)."""
    t0 = time.monotonic()
    L = light(name)
    part, F, pos, i = L["parts"]["V"], L["F"], L["pos"], L["i"]
    N, dim = spec["N"], len(L["basis"])
    exact, counts = np.zeros((5, dim)), np.zeros((5, dim), np.int64)
    norm, law = 0., 0.
    rng, shots = np.random.default_rng([SEED, i, j, 0]), np.random.default_rng([SEED, i, j, 5])
    for _ in range(FIG7_R):
        for k in KS:
            d = cs.draw(part.terms, N, rng, F)
            theta = k * part.lam / N
            steps = [(part.gens[q], theta) for q in d]
            arms = [circuit(steps, F, pos), circuit(steps, F, pos, law=True)]
            for s in SCRAMBLES:
                e = part.eps[s]
                arms.append(circuit([(part.neg[q] if e[q] < 0 else part.gens[q], theta) for q in d], F, pos))
            for a, (idx, p) in enumerate(arms):
                if a == 1:
                    law = max(law, abs(p.sum() - 1))
                else:
                    norm = max(norm, abs(p.sum() - 1))
                exact[a, idx] += p
                counts[a, idx] += shots.multinomial(SHOTS, p / p.sum())
    meta = dict(max_norm_error=norm, max_law_error=law, seconds=time.monotonic() - t0)
    save_npz(cache / f"{stem('F7', name, j)}.npz", exact=exact / (len(KS) * FIG7_R), counts=counts,
             meta=json.dumps(meta))
    return stem("F7", name, j), meta["seconds"]


def worker(task):
    kind, name, j, spec, cache = task
    return (simulate_s1 if kind == "S1" else simulate_f7)(name, j, spec, Path(cache))


def chain(a, b, w, dim, h0, theta, L, steps=cf.D):
    """Pooled K^{kL} e_F, k = 0..steps-1: hop along each off-diagonal edge a <-> b w.p. w sin^2 theta."""
    s2 = math.sin(theta) ** 2
    stay = 1 - s2 * (np.bincount(a, w, minlength=dim) + np.bincount(b, w, minlength=dim))
    v = np.zeros(dim)
    v[h0] = 1
    pooled = v.copy()
    for _ in range(steps - 1):
        for _ in range(L):
            v = stay * v + s2 * (np.bincount(b, w * v[a], minlength=dim) + np.bincount(a, w * v[b], minlength=dim))
        pooled += v
    return pooled / steps


def tv(p, q):
    return float(.5 * np.abs(p - q).sum())


# Scoring context (scipy, pyscf checks).

class DenseSelection(nf.Selection):
    def error(self, keep):
        return float(np.linalg.eigvalsh(self.H[np.ix_(keep, keep)])[0] - self.energy)


class Context:
    def __init__(self, name):
        L = light(name)
        self.name, self.L, self.i, self.F, self.basis, self.level = name, L, L["i"], L["F"], L["basis"], L["level"]
        self.dim, self.h0 = len(self.basis), int(np.flatnonzero(self.basis == self.F)[0])
        v5 = L["parts"]["V"].terms
        self.gates, self.info = {}, {}
        raw = (cf.DATA / f"{name}.json").read_bytes()
        self.gates["input_sha256"] = hashlib.sha256(raw).hexdigest() == SYSTEMS[name]
        self.spart = nf.SparsePartition(v5, self.basis, L["n"])
        if name == NAPH:
            sector = nf.setup(json.loads(raw), both=True)
            self.info = sector.system
            self.H, self.energy, self.component = sector.full_H, sector.energy, sector.keep
            self.qins_part = sector.vacuum
            self.gates["partition_reconstruction"] = (abs(self.spart.H - self.H).max() <= 1e-9
                                                      and sector.system["NO"]["max_abs_row_sum_error"] <= 1e-9)
            self.pi = np.zeros(self.dim)
            self.pi[self.component] = sector.pi
            self.dt = math.pi / (self.info["fock_max"] - self.info["fock_min"])
            self.ibm_checks()
        else:
            s = cf.load(name)
            self.se = se = cf.sector_setup(s)
            self.dt = cf.check_system(s, se)         # asserts FCI, HF and dt against the export
            eye = np.eye(self.dim)
            no = nf.SparsePartition(L["parts"]["NO"].terms, self.basis, L["n"])
            recon = max(np.abs(self.spart.H.toarray() + L["vacuum"] * eye - se["H"]).max(),
                        np.abs(no.H.toarray() + (L["vacuum"] + L["no_shift"]) * eye - se["H"]).max())
            self.info = dict(sector_dim=self.dim, reconstruction_max_error=float(recon),
                             max_imag=float(np.abs(se["H"].imag).max()))
            self.gates["partition_reconstruction"] = recon <= 1e-9 and self.info["max_imag"] <= 1e-12
            self.H, self.energy = se["H"].real.copy(), float(se["e"][0])
        self.info.update(n=L["n"], dt=self.dt, lam={k: p.lam for k, p in L["parts"].items()},
                         terms={k: len(p.terms) for k, p in L["parts"].items()})
        self.scrambled = {s: self.scramble(s) for s in SCRAMBLES}
        self.sel, self.strings, self.exact = {}, {}, {}
        for sched in ("S1", "S2"):
            X = self.evolve(self.H, sched)
            self.exact[sched] = X
            self.sel[sched] = (nf.Selection if name == NAPH else DenseSelection)(self.H, self.energy, X)
            if name == NAPH:
                self.strings[sched] = nf.CartesianSelection(self.H, self.energy, X, np.arange(self.dim))
        if name == NAPH:
            self.gates["M_star_matches_qins_13ph"] = (
                (self.sel["S1"].M, self.strings["S1"].M) == (QINS_PAPER["M"], QINS_PAPER["m"])
                and (self.sel["S2"].M, self.strings["S2"].M) == (QINS_D1["M"], QINS_D1["m"]))
        else:
            n1oc = json.loads((cf.ROOT / "results/mathgraph-n1oc.json").read_text())
            self.gates["M_star_matches_n1oc"] = (
                self.sel["S2"].M == n1oc["systems"][name]["arms"]["V"]["cells"][0]["M_star"])
        self.controls = {sched: self.control(sched) for sched in ("S1", "S2")}

    def scramble(self, s):
        """Sector H'_s (V partition with scrambled off-diagonal signs) and the walk partition for it."""
        part = self.L["parts"]["V"]
        terms = [(I, J, e * c, n, h) for (I, J, c, n, h), e in zip(part.terms, part.eps[s])]
        H = nf.SparsePartition(terms, self.basis, self.L["n"]).H
        walk = copy.copy(self.spart)
        walk.edges = self.spart.edges.copy()
        walk.edges[:, 2] *= np.repeat(part.eps[s], np.diff(self.spart.offset)).astype(np.int32)
        return H if self.name == NAPH else H.toarray() + self.L["vacuum"] * np.eye(self.dim), walk

    def evolve(self, H, sched):
        """Exact pooled probabilities: t = 1, 2, 3 (S1) or k dt, k = 0..4 (S2)."""
        if self.name == NAPH:
            return nf.exact_probabilities(H, 1. if sched == "S1" else self.dt, sched == "S1")[0]
        times = np.array(KS, float) if sched == "S1" else np.arange(cf.D) * self.dt
        if H is self.H:      # the n1oc route for the reference ranking
            e, V, gamma = self.se["e"], self.se["V"], self.se["gamma"]
        else:
            e, V = np.linalg.eigh(H)
            gamma = V[self.h0].conj()
        return np.mean(np.abs((V @ (np.exp(-1j * np.outer(times, e)) * gamma).T).T) ** 2, axis=0)

    def score(self, sched, arms):
        sel, out = self.sel[sched], {}
        for name, v in arms.items():
            chosen = cf.top_indices(v, sel.M)
            row = dict(det_e=sel.error(chosen), det_selected=len(chosen), support=int((v > 1e-20).sum()),
                       singles=float(v[self.level == 1].sum()))
            if sched in self.strings:
                sc = self.strings[sched].score(v)
                row.update(str_e=sc["error"], str_selected=sc["selected"])
            out[name] = row
        return out

    def control(self, sched):
        X = self.exact[sched]
        ref = self.score(sched, dict(X=X))["X"]
        out = dict(M_star=self.sel[sched].M, exact_error=self.sel[sched].exact_error,
                   preceding_error=self.sel[sched].previous, X=ref, scrambles=[])
        if sched in self.strings:
            st = self.strings[sched]
            out.update(m_star=st.M, string_exact_error=st.exact_error, string_preceding_error=st.previous)
        for s in SCRAMBLES:
            Xs = self.evolve(self.scrambled[s][0], sched)
            row = self.score(sched, dict(Xs=Xs))["Xs"]
            row.update(s=s, tv=tv(X, Xs), det_dE=row["det_e"] - ref["det_e"])
            if "str_e" in row:
                row["str_dE"] = row["str_e"] - ref["str_e"]
            out["scrambles"].append(row)
        return out

    def ibm_checks(self):
        """Every group single-mask (enforced on build) and Hermitian; true coefficients rebuild H."""
        groups = json.loads((cf.DATA / f"{IBM}.json").read_bytes())
        self.gates["ibm_input_sha256"] = hashlib.sha256((cf.DATA / f"{IBM}.json").read_bytes()).hexdigest() == IBM_SHA
        x, pos = self.basis, self.L["pos"]
        v = np.random.default_rng([SEED, 0, 0, 99]).normal(size=self.dim)
        v /= np.linalg.norm(v)
        out, herm = np.zeros(self.dim, complex), 0.
        for g, sign_term in zip(groups["groups"], self.L["parts"]["IBM"].gens):
            t = group_term([a for a, _ in g["terms"]], [c for _, c in g["terms"]])
            for term in (t, sign_term):
                d = term.d(x)
                herm = max(herm, np.abs(np.imag(d)).max())
                if term.mask:
                    o = term.o(x)
                    herm = max(herm, np.abs(o - np.conj(term.o(x ^ term.mask))).max())
            out += t.d(x) * v
            if t.mask:
                o = t.o(x)
                nz = o != 0
                dst = pos[x[nz] ^ t.mask]
                if (dst < 0).any():
                    raise ValueError("IBM group leaves the sector")
                np.add.at(out, dst, o[nz] * v[nz])
        err = float(np.linalg.norm(out - self.spart.H @ v))
        self.info["ibm"] = dict(groups=len(groups["groups"]), lam=self.L["parts"]["IBM"].lam,
                                max_hermiticity_error=float(herm), reconstruction_error=err)
        self.gates["ibm_groups"] = herm <= 1e-12 and err <= 1e-9

    def walks(self, L, theta, j):
        """S2 P, P'_s on shared draws and fresh-draw P2, with the dense sector kernel."""
        ff.kernel()
        sets = [(0, None)] + [(0, s) for s in SCRAMBLES] + [(4, None)]
        rows = 16 if self.dim > 10000 else 64

        def run(spec):
            s, sc = spec
            part = self.spart if sc is None else self.scrambled[sc][1]
            rng = np.random.default_rng([SEED, self.i, j, s])
            acc, worst = np.zeros(self.dim), 0.
            for start in range(0, R2, rows):
                draws = rng.choice(len(self.spart.p), size=(min(rows, R2 - start), cf.D - 1, L), p=self.spart.p)
                probs = np.abs(part.states(theta, draws, self.h0)) ** 2
                worst = max(worst, float(np.abs(probs.sum(axis=2) - 1).max()))
                acc += probs.mean(axis=1).sum(axis=0)
            return acc / R2, worst

        with ThreadPoolExecutor(max_workers=len(sets)) as pool:
            return list(pool.map(run, sets))

    def simulate_s2(self, j, spec, cache):
        t0 = time.monotonic()
        part = self.spart
        L = spec["grid"] if self.name == NAPH else ff.step_length(part, self.dt, spec["grid"])
        theta = part.lam * self.dt / L
        (P, e0), *scr, (P2, e4) = self.walks(L, theta, j)
        a, b, sign = part.edges.T
        w = np.repeat(part.p, np.diff(part.offset))
        off = a != b
        C = chain(a[off], b[off], w[off], self.dim, self.h0, theta, L)
        meta = dict(L=int(L), theta=theta, actual_r=L / ((cf.D - 1) * (part.lam * self.dt) ** 2),
                    max_norm_error=max(e0, e4, *(e for _, e in scr)), seconds=time.monotonic() - t0)
        save_npz(cache / f"{stem('S2', self.name, j)}.npz", P=P, C=C, S=np.array([p for p, _ in scr]), P2=P2,
                 meta=json.dumps(meta))


def endpoints(ctx, sched, P, C, S, P2):
    arms = dict(P=P, C=C, P2=P2, **{f"S{s}": S[a] for a, s in enumerate(SCRAMBLES)})
    sc = ctx.score(sched, arms)
    out = dict(E1=tv(P, C), tv_S=[tv(P, x) for x in S], noise_tv=tv(P, P2), arms=sc)
    out["E2"] = max(out["tv_S"])
    for level in ("det", "str"):
        if f"{level}_e" in sc["P"]:
            out[f"{level}_dE_C"] = sc["C"][f"{level}_e"] - sc["P"][f"{level}_e"]
            out[f"{level}_dE_S"] = [sc[f"S{s}"][f"{level}_e"] - sc["P"][f"{level}_e"] for s in SCRAMBLES]
            out[f"{level}_dE_P2"] = sc["P2"][f"{level}_e"] - sc["P"][f"{level}_e"]
        else:
            out[f"{level}_dE_C"] = None
    return out


def score_cell(ctx, kind, j, spec, cache):
    raw = np.load(cache / f"{stem(kind, ctx.name, j)}.npz")
    meta = json.loads(str(raw["meta"]))
    row = dict(kind=kind, system=ctx.name, j=j, **spec, **meta)
    if kind == "F7":
        row.update(fig7(ctx, raw["exact"], raw["counts"]))
        return row
    sched = "S1" if kind == "S1" else "S2"
    row.update(endpoints(ctx, sched, raw["P"], raw["C"], raw["S"], raw["P2"]))
    if kind == "S1":
        row["N_over_n"] = spec["N"] / ctx.L["n"]
        row["R"] = R1
        row["bound_ok"] = bool(max(row["E1"], *row["tv_S"]) <= row["pr_nu_positive"] + TOL)
    else:
        row["R"] = R2
    return row


def fig7(ctx, exact, counts):
    from scipy.stats import spearmanr

    comp = ctx.component
    amp = np.sqrt(ctx.pi)
    order = comp[np.lexsort((comp, -amp[comp]))]
    top = order[:1000]
    total = len(KS) * FIG7_R * SHOTS
    x = np.log10(np.arange(1, 1001))
    out = {}
    for a, name in enumerate(("P", "C", "S1", "S2", "S3")):
        row = {}
        for label, v in (("shots", counts[a] / total), ("exact", exact[a])):
            row[label] = dict(rho_component=float(spearmanr(v[comp], amp[comp]).statistic),
                              rho_top1000=float(spearmanr(v[top], amp[top]).statistic),
                              slope_top1000=float(np.polyfit(x, np.log10(v[top] + 1 / total), 1)[0]),
                              mass_top1000=float(v[top].sum()))
        out[name] = row
    out["total_shots"] = total
    out["tv_exact"] = {name: tv(exact[0], exact[a]) for a, name in enumerate(("P", "C", "S1", "S2", "S3")) if a}
    return out


def reproduces(f7):
    """At N = 50: within 0.05 in top-1000 rho and 10% in slope of P (shot frequencies)."""
    big = next(c for c in f7 if c["N"] == 50)
    p = big["P"]["shots"]
    return {a: bool(abs(big[a]["shots"]["rho_top1000"] - p["rho_top1000"]) <= .05
                    and abs(big[a]["shots"]["slope_top1000"] - p["slope_top1000"]) <= .1 * abs(p["slope_top1000"]))
            for a in ("C", "S1", "S2", "S3")}


# E0 replay of one qins cell.

def qins_replay(ctx):
    """cascade.py vs the fermionic_walk.c kernel on the qins V paper-timing N = 10 draws."""
    part, keep = ctx.qins_part, ctx.component
    cpos = np.full(1 << 20, -1, np.int64)
    cpos[ctx.basis[keep]] = np.arange(len(keep))
    gens = ctx.L["parts"]["V"].gens
    if [t[:3] for t in ctx.L["parts"]["V"].terms] != list(nf.coefficients(*ctx_integrals())):
        raise ValueError("term order")
    draws = np.random.default_rng([cf.SEED, 6, 1, 0]).choice(len(part.p), size=(4000, 3, 10), p=part.p)
    angles = nf.angles(part.lam, 1., 10, True)
    ff.kernel()
    worst, mean = 0., np.zeros(len(keep))
    for start in range(0, 4000, 16):
        block = draws[start:start + 16]
        for k, angle in enumerate(angles):
            kernel = np.abs(part.states(angle, block[:, k:k + 1], 0)[:, 1]) ** 2
            for row, d in enumerate(block[:, k]):
                idx, p = circuit([(gens[q], angle) for q in d], ctx.F, cpos)
                dense = np.zeros(len(keep))
                dense[idx] = p
                worst = max(worst, float(np.abs(dense - kernel[row]).max()))
                mean += dense
    full = np.zeros(ctx.dim)
    full[keep] = mean / 12000
    sel = ctx.sel["S1"]
    dE = sel.error(cf.top_indices(full, sel.M)) - sel.exact_error
    qins = json.loads((cf.ROOT / "results/mathgraph-qins.json").read_text())["paper"]["cells"][0]["dE_Mstar"]
    return dict(circuits=12000, max_abs_probability_difference=worst, dE_Mstar=dE, qins_dE_Mstar=qins,
                dE_difference=dE - qins)


@lru_cache(maxsize=1)
def ctx_integrals():
    rec = json.loads((cf.DATA / f"{NAPH}.json").read_text())
    return np.array(rec["h1"]), np.array(rec["eri"])


# Driver.

def rss():
    child = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    own = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    scale = 1 if sys.platform == "darwin" else 1024
    return own * scale, child * scale


def study(out, cache, wall_minutes):
    start = time.monotonic()
    deadline = start + 60 * wall_minutes
    cache.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%dT%H%M%S")
    ledger = cache / f"invocation-{stamp}-{os.getpid()}.json"
    prereg_sha = hashlib.sha256(PREREG.read_bytes()).hexdigest()
    if prereg_sha != PREREG_SHA:
        raise SystemExit(f"preregistration changed: {prereg_sha}")
    contexts = {}

    def ctx(name):
        if name not in contexts:
            c = contexts[name] = Context(name)
            target = cache / f"system-{c.i}.json"
            if not target.exists():
                save_json(target, dict(info=c.info, gates={k: bool(v) for k, v in c.gates.items()},
                                       controls=c.controls,
                                       max_selection_residual=max(s.max_residual for s in c.sel.values())))
            print(f"context {name} {time.monotonic() - start:.0f}s", flush=True)
        return contexts[name]

    def log():
        own, child = rss()
        save_json(ledger, dict(started=stamp, seconds=time.monotonic() - start, max_rss_self=own,
                               max_rss_children=child, workers=WORKERS, wall_minutes=wall_minutes))
        prior = sum(json.loads(p.read_text())["seconds"] for p in cache.glob("invocation-*.json"))
        return prior, own + WORKERS * child

    def over():
        used, peak = log()
        return used > BUDGET_SECONDS or peak > BUDGET_RSS

    # E0 gates that precede scoring.
    e0_path = cache / "e0.json"
    if not e0_path.exists():
        tests = subprocess.run([sys.executable, "-m", "pytest", "-q", "tests/test_cascade.py"], cwd=cf.ROOT,
                               capture_output=True, text=True)
        c = ctx(NAPH)
        replay = qins_replay(c)
        e0 = dict(tests=dict(returncode=tests.returncode, tail=tests.stdout.strip().splitlines()[-1:]),
                  qins_replay=replay,
                  gates=dict(qins_replay=replay["max_abs_probability_difference"] <= TOL,
                             ks6i_tests=tests.returncode == 0))
        save_json(e0_path, e0)
        print("E0", e0["gates"], replay, flush=True)
    e0 = json.loads(e0_path.read_text())
    if all(e0["gates"].values()):
        todo = [c for c in cells() if not (cache / f"{stem(c[0], c[1], c[2])}.npz").exists()]
        pool_tasks = [(*c, str(cache)) for c in todo if c[0] in ("S1", "F7")]
        if pool_tasks and time.monotonic() < deadline and not over():
            with ProcessPoolExecutor(max_workers=WORKERS) as pool:
                futures = [pool.submit(worker, t) for t in pool_tasks]
                for f in futures:
                    if time.monotonic() > deadline or over():
                        pool.shutdown(wait=True, cancel_futures=True)
                        break
                    done, sec = f.result()
                    print(f"simulated {done} {sec:.0f}s", flush=True)
        for kind, name, j, spec in (c for c in todo if c[0] == "S2"):
            if time.monotonic() > deadline or over():
                break
            ctx(name).simulate_s2(j, spec, cache)
            print(f"simulated {stem(kind, name, j)}", flush=True)
        for kind, name, j, spec in sorted(cells(), key=lambda c: list(SYSTEMS).index(c[1])):
            target = cache / f"{stem(kind, name, j)}.json"
            if target.exists() or not (cache / f"{stem(kind, name, j)}.npz").exists():
                continue
            if time.monotonic() > deadline or over():
                break
            save_json(target, score_cell(ctx(name), kind, j, spec, cache))
            print(f"scored {target.stem}", flush=True)
        for name in SYSTEMS:
            if not (cache / f"system-{list(SYSTEMS).index(name)}.json").exists() and not (
                    time.monotonic() > deadline or over()):
                ctx(name)
    used, peak = log()
    missing = [c for c in cells() if not (cache / f"{stem(c[0], c[1], c[2])}.json").exists()]
    missing += [n for n in SYSTEMS if not (cache / f"system-{list(SYSTEMS).index(n)}.json").exists()]
    status = None
    if not all(e0["gates"].values()):
        status = "killed"
    elif used > BUDGET_SECONDS or peak > BUDGET_RSS:
        status = "inconclusive (budget)"
    elif not missing:
        status = "complete"
    if status is None:
        print(f"PARTIAL: {len(missing)} cells or systems remain; rerun to continue", flush=True)
        return None
    res = assemble(cache, e0, status, used, peak, prereg_sha)
    out.write_text(json.dumps(res, indent=1, allow_nan=False) + "\n")
    print(status.upper(), json.dumps(res.get("decisions", {}).get("H1")), json.dumps(res.get("decisions", {}).get("H2")))
    return res


def assemble(cache, e0, status, used, peak, prereg_sha):
    import scipy

    head, dirty = cs.revision()
    res = dict(bead="mathgraph-1qqh", status=status, prereg_sha256=prereg_sha, prereg_commit="aad1e0f",
               source_revision=head, dirty_worktree=dirty, numpy=np.__version__, scipy=scipy.__version__,
               python=sys.version.split()[0],
               command="python -m mathgraph.discovery.cascade study --out results/mathgraph-1qqh.json",
               inputs=dict(SYSTEMS, **{IBM: IBM_SHA}),
               parameters=dict(seed=SEED, NS=NS, KS=KS, R_S1=R1, R_S2=R2, D1_naphthalene=D1_NAPH,
                               D1_small=cf.GRID, fig7_N=FIG7, fig7_circuits_per_k=FIG7_R, shots=SHOTS,
                               scrambles=SCRAMBLES, t=1, tol=TOL, small_mHa=.5, large_mHa=1.6),
               e0=copy.deepcopy(e0), systems={}, fig7=[],
               budget=dict(seconds=used, rss_estimate=peak, invocations=[
                   json.loads(p.read_text()) | dict(file=p.name) for p in sorted(cache.glob("invocation-*.json"))],
                   limit_seconds=BUDGET_SECONDS, limit_rss=BUDGET_RSS))
    for name in SYSTEMS:
        path = cache / f"system-{list(SYSTEMS).index(name)}.json"
        if not path.exists():
            continue
        sysrec = json.loads(path.read_text())
        for k, v in sysrec["gates"].items():
            res["e0"]["gates"][f"{name}:{k}"] = v
        res["systems"][name] = dict(info=sysrec["info"], max_selection_residual=sysrec["max_selection_residual"],
                                    S1=dict(sysrec["controls"]["S1"], cells=[]),
                                    S2=dict(sysrec["controls"]["S2"], cells=[]))
    for kind, name, j, spec in cells():
        path = cache / f"{stem(kind, name, j)}.json"
        if not path.exists():
            continue
        row = json.loads(path.read_text())
        if kind == "F7":
            res["fig7"].append(row)
        elif name in res["systems"]:
            res["systems"][name][kind]["cells"].append(row)
    for row in res["systems"].values():
        row["S1"]["controls"] = row["S1"].pop("scrambles")
        row["S2"]["controls"] = row["S2"].pop("scrambles")
    s1 = [c for r in res["systems"].values() for c in r["S1"]["cells"]]
    res["e0"]["gates"]["norms"] = bool(
        all(c["max_norm_error"] <= TOL and c["max_law_error"] <= TOL for c in s1 + res["fig7"])
        and all(c["max_norm_error"] <= 1e-9 for r in res["systems"].values() for c in r["S2"]["cells"]))
    res["e0"]["gates"]["theorem_bound"] = bool(all(c["bound_ok"] for c in s1))
    if status == "complete" and not all(res["e0"]["gates"].values()):
        res["status"] = "killed"
    if res["status"] == "complete":
        res["decisions"] = vc.decide(res)
        res["decisions"]["fig7_reproduces_reweighting"] = reproduces(res["fig7"])
    return res


def main(argv=None):
    import argparse

    ap = argparse.ArgumentParser(prog="cascade study", description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=cf.ROOT / "results/mathgraph-1qqh.json")
    ap.add_argument("--cache", type=Path,
                    default=Path(os.environ.get("MATHGRAPH_ARTIFACT_DIR", cf.ROOT / ".cache")) / "1qqh-cells")
    ap.add_argument("--wall-minutes", type=float, default=50.)
    args = ap.parse_args(argv)
    res = study(args.out, args.cache, args.wall_minutes)
    sys.exit(0 if res is not None else 3)

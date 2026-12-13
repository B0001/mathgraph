"""Path-mask cascade for single-mask rotation circuits from a determinant (mathgraph-ks6i).

A Hermitian generator h is single-mask with mask m when h|x> lies in span{|x>, |x^m>}
for every bit string x. Then exp(-i theta h) keeps a path on x or hops it to x^m, so
<b|W|F> is a sum over hop patterns. The cascade C_W is the Markov chain that hops with
probability |<x^m|U|x>|^2. Statements and proofs: sandbox-handoffs/mathgraph-ks6i-theorem.md.

    uv run python -m mathgraph.discovery.cascade verify --out results/mathgraph-ks6i.json
"""
import argparse
import hashlib
import itertools
import json
import math
import os
import resource
import subprocess
import sys
import time
from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache, reduce
from pathlib import Path
from typing import Callable

import numpy as np

from . import coherent_floor as cf, naphthalene_floor as nf

ANGLES = (0.3, 1.1, math.pi / 2, 2.0, 12.373)
SEED = 20261213
TOL = 1e-12      # T3-T6 and the rejection law, as registered in the bead
TOL_T1 = 1e-10   # inherited tolerance for the eigh-based dense oracle
MAX_SECONDS = 3600
MAX_RSS_BYTES = 4_000_000_000


def bits(modes):
    return sum(1 << int(m) for m in set(modes))


def abs2(z):
    return z.real**2 + z.imag**2


def _zero(x):
    return np.zeros(np.shape(x), complex)


@dataclass(frozen=True)
class Term:
    """Single-mask generator: d(x) = <x|h|x>, o(x) = <x^mask|h|x>, both vectorized over int arrays."""
    mask: int
    d: Callable
    o: Callable

    def __neg__(self):
        return Term(self.mask, lambda x: -self.d(x), lambda x: -self.o(x))


def ladder(x, I, J, n=(), h=()):
    """(applies, sign) of A_I^dag A_J with occupied (n) and empty (h) spectators, in ff.excitation's order."""
    x = np.asarray(x, dtype=np.int64)
    occupied = bits((*J, *n))
    empty = bits(i for i in I if i not in J) | bits(h)
    y, parity = x.copy(), np.zeros_like(x)
    for mode in (*J, *reversed(I)):
        parity ^= np.bitwise_count(y & ((1 << mode) - 1))
        y ^= 1 << mode
    return (x & (occupied | empty)) == occupied, 1 - 2 * (parity & 1)


def fermion(I, J, c=1., n=(), h=()):
    """c A_I^dag A_J n_n (1 - n_h) + h.c. A diagonal term (I == J, real c) is included once."""
    I, J, n, h = map(tuple, (I, J, n, h))
    if (len(set(I)) != len(I) or len(set(J)) != len(J)
            or len(set((*n, *h))) != len(n) + len(h)
            or set((*I, *J)) & set((*n, *h))):
        raise ValueError("ladder modes and spectators must have no repeated indices within a role")
    mask = bits(I) ^ bits(J)
    if not mask and I != J:
        raise ValueError(f"order equal mode sets identically: {I}, {J}")
    if not mask and np.imag(c) != 0:
        raise ValueError("diagonal coefficients must be real")

    def fwd(x):
        ok, sign = ladder(x, I, J, n, h)
        return np.where(ok, c * sign, 0).astype(complex)

    if not mask:
        return Term(0, fwd, _zero)
    # At most one of the two terms is nonzero: x^m lies in the domain only when x does not.
    return Term(mask, _zero, lambda x: fwd(x) + np.conj(fwd(np.asarray(x) ^ mask)))


def pauli(label, c=1.):
    """c P where label[q] in 'IXYZ' acts on bit q."""
    if any(letter not in "IXYZ" for letter in label) or np.imag(c) != 0:
        raise ValueError("expected an IXYZ label and a real coefficient")
    flip = bits(q for q, l in enumerate(label) if l in "XY")
    z = bits(q for q, l in enumerate(label) if l in "YZ")
    phase = c * 1j ** label.count("Y")

    def act(x):
        parity = np.bitwise_count(np.asarray(x, dtype=np.int64) & z) & 1
        return np.where(parity, -phase, phase)

    return Term(flip, _zero, act) if flip else Term(0, act, _zero)


def merge(*terms):
    """Sum of terms sharing one mask; diagonal (mask 0) terms merge with any mask."""
    masks = {t.mask for t in terms} - {0}
    if len(masks) > 1:
        raise ValueError(f"masks differ: {sorted(masks)}")
    return Term(masks.pop() if masks else 0,
                lambda x: sum(t.d(x) for t in terms), lambda x: sum(t.o(x) for t in terms))


def phased(t, phi):
    """Multiply the off-diagonal pair of each block by exp(+-i phi[min(x, x^m)]); h stays Hermitian."""
    def o(x):
        x = np.asarray(x, dtype=np.int64)
        y = x ^ t.mask
        return t.o(x) * np.exp(1j * np.where(x < y, 1, -1) * phi[np.minimum(x, y)])

    return Term(t.mask, t.d, o)


def block(t, theta, x):
    """(stay, hop) = (<x|U|x>, <x^m|U|x>) for U = exp(-i theta h), from the exact 2x2 exponential."""
    x = np.asarray(x, dtype=np.int64)
    a = np.real(t.d(x))
    if not t.mask:
        return np.exp(-1j * theta * a), np.zeros(x.shape, complex)
    b, o = np.real(t.d(x ^ t.mask)), t.o(x)
    delta = (a - b) / 2
    r = np.hypot(delta, np.abs(o))
    sinc = theta * np.sinc(theta * r / np.pi)   # sin(theta r) / r, theta at r = 0
    phase = np.exp(-1j * theta * (a + b) / 2)
    return phase * (np.cos(theta * r) - 1j * delta * sinc), -1j * phase * sinc * o


def _collect(x, v):
    x, inv = np.unique(x, return_inverse=True)
    out = np.zeros(len(x), v.dtype)
    np.add.at(out, inv, v)
    return x, out


def evolve(steps, F, law=False):
    """Sparse <b|W|F> over strings, or the cascade law C_W when law=True.

    steps are (term, theta) pairs applied first to last. Returns (strings, values).
    """
    x, v = np.array([F], np.int64), np.ones(1, float if law else complex)
    for t, theta in steps:
        stay, hop = block(t, theta, x)
        if law:
            stay, hop = abs2(stay), abs2(hop)
        live = hop != 0
        x, v = _collect(np.r_[x, x[live] ^ t.mask], np.r_[v * stay, (v * hop)[live]])
    return x, v


def patterns(steps, F):
    """All valid hop patterns: endpoints, amplitudes a(s) and hop steps as bitmasks (2^|K| rows at most)."""
    if len(steps) > 62:
        raise ValueError("pattern bitmasks hold at most 62 steps")
    x, a, s = np.array([F], np.int64), np.ones(1, complex), np.zeros(1, np.int64)
    for k, (t, theta) in enumerate(steps):
        stay, hop = block(t, theta, x)
        live = hop != 0
        x, a, s = (np.r_[x, x[live] ^ t.mask], np.r_[a * stay, (a * hop)[live]],
                   np.r_[s, s[live] | (1 << k)])
    return x, a, s


def eliminate(vectors):
    """GF(2) elimination of int masks: pivots {top bit: (vector, combination)} and null combinations."""
    pivots, null = {}, []
    for i, v in enumerate(vectors):
        c = 1 << i
        while v:
            top = v.bit_length() - 1
            if top not in pivots:
                pivots[top] = v, c
                break
            v, c = v ^ pivots[top][0], c ^ pivots[top][1]
        else:
            null.append(c)
    return pivots, null


def solve(pivots, v):
    c = 0
    while v:
        top = v.bit_length() - 1
        if top not in pivots:
            return None
        v, c = v ^ pivots[top][0], c ^ pivots[top][1]
    return c


def structure(steps, F):
    """K (steps hopping from some valid-prefix endpoint), rank_GF(2) of their masks, and nu."""
    reach, K = np.array([F], np.int64), []
    for k, (t, theta) in enumerate(steps):
        live = block(t, theta, reach)[1] != 0
        if live.any():
            K.append(k)
            reach = np.union1d(reach, reach[live] ^ t.mask)
    rank = len(eliminate([steps[k][0].mask for k in K])[0])
    return K, rank, len(K) - rank


def even_nullity(steps, K):
    """nu_e = dim{s in ker M : |s| even}: eliminate the K masks with an appended parity bit (mathgraph-z8kj)."""
    return len(K) - len(eliminate([steps[k][0].mask << 1 | 1 for k in K])[0])


def real_offdiagonal(t, n):
    """R1' hypothesis on n bits: nonzero mask, zero diagonal on every block, real off-diagonal elements."""
    x = np.arange(1 << n)
    return bool(t.mask) and not np.any(t.d(x)) and not np.any(np.imag(t.o(x)))


def coset(steps, F, b, K=None):
    """Amplitudes a(s) of the valid patterns reaching b, by walking the 2^nu solutions of M s = b ^ F."""
    if K is None:
        K = structure(steps, F)[0]
    pivots, null = eliminate([steps[k][0].mask for k in K])
    sol = solve(pivots, int(b) ^ int(F))
    if sol is None:
        return np.zeros(0, complex)
    amps = []
    for r in range(1 << len(null)):
        s = sol
        for i, z in enumerate(null):
            if r >> i & 1:
                s ^= z
        hops = {K[i] for i in range(len(K)) if s >> i & 1}
        x, a = int(F), 1 + 0j
        for k, (t, theta) in enumerate(steps):
            stay, hop = block(t, theta, x)
            if k not in hops:
                a *= stay
            elif hop == 0:
                break
            else:
                a, x = a * hop, x ^ t.mask
        else:
            amps.append(a)
    return np.array(amps, complex)


def sample(steps, F, rng, parity=False):
    """Exact draw from P_W: propose b from the cascade chain, accept w.p. P(b) / (2^nu C(b)).

    Returns (b, proposals). After computing K, each proposal uses N block
    evaluations and at most 2^nu pattern walks. parity=True uses nu_e, which is
    valid only under the R1' hypotheses (real_offdiagonal steps); a proposal
    that exceeds the bound raises instead of returning a biased draw.
    """
    K, _, nu = structure(steps, F)
    if parity:
        nu = even_nullity(steps, K)
    for tries in itertools.count(1):
        b = int(F)
        for t, theta in steps:
            if rng.random() < abs2(block(t, theta, b)[1]):
                b ^= t.mask
        a = coset(steps, F, b, K)
        P, C = abs2(a.sum()), abs2(a).sum()
        if P > 2.0**nu * C + 1e-9:
            raise ValueError(f"P(b) > 2^{nu} C(b) at b={b}: the steps violate the bound's hypotheses")
        if rng.random() < acceptance_probability(P, C, nu):
            return b, tries


def acceptance_probability(P, C, nu):
    """Rejection probability of acceptance, with zero for a zero-mass proposal."""
    C = np.asarray(C)
    ratio = np.divide(P, C, out=np.zeros_like(C, dtype=float), where=C > 0)
    return np.clip(np.ldexp(ratio, -np.asarray(nu)), 0, 1)


# qDRIFT drawing over fermionic partitions of (I, J, c, n, h) tuples.

def vacuum_partition(h1, eri):
    """The vacuum partition of naphthalene_floor.coefficients as (I, J, c, n, h) terms."""
    return [(I, J, c, (), ()) for I, J, c in nf.coefficients(h1, eri)]


def weights(part):
    w = np.abs([term[2] for term in part])
    total = w.sum()
    if not np.isfinite(total) or total <= 0:
        raise ValueError("qDRIFT requires a positive finite coefficient 1-norm")
    return w / total


def scramble_signs(part, signs):
    """Flip real coefficient signs, preserving their magnitudes and indices."""
    signs = tuple(signs)
    if len(signs) != len(part) or any(sign not in (-1, 1) for sign in signs):
        raise ValueError("expected one real sign (+1 or -1) per term")
    return [(I, J, sign * c, n, h) for (I, J, c, n, h), sign in zip(part, signs)]


def rails(term, creatable, annihilable):
    """Each index-paired rail must have a creatable end and an annihilable end."""
    I, J, _, _, _ = term
    return all((creatable >> i & 1 and annihilable >> j & 1) or (creatable >> j & 1 and annihilable >> i & 1)
               for i, j in zip(I, J, strict=True))


def oriented(term, creatable, annihilable):
    """Created I\\J all creatable and annihilated J\\I all annihilable, or the reverse.

    A diagonal term is accepted only if one of its modes (spectators included) was touched.
    """
    I, J, _, n, h = term
    up, down = bits(I) & ~bits(J), bits(J) & ~bits(I)
    if not (up | down):
        return bool(bits((*I, *n, *h)) & creatable & annihilable)
    return (not up & ~creatable and not down & ~annihilable) or (not down & ~creatable and not up & ~annihilable)


def _touched_modes(term):
    I, J, _, n, h = term
    return bits((*I, *J, *n, *h))


def draw(part, N, rng, F=0, accept=None, max_tries=10**6):
    """N qDRIFT draws with p_j = |c_j| / lambda; with accept, a rejection loop.

    Sets are int bitmasks: creatable starts as the empty modes of F (~F), annihilable as F.
    An accepted term adds every indexed mode, including spectators, to both sets.
    """
    if N < 0:
        raise ValueError("draw count must be nonnegative")
    if N == 0:
        return np.empty(0, dtype=int)
    p = weights(part)
    if accept is None:
        return rng.choice(len(part), size=N, p=p)
    creatable, annihilable, out = ~F, F, []
    for _ in range(max_tries):
        j = int(rng.choice(len(part), p=p))
        if accept(part[j], creatable, annihilable):
            out.append(j)
            touched = _touched_modes(part[j])
            creatable, annihilable = creatable | touched, annihilable | touched
            if len(out) == N:
                return np.array(out)
    raise RuntimeError(f"accepted {len(out)} of {N} draws in {max_tries} tries")


def circuit(part, draws, t, k=1):
    """Gates exp(-i theta sign(c_j) g_j), theta = k lambda t / N with the full-partition 1-norm."""
    if not len(draws):
        return []
    lam = sum(abs(term[2]) for term in part)
    theta = k * lam * t / len(draws)
    return [(fermion(I, J, np.sign(c), n, h), theta) for I, J, c, n, h in (part[j] for j in draws)]


def ensemble(part, F, N, theta, accept=None, parity=False):
    """Exact P_N, C_N (dicts) and Pr(nu > 0) over every N-draw sequence of the drawing rule; parity=True
    also returns Pr(nu_e > 0) (mathgraph-z8kj)."""
    p = weights(part)
    layer = [((), 1., ~F, F)]
    for _ in range(N):
        nxt = []
        for draws, w, cr, an in layer:
            ok = [j for j, term in enumerate(part) if accept is None or accept(term, cr, an)]
            mass = p[ok].sum()
            if not mass:
                raise RuntimeError("no acceptable term")
            for j in ok:
                touched = _touched_modes(part[j])
                nxt.append((draws + (j,), w * p[j] / mass, cr | touched, an | touched))
        layer = nxt
    P, C, bad, bad_e = defaultdict(float), defaultdict(float), 0., 0.
    for draws, w, *_ in layer:
        steps = [(fermion(I, J, np.sign(c), n, h), theta) for I, J, c, n, h in (part[j] for j in draws)]
        for b, v in zip(*evolve(steps, F)):
            P[int(b)] += w * abs2(v)
        for b, v in zip(*evolve(steps, F, law=True)):
            C[int(b)] += w * v
        K, _, nu = structure(steps, F)
        bad += w * (nu > 0)
        bad_e += w * (even_nullity(steps, K) > 0)
    return (P, C, bad, bad_e) if parity else (P, C, bad)


def tv(P, Q):
    return .5 * sum(abs(P.get(b, 0.) - Q.get(b, 0.)) for b in set(P) | set(Q))


# Independent dense oracles and the verification runner.

PAULI = dict(I=np.eye(2), X=np.array([[0, 1], [1, 0]]), Y=np.array([[0, -1j], [1j, 0]]), Z=np.diag([1, -1]))


@lru_cache(maxsize=None)
def annihilators(n):
    """Kronecker JW annihilators, qubit 0 rightmost."""
    return [reduce(np.kron, [np.eye(2)] * (n - 1 - i) + [np.array([[0, 1], [0, 0]])] + [PAULI["Z"]] * i)
            for i in range(n)]


def jw_dense(I, J, c, nn, hh, n):
    a = annihilators(n)
    m = reduce(np.matmul, [a[i].T for i in I] + [a[j] for j in reversed(J)], np.eye(1 << n))
    for k in nn:
        m = m @ a[k].T @ a[k]
    for k in hh:
        m = m @ (np.eye(1 << n) - a[k].T @ a[k])
    m = c * m
    return m if I == J else m + m.conj().T


def pauli_dense(label, c=1.):
    return c * reduce(np.kron, [PAULI[l] for l in reversed(label)])


def matrix(t, n):
    """Dense h read from the term's bitwise formulas."""
    x = np.arange(1 << n)
    H = np.zeros((len(x),) * 2, complex)
    H[x, x] = t.d(x)
    if t.mask:
        H[x ^ t.mask, x] += t.o(x)
    return H


def gate(t, theta, n):
    """Block-formula U (the path sum for one step), valid-move counts A and hop capability."""
    x = np.arange(1 << n)
    stay, hop = block(t, theta, x)
    live = hop != 0
    U = np.zeros((len(x),) * 2, complex)
    U[x, x] = stay
    U[x ^ t.mask, x] += hop
    A = np.eye(len(x))
    A[(x ^ t.mask)[live], x[live]] += 1
    return U, A, live


def balanced(t, n):
    """Equal diagonal entries on every block with a nonzero off-diagonal element (T6 hypothesis)."""
    if not t.mask:
        return True
    x = np.arange(1 << n)
    d = np.real(t.d(x))
    return bool(np.all(np.abs(np.where(t.o(x) != 0, d - d[x ^ t.mask], 0)) <= 1e-14))


class Pool:
    """Generators (cls, name, term, dense spec) on n bits with cached eigendecompositions."""

    def __init__(self, n, items):
        self.n, self.items, self._eig = n, items, {}
        self.balanced = np.array([balanced(it[2], n) for it in items])

    def dense(self, i):
        spec = self.items[i][3]
        if isinstance(spec, str):
            return pauli_dense(spec)
        return sum(jw_dense(*m, self.n) for m in spec)

    def U(self, i, theta):
        if i not in self._eig:
            self._eig[i] = np.linalg.eigh(self.dense(i))
        w, V = self._eig[i]
        return (V * np.exp(-1j * theta * w)) @ V.conj().T


def fermion_pool(n, rng, full=True):
    """Single-mask fermionic generators; full=False keeps one merged group and one unbalanced mixture."""
    modes, items = range(n), []

    def add(cls, spec):
        terms = [fermion(*m) for m in spec]
        items.append((cls, repr([m[:2] + m[3:] for m in spec]), terms[0] if len(terms) == 1 else merge(*terms), spec))

    pairs = list(itertools.combinations(modes, 2))
    for i, j in pairs:
        add("hop", [((i,), (j,), 1., (), ())])
    for i, j in pairs:
        rest = [k for k in modes if k not in (i, j)]
        for roles in itertools.product((None, "n", "h"), repeat=len(rest)):
            if any(roles):
                add("spectator", [((i,), (j,), 1., tuple(k for k, r in zip(rest, roles) if r == "n"),
                                   tuple(k for k, r in zip(rest, roles) if r == "h"))])
    for I, J in itertools.combinations(pairs, 2):
        add("double", [(I, J, 1., (), ())])
    for r in range(1, n + 1):
        for S in itertools.combinations(modes, r):
            add("number", [(S, S, 1., (), ())])
    for a, b, c, d in itertools.combinations(modes, 4) if full else [tuple(range(4))]:
        w = rng.normal(size=3)
        add("merged", [((a, b), (c, d), w[0], (), ()), ((a, c), (b, d), w[1], (), ()),
                       ((a, d), (b, c), w[2], (), ())])
    for (i, j), k in itertools.product(pairs, modes) if full else [((0, 1), 0)]:
        add("mixture", [((i,), (j,), 1., (), ()), ((k,), (k,), rng.normal(), (), ())])
    return Pool(n, items)


def pauli_pool(n):
    labels = ("".join(p) for p in itertools.product("IXYZ", repeat=n))
    return Pool(n, [("pauli", l, pauli(l), l) for l in labels if set(l) != {"I"}])


def combine(total, m):
    for k, v in m.items():
        total[k] = v if k not in total else (max(total[k], v) if k.startswith("max") else total[k] + v)


def average_directions(U, masks, initial):
    """Sum all independent equiprobable signs by composing the averaged density channels.

    Even and odd parts of the dense-oracle gates preserve the same mask.
    Use their two matrix diagonals to apply each channel in quadratic time.
    """
    size, length, D, _ = U.shape
    rows = np.arange(size)[:, None]
    x = np.broadcast_to(np.arange(D), (size, D))
    rho = initial * initial.swapaxes(-1, -2)
    for k in range(length):
        mate = x ^ masks[:, k, None]
        gate = U[:, k]
        diagonal = gate[rows, x, x]
        off = np.where(mate != x, gate[rows, x, mate], 0)
        reverse = np.where(mate != x, gate[rows, mate, x].conj(), 0)
        left = rho[rows[:, :, None], mate[:, :, None], x[:, None, :]]
        right = rho[rows[:, :, None], x[:, :, None], mate[:, None, :]]
        both = rho[rows[:, :, None], mate[:, :, None], mate[:, None, :]]
        updated = np.zeros_like(rho, dtype=complex)
        for sign in (-1, 1):
            d = (diagonal + sign * diagonal.conj()) / 2
            h = (off + sign * reverse) / 2
            dr, hr = d[:, None, :].conj(), h[:, None, :].conj()
            updated += d[:, :, None] * (dr * rho + hr * right)
            updated += h[:, :, None] * (dr * left + hr * both)
        rho = updated
    return np.diagonal(rho, axis1=-2, axis2=-1).real[:, None, :]


def check(Ud, Ub, A, HC, M, n, bal, cols=None):
    """Matrix-route checks for sequences stacked as (S, L, D, D), every input or one input per row.

    Returns (metrics, nu, rank) with nu and rank indexed [sequence, input].
    """
    S, L, D = Ud.shape[:3]
    if cols is None:
        initial = np.broadcast_to(np.eye(D), (S, D, D))
    else:
        initial = np.zeros((S, D, 1))
        initial[np.arange(S), cols, 0] = 1
    inputs = initial.shape[-1]
    X = Y = Q = N = initial
    for k in range(L):
        X, Y, Q, N = Ud[:, k] @ X, Ub[:, k] @ Y, abs2(Ub[:, k]) @ Q, A[:, k] @ N
    reach = initial.swapaxes(1, 2).astype(bool)   # [s, F, x]
    size = np.zeros((S, inputs), int)
    basis = np.zeros((S, inputs, n), np.int64)
    s_ix, f_ix = np.arange(S)[:, None, None], np.arange(inputs)[None, :, None]
    for k in range(L):
        live = reach & HC[:, k, None, :]
        inK = live.any(-1)
        size += inK
        reach |= live[s_ix, f_ix, (np.arange(D)[None, :] ^ M[:, k, None])[:, None, :]]
        v = np.where(inK, M[:, k, None], 0)
        for bit in reversed(range(n)):
            has = (v >> bit & 1).astype(bool)
            ins = has & (basis[..., bit] == 0)
            basis[..., bit] = np.where(ins, v, basis[..., bit])
            v = np.where(ins, 0, np.where(has, v ^ basis[..., bit], v))
    rank = (basis != 0).sum(-1)
    nu = size - rank
    P, C, N, Y, X = (z.swapaxes(1, 2) for z in (abs2(X), Q, N, Y, X))   # [s, F, b]
    w = 2.0**nu[..., None]
    zero = (nu == 0)[..., None]
    accept_mass = C * acceptance_probability(P, C, nu[..., None])
    law = accept_mass / accept_mass.sum(-1, keepdims=True)
    m = dict(n_sequences=S, n_cases=S * inputs, n_nu_positive=int((nu > 0).sum()), max_nu=int(nu.max()),
             max_t1_path_sum_error=float(np.abs(Y - X).max()),
             max_t2_patterns_minus_2nu=float((N - w).max()),
             n_t2_support_over_2rank=int(((N > 0).sum(-1) > 2.0**rank).sum()),
             max_P_without_patterns=float(np.where(N == 0, P, 0).max()),
             max_t3_abs_P_minus_C=float(np.where(zero, np.abs(P - C), 0).max()),
             max_t4_P_minus_2nuC=float((P - w * C).max()),
             max_t4_P_minus_countC=float((P - N * C).max()),
             max_rejection_law_error=float(np.abs(law - P).max()),
             max_rejection_rate_error=float(np.abs(accept_mass.sum(-1) - 2.0**-nu).max()),
             max_abs_P_minus_C_nu_positive=float(np.where(zero, 0, np.abs(P - C)).max()))
    # T6: enumerate directions for the short full-basis checks. For the longer
    # sampled cases sum the same mixture by applying independent slot channels.
    if cols is None:
        Ui = Ud.conj().swapaxes(-1, -2)
        E = np.zeros_like(C)
        for pattern in range(1 << L):
            Z = initial
            for k in range(L):
                Z = (Ui if pattern >> k & 1 else Ud)[:, k] @ Z
            E += abs2(Z).swapaxes(1, 2)
        E /= 2**L
    else:
        E = average_directions(Ud, M, initial)
    err = np.abs(E - C).max(axis=(1, 2))
    m.update(n_t6_cases=int(bal.sum()) * inputs,
             max_t6_error=float(err[bal].max()) if bal.any() else 0.,
             max_t6_error_unbalanced=float(err[~bal].max()) if (~bal).any() else 0.)
    return m, nu, rank


def generator_checks(pool, theta):
    """Bitwise formulas vs JW/Kronecker matrices, block exponential vs eigh, and T5 at generator level."""
    n, x = pool.n, np.arange(1 << pool.n)
    rng = np.random.default_rng([SEED, 2])
    m = defaultdict(float)
    for i, (_, _, t, _) in enumerate(pool.items):
        Ub = gate(t, theta, n)[0]
        Q = abs2(Ub)
        m["max_formula_vs_dense_h"] = max(m["max_formula_vs_dense_h"], np.abs(matrix(t, n) - pool.dense(i)).max())
        m["max_block_vs_eigh"] = max(m["max_block_vs_eigh"], np.abs(Ub - pool.U(i, theta)).max())
        m["max_t5_sign_flip"] = max(m["max_t5_sign_flip"], np.abs(abs2(gate(-t, theta, n)[0]) - Q).max())
        phi = rng.uniform(0, 2 * math.pi, size=len(x))
        m["max_t5_phase"] = max(m["max_t5_phase"], np.abs(abs2(gate(phased(t, phi), theta, n)[0]) - Q).max())
        if not t.mask:
            m["max_diagonal_kernel_minus_identity"] = max(m["max_diagonal_kernel_minus_identity"],
                                                          np.abs(Q - np.eye(len(x))).max())
    return {k: float(v) for k, v in m.items()} | dict(n_generators=len(pool.items))


def exhaustive(pool, lengths=(0, 1, 2, 3), angles=ANGLES, chunk=2048, guard=lambda: None):
    """Every sequence of the given lengths at each common angle, on every basis input."""
    total, G, n = {}, len(pool.items), pool.n
    M = np.array([it[2].mask for it in pool.items])
    for theta in angles:
        combine(total, generator_checks(pool, theta))
        Ud = np.array([pool.U(i, theta) for i in range(G)])
        Ub, A, HC = map(np.array, zip(*(gate(it[2], theta, n) for it in pool.items)))
        for L in lengths:
            seqs = np.indices((G,) * L).reshape(L, -1).T if L else np.empty((1, 0), dtype=int)
            for lo in range(0, len(seqs), chunk):
                guard()
                s = seqs[lo:lo + chunk]
                combine(total, check(Ud[s], Ub[s], A[s], HC[s], M[s], n, pool.balanced[s].all(1))[0])
            print(f"exhaustive n={n} theta={theta:.4g} L={L}", flush=True)
    total["n_generators"] = G
    return total


def stacks(steps_spec, n):
    """(Ud, Ub, A, HC, M, steps) for one sequence of (pool, index, sign, theta)."""
    Ud, Ub, A, HC, M, steps = [], [], [], [], [], []
    for pool, i, sign, theta in steps_spec:
        t = pool.items[i][2] if sign > 0 else -pool.items[i][2]
        Ud.append(pool.U(i, sign * theta))
        u, a, hc = gate(t, theta, n)
        Ub.append(u), A.append(a), HC.append(hc), M.append(t.mask), steps.append((t, theta))
    return Ud, Ub, A, HC, M, steps


def run_batch(specs, n, cols=None):
    """Stack equal-length sequences and run check()."""
    parts = [stacks(s, n) for s in specs]
    arrays = [np.array([p[j] for p in parts]) for j in range(5)]
    bal = np.array([all(pool.balanced[i] for pool, i, *_ in s) for s in specs])
    m, nu, rank = check(*arrays, n, bal, cols)
    return m, nu, rank, [p[5] for p in parts], arrays


def random_angles(pools, count, rng, guard=lambda: None):
    """Sequences of length 1-3 with independent per-step angles in [0, 4 pi), every input."""
    total = {}
    for _ in range(count):
        guard()
        pool = pools[rng.integers(len(pools))]
        L = int(rng.integers(1, 4))
        spec = [(pool, int(rng.integers(len(pool.items))), 1, rng.uniform(0, 4 * math.pi)) for _ in range(L)]
        combine(total, run_batch([spec], pool.n)[0])
    return total


def library_route(steps, F, Ud, Ub, A, nu, rank, rng):
    """Sparse simulation, cascade, structure, patterns, coset, T5 and diagonal-step checks on one input."""
    D = Ud.shape[-1]
    e = np.zeros(D)
    e[F] = 1
    amp, law, cnt = e.astype(complex), e.copy(), e.copy()
    for u, ub, a in zip(Ud, Ub, A):
        amp, law, cnt = u @ amp, abs2(ub) @ law, a @ cnt

    def dense(x, v):
        out = np.zeros(D, v.dtype)
        out[x] = v
        return out

    C = dense(*evolve(steps, F, law=True))
    K, r, v = structure(steps, F)
    x, a, s = patterns(steps, F)
    pa, pc, pn = (dense(*_collect(x, z)) for z in (a, abs2(a), np.ones(len(x))))
    b = int(rng.choice(np.flatnonzero(pn)))
    ca = coset(steps, F, b, K)
    flipped = [(-t if rng.random() < .5 else t, th) for t, th in steps]
    flipped = [(phased(t, rng.uniform(0, 2 * math.pi, size=D)), th) for t, th in flipped]
    no_diag = [(t, th) for t, th in steps if t.mask]
    return dict(
        n_library_cases=1,
        max_library_amplitude_error=float(np.abs(dense(*evolve(steps, F)) - amp).max()),
        max_library_cascade_error=float(np.abs(C - law).max()),
        n_library_structure_mismatch=int((r, v) != (rank, nu)),
        max_library_pattern_amplitude_error=float(np.abs(pa - amp).max()),
        max_library_pattern_cascade_error=float(np.abs(pc - law).max()),
        n_library_pattern_count_mismatch=int(np.any(pn != cnt)),
        max_library_patterns_minus_2nu=float(pn.max() - 2.0**v),
        max_library_coset_error=float(max(abs(ca.sum() - amp[b]), abs(abs2(ca).sum() - law[b]))),
        n_library_coset_count_mismatch=int(len(ca) != pn[b]),
        max_t5_sequence_flip_phase=float(np.abs(dense(*evolve(flipped, F, law=True)) - C).max()),
        max_t5_without_diagonal_steps=float(np.abs(dense(*evolve(no_diag, F, law=True)) - C).max()))


def seeded(count, seed=SEED, batch=64, guard=lambda: None):
    """count sequences of length 4-8 on 6 spin-orbitals: fermionic classes and 6-qubit Pauli strings."""
    rng = np.random.default_rng(seed)
    ferm, paul = fermion_pool(6, np.random.default_rng([seed, 1])), pauli_pool(6)
    classes = defaultdict(list)
    for i, it in enumerate(ferm.items):
        classes[it[0]].append((ferm, i))
    classes["pauli"] = [(paul, i) for i in range(len(paul.items))]
    names = sorted(classes)
    specs = []
    for _ in range(count):
        L = int(rng.integers(4, 9))
        picks = [classes[names[rng.integers(len(names))]] for _ in range(L)]
        picks = [p[rng.integers(len(p))] for p in picks]
        signs = rng.choice((-1, 1), size=L)
        if rng.random() < .5:
            thetas = [ANGLES[rng.integers(len(ANGLES))]] * L
        else:
            thetas = rng.uniform(0, 4 * math.pi, size=L)
        specs.append(([(pool, i, int(sg), float(th)) for (pool, i), sg, th in zip(picks, signs, thetas)],
                      int(rng.integers(64))))
    total = {}
    by_length = defaultdict(list)
    for spec in specs:
        by_length[len(spec[0])].append(spec)
    done = 0
    for L in sorted(by_length):
        group = by_length[L]
        for lo in range(0, len(group), batch):
            guard()
            chunk = group[lo:lo + batch]
            cols = np.array([F for _, F in chunk])
            m, nu, rank, steps, (Ud, Ub, A, *_) = run_batch([s for s, _ in chunk], 6, cols)
            combine(total, m)
            for j, F in enumerate(cols):
                combine(total, library_route(steps[j], int(F), Ud[j], Ub[j], A[j], int(nu[j, 0]),
                                             int(rank[j, 0]), rng))
            done += len(chunk)
        print(f"seeded L={L} done={done}", flush=True)
    total["generators_fermion"], total["generators_pauli"] = len(ferm.items), len(paul.items)
    return total


def small_integrals(seed):
    """Seeded 2-orbital real integrals with 8-fold symmetry (4 spin-orbitals)."""
    rng = np.random.default_rng(seed)
    h1 = rng.normal(size=(2, 2))
    L = rng.normal(size=(3, 2, 2))
    h1, L = h1 + h1.T, L + L.swapaxes(1, 2)
    return h1, np.einsum("kpq,krs->pqrs", L, L)


def ensemble_checks(N=(2, 3), scrambles=32, t=.5):
    """T5 corollaries for the exact qDRIFT ensemble on a 4-spin-orbital vacuum partition from HF (F = 5)."""
    part = vacuum_partition(*small_integrals([SEED, 3]))
    lam, F = sum(abs(term[2]) for term in part), 0b0101
    rng = np.random.default_rng([SEED, 4])
    rows = []
    for rule, accept in (("plain", None), ("rails", rails), ("oriented", oriented)):
        for n in N:
            theta = lam * t / n
            P, C, bad = ensemble(part, F, n, theta, accept)
            row = dict(rule=rule, N=n, theta=theta, pr_nu_positive=bad, tv_P_C=tv(P, C),
                       max_tv_scramble=0., max_C_scramble=0., scrambles=0)
            if n == min(N):
                for _ in range(scrambles):
                    eps = rng.choice((-1, 1), size=len(part))
                    other = scramble_signs(part, eps)
                    P2, C2, bad2 = ensemble(other, F, n, theta, accept)
                    row["max_tv_scramble"] = max(row["max_tv_scramble"], tv(P, P2))
                    row["max_C_scramble"] = max(row["max_C_scramble"], max(abs(C[b] - C2.get(b, 0.)) for b in C))
                    row["scrambles"] += 1
                    assert bad2 == bad
            row["passed"] = bool(row["tv_P_C"] <= bad + TOL and row["max_tv_scramble"] <= 2 * bad + TOL
                                 and row["max_C_scramble"] <= TOL)
            rows.append(row)
            print(f"ensemble {rule} N={n}", flush=True)
    return dict(terms=len(part), lam=lam, F=F, t=t, rows=rows)


def cycle(length, flip_last, theta):
    """One particle hopping around a mode cycle 0 -> 1 -> ... -> 0; the masks sum to zero."""
    spec = [((k + 1) % length, k) for k in range(length)]
    steps = [(fermion((i,), (j,), -1. if flip_last and k == length - 1 else 1.), theta)
             for k, (i, j) in enumerate(spec)]
    P = dict(zip(*map(np.ndarray.tolist, (lambda x, v: (x, abs2(v)))(*evolve(steps, 1)))))
    C = dict(zip(*map(np.ndarray.tolist, evolve(steps, 1, law=True))))
    gap = max(abs(P.get(b, 0) - C.get(b, 0)) for b in set(P) | set(C))
    return dict(terms=[dict(I=[i], J=[j], c=-1. if flip_last and k == length - 1 else 1.)
                       for k, (i, j) in enumerate(spec)],
                theta=theta, input=1, nu=structure(steps, 1)[2],
                P={str(b): v for b, v in sorted(P.items())}, C={str(b): v for b, v in sorted(C.items())},
                max_abs_P_minus_C=gap)


def necessity():
    square = [cycle(4, flip, math.pi / 4) for flip in (False, True)]
    tri = [cycle(3, flip, math.pi / 4) for flip in (False, True)]
    swap = [(fermion((1,), (0,)), math.pi / 4), (fermion((1,), (0,), -1.), math.pi / 4)]
    x, a = evolve(swap, 1)
    xc, c = evolve(swap, 1, law=True)
    rng = np.random.default_rng([SEED, 5])
    steps = [(fermion(((k + 1) % 4,), (k,)), math.pi / 4) for k in range(4)]
    draws = [sample(steps, 1, rng) for _ in range(20000)]
    counts = defaultdict(int)
    for b, _ in draws:
        counts[b] += 1
    P = {int(b): float(abs2(v)) for b, v in zip(*evolve(steps, 1))}
    return dict(
        example=square[0] | dict(sign_flipped=square[1]),
        passed=bool(min(s["max_abs_P_minus_C"] for s in square) >= .1 and all(s["nu"] > 0 for s in square)),
        triangle_no_interference=[t["max_abs_P_minus_C"] for t in tri],
        opposite_swaps=dict(P={str(b): float(abs2(v)) for b, v in zip(x, a)},
                            C={str(b): float(v) for b, v in zip(xc, c)}),
        sampler=dict(draws=len(draws), seed=[SEED, 5], mean_proposals=float(np.mean([k for _, k in draws])),
                     nu=1, empirical_tv=tv({b: k / len(draws) for b, k in counts.items()}, P)))


def weighted_t6_counterexample():
    """Exact obstruction to using the unit-block moment at a nonunit scale."""
    theta = math.pi / 2
    steps = [(pauli("X", 0.5), theta)] * 2
    x, amp = evolve(steps, 0)
    b, mass = evolve(steps, 0, law=True)
    P, C = abs2(amp), mass
    return dict(claim="T6 with a nonunit off-diagonal block", basis_order=[0, 1], input=0,
                generators=[dict(pauli="X", coefficient="1/2")] * 2,
                angle_distributions=[{"pi/2": 1}] * 2, nu=structure(steps, 0)[2],
                exact=dict(P=[0, 1], actual_C=["1/2", "1/2"], C_with_printed_q=[1, 0]),
                numerical=dict(P=dict(zip(x.tolist(), P.tolist())), C=dict(zip(b.tolist(), C.tolist())),
                               max_abs_P_minus_C=float(np.abs(P - C).max())),
                confirmed=bool(np.allclose(P, [0, 1], atol=TOL, rtol=0)
                               and np.allclose(C, [0.5, 0.5], atol=TOL, rtol=0)))


def revision():
    git = ["git", "-C", str(cf.ROOT)]
    head = subprocess.run([*git, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    dirty = bool(subprocess.run([*git, "status", "--porcelain"], capture_output=True, text=True).stdout.strip())
    return head, dirty


def verdict(rec):
    checks = []
    for name in ("exhaustive_A", "exhaustive_B", "random_angles", "seeded"):
        m = rec[name]
        checks += [m["max_t1_path_sum_error"] <= TOL_T1, m["max_t2_patterns_minus_2nu"] <= 0,
                   m["n_t2_support_over_2rank"] == 0, m["max_P_without_patterns"] <= TOL,
                   m["max_t3_abs_P_minus_C"] <= TOL, m["max_t4_P_minus_2nuC"] <= TOL,
                   m["max_t4_P_minus_countC"] <= TOL, m["max_rejection_law_error"] <= TOL,
                   m["max_rejection_rate_error"] <= TOL,
                   m["max_t6_error"] <= TOL]
        if "max_t5_sign_flip" in m:
            checks += [m["max_formula_vs_dense_h"] <= TOL, m["max_block_vs_eigh"] <= TOL_T1,
                       m["max_t5_sign_flip"] <= TOL, m["max_t5_phase"] <= TOL,
                       m["max_diagonal_kernel_minus_identity"] <= TOL]
    s = rec["seeded"]
    checks += [s[k] <= TOL_T1 for k in s if k.startswith("max_library") and "minus_2nu" not in k]
    checks += [s["max_library_patterns_minus_2nu"] <= 0, s["max_t5_sequence_flip_phase"] <= TOL,
               s["max_t5_without_diagonal_steps"] <= TOL]
    checks += [s[k] == 0 for k in s if k.startswith("n_library") and k != "n_library_cases"]
    checks += [r["passed"] for r in rec["ensemble"]["rows"]] + [rec["necessity"]["passed"]]
    return all(checks), len(checks)


class BudgetExceeded(RuntimeError):
    pass


def max_rss_bytes():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == "darwin" else 1024)


def verify(out, seeded_count=10**5, random_count=10**4):
    if not 1 <= seeded_count <= 10**5 or not 1 <= random_count <= 10**4:
        raise ValueError("sequence counts must be positive and within the registered bounds")
    start = time.monotonic()
    head, dirty = revision()
    theorem = cf.ROOT / "sandbox-handoffs/mathgraph-ks6i-theorem.md"
    out = Path(out)
    rec = dict(bead="mathgraph-ks6i", source_revision=head, dirty_worktree=dirty, numpy=np.__version__,
               python=sys.version.split()[0], angles=list(ANGLES), seed=SEED, tol=TOL, tol_t1=TOL_T1,
               generator_version="ks6i-v1", budget=dict(seconds=MAX_SECONDS, rss_bytes=MAX_RSS_BYTES),
               requested_counts=dict(seeded=seeded_count, random_angles=random_count),
               verifier_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
               protocol_sha256=hashlib.sha256(theorem.read_bytes()).hexdigest(),
               command=" ".join(["uv run python -m mathgraph.discovery.cascade", *sys.argv[1:]]))

    def guard():
        if time.monotonic() - start >= MAX_SECONDS or max_rss_bytes() > MAX_RSS_BYTES:
            raise BudgetExceeded("registered wall-time or peak-RSS limit reached")

    def save():
        rec.update(seconds=time.monotonic() - start, max_rss_bytes=max_rss_bytes())
        tmp = out.with_suffix(out.suffix + ".tmp")
        tmp.write_text(json.dumps(rec, indent=2, sort_keys=True, allow_nan=False) + "\n")
        tmp.replace(out)

    witness = weighted_t6_counterexample()
    rec.update(verdict="falsified" if witness["confirmed"] else "inconclusive",
               counterexample=witness, finite_checks="in_progress")
    save()
    pool_a = fermion_pool(4, np.random.default_rng([SEED, 0]), full=False)
    pool_b = pauli_pool(3)
    phases = (
        ("exhaustive_A", lambda: exhaustive(pool_a, guard=guard)),
        ("exhaustive_B", lambda: exhaustive(pool_b, guard=guard)),
        ("random_angles", lambda: random_angles([pool_a, pool_b], random_count,
                                                np.random.default_rng([SEED, 1]), guard=guard)),
        ("seeded", lambda: seeded(seeded_count, guard=guard)),
        ("ensemble", ensemble_checks),
        ("necessity", necessity),
    )
    try:
        for name, run in phases:
            guard()
            rec[name] = run()
            guard()
            save()
        passed, n_checks = verdict(rec)
        rec.update(finite_checks="passed" if passed else "failed", n_checks=n_checks)
    except BudgetExceeded as exc:
        rec.update(finite_checks="inconclusive", reason=str(exc))
    save()
    print(f"verdict={rec['verdict']} finite_checks={rec['finite_checks']} seconds={rec['seconds']:.1f}")
    return rec


# mathgraph-z8kj: parity refinement R1 for real, zero-diagonal single-mask steps.
# Statements and proofs: sandbox-handoffs/mathgraph-z8kj-parity.md. Metric keys: max_* must be
# <= TOL (TOL_T1 for *_vs_dense / *_vs_eigh), n_bad_* must be 0; max_desc_* and counts are descriptive.

DATA = Path(os.environ.get("MATHGRAPH_DATA", cf.ROOT / "mathgraph-data")) / "qchem"


def printed_r1(t, n):
    """R1 as printed: nonzero mask, active blocks (o != 0) purely off-diagonal, real off-diagonal elements."""
    x = np.arange(1 << n)
    o = t.o(x)
    return bool(t.mask) and not np.any(np.where(o != 0, t.d(x), 0)) and not np.any(np.imag(o))


def r1_pool(pool):
    return Pool(pool.n, [it for it in pool.items if real_offdiagonal(it[2], pool.n)])


def parity_case(steps, F):
    """Per-pattern R1 quantities on one input, with rho(s) = i^|s| a(s) and endpoint sums split by hop parity."""
    K, _, nu = structure(steps, F)
    x, a, s = patterns(steps, F)
    hops = np.bitwise_count(s)
    rho, odd = a * 1j**hops, (hops & 1).astype(bool)
    b, inv = np.unique(x, return_inverse=True)

    def by_b(v, sel):
        out = np.zeros(len(b), complex)
        np.add.at(out, inv[sel], v[sel])
        return out

    even_a, odd_a = by_b(a, ~odd), by_b(a, odd)
    return dict(nu=nu, nu_e=even_nullity(steps, K), K=K, b=b, P=abs2(even_a + odd_a),
                C=by_b(abs2(a), odd | ~odd).real, max_imag_rho=float(np.abs(rho.imag).max()),
                corrected_P=abs2(even_a) + abs2(odd_a),
                literal_P=by_b(rho, ~odd).real**2 + by_b(rho, odd).real**2,
                max_parity_count=int(max(np.bincount(inv[~odd], minlength=len(b)).max(),
                                         np.bincount(inv[odd], minlength=len(b)).max())))


def case_record(steps, F):
    r = parity_case(steps, F)
    gap = np.abs(r["P"] - r["C"])
    return dict(input=int(F), nu=r["nu"], nu_e=r["nu_e"], max_imag_rho=r["max_imag_rho"],
                P={str(b): float(v) for b, v in zip(r["b"], r["P"])},
                C={str(b): float(v) for b, v in zip(r["b"], r["C"])},
                literal_P={str(b): float(v) for b, v in zip(r["b"], r["literal_P"])},
                max_abs_P_minus_C=float(gap.max()),
                max_P_minus_2nue_C=float((r["P"] - 2.0**r["nu_e"] * r["C"]).max()))


ANGLE = {"pi/4": math.pi / 4, "pi/2": math.pi / 2}


def build(spec):
    """[(generator, angle name)]; a generator is a Pauli label or a list of fermion (I, J, c, n, h) summands."""
    return [(pauli(g) if isinstance(g, str) else merge(*(fermion(*f) for f in g)), ANGLE[a]) for g, a in spec]


def r1_witnesses():
    """Exact instances: the printed (a) fails as worded, (d) necessity, and the ks6i cycle controls."""
    def hop(i, j):
        return [((i,), (j,), 1., (), ())]

    triangle = [(hop(1, 0), "pi/4"), (hop(2, 1), "pi/4"), (hop(0, 2), "pi/4")]
    cases = dict(
        # a = (-i)^|s| rho makes the |s| = 0 and |s| = 2 patterns cancel; the printed sum adds them.
        printed_formula=([("X", "pi/4"), ("X", "pi/4")], 0),
        # Active blocks purely off-diagonal and real, but an inactive block carries w n_0 (1 - n_2).
        inactive_block_diagonal=([(hop(2, 3), "pi/4"),
                                  ([((1,), (0,), 1., (2,), ()), ((0,), (0,), 2., (), (2,))], "pi/4"),
                                  ([((0, 3), (1, 2), 1., (), ())], "pi/4")], 0b1001),
        standalone_diagonal=([triangle[0], ([((0,), (0,), 1., (), ())], "pi/2"), *triangle[1:]], 1),
        active_block_diagonal=([(hop(1, 0) + [((0,), (0,), 1., (), ())], "pi/4"), *triangle[1:]], 1),
        imaginary_generator=([("XI", "pi/4"), ("IX", "pi/4"), ("XY", "pi/4")], 0),
        control_real_pauli_triangle=([("XI", "pi/4"), ("IX", "pi/4"), ("XX", "pi/4")], 0),
        control_ks6i_triangle=(triangle, 1),
        control_ks6i_triangle_flipped=(triangle[:2] + [([((0,), (2,), -1., (), ())], "pi/4")], 1),
        control_ks6i_square=([(hop((k + 1) % 4, k), "pi/4") for k in range(4)], 1),
    )
    out = {}
    for name, (spec, F) in cases.items():
        steps = build(spec)
        rec = case_record(steps, F)
        rec.update(generators=[g if isinstance(g, str) else [list(map(list, f[:2])) + [f[2], list(f[3]), list(f[4])]
                                                             for f in g] for g, _ in spec],
                   angles=[a for _, a in spec], r1_hypotheses=all(real_offdiagonal(t, 4) for t, _ in steps),
                   printed_hypotheses=all(printed_r1(t, 4) for t, _ in steps),
                   fails_a=rec["max_imag_rho"] >= .1,
                   fails_b=rec["nu_e"] == 0 and rec["max_abs_P_minus_C"] >= .1)
        out[name] = rec
    rng = np.random.default_rng([SEED, 5])
    for name in ("control_ks6i_triangle", "control_ks6i_square"):
        steps, F = build(cases[name][0]), cases[name][1]
        draws = [sample(steps, F, rng, parity=True) for _ in range(20000)]
        counts = defaultdict(int)
        for b, _ in draws:
            counts[b] += 1
        out[name]["parity_sampler"] = dict(
            draws=len(draws), seed=[SEED, 5], mean_proposals=float(np.mean([k for _, k in draws])),
            expected_proposals=2**out[name]["nu_e"],
            empirical_tv=tv({b: k / len(draws) for b, k in counts.items()},
                            {int(b): v for b, v in out[name]["P"].items()}))
    p = out["printed_formula"]
    p["exact"] = dict(basis_order=[0, 1], P=[0, 1], literal_P=[1, 1], rho_stay_stay="1/2", rho_hop_hop="1/2")
    out["printed_formula_confirmed"] = bool(
        np.allclose([p["P"]["0"], p["P"]["1"], p["literal_P"]["0"], p["literal_P"]["1"]], [0, 1, 1, 1], atol=TOL))
    w = out["inactive_block_diagonal"]
    out["inactive_block_diagonal_confirmed"] = bool(w["printed_hypotheses"] and not w["r1_hypotheses"]
                                                    and w["fails_a"] and w["fails_b"])
    out["necessity_confirmed"] = all(out[k]["fails_a"] and out[k]["fails_b"] and not out[k]["r1_hypotheses"]
                                     for k in ("standalone_diagonal", "active_block_diagonal", "imaginary_generator"))
    out["controls_confirmed"] = bool(
        all(out[k]["r1_hypotheses"] and out[k]["max_imag_rho"] <= TOL and out[k]["max_P_minus_2nue_C"] <= TOL
            for k in cases if k.startswith("control"))
        and all(out[k]["nu"] == 1 and out[k]["nu_e"] == 0 and out[k]["max_abs_P_minus_C"] <= TOL
                for k in ("control_real_pauli_triangle", "control_ks6i_triangle", "control_ks6i_triangle_flipped"))
        and out["control_ks6i_square"]["nu_e"] == 1 and out["control_ks6i_square"]["max_abs_P_minus_C"] >= .1)
    return out


def parity_generator_checks(pool, theta):
    """Per-step factors behind (a): real stays and imaginary hops, from the block formula and from eigh."""
    n, x = pool.n, np.arange(1 << pool.n)
    m = defaultdict(float)
    for i, (_, _, t, _) in enumerate(pool.items):
        stay, hop = block(t, theta, x)
        U, y = pool.U(i, theta), x ^ t.mask
        rest = U.copy()
        rest[x, x] = rest[y, x] = 0
        for k, v in (("max_block_stay_imag", stay.imag), ("max_block_hop_real", hop.real),
                     ("max_eigh_stay_imag", U[x, x].imag), ("max_eigh_hop_real", U[y, x].real),
                     ("max_eigh_inactive_hop", np.where(t.o(x) == 0, U[y, x], 0)),
                     ("max_eigh_off_structure", rest), ("max_block_vs_eigh", gate(t, theta, n)[0] - U)):
            m[k] = max(m[k], float(np.abs(v).max()))
        m["n_bad_not_r1"] += not real_offdiagonal(t, n)
    return dict(m)


def null_counts(masks):
    """For masks (B, L): numbers of XOR-null subsets, all and even, inside each K bitset (B, 2^L)."""
    B, L = masks.shape
    S = np.arange(1 << L)
    X = np.zeros((B, 1 << L), np.int64)
    for k in range(L):
        X ^= np.where(S >> k & 1, masks[:, k:k + 1], 0)
    zero = (X == 0).astype(np.int64)
    inside = ((S[:, None] & ~S[None, :]) == 0).astype(np.int64)   # [S, kb]: S subset of kb
    return zero @ inside, (zero * (np.bitwise_count(S) % 2 == 0)) @ inside


def parity_exhaustive(pool, lengths=(0, 1, 2, 3, 4), angles=ANGLES, guard=lambda: None):
    """Every sequence of the pool's generators up to length 4 at each common angle, on every basis input.

    States live on (input, string) pairs closed under the pool's active hops, plus one zero slot.
    The block route carries the even- and odd-hop path sums, the eigh route the amplitude, and the
    chain the cascade. nu and nu_e count XOR-null subsets of K, independently of eliminate().
    Prefixes of length L - 2 loop in Python; the last two steps are vectorized.
    """
    n, G, D = pool.n, len(pool.items), 1 << pool.n
    x = np.arange(D)
    terms = [it[2] for it in pool.items]
    m = np.array([t.mask for t in terms])
    active = np.array([t.o(x) != 0 for t in terms])
    pair = np.eye(D, dtype=bool)
    while True:
        grown = pair.copy()
        for g in range(G):
            grown[:, x ^ m[g]] |= pair & active[g]
        if (grown == pair).all():
            break
        pair = grown
    Fs, xs = np.nonzero(pair)
    Pn = len(Fs)
    pos = np.full((D, D), Pn)
    pos[Fs, xs] = np.arange(Pn)
    partner = np.c_[pos[Fs, xs ^ m[:, None]], np.full(G, Pn)]
    v = np.arange(1 << D)
    T = np.zeros((G, 1 << D), np.int64)   # T[g, reach bitset] = the bitset with every string XORed by m_g
    for bit in range(D):
        T |= (v >> bit & 1) << (bit ^ m)[:, None]
    gi = np.arange(G)[:, None]
    start = np.zeros((1, Pn + 1))
    start[0, :Pn] = xs == Fs
    total = {}
    for theta in angles:
        combine(total, parity_generator_checks(pool, theta))
        st, hp = map(np.array, zip(*(block(t, theta, x) for t in terms)))
        U = np.array([pool.U(i, theta) for i in range(G)])
        sd, hd = U[gi, x, x], U[gi, x ^ m[:, None], x]
        HC = np.where(hp != 0, 1 << x, 0).sum(1)

        def tab(stay, hop):   # (G, Pn + 1): stay at the pair, hop into it from its partner
            return np.c_[stay[:, xs], np.zeros(G)], np.c_[hop[gi, xs ^ m[:, None]], np.zeros(G)]

        (S, H), (Sd, Hd) = tab(st, hp), tab(sd, hd)
        S2, H2 = abs2(S), abs2(H)
        for L in lengths:
            for pre in itertools.product(range(G), repeat=max(L - 2, 0)):
                guard()
                Ae, Ao, Ad, C = start.astype(complex), np.zeros((1, Pn + 1), complex), start.astype(complex), start
                reach, kb, seq = (1 << x)[None], np.zeros((1, D), np.int64), np.zeros((1, 0), np.int64)
                for k in range(L):
                    if k < len(pre):
                        seq = np.c_[seq, [pre[k]]]
                    else:
                        B = len(seq)
                        Ae, Ao, Ad, C, reach, kb = (np.repeat(a, G, 0) for a in (Ae, Ao, Ad, C, reach, kb))
                        seq = np.c_[np.repeat(seq, G, 0), np.tile(np.arange(G), B)]
                    g = seq[:, k]
                    rows, p = np.arange(len(g))[:, None], partner[g]
                    Ae, Ao = S[g] * Ae + H[g] * Ao[rows, p], S[g] * Ao + H[g] * Ae[rows, p]
                    Ad = Sd[g] * Ad + Hd[g] * Ad[rows, p]
                    C = S2[g] * C + H2[g] * C[rows, p]
                    live = reach & HC[g][:, None]
                    kb = kb | (live != 0).astype(np.int64) << k
                    reach = reach | T[g[:, None], live]
                combine(total, parity_metrics(m[seq], Ae[:, :Pn], Ao[:, :Pn], Ad[:, :Pn], C[:, :Pn], kb, Fs))
            print(f"parity exhaustive n={n} theta={theta:.4g} L={L}", flush=True)
    total["n_generators"], total["n_pairs"] = G, Pn
    return total


def parity_metrics(masks, Ae, Ao, Ad, C, kb, Fs):
    rows = np.arange(len(masks))[:, None]
    cnt, cnt_e = (c[rows, kb] for c in null_counts(masks))
    nu, nu_e = np.log2(cnt).round().astype(int), np.log2(cnt_e).round().astype(int)
    nup, nuep = nu[:, Fs], nu_e[:, Fs]
    P, gap = abs2(Ad), np.abs(abs2(Ad) - C)
    return dict(
        n_sequences=len(masks), n_cases=kb.size, n_nu_positive=int((nu > 0).sum()),
        n_nue_positive=int((nu_e > 0).sum()), n_nu_positive_nue_zero=int(((nu > 0) & (nu_e == 0)).sum()),
        max_desc_nu=int(nu.max()), max_a_even_imag=float(np.abs(Ae.imag).max()),
        max_a_odd_real=float(np.abs(Ao.real).max()), max_path_sum_vs_dense=float(np.abs(Ae + Ao - Ad).max()),
        max_corrected_formula_error=float(np.abs(P - abs2(Ae) - abs2(Ao)).max()),
        max_P_minus_2nue_C=float((P - 2.0**nuep * C).max()),
        max_abs_P_minus_C_nue0=float(np.where(nuep == 0, gap, 0).max()),
        max_desc_abs_P_minus_C_nu_positive_nue0=float(np.where((nuep == 0) & (nup > 0), gap, 0).max()),
        max_desc_abs_P_minus_C_nue_positive=float(np.where(nuep > 0, gap, 0).max()),
        n_bad_nue_identity=int((cnt != cnt_e * np.where(cnt != cnt_e, 2, 1)).sum()))


def parity_seeded(count, guard=lambda: None):
    """count R1' sequences of length 4-8 on 6 modes/qubits, class-balanced, one uniform input each."""
    rng = np.random.default_rng([SEED, 2])
    ferm, paul = r1_pool(fermion_pool(6, np.random.default_rng([SEED, 1]))), r1_pool(pauli_pool(6))
    classes = defaultdict(list)
    for pool in (ferm, paul):
        for i, it in enumerate(pool.items):
            classes[it[0]].append((pool, i))
    names = sorted(classes)
    total = {}
    for j in range(count):
        if j % 1000 == 0:
            guard()
        L = int(rng.integers(4, 9))
        picks = [classes[names[rng.integers(len(names))]] for _ in range(L)]
        picks = [p[rng.integers(len(p))] for p in picks]
        signs = rng.choice((-1, 1), size=L)
        thetas = [ANGLES[rng.integers(len(ANGLES))]] * L if rng.random() < .5 else rng.uniform(0, 4 * math.pi, L)
        F = int(rng.integers(64))
        steps = [(pool.items[i][2] if sg > 0 else -pool.items[i][2], float(th))
                 for (pool, i), sg, th in zip(picks, signs, thetas)]
        r = parity_case(steps, F)
        amp = np.zeros(64, complex)
        amp[F] = 1
        for (pool, i), sg, th in zip(picks, signs, thetas):
            amp = pool.U(i, sg * th) @ amp
        Pd = abs2(amp)
        P, C, nu_e = Pd[r["b"]], r["C"], r["nu_e"]
        outside = Pd.copy()
        outside[r["b"]] = 0
        masks = np.array([[steps[k][0].mask for k in r["K"]]])
        cnt, cnt_e = (int(c[0, -1]) for c in null_counts(masks))
        mass = C * acceptance_probability(P, C, nu_e)
        combine(total, dict(
            n_sequences=1, n_nu_positive=int(r["nu"] > 0), n_nue_positive=int(nu_e > 0),
            n_nu_positive_nue_zero=int(r["nu"] > 0 and nu_e == 0), max_desc_nu=r["nu"],
            max_imag_rho=r["max_imag_rho"],
            max_path_P_vs_dense=float(max(np.abs(r["P"] - P).max(), outside.max())),
            max_corrected_formula_error=float(np.abs(r["corrected_P"] - P).max()),
            max_P_minus_2nue_C=float((P - 2.0**nu_e * C).max()),
            max_abs_P_minus_C_nue0=float(np.abs(P - C).max()) if nu_e == 0 else 0.,
            max_parity_count_minus_2nue=r["max_parity_count"] - 2**nu_e,
            max_rejection_law_error=float(np.abs(mass / mass.sum() - P).max()),
            max_rejection_rate_error=float(abs(mass.sum() - 2.0**-nu_e)),
            n_bad_nue_library=int((cnt, cnt_e) != (2**r["nu"], 2**nu_e)),
            n_bad_nue_identity=int(cnt != cnt_e * (2 if cnt != cnt_e else 1)),
            max_desc_literal_formula_error=float(np.abs(r["literal_P"] - P).max()),
            n_literal_formula_wrong=int(np.abs(r["literal_P"] - P).max() > 1e-9)))
    total["generators_fermion"], total["generators_pauli"] = len(ferm.items), len(paul.items)
    return total


def parity_ensemble_checks(N=(2, 3), scrambles=16, t=.5):
    """(c) on the exact qDRIFT ensemble of the non-diagonal 4-spin-orbital vacuum partition, from F = 5."""
    part = [term for term in vacuum_partition(*small_integrals([SEED, 3])) if term[0] != term[1]]
    lam, F = sum(abs(term[2]) for term in part), 0b0101
    rng = np.random.default_rng([SEED, 4])
    rows = []
    for rule, accept in (("plain", None), ("rails", rails), ("oriented", oriented)):
        for n in N:
            theta = lam * t / n
            P, C, bad, bad_e = ensemble(part, F, n, theta, accept, parity=True)
            row = dict(rule=rule, N=n, theta=theta, pr_nu_positive=bad, pr_nue_positive=bad_e, tv_P_C=tv(P, C),
                       max_tv_scramble=0., scrambles=scrambles, nue_scramble_mismatch=0)
            for _ in range(scrambles):
                P2, _, _, bad_e2 = ensemble(scramble_signs(part, rng.choice((-1, 1), size=len(part))),
                                            F, n, theta, accept, parity=True)
                row["max_tv_scramble"] = max(row["max_tv_scramble"], tv(P, P2))
                row["nue_scramble_mismatch"] += int(bad_e2 != bad_e)
            row["passed"] = bool(row["tv_P_C"] <= bad_e + TOL and row["max_tv_scramble"] <= bad_e + TOL
                                 and not row["nue_scramble_mismatch"])
            rows.append(row)
            print(f"parity ensemble {rule} N={n}", flush=True)
    return dict(terms=len(part), lam=lam, F=F, t=t, scramble_seed=[SEED, 4], rows=rows)


def naphthalene_parity(R=1000, Ns=(5, 10, 15, 20, 25), ks=(1, 2, 3), guard=lambda: None):
    """Descriptive: diagonal-free circuits and Pr(nu = 0), Pr(nu_e = 0) under paper timing (t = 1)."""
    path = DATA / "naphthalene_cas1010.json"
    raw = path.read_bytes()
    rec = json.loads(raw)
    part = vacuum_partition(np.array(rec["h1"]), np.array(rec["eri"]))
    F, lam = int(rec["hf_index"]), sum(abs(term[2]) for term in part)
    rows = []
    for rule, accept in (("rails", rails), ("oriented", oriented)):
        for N in Ns:
            for k in ks:
                guard()
                rng = np.random.default_rng([SEED, 3, N, k])
                free = nu0 = nue0 = nu0_all = refined0 = 0
                for _ in range(R):
                    steps = circuit(part, draw(part, N, rng, F, accept), 1, k)
                    K, _, nu = structure(steps, F)
                    ok = all(t.mask for t, _ in steps)
                    nu_e = even_nullity(steps, K) if ok else nu
                    free, nu0_all, refined0 = free + ok, nu0_all + (nu == 0), refined0 + (nu_e == 0)
                    nu0, nue0 = nu0 + (ok and nu == 0), nue0 + (ok and nu_e == 0)
                rows.append(dict(rule=rule, N=N, k=k, theta=k * lam / N, R=R, n_no_diagonal=free,
                                 frac_no_diagonal=free / R,
                                 pr_nu0_given_no_diagonal=nu0 / free if free else None,
                                 pr_nue0_given_no_diagonal=nue0 / free if free else None,
                                 pr_nu0_all=nu0_all / R, pr_refined0_all=refined0 / R))
                print(f"naphthalene {rule} N={N} k={k} free={free}", flush=True)
    return dict(input=str(path), input_sha256=hashlib.sha256(raw).hexdigest(), terms=len(part),
                diagonal_terms=sum(term[0] == term[1] for term in part), lam=lam, F=F, t=1,
                seed="default_rng([20261213, 3, N, k]), fresh per rule", rows=rows,
                refined_definition="nu_e on diagonal-free circuits, nu otherwise")


def parity_verdict(rec):
    checks = []
    for name in ("exhaustive_A", "exhaustive_B", "seeded"):
        for k, v in rec[name].items():
            if k.startswith("max_") and not k.startswith("max_desc_"):
                checks.append(v <= (TOL_T1 if k.endswith(("_vs_dense", "_vs_eigh")) else TOL))
            elif k.startswith("n_bad_"):
                checks.append(v == 0)
    checks += [r["passed"] for r in rec["ensemble"]["rows"]]
    w = rec["witnesses"]
    checks += [w["necessity_confirmed"], w["controls_confirmed"]]
    return all(checks), len(checks)


def parity(out, seeded_count=10**5, replicates=1000):
    if not 1 <= seeded_count <= 10**5 or not 1 <= replicates <= 1000:
        raise ValueError("counts must be positive and within the registered bounds")
    start = time.monotonic()
    head, dirty = revision()
    note = cf.ROOT / "sandbox-handoffs/mathgraph-z8kj-parity.md"
    out = Path(out)
    rec = dict(bead="mathgraph-z8kj", source_revision=head, dirty_worktree=dirty, numpy=np.__version__,
               python=sys.version.split()[0], angles=list(ANGLES), seed=SEED, tol=TOL, tol_t1=TOL_T1,
               generator_version="z8kj-v1", budget=dict(seconds=MAX_SECONDS, rss_bytes=MAX_RSS_BYTES),
               requested_counts=dict(seeded=seeded_count, naphthalene_replicates=replicates),
               verifier_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
               protocol_sha256=hashlib.sha256(note.read_bytes()).hexdigest(),
               command=" ".join(["uv run python -m mathgraph.discovery.cascade", *sys.argv[1:]]))

    def guard():
        if time.monotonic() - start >= MAX_SECONDS or max_rss_bytes() > MAX_RSS_BYTES:
            raise BudgetExceeded("registered wall-time or peak-RSS limit reached")

    def save():
        rec.update(seconds=time.monotonic() - start, max_rss_bytes=max_rss_bytes())
        tmp = out.with_suffix(out.suffix + ".tmp")
        tmp.write_text(json.dumps(rec, indent=2, sort_keys=True, allow_nan=False) + "\n")
        tmp.replace(out)

    w = r1_witnesses()
    printed = w["printed_formula_confirmed"] or w["inactive_block_diagonal_confirmed"]
    rec.update(witnesses=w, finite_checks="in_progress",
               verdict="falsified as printed; corrected R1' under test" if printed else "under test")
    save()
    pool_a = r1_pool(fermion_pool(4, np.random.default_rng([SEED, 0]), full=False))
    pool_b = r1_pool(pauli_pool(3))
    phases = (("exhaustive_B", lambda: parity_exhaustive(pool_b, guard=guard)),
              ("exhaustive_A", lambda: parity_exhaustive(pool_a, guard=guard)),
              ("seeded", lambda: parity_seeded(seeded_count, guard=guard)),
              ("ensemble", parity_ensemble_checks),
              ("naphthalene", lambda: naphthalene_parity(replicates, guard=guard)))
    try:
        for name, run in phases:
            guard()
            rec[name] = run()
            save()
        passed, n_checks = parity_verdict(rec)
        rec.update(finite_checks="passed" if passed else "failed", n_checks=n_checks)
    except BudgetExceeded as exc:
        rec.update(finite_checks="inconclusive", reason=str(exc))
    save()
    print(f"verdict={rec['verdict']} finite_checks={rec['finite_checks']} seconds={rec['seconds']:.1f}")
    return rec, printed


# Exact replay of SqDRIFT's coronene circuits (mathgraph-p7qx,
# preregistered in sandbox-handoffs/mathgraph-p7qx-prereg.md).

REPLAY_RULES = ("eff", "plain", "ibm")
REPLAY_N = (5, 10, 15, 20, 25)
KILL_SUPPORT = 5 * 10**7


def intersects_both(term, creatable, annihilable):
    """qiskit-fermions filter_trivial: the mode support meets the known-unoccupied and known-occupied sets."""
    support = _touched_modes(term)
    return bool(support & creatable) and bool(support & annihilable)


def perm_sign(seq):
    return (-1) ** sum(a > b for a, b in itertools.combinations(seq, 2))


def ibm_op(actions):
    """Normal-ordered [[dag, mode], ...] as (I, J, sign): the string is sign A_I^dag A_J with I, J sorted."""
    if [dag for dag, _ in actions] != sorted((dag for dag, _ in actions), reverse=True):
        raise ValueError(f"not normal ordered: {actions}")
    I = tuple(m for dag, m in actions if dag)
    J = tuple(m for dag, m in actions if not dag)[::-1]   # ladder() applies J[0] first
    return tuple(sorted(I)), tuple(sorted(J)), perm_sign(I) * perm_sign(J)


def ibm_generator(group, eps=None):
    """Sum of a group's members with coefficients reduced to signs; eps flips each Hermitian pair.

    A pair takes the eps of its member whose canonical (I, J) is the smaller.
    """
    ops, flip = {}, {}
    for i, (actions, c) in enumerate(group["terms"]):
        I, J, sign = ibm_op(actions)
        ops[I, J] = sign * np.sign(c)
        if (I, J) <= (J, I):
            flip[I, J] = 1 if eps is None else int(eps[i])
    if len(ops) != len(group["terms"]) or any(ops.get((J, I)) != s for (I, J), s in ops.items()):
        raise ValueError(f"group is not a sum of Hermitian pairs: {group}")
    # Each off-diagonal pair appears twice, and fermion() adds the adjoint, hence the 1/2.
    return merge(*(fermion(I, J, s * flip[min((I, J), (J, I))] * (1 if I == J else .5))
                   for (I, J), s in ops.items()))


@lru_cache(maxsize=None)
def replay_setup(rule, data):
    """(rows, gen(j, scrambled), accept, lam, F) for a rule; rows are drawable (I, J, c, n, h) tuples."""
    qchem = Path(data) / "qchem"
    d = json.loads((qchem / "coronene_cas2424.json").read_text())
    F = int(d["hf_index"])
    if rule == "ibm":
        groups = json.loads((qchem / "coronene_cas2424_ibm_groups.json").read_text())["groups"]
        rows = [(tuple(sorted({m for a, _ in g["terms"] for _, m in a})), (), g["weight"], (), ()) for g in groups]
        start = np.cumsum([0] + [len(g["terms"]) for g in groups])
        eps = np.random.default_rng([SEED, 8, 1]).choice((-1, 1), size=start[-1])

        def gen(j, scrambled):
            return ibm_generator(groups[j], eps[start[j]:start[j + 1]] if scrambled else None)

        accept = intersects_both
    else:
        rows = vacuum_partition(np.array(d["h1"]), np.array(d["eri"]))
        eps = np.random.default_rng([SEED, 8]).choice((-1, 1), size=len(rows))

        def gen(j, scrambled):
            I, J, c, n, h = rows[j]
            return fermion(I, J, np.sign(c) * (eps[j] if scrambled else 1), n, h)

        accept = rails if rule == "eff" else None
    return rows, gen, accept, float(sum(abs(r[2]) for r in rows)), F


def closure_check(steps, F, x, amp, law, limit=24):
    """Max |P| and |C| gaps between the sparse results and a dense run on F ^ span(masks).

    The dense run exponentiates each 2x2 block with eigh, independently of block().
    Returns None when the span exceeds 2^limit strings.
    """
    basis = sorted((v for v, _ in eliminate([t.mask for t, _ in steps])[0].values()), reverse=True)
    if len(basis) > limit:
        return None

    def coord(m):
        c = 0
        for i, b in enumerate(basis):
            if m >> (b.bit_length() - 1) & 1:
                m, c = m ^ b, c | 1 << i
        assert m == 0
        return c

    X = np.array([F], np.int64)
    for b in basis:
        X = np.r_[X, X ^ b]   # X[i] = F ^ (basis vectors at the set bits of i)
    idx = np.arange(len(X))
    psi, L = (idx == 0).astype(complex), (idx == 0).astype(float)
    for t, theta in steps:
        if not t.mask:
            psi = psi * np.exp(-1j * theta * np.real(t.d(X)))
            continue
        lo = idx[idx < idx ^ coord(t.mask)]
        hi = lo ^ coord(t.mask)
        H = np.zeros((len(lo), 2, 2), complex)
        H[:, 0, 0], H[:, 1, 1], H[:, 1, 0], H[:, 0, 1] = t.d(X[lo]), t.d(X[hi]), t.o(X[lo]), t.o(X[hi])
        keys, inv = np.unique(H.reshape(len(lo), 4).view(float), axis=0, return_inverse=True)
        w, V = np.linalg.eigh(np.ascontiguousarray(keys).view(complex).reshape(-1, 2, 2))
        U = ((V * np.exp(-1j * theta * w)[:, None, :]) @ V.conj().swapaxes(1, 2))[inv.reshape(-1)]
        Q = abs2(U)
        for v, G in ((psi, U), (L, Q)):
            a, b = v[lo], v[hi]
            v[lo], v[hi] = G[:, 0, 0] * a + G[:, 0, 1] * b, G[:, 1, 0] * a + G[:, 1, 1] * b
    order = np.argsort(X)
    pos = order[np.searchsorted(X[order], x)]
    assert np.array_equal(X[pos], x)
    Ps, Cs = np.zeros(len(X)), np.zeros(len(X))
    Ps[pos], Cs[pos] = abs2(amp), law
    return float(np.abs(abs2(psi) - Ps).max()), float(np.abs(L - Cs).max()), len(X)


def wilson(hits, n, z=1.959963984540054):
    p, d = hits / n, 1 + z * z / n
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [(p + z * z / (2 * n)) / d - half, (p + z * z / (2 * n)) / d + half]


def replay_cell(rule, N, k, data, circuits=1000, shots=1024, t=1., checks=10):
    """Exact P_W, C_W and sign-scrambled P'_W for one (rule, N, k) cell, with shots and exact ensemble TVs."""
    cpu = time.process_time()
    rows, gen, accept, lam, F = replay_setup(rule, str(data))
    theta = k * lam * t / N
    picked = set(np.random.default_rng([SEED, 9, REPLAY_RULES.index(rule), N, k])
                 .choice(circuits, min(checks, circuits), replace=False).tolist())
    stats, ens = defaultdict(list), ([], [], [], [])
    shot_rows = {name: [] for name in ("P", "C", "Pscr")}
    dense = dict(n=0, skipped=0, max_P_error=0., max_C_error=0., max_strings=0)
    for s in range(circuits):
        rng = np.random.default_rng([SEED, 7, N, k, s])
        draws = draw(rows, N, rng, F, accept)
        steps = [(gen(j, False), theta) for j in draws]
        x, a = evolve(steps, F)
        xc, c = evolve(steps, F, law=True)
        xs, a2 = evolve([(gen(j, True), theta) for j in draws], F)
        if not (np.array_equal(x, xc) and np.array_equal(x, xs)):
            raise RuntimeError(f"support mismatch in {rule} N={N} k={k} s={s}")
        if len(x) > KILL_SUPPORT:
            raise RuntimeError("kill criterion: support above 5e7 (unreachable for N <= 25)")
        K, rank, nu = structure(steps, F)
        P, P2 = abs2(a), abs2(a2)
        for key, v in (("support", len(x)), ("K", len(K)), ("rank", rank), ("nu", nu),
                       ("mass_error", max(abs(P.sum() - 1), abs(c.sum() - 1), abs(P2.sum() - 1)))):
            stats[key].append(v)
        for (name, out), law in zip(shot_rows.items(), (P, c, P2)):
            b, n = np.unique(rng.choice(x, shots, p=law / law.sum()), return_counts=True)
            out.append((np.full(len(b), s), b, n))
        for acc, v in zip(ens, (x, P, c, P2)):
            acc.append(v)
        if s in picked:
            gap = closure_check(steps, F, x, a, c)
            if gap is None:
                dense["skipped"] += 1
            else:
                dense["n"] += 1
                dense["max_P_error"] = max(dense["max_P_error"], gap[0])
                dense["max_C_error"] = max(dense["max_C_error"], gap[1])
                dense["max_strings"] = max(dense["max_strings"], gap[2])
    u, inv = np.unique(np.concatenate(ens[0]), return_inverse=True)
    Pe, Ce, Se = (np.bincount(inv, weights=np.concatenate(v), minlength=len(u)) / circuits for v in ens[1:])
    support, nu = np.array(stats["support"]), np.array(stats["nu"])
    cell = dict(
        rule=rule, N=N, k=k, theta=theta, lam=lam, circuits=circuits, shots=shots,
        support_max=int(support.max()), support_median=float(np.median(support)),
        support_mean=float(support.mean()), support_quantiles={q: float(np.quantile(support, q / 100))
                                                             for q in (90, 99)},
        rank_max=int(max(stats["rank"])), K_mean=float(np.mean(stats["K"])),
        nu_histogram={int(v): int(n) for v, n in zip(*np.unique(nu, return_counts=True))},
        pr_nu0=float((nu == 0).mean()), pr_nu0_wilson95=wilson(int((nu == 0).sum()), circuits),
        pr_nu_positive=float((nu > 0).mean()), max_mass_error=float(max(stats["mass_error"])),
        ensemble_support=len(u), tv_P_C=float(.5 * np.abs(Pe - Ce).sum()),
        tv_P_Pscr=float(.5 * np.abs(Pe - Se).sum()), tv_C_Pscr=float(.5 * np.abs(Ce - Se).sum()),
        dense_check=dense, cpu_seconds=time.process_time() - cpu, worker_max_rss_bytes=max_rss_bytes())
    shots_out = {name: tuple(np.concatenate(z) for z in zip(*out)) for name, out in shot_rows.items()}
    print(f"cell {rule} N={N} k={k} cpu={cell['cpu_seconds']:.1f}s pr_nu0={cell['pr_nu0']:.3f} "
          f"tv_PC={cell['tv_P_C']:.4f} tv_PP'={cell['tv_P_Pscr']:.4f}", flush=True)
    return cell, shots_out


def _replay_job(args):
    return replay_cell(*args)


def replay_verdicts(cells):
    """Preregistered P1-P3 per rule (eff is scored; plain and ibm are descriptive), plus consistency checks."""
    out = {}
    for rule in REPLAY_RULES:
        rc = [c for c in cells if c["rule"] == rule]
        if not rc:
            continue
        verdict = dict(
            P1=all(c["support_max"] <= 2**c["N"] and c["support_median"] <= 2**(c["N"] / 2) for c in rc),
            P2=all(c["pr_nu0"] >= .5 for c in rc if c["N"] <= 15),
            P3=all(c["tv_P_C"] <= .05 and c["tv_P_Pscr"] <= .05 for c in rc if c["N"] <= 20))
        out[rule] = {key: "confirmed" if ok else "falsified" for key, ok in verdict.items()} | dict(
            tv_bounds_hold=all(c["tv_P_C"] <= c["pr_nu_positive"] + TOL
                               and c["tv_P_Pscr"] <= c["pr_nu_positive"] + TOL for c in rc),
            dense_checks_pass=all(c["dense_check"]["max_P_error"] <= TOL
                                  and c["dense_check"]["max_C_error"] <= TOL for c in rc),
            dense_checks=sum(c["dense_check"]["n"] for c in rc),
            dense_skipped=sum(c["dense_check"]["skipped"] for c in rc),
            max_mass_error=max(c["max_mass_error"] for c in rc))
    return out


def coronene(out, npz_dir, data, workers=4, circuits=1000, shots=1024, rules=REPLAY_RULES, Ns=REPLAY_N):
    import multiprocessing as mp

    start, cpu = time.monotonic(), time.process_time()
    head, dirty = revision()
    qchem = data / "qchem"
    jobs = [(rule, N, k, str(data), circuits, shots) for N in sorted(Ns, reverse=True)
            for rule in rules for k in (1, 2, 3)]
    with mp.get_context("spawn").Pool(workers) as pool:
        results = list(pool.imap_unordered(_replay_job, jobs))
    cells = sorted((c for c, _ in results), key=lambda c: (REPLAY_RULES.index(c["rule"]), c["N"], c["k"]))
    npz_dir = Path(npz_dir)
    npz_dir.mkdir(parents=True, exist_ok=True)
    files = {}
    for name in ("P", "C", "Pscr"):
        for rule in rules:
            for N in Ns:
                parts = [(c["k"], sh[name]) for c, sh in results if c["rule"] == rule and c["N"] == N]
                path = npz_dir / f"{name}-{rule}-N{N}.npz"
                np.savez_compressed(path, k=np.concatenate([np.full(len(s), k, np.uint8) for k, (s, _, _) in parts]),
                                    circuit=np.concatenate([s for _, (s, _, _) in parts]).astype(np.uint16),
                                    det=np.concatenate([b for _, (_, b, _) in parts]).astype(np.uint64),
                                    count=np.concatenate([n for _, (_, _, n) in parts]).astype(np.uint16))
                files[path.name] = path.stat().st_size
    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu_total = time.process_time() - cpu + children.ru_utime + children.ru_stime
    child_rss = children.ru_maxrss * (1 if sys.platform == "darwin" else 1024)
    inputs = {p: hashlib.sha256((qchem / p).read_bytes()).hexdigest()
              for p in ("coronene_cas2424.json", "coronene_cas2424_ibm_groups.json")}
    lams = {rule: next(c["lam"] for c in cells if c["rule"] == rule) for rule in rules}
    rec = dict(
        bead="mathgraph-p7qx", source_revision=head, dirty_worktree=dirty, numpy=np.__version__,
        python=sys.version.split()[0], input_sha256=inputs,
        script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), prereg="sandbox-handoffs/mathgraph-p7qx-prereg.md",
        command=" ".join(["uv run python -m mathgraph.discovery.cascade", *sys.argv[1:]]),
        rules=dict(eff="V + rails (primary)", plain="V, i.i.d. draws (control)",
                   ibm="IBM qiskit-fermions groups + intersects-both (secondary)"),
        lambda_by_rule=lams, t=1., k=[1, 2, 3], N=list(Ns), circuits_per_cell=circuits, shots=shots,
        seeds=dict(circuit=[SEED, 7, "N", "k", "s"], scramble_V=[SEED, 8], scramble_ibm=[SEED, 8, 1],
                   dense_pick=[SEED, 9, "rule_index", "N", "k"]),
        cells=cells, verdicts=replay_verdicts(cells), npz_dir=str(npz_dir), npz_bytes=files,
        npz_total_bytes=sum(files.values()), wall_seconds=time.monotonic() - start, cpu_seconds=cpu_total,
        workers=workers, max_child_rss_bytes=child_rss, parent_max_rss_bytes=max_rss_bytes(),
        budget=dict(cpu_seconds=4 * 3600, rss_bytes=8 * 10**9))
    rec["budget"]["within"] = bool(cpu_total <= 4 * 3600 and max(child_rss * workers, max_rss_bytes()) <= 8 * 10**9
                                   and circuits == 1000 and shots == 1024)
    Path(out).write_text(json.dumps(rec, indent=1, allow_nan=False) + "\n")
    print(json.dumps(rec["verdicts"], indent=1))
    return rec


def main():
    if sys.argv[1:2] == ["study"]:   # mathgraph-1qqh, see cascade_study.py
        from . import cascade_study
        return cascade_study.main(sys.argv[2:])
    if sys.argv[1:2] == ["regime"]:  # mathgraph-tggn, see cascade_regime.py
        from . import cascade_regime
        return cascade_regime.main(sys.argv[2:])
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("verify")
    v.add_argument("--out", default=str(cf.ROOT / "results/mathgraph-ks6i.json"))
    v.add_argument("--seeded", type=int, default=10**5)
    v.add_argument("--random", type=int, default=10**4)
    p = sub.add_parser("parity")
    p.add_argument("--out", default=str(cf.ROOT / "results/mathgraph-z8kj.json"))
    p.add_argument("--seeded", type=int, default=10**5)
    p.add_argument("--replicates", type=int, default=1000)
    r = sub.add_parser("coronene")
    r.add_argument("--out", default=str(cf.ROOT / "results/mathgraph-p7qx.json"))
    r.add_argument("--data", default=str(DATA.parent), help="mathgraph-data root (default $MATHGRAPH_DATA)")
    r.add_argument("--npz-dir", help="default DATA/coronene-replay")
    r.add_argument("--workers", type=int, default=4)
    r.add_argument("--circuits", type=int, default=1000)
    r.add_argument("--shots", type=int, default=1024)
    r.add_argument("--rules", nargs="+", default=list(REPLAY_RULES), choices=REPLAY_RULES)
    r.add_argument("--N", nargs="+", type=int, default=list(REPLAY_N))
    args = ap.parse_args()
    if args.cmd == "parity":
        rec, printed = parity(args.out, args.seeded, args.replicates)
        sys.exit(2 if rec["finite_checks"] != "passed" else 1 if printed else 0)
    if args.cmd == "coronene":
        coronene(args.out, args.npz_dir or Path(args.data) / "coronene-replay", Path(args.data), args.workers,
                 args.circuits, args.shots, args.rules, args.N)
        return
    rec = verify(args.out, args.seeded, args.random)
    sys.exit(1 if rec["verdict"] == "falsified" else 2)


if __name__ == "__main__":
    main()

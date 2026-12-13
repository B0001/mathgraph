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


def sample(steps, F, rng):
    """Exact draw from P_W: propose b from the cascade chain, accept w.p. P(b) / (2^nu C(b)).

    Returns (b, proposals). After computing K, each proposal uses N block
    evaluations and at most 2^nu pattern walks.
    """
    K, _, nu = structure(steps, F)
    for tries in itertools.count(1):
        b = int(F)
        for t, theta in steps:
            if rng.random() < abs2(block(t, theta, b)[1]):
                b ^= t.mask
        a = coset(steps, F, b, K)
        if rng.random() < acceptance_probability(abs2(a.sum()), abs2(a).sum(), nu):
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


def ensemble(part, F, N, theta, accept=None):
    """Exact P_N, C_N (dicts) and Pr(nu > 0) over every N-draw sequence of the drawing rule."""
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
    P, C, bad = defaultdict(float), defaultdict(float), 0.
    for draws, w, *_ in layer:
        steps = [(fermion(I, J, np.sign(c), n, h), theta) for I, J, c, n, h in (part[j] for j in draws)]
        for b, v in zip(*evolve(steps, F)):
            P[int(b)] += w * abs2(v)
        for b, v in zip(*evolve(steps, F, law=True)):
            C[int(b)] += w * v
        bad += w * (structure(steps, F)[2] > 0)
    return P, C, bad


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


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("verify")
    v.add_argument("--out", default=str(cf.ROOT / "results/mathgraph-ks6i.json"))
    v.add_argument("--seeded", type=int, default=10**5)
    v.add_argument("--random", type=int, default=10**4)
    args = ap.parse_args()
    rec = verify(args.out, args.seeded, args.random)
    sys.exit(1 if rec["verdict"] == "falsified" else 2)


if __name__ == "__main__":
    main()

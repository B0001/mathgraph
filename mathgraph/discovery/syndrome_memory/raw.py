"""Exact checks for the raw two-setting suffix readout of mathgraph-qe0c.

Bit q is wire q: R syndrome bits low, then k logical bits. A Pauli is
(sign, x, z) for sign * i^#Y X^x Z^z. Gaussian-integer matrices are
(real, imaginary) int64 pairs scaled by 2^((b+k)/2), which clears the
quarter-pi and logical X-basis denominators.
"""
import argparse
import functools
import hashlib
import itertools
import json
import math
import platform
import resource
import subprocess
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
PROTOCOL = ROOT / "sandbox-handoffs/syndrome-memory/raw-prereg.md"
RESULT = ROOT / "results/syndrome-memory-raw.json"
COMMAND = "uv run python -m mathgraph.discovery.syndrome_memory.raw"
R = 2  # syndrome wires in the exhaustive domain
MASK = (1 << R) - 1
MAX_SECONDS = 5400
MAX_BYTES = 3_000_000_000
KILLING = {"flat diagonal", "zero off B"}  # prereg: these refute the flat-row claim
_O = np.zeros((2, 2), np.int64)
LETTERS = (  # standard I, X, Z, Y indexed by x + 2z, independent of the mask phase rule
    (np.eye(2, dtype=np.int64), _O), (np.array([[0, 1], [1, 0]]), _O),
    (np.diag([1, -1]), _O), (_O, np.array([[0, -1], [1, 0]])))


class Discrepancy(AssertionError):
    pass


def _need(ok, kind, **detail):
    if not ok:
        raise Discrepancy(kind, detail)


def _dump(a):
    return [[[int(re), int(im)] for re, im in zip(*rows)] for rows in zip(*a)]


def mul(a, b):
    return a[0] @ b[0] - a[1] @ b[1], a[0] @ b[1] + a[1] @ b[0]


def dagger(a):
    return a[0].T, -a[1].T


def parity(word):
    return word.bit_count() & 1


def pauli_matrix(sign, x, z, n):
    out = (np.ones((1, 1), np.int64), np.zeros((1, 1), np.int64))
    for q in reversed(range(n)):  # wire 0 is the least significant factor
        p = LETTERS[(x >> q & 1) + 2 * (z >> q & 1)]
        out = (np.kron(out[0], p[0]) - np.kron(out[1], p[1]),
               np.kron(out[0], p[1]) + np.kron(out[1], p[0]))
    return sign * out[0], sign * out[1]


@functools.lru_cache(maxsize=64)
def _unitary(k, paulis):
    eye = np.eye(1 << (R + k), dtype=np.int64)
    v = (eye, 0 * eye)
    for p in paulis:  # gate order: later gates act on the left
        re, im = pauli_matrix(*p, R + k)
        v = mul((eye + im, -re), v)  # sqrt(2) exp(-i pi/4 P) = I - iP
    return v


def effects(k, paulis, inputs):
    """Scaled setting-X amplitude row <s,x|V and effect for each raw (s, x)."""
    cols = [u | l << R for l in range(1 << k) for u in sorted(inputs)]
    v = tuple(part[:, cols] for part in _unitary(k, paulis))
    out = {}
    for s, x in itertools.product(range(1 << R), range(1 << k)):
        bra = np.array([[int(w & MASK == s) * (-1) ** parity(x & w >> R)
                         for w in range(1 << (R + k))]])
        row = (bra @ v[0], bra @ v[1])
        out[s, x] = row, mul(dagger(row), row)
    return out


def _span(columns):
    words = {0}
    for c in columns:
        words |= {w ^ c for w in words}
    return words


def _subspaces(words):
    words = sorted(words)
    for pick in range(1 << len(words)):
        sub = frozenset(w for i, w in enumerate(words) if pick >> i & 1)
        if 0 in sub and all(u ^ w in sub for u in sub for w in sub):
            yield sub


def _symplectic(p, q):
    return parity(p[1] & q[2] ^ p[2] & q[1])


def _coordinates(paulis, word):
    columns = [p[1] & MASK for p in paulis]
    return next(m for m in range(1 << len(columns))
                if functools.reduce(int.__xor__, (c for i, c in enumerate(columns)
                                                  if m >> i & 1), 0) == word)


def label(k, paulis, inputs, s, x):
    """Predicted class (L2): logical frame x + H beta and the D-character of K beta."""
    beta = _coordinates(paulis, s)
    kb = frame = 0
    for i, p in enumerate(paulis):
        bit = beta >> i & 1
        for j in range(i):
            bit ^= beta >> j & _symplectic(p, paulis[j])
        kb |= bit << i
        if beta >> i & 1:
            frame ^= p[2] >> R
    return x ^ frame, tuple(parity(_coordinates(paulis, u) & kb) for u in sorted(inputs))


def check_case(k, paulis, inputs):
    """Check L1 and L2 for one pivot list and input subspace D. Returns t."""
    b, d = len(paulis), len(inputs) << k
    t = d.bit_length() - 1 - k
    suffix = _span(p[1] & MASK for p in paulis)
    total = (np.zeros((d, d), np.int64), np.zeros((d, d), np.int64))
    keys, rows = [], []
    for (s, x), (row, effect) in effects(k, paulis, inputs).items():
        live = s in suffix
        diag = np.diagonal(effect[0])
        witness = dict(s=s, x=x, scaled_effect=_dump(effect))
        _need(not np.diagonal(effect[1]).any() and (diag == live).all(), "flat diagonal", **witness)
        _need(live or not (effect[0].any() or effect[1].any()), "zero off B", **witness)
        square = mul(effect, effect)
        _need(all((sq == d * live * e).all() for sq, e in zip(square, effect)), "rank one", **witness)
        total = (total[0] + effect[0], total[1] + effect[1])
        if live:
            keys.append((s, x))
            rows.append(row)
    _need((total[0] == (1 << b + k) * np.eye(d, dtype=np.int64)).all() and not total[1].any(),
          "completeness")
    cols = [u | l << R for l in range(1 << k) for u in sorted(inputs)]
    read = np.eye(1 << (R + k), dtype=np.int64)[:, cols]  # setting Z raw outcomes
    _need((read.sum(axis=0) == 1).all() and all(
        read[w].any() == (w & MASK in inputs) for w in range(1 << (R + k))), "setting Z")
    a = (np.vstack([r[0] for r in rows]), np.vstack([r[1] for r in rows]))
    gram = mul(a, dagger(a))
    size = gram[0] ** 2 + gram[1] ** 2
    labels = [label(k, paulis, inputs, s, x) for s, x in keys]
    same = np.array([[u == w for w in labels] for u in labels])
    _need(np.isin(size, (0, d * d)).all() and ((size != 0) == same).all(), "classes",
          raw=keys, labels=labels, gram=_dump(gram))
    counts = Counter(labels)
    _need(len(counts) == d and set(counts.values()) == {1 << (b - t)}, "class sizes",
          labels=labels)
    return t


def route_control():
    """Z versus the flat rank-one {X, Y} POVM, simulated with classical memory only."""
    e1, e2 = 0.75, math.sqrt(7) / 4
    sx, sy, sz = (np.array(m, complex) for m in (
        [[0, 1], [1, 0]], [[0, -1j], [1j, 0]], [[1, 0], [0, -1]]))
    one = np.eye(2)
    letters = (("x", sx), ("y", sy))
    joint = {(p, a, c): (one + a * e1 * sz + c * e2 * m) / 8  # letter chosen with probability 1/2
             for p, m in letters for a in (1, -1) for c in (1, -1)}
    true = {"Z": {a: (one + a * sz) / 2 for a in (1, -1)},
            "X": {(p, c): (one + c * m) / 4 for p, m in letters for c in (1, -1)}}
    sim = {"Z": {a: sum(g for (_, a2, _), g in joint.items() if a2 == a) for a in (1, -1)},
           "X": {(p, c): sum(g for (p2, _, c2), g in joint.items() if (p2, c2) == (p, c))
                 for p, _ in letters for c in (1, -1)}}
    _need(min(np.linalg.eigvalsh(g).min() for g in joint.values()) > -1e-12 and
          np.allclose(sum(joint.values()), one), "route control POVM")
    _need(all(np.allclose(np.diag(f), np.trace(f) / 2) and np.allclose(f @ f, np.trace(f) * f)
              for f in true["X"].values()), "route control flat rows")
    worst = {}
    for setting, povm in true.items():
        diff = [povm[o] - sim[setting][o] for o in povm]
        _need(all(abs(np.trace(g)) < 1e-12 for g in diff), "route control traceless")
        # tr(rho G) = r.w/2 for rho = (I + r.sigma)/2, so TV = sum |r.w| / 4.
        w = [np.real([np.trace(g @ m) for m in (sx, sy, sz)]) for g in diff]
        worst[setting] = max(np.linalg.norm(sum(sg * v for sg, v in zip(signs, w)))
                             for signs in itertools.product((1, -1), repeat=len(w))) / 4
    target = (1 - math.sqrt(0.5)) / 2
    return dict(eta=["3/4", "sqrt(7)/4"], worst_tv={k: round(v, 12) for k, v in worst.items()},
                target=round(target, 12), below_target=bool(max(worst.values()) < target - 0.02))


def _resources(start):
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    if sys.platform != "darwin":
        rss *= 1024
    return dict(wall_seconds=round(time.monotonic() - start, 6), peak_rss_bytes=rss)


def _check_limits(usage):
    if not (0 <= usage["wall_seconds"] < MAX_SECONDS and 0 < usage["peak_rss_bytes"] < MAX_BYTES):
        raise RuntimeError(f"INCONCLUSIVE: resource limit {usage}")


def exhaustive():
    start = time.monotonic()
    shapes = Counter()
    lists = 0
    for k in (0, 1):
        decorations = list(itertools.product((1, -1), range(1 << R), range(1 << k), range(1 << k)))
        for b in range(R + 1):
            # Distinct nonzero columns of GF(2)^2 are independent.
            for columns in itertools.permutations(range(1, 1 << R), b):
                for decor in itertools.product(decorations, repeat=b):
                    paulis = tuple((sign, c | lx << R, g | lz << R)
                                   for c, (sign, g, lx, lz) in zip(columns, decor))
                    lists += 1
                    for inputs in _subspaces(_span(columns)):
                        try:
                            shapes[k, b, check_case(k, paulis, inputs)] += 1
                        except Discrepancy as error:
                            return dict(first_failure=dict(
                                k=k, paulis=paulis, D=sorted(inputs), kind=error.args[0],
                                detail=error.args[1] if len(error.args) > 1 else {}))
                    if lists % 256 == 0:
                        _check_limits(_resources(start))
    return dict(lists=lists, cases=sum(shapes.values()),
                raw_effects=sum(n << (R + k) for (k, _, _), n in shapes.items()),
                shapes=[[k, b, t, n] for (k, b, t), n in sorted(shapes.items())])


def _hashes():
    files = (PROTOCOL, PROTOCOL.with_name("raw.md"), Path(__file__).resolve(),
             ROOT / "tests/test_syndrome_memory_raw.py")
    return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in files}


def _record():
    start = time.monotonic()
    hashes = _hashes()
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    checks = dict(exhaustive=exhaustive(), route_control=route_control())
    if hashes != _hashes():
        raise RuntimeError("source changed during enumeration")
    usage = _resources(start)
    _check_limits(usage)
    failure = checks["exhaustive"].get("first_failure")
    if failure:
        verdict = "KILL" if failure["kind"] in KILLING else "INCONCLUSIVE"
    else:
        verdict = "PASS" if checks["route_control"]["below_target"] else "INCONCLUSIVE"
    return dict(bead="mathgraph-qe0c", command=COMMAND + " --record",
                replay=COMMAND + " --verify", sha256=hashes,
                inputs=("Ordered independent pivot lists of length 0..2 on 2 syndrome bits, "
                        "k=0,1, all signs, Z and logical decorations, every D within the "
                        "suffix span; qubit route control"),
                budget=dict(seconds=MAX_SECONDS, rss_bytes=MAX_BYTES, cores=2),
                workers=1, run=dict(revision=revision, python=sys.version,
                                    numpy=np.__version__, platform=platform.platform(),
                                    usage=usage),
                checks=checks, verdict=verdict,
                scope="Universal proof in raw.md plus exact finite checks; delayed choice only")


def _compare(saved, fresh):
    for record in (saved, fresh):
        _check_limits(record["run"]["usage"])
    for key in (saved.keys() | fresh.keys()) - {"run"}:
        if key not in saved or key not in fresh or saved[key] != fresh[key]:
            raise ValueError(f"evidence differs in {key}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--record", action="store_true")
    mode.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    if args.record and RESULT.exists():
        parser.error(f"refusing to replace {RESULT}")
    with tempfile.TemporaryDirectory() as tmp:
        scratch = Path(tmp) / RESULT.name
        scratch.write_text(json.dumps(_record(), sort_keys=True, indent=2) + "\n")
        fresh = json.loads(scratch.read_text())
        if args.verify:
            _compare(json.loads(RESULT.read_text()), fresh)
        else:
            with RESULT.open("xb") as out:
                out.write(scratch.read_bytes())
        print(fresh["verdict"], {k: v for k, v in fresh["checks"]["exhaustive"].items()
                                 if isinstance(v, int)}, fresh["run"]["usage"])


if __name__ == "__main__":
    main()

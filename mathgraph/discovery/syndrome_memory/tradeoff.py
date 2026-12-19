"""Delayed-choice Walsh readout compression. See tradeoff.md for proofs."""
import argparse
import hashlib
import itertools
import json
import math
import os
import platform
import resource
import subprocess
import sys
import time
from decimal import Decimal, localcontext
from pathlib import Path

if __name__ == "__main__":
    for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS"):
        os.environ[key] = "1"

import numpy as np

from . import raw

ROOT = Path(__file__).resolve().parents[3]
NOTES = ROOT / "sandbox-handoffs/syndrome-memory"
RESULT = ROOT / "results/syndrome-memory-tradeoff.json"
COMMAND = "uv run python -m mathgraph.discovery.syndrome_memory.tradeoff"
TOL = 1e-10
PREDICTIONS = (
    (2, 1, "14.6447"), (4, 1, "25.0000"), (4, 2, "14.6447"),
    (4, 3, "6.6987"), (8, 2, "25.0000"), (8, 4, "14.6447"),
    (16, 2, "32.3223"),
)


def predictions():
    with localcontext() as ctx:
        ctx.prec = 50
        rows = []
        for d, q, expected in PREDICTIONS:
            value = 50 * (1 - (Decimal(q) / d).sqrt())
            if f"{value:.4f}" != expected:
                raise AssertionError((d, q, expected, value))
            rows.append([d, q, expected])
        return rows


def walsh(d):
    if d < 1 or d & (d - 1):
        raise ValueError("expected a power of two")
    h = np.ones((1, 1), dtype=np.int64)
    while len(h) < d:
        h = np.block([[h, h], [h, -h]])
    return h


def error_bound(d, q):
    if d < 1 or d & (d - 1) or not 1 <= q <= d:
        raise ValueError((d, q))
    return (1 - math.sqrt(q / d)) / 2


def dyadic_effects(d, q):
    """Construct parent, marginalize, and tensor with stored basis projectors.

    Pairs (a,b) represent a+b sqrt(m), common denominator 2m(m+sqrt(m)).
    Coefficient comparisons remain valid even for square m.
    """
    if q < 1 or q & (q - 1) or d < q or d & (d - 1):
        raise ValueError((d, q))
    m = d // q
    h, eye = walsh(m), np.eye(m, dtype=np.int64)
    z = np.zeros((m, 2, m, m), dtype=np.int64)
    x = np.zeros_like(z)
    for i, j in itertools.product(range(m), repeat=2):
        u, v = eye[i], h[i, j] * h[j]
        effect = np.array([m * np.outer(u, u) + np.outer(v, v),
                           np.outer(u, v) + np.outer(v, u)])
        z[i] += effect
        x[j] += effect

    # In the requested basis expect m I + (m²+2m sqrt(m)) |i><i|.
    target = np.array([[m * eye + m*m * np.outer(u, u),
                        2*m * np.outer(u, u)] for u in eye])
    np.testing.assert_array_equal(z, target)
    np.testing.assert_array_equal(h @ x @ h, m * target)
    np.testing.assert_array_equal(x.sum(axis=0), [2*m*m * eye, 2*m * eye])
    np.testing.assert_array_equal(z.sum(axis=0), x.sum(axis=0))
    settings = []
    for basis, marginal in ((np.eye(q), z), (walsh(q) / math.sqrt(q), x)):
        small = (marginal[:, 0] + math.sqrt(m) * marginal[:, 1]) / (2*m*(m+math.sqrt(m)))
        settings.append(np.array([np.kron(np.outer(v, v), e) for v in basis for e in small]))
    return settings


def check_close(actual, expected):
    np.testing.assert_allclose(actual, expected, rtol=0, atol=TOL)


def event_check(actual, ideal, expected):
    """Enumerate all events, including empty and full, on arbitrary states."""
    check_close(actual.sum(axis=0), np.eye(actual.shape[-1]))
    delta = actual - ideal
    check_close(delta, delta.conj().swapaxes(-2, -1))
    masks = np.arange(1 << len(delta))[:, None] >> np.arange(len(delta)) & 1
    events = np.einsum("si,ijk->sjk", masks, delta)
    check_close(np.max(np.abs(np.linalg.eigvalsh(events))), expected)
    return len(events)


def check_settings(settings, expected):
    d = len(settings[0])
    count = 0
    for actual, basis in zip(settings, (np.eye(d), walsh(d) / math.sqrt(d)), strict=True):
        ideal = np.einsum("ij,ik->ijk", basis, basis)
        if d <= 8:
            count += event_check(actual, ideal, expected)
        else:
            check_close(actual.sum(axis=0), np.eye(d))
            in_basis = basis @ actual @ basis.T
            check_close(in_basis * (1 - np.eye(d)), 0)
            check_close(np.einsum("iii->i", in_basis), 1 - expected)
    return count


def raw_check():
    # Two independent pivots including a signed Y and logical frame.
    pivots = ((-1, 5, 5), (1, 2, 3))
    count = 0
    for inputs in ({0}, {0, 3}, {0, 1, 2, 3}):
        d = 2 * len(inputs)
        direct = raw.effects(1, pivots, inputs)
        re, im = direct[0, 0][0]
        phase = (re + 1j * im).ravel()
        basis = walsh(d) * phase
        labels, ideal_x = [], []
        for (s, x), (_, (re, im)) in direct.items():
            logical, character = raw.label(1, pivots, inputs, s, x)
            index = len(inputs) * logical
            for bit in range(len(inputs).bit_length() - 1):
                # Comparing *different* logical labels adds L dot a_mu
                # to the raw parallel-class character (raw.md L2).
                u = sorted(inputs)[1 << bit]
                index += (character[1 << bit] ^ (logical & u & 1)) << bit
            row = basis[index]
            np.testing.assert_array_equal(np.outer(row.conj(), row), re + 1j * im)
            labels.append(index)
            ideal_x.append((re + 1j * im) / 8)
        cols = [u + 4*l for l in range(2) for u in sorted(inputs)]
        ideal_z = np.zeros((8, d, d))
        ideal_z[cols] = np.einsum("ij,ik->ijk", np.eye(d), np.eye(d))
        for q in (1 << i for i in range(d.bit_length())):
            z, x = dyadic_effects(d, q)
            full_z = np.zeros_like(ideal_z)
            full_z[cols] = z
            full_x = phase.conj()[:, None] * x[labels] * phase * (d / 8)
            count += event_check(full_z, ideal_z, error_bound(d, q))
            count += event_check(full_x, np.array(ideal_x), error_bound(d, q))
    return count


def is_hadamard(block):
    q = len(block)
    return np.array_equal(block @ block.T, q * np.eye(q))


def classify(d, q):
    """Exact decisions in the registered range. Never extrapolate a failure."""
    error_bound(d, q)
    if q & (q - 1) == 0:
        if not is_hadamard(walsh(d)[:q, :q]):
            raise AssertionError((d, q))
        return "Walsh corner"
    if q % 4:
        return "order obstruction"
    if 2*q > d:
        return "difference set obstruction"
    raise ValueError("requires a separate spectral-pair decision")


def brute_count(d, q):
    h = walsh(d)
    subsets = list(itertools.combinations(range(d), q))
    return sum(is_hadamard(h[np.ix_(a, b)]) for a in subsets for b in subsets)


def order_twelve():
    """Paley block for 11, embedded by factoring its sign bits over GF(2)."""
    h = np.ones((12, 12), dtype=np.int64)
    squares = {i*i % 11 for i in range(1, 11)}
    for i, j in itertools.product(range(11), repeat=2):
        h[i+1, j+1] = 1 if (j-i) % 11 in squares else -1
    bits = (h < 0).astype(np.int64)
    # Find a basis of columns, keeping the coefficient masks of their span.
    basis, masks = [], {0: 0}
    words = list(map(int, (1 << np.arange(12)) @ bits))
    for word, col in zip(words, bits.T):
        if word not in masks:
            masks.update({w ^ word: m | (1 << len(basis)) for w, m in masks.items()})
            basis.append(col)
    rows = list(map(int, (1 << np.arange(len(basis))) @ np.array(basis)))
    cols = [masks[w] for w in words]
    if len(basis) != 10 or not is_hadamard(h):
        raise AssertionError("order 12")
    block = np.array([[(-1)**((a & b).bit_count()) for b in cols] for a in rows])
    np.testing.assert_array_equal(block, h)
    # Independently evaluate both seed scores in Q x d storage, avoiding
    # enumeration of the 2d² translated branches.
    u = block / math.sqrt(12)
    hz = walsh(1024)[cols] / 32
    seed = u @ hz
    seed[:, rows] += np.eye(12)
    seed /= np.linalg.norm(seed)
    z_hits = np.diag(seed[:, rows])
    x_hits = np.diag(u.T @ seed @ hz.T)
    for hits in (z_hits, x_hits):
        check_close(1 - hits @ hits, error_bound(1024, 12))
    return rows, cols


def polar(matrix):
    u, _, vh = np.linalg.svd(matrix, full_matrices=False)
    return u @ vh


def optimize(d, q, seed):
    """Coordinate ascent for ||S ⊙ U||, with U a complex decoder unitary."""
    rng = np.random.default_rng(seed)
    a, b = (rng.choice(d, q, replace=False) for _ in range(2))
    signs = walsh(d)[np.ix_(a, b)]
    unitary = polar(rng.normal(size=(q, q)) + 1j * rng.normal(size=(q, q)))
    for _ in range(64):
        left, _, right = np.linalg.svd(signs * unitary)
        unitary = polar(signs * np.outer(left[:, 0], right[0]))
    overlap = np.linalg.norm(signs * unitary, ord=2) / math.sqrt(d)
    return float((1 - overlap) / 2), a, b, unitary


def orbit_effects(d, a, b, unitary):
    """Independently form the seed game operator and every twirled Kraus map."""
    q = len(a)
    eye, h = np.eye(d), walsh(d) / math.sqrt(d)
    check_close(unitary.conj().T @ unitary, np.eye(q))
    vectors = np.array([np.kron(v, eye[i]) for v, i in zip(np.eye(q), a)] +
                       [np.kron(v, h[i]) for v, i in zip(unitary.T, b)])
    values, states = np.linalg.eigh(vectors.T @ vectors.conj())
    seed = states[:, -1].reshape(q, d)
    # Rows are memory amplitudes. On input W|psi>, apply the seed map.
    indices = np.arange(d)
    paulis = np.array([eye[indices ^ u] * walsh(d)[v]
                       for u, v in itertools.product(range(d), repeat=2)])
    kraus = seed @ paulis / math.sqrt(2*d)
    effects = np.zeros((2, d, d, d), dtype=complex)
    shifts = np.arange(d*d)
    for swap, maps in enumerate((kraus, kraus @ h)):
        for setting, labels, basis, offset in (
            (0, a, np.eye(q), shifts // d), (1, b, unitary, shifts % d)
        ):
            amps = basis.conj().T @ maps
            for i, label in enumerate(labels):
                rows = amps[:, i]
                np.add.at(effects[setting ^ swap], offset ^ label,
                          rows.conj()[:, :, None] * rows[:, None, :])
    return effects, 1 - values[-1] / 2


def search(d, q):
    trials = [optimize(d, q, seed) for seed in range(32)]
    minimum = min(t[0] for t in trials)
    best = next(i for i, trial in enumerate(trials) if trial[0] <= minimum + 1e-12)
    error, a, b, unitary = trials[best]
    effects, actual = orbit_effects(d, a, b, unitary)
    check_close(error, actual)
    count = check_settings(effects, error)
    lower = error_bound(d, q) + 1 / (512*d*q*q)
    if error < lower - TOL:
        raise AssertionError((d, q, best, error, lower))
    return dict(d=d, Q=q, seed=best, rows=a.tolist(), columns=b.tolist(),
                best_tv=round(error, 12), baseline=round(error_bound(d, 1 << (q.bit_length()-1)), 12),
                certified_lower=round(lower, 12), events=count)


def three_level():
    # On nonzero binary vectors in dimension two swap the two bits of
    # the column index. S=2I-J, 3U=3I-2J, so 3(S ⊙ U)=2J-I.
    a, b = [1, 2, 3], [2, 1, 3]
    scaled = 3 * np.eye(3, dtype=np.int64) - 2
    signs = walsh(4)[np.ix_(a, b)]
    np.testing.assert_array_equal(scaled.T @ scaled, 9 * np.eye(3))
    np.testing.assert_array_equal(signs * scaled, 2 - np.eye(3))
    settings, error = orbit_effects(4, a, b, scaled / 3)
    check_close(error, 1/12)
    return check_settings(settings, 1/12)


def checks():
    out = {"predictions_percent": predictions()}
    counts, cases, trials = 0, [], []
    for d in (1, 2, 4, 8, 16):
        for q in range(1, d+1):
            reason = classify(d, q)
            dyadic = reason == "Walsh corner"
            n = brute_count(d, q) if d <= 8 else None
            if n is not None and bool(n) != dyadic:
                raise AssertionError((d, q, n))
            cases.append([d, q, reason, n])
            if dyadic:
                counts += check_settings(dyadic_effects(d, q), error_bound(d, q))
                u = walsh(q) / math.sqrt(q)
                effects, actual = orbit_effects(d, range(q), range(q), u)
                check_close(actual, error_bound(d, q))
                counts += check_settings(effects, actual)
            else:
                trials.append(search(d, q))
    rows, cols = order_twelve()
    out.update(three_level_events=three_level(), classification=cases, dyadic_events=counts, raw_events=raw_check(),
               order_12=dict(d=1024, rows=rows, columns=cols), optimization=trials)
    return out


def sources():
    paths = [Path(__file__), Path(raw.__file__), ROOT / "tests/test_syndrome_memory_tradeoff.py"]
    paths += [NOTES / f"{name}.md" for name in
              ("tradeoff-prereg", "tradeoff", "tradeoff-prior", "raw")]
    hashes = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
              for p in paths}
    if hashes[str((NOTES / "tradeoff-prereg.md").relative_to(ROOT))] != (
            "24d400fcb704302c536476523e3b3420d53696bf33af4096bea1108b28ec5b92"):
        raise ValueError("registration changed")
    return hashes


def evidence():
    hashes = sources()
    result = checks()
    if sources() != hashes:
        raise ValueError("inputs changed during verification")
    return dict(beads=[f"mathgraph-9br0.{i}" for i in range(10, 15)],
                registration_revision="6ff7d92d24786aa500a1cbe464589f061dd07d92",
                sha256=hashes, command=COMMAND + " --verify",
                tests="uv run python -m pytest -q tests/test_syndrome_memory_tradeoff.py",
                manual_verdicts={
                    "all_integers": "KILL (4,3)", "qubit_memory": "PASS",
                    "spectral_pair_iff": "PASS", "excluded_optima": "INCONCLUSIVE",
                    "qubit_construction_priority": "KILL", "other_priority": "HOLD"},
                parameters=dict(generator="binary Walsh v1", seeds=[0, 31], steps=64,
                                atol=TOL, bytes=3_000_000_000, seconds=7200, cores=2),
                checks=result)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--verify", action="store_true")
    mode.add_argument("--record", type=Path, help="new file, never overwrite")
    args = cli.parse_args()
    start = time.monotonic()
    record = evidence()
    elapsed = time.monotonic() - start
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    if sys.platform != "darwin":
        rss *= 1024
    if elapsed > 7200 or rss > 3_000_000_000:
        raise RuntimeError("INCONCLUSIVE: checker budget exceeded")
    if args.verify:
        frozen = json.loads(RESULT.read_bytes())
        frozen.pop("run")
        if record != frozen:
            raise ValueError("evidence differs from frozen result")
        print("Verified tradeoff checks and source hashes")
    else:
        revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True)
        record["run"] = dict(revision=revision.strip(), python=platform.python_version(),
                             numpy=np.__version__, rss_bytes=rss, seconds=elapsed)
        with args.record.open("x") as stream:
            json.dump(record, stream, sort_keys=True, indent=2, allow_nan=False)
            stream.write("\n")


if __name__ == "__main__":
    main()

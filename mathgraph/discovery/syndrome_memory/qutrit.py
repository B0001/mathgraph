"""Exact finite checks for qutrit.md. No optimizer or eigensolver required."""
import argparse
import hashlib
import itertools
import json
import os
import platform
import resource
import subprocess
import sys
import time
from fractions import Fraction
from pathlib import Path

if __name__ == "__main__":
    for name in ("OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "MKL_NUM_THREADS",
                 "OMP_NUM_THREADS", "BLIS_NUM_THREADS"):
        os.environ[name] = "1"

import numpy as np

from . import raw

ROOT = Path(__file__).resolve().parents[3]
NOTES = ROOT / "sandbox-handoffs/syndrome-memory"
RESULT = ROOT / "results/syndrome-memory-qutrit.json"
COMMAND = "uv run python -m mathgraph.discovery.syndrome_memory.qutrit"
I3 = np.eye(3, dtype=np.int64)
I4 = np.eye(4, dtype=np.int64)
WALSH = np.kron([[1, 1], [1, -1]], [[1, 1], [1, -1]])


def require(ok, label):
    if not ok:
        raise AssertionError(label)


def finite_bounds():
    """Rational endpoints in the concentration and residual estimates."""
    def loss(t):
        return (1-t) * (1 - (1 + Fraction(6, 5)*t)**-2)

    a = Fraction(2, 9)
    cutoff = loss(a) + loss(1-a)
    require(cutoff > 2*a, "concentration")
    require(2 + a + a*a/4 < Fraction(25, 9), "singular corner")
    require(Fraction(4, 9) - Fraction(4, 3)*a - 3*a*a == 0,
            "residual determinant endpoint")
    # In tradeoff.md, sqrt(2) < 3/2 gives a rational upper bound.
    rounding = (Fraction(9, 16) + Fraction(24, 256)) / (1-Fraction(24, 256))
    rounding += Fraction(24, 256)
    require(rounding < 1, "integer rounding")
    return dict(cutoff=str(cutoff), rounding_upper=str(rounding))


def sign_cases():
    """Verify every 3 by 3 sign type and all one-sided sign extensions."""
    full = 0
    signs = list(itertools.product((-1, 1), repeat=3))
    for rows in itertools.product(signs, repeat=3):
        a = np.array(rows, dtype=np.int64)
        independent = np.dot(a[0], np.cross(a[1], a[2])) != 0
        if not independent:
            require(len({tuple(row * row[0]) for row in a}) <= 2, "singular type")
            continue
        full += 1
        for m in (a, a.T):
            # 3G = 3 sqrt(m m*) and 6G^{-1} for the heavy vectors.
            g3 = m @ m.T + 2*I3
            inv6 = 9*I3 - g3
            np.testing.assert_array_equal(g3 @ g3, 9 * (m @ m.T))
            np.testing.assert_array_equal(g3 @ inv6, 18*I3)
            np.testing.assert_array_equal(g3.diagonal(), [5]*3)
            for v in signs:
                require(v @ inv6 @ v <= 18, "light vector length")
    return dict(invertible=full, singular=512-full, extensions=16*full)


def instrument(s):
    """Independently sum the 16 deletion branches for a Gaussian sign matrix.

    s/2 has the second basis as columns. All complex operations here and
    below are additions, conjugations and products of small Gaussian integers.
    The largest running sums are below 2**32, exact in complex128.
    """
    np.testing.assert_array_equal(np.abs(s)**2, np.ones((4, 4)))
    np.testing.assert_array_equal(s.conj().T @ s, 4*I4)
    z, x = np.zeros((2, 4, 4, 4), dtype=complex)
    total = np.zeros((4, 4), dtype=complex)
    for r, c in itertools.product(range(4), repeat=2):
        rows = [i for i in range(4) if i != r]
        cols = [i for i in range(4) if i != c]
        a = s[np.ix_(rows, cols)]
        h = s[rows, c]
        decoder = (3*I3 + np.outer(h, h.conj())) @ a  # 6 times polar factor
        np.testing.assert_array_equal(decoder.conj().T @ decoder, 36*I3)
        branch = 12*I4[rows] + decoder @ s[:, cols].conj().T
        total += branch.conj().T @ branch
        for i, row in zip(rows, branch):
            z[i] += 36 * np.outer(row.conj(), row)
        for j, row in zip(cols, decoder.conj().T @ branch):
            x[j] += np.outer(row.conj(), row)
    scale = 4 * 144 * 11
    np.testing.assert_array_equal(total, scale*I4)
    for effects, basis in ((z, I4), (x, s)):
        np.testing.assert_array_equal(effects.sum(axis=0), 36*scale*I4)
        diagonal = basis.conj().T @ effects @ basis
        norm = int((basis.conj().T @ basis)[0, 0].real)
        target = I4 + 32*np.einsum("ij,ik->ijk", I4, I4)
        np.testing.assert_array_equal(diagonal, norm*scale*target)
    return z, x, 36*scale


def events(actual, ideal, basis, denominator):
    """Simultaneously diagonalize, then maximize over all outcome events."""
    delta = basis.conj().T @ (actual - ideal) @ basis
    np.testing.assert_array_equal(delta * (1-I4), 0*delta)
    np.testing.assert_array_equal(delta.imag, 0*delta.real)
    entries = np.diagonal(delta.real, axis1=1, axis2=2).astype(np.int64)
    masks = np.array(list(itertools.product((0, 1), repeat=len(actual))))
    peak = int(np.max(np.abs(masks @ entries)))
    require(12*peak == denominator, "event TV")
    return len(masks)


def basis_check(s):
    z, x, scale = instrument(s)
    ideal_z = scale * np.einsum("ij,ik->ijk", I4, I4)
    ideal_x = (scale//4) * np.einsum("ij,kj->jik", s, s.conj())
    return events(z, ideal_z, I4, scale) + events(x, ideal_x, s, 4*scale)


def raw_check():
    # Recover duplicate effects from dense matrices, without using raw.label.
    direct = raw.effects(1, ((-1, 5, 5), (1, 2, 3)), {0, 3})
    re, im = direct[0, 0][0]
    phase = (re + 1j*im).ravel()
    s = phase.conj()[:, None] * WALSH
    z, x, scale = instrument(s)
    ideal = np.array([r + 1j*i for _, (r, i) in direct.values()])
    projectors = np.einsum("ij,kj->jik", s, s.conj())
    match = np.all(ideal[:, None] == projectors, axis=(2, 3))
    np.testing.assert_array_equal(match.sum(axis=1), np.ones(8))
    np.testing.assert_array_equal(match.sum(axis=0), 2*np.ones(4))
    ids = match.argmax(axis=1)
    # Each X outcome gets half the simulated effect. Denominator 2*scale.
    count = events(x[ids], (scale//4)*ideal, s, 8*scale)
    full_z, ideal_z = np.zeros((2, 8, 4, 4), dtype=complex)
    full_z[[0, 3, 4, 7]] = z
    ideal_z[[0, 3, 4, 7]] = scale*np.einsum("ij,ik->ijk", I4, I4)
    return count + events(full_z, ideal_z, I4, scale)


def evidence():
    files = [Path(__file__), Path(raw.__file__), ROOT/"tests/test_syndrome_memory_qutrit.py"]
    files.extend(NOTES/name for name in ("qutrit-prereg.md", "qutrit.md", "tradeoff.md", "raw.md"))
    hashes = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    require(hashes["sandbox-handoffs/syndrome-memory/qutrit-prereg.md"] ==
            "2a7519044aad44387c41d22c580ced34c0bd1e8bf0acb13ce833ba3976486d03", "registration")
    fourier = (1j)**np.outer(range(4), range(4))
    checks = dict(constants=finite_bounds(), signs=sign_cases(), branches_per_pair=16,
                  walsh_events=basis_check(WALSH), fourier_events=basis_check(fourier),
                  raw_events=raw_check())
    return dict(beads=[f"mathgraph-9br0.{n}" for n in (15, 16, 17)],
                prereg_revision="de55a1f28f63443a464bb3fea04c06c8c52955e0",
                command=COMMAND + " --verify", sha256=hashes, checks=checks,
                budget=dict(cores=2, rss_bytes=3_000_000_000, seconds=5400),
                manual=dict(qutrit="PASS", walsh="(1-5/(3 sqrt(d)))/2 for d>=4",
                            four_dimensional_mub="1/12", novelty="HOLD",
                            external_review="outstanding"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--verify", action="store_true")
    mode.add_argument("--record", type=Path)
    args = parser.parse_args()
    start = time.monotonic()
    data = evidence()
    seconds = time.monotonic() - start
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    if sys.platform != "darwin":
        rss *= 1024
    if rss > data["budget"]["rss_bytes"] or seconds > data["budget"]["seconds"]:
        raise RuntimeError("INCONCLUSIVE: checker budget")
    if args.verify:
        frozen = json.loads(RESULT.read_bytes())
        frozen.pop("run")
        require(frozen == data, "qutrit evidence differs")
        print("Verified qutrit certificates, effects and source hashes")
    else:
        revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True)
        data["run"] = dict(revision=revision.strip(), seconds=seconds, rss_bytes=rss,
                           python=platform.python_version(), numpy=np.__version__)
        with args.record.open("x") as stream:
            json.dump(data, stream, sort_keys=True, indent=2)
            stream.write("\n")


if __name__ == "__main__":
    main()

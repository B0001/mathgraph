"""Minimal-span syndrome coordinates and exact checks for mathgraph-9br0.2.

Bit q is wire q. Syndrome bits occupy the low end, then logical bits.
Matrices acting on words are tuples of row masks. All indices start at zero.
"""
import argparse
import hashlib
import itertools
import json
import platform
import resource
import subprocess
import sys
import tempfile
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PROTOCOL = ROOT / "sandbox-handoffs/syndrome-memory/algebra-prereg.md"
RESULT = ROOT / "results/syndrome-memory-algebra.json"
COMMAND = "uv run python -m mathgraph.discovery.syndrome_memory.algebra"
MAX_SECONDS = 7200
MAX_BYTES = 4_000_000_000


def apply_rows(rows: tuple[int, ...], word: int) -> int:
    return sum(((row & word).bit_count() & 1) << q for q, row in enumerate(rows))


def _transpose(rows, width):
    return tuple(sum(((row >> j) & 1) << i for i, row in enumerate(rows))
                 for j in range(width))


@dataclass(frozen=True)
class SpanForm:
    rows: tuple[int, ...]  # RM, bit j is rotation j
    change: tuple[int, ...]  # R
    inverse: tuple[int, ...]
    dual: tuple[int, ...]  # R^{-T}
    intervals: tuple[tuple[int, int] | None, ...]  # inclusive
    widths: tuple[int, ...]  # after 0..m rotations

    def transform_pauli(self, sign: int, x: int, z: int) -> tuple[int, int, int]:
        """Conjugate sign * i^#Y X^x Z^z by the syndrome basis permutation."""
        high = -(1 << len(self.change))
        xp = (x & high) | apply_rows(self.change, x)
        zp = (z & high) | apply_rows(self.dual, z)
        delta = (x & z).bit_count() - (xp & zp).bit_count()
        return (-sign if delta % 4 else sign), xp, zp


def minimal_span(a: int, columns: tuple[int, ...]) -> SpanForm:
    """Reduce M by row operations, tracking R and its inverse (as columns)."""
    if a < 0 or any(c < 0 or c.bit_length() > a for c in columns):
        raise ValueError("expected nonnegative height and a-bit columns")
    m = len(columns)
    rows = list(_transpose(columns, a))
    change = [1 << i for i in range(a)]
    dual = change.copy()

    def add(dst, src):
        rows[dst] ^= rows[src]
        change[dst] ^= change[src]
        dual[src] ^= dual[dst]

    rank = 0
    for j in range(m):
        pivot = next((i for i in range(rank, a) if rows[i] >> j & 1), None)
        if pivot is None:
            continue
        for table in (rows, change, dual):
            table[rank], table[pivot] = table[pivot], table[rank]
        for i in range(rank + 1, a):
            if rows[i] >> j & 1:
                add(i, rank)
        rank += 1

    # Later starters cannot cancel an earlier start. Each XOR lowers its end.
    owner = {}
    for i in reversed(range(rank)):
        while (end := rows[i].bit_length() - 1) in owner:
            add(i, owner[end])
        owner[end] = i

    intervals = []
    widths = [0] * (m + 1)
    for row in rows:
        if not row:
            intervals.append(None)
            continue
        first, last = (row & -row).bit_length() - 1, row.bit_length() - 1
        intervals.append((first, last))
        for cut in range(first + 1, last + 1):
            widths[cut] += 1
    return SpanForm(tuple(rows), tuple(change), _transpose(dual, a),
                    tuple(dual), tuple(intervals), tuple(widths))


def _span(columns):
    words = {0}
    for c in columns:
        words |= {x ^ c for x in words}
    return words


def _check_matrix(columns, form):
    a, m = len(form.change), len(columns)
    for s in range(1 << a):
        assert apply_rows(form.inverse, apply_rows(form.change, s)) == s, s
    assert tuple(apply_rows(form.change, c) for c in columns) == _transpose(form.rows, m)
    spans = []
    for row, interval in zip(form.rows, form.intervals, strict=True):
        support = [j for j in range(m) if row >> j & 1]
        assert interval == ((min(support), max(support)) if support else None)
        if interval is not None:
            spans.append(interval)
    assert 1 << len(spans) == len(_span(columns))
    assert len({l for l, r in spans}) == len({r for l, r in spans}) == len(spans)
    live = set()
    peak = 0
    for i, width in enumerate(form.widths):
        left, right = _span(columns[:i]), _span(columns[i:])
        assert len(left & right) == 1 << width, (i, left, right)
        assert len(left) * len(right) == 1 << (len(spans) + width)
        assert live == {(l, r) for l, r in spans if l < i <= r}
        assert len(live) == width
        if i < m:
            live.update(pair for pair in spans if pair[0] == i)
            assert live == {(l, r) for l, r in spans if l <= i <= r}
            assert len(live) <= width + 1
            peak = max(peak, len(live))
            live = {pair for pair in live if pair[1] != i}
    assert len(form.widths) == m + 1 and peak <= max(form.widths) + 1
    return peak


def _literal_action(sign, x, z, s, a):
    # Independent one-wire lookup: I, X, Z, Y give powers of i on |0>, |1>.
    phases = ((0, 0), (0, 0), (0, 2), (1, 3))
    power = 2 if sign < 0 else 0
    for q in range(a):
        letter = ((x >> q) & 1) + 2 * ((z >> q) & 1)
        power += phases[letter][(s >> q) & 1]
    return s ^ x, power % 4


def _check_paulis(form):
    a = len(form.change)
    words = range(1 << a)
    for sign, x, z in itertools.product((1, -1), words, words):
        transformed = form.transform_pauli(sign, x, z)
        for s in words:
            t, phase = _literal_action(sign, x, z, s, a)
            actual = _literal_action(*transformed, apply_rows(form.change, s), a)
            assert actual == (apply_rows(form.change, t), phase), (sign, x, z, s)
    return 2 * len(words) ** 3


# Gaussian integer pairs. The fixture evaluator omits one sqrt(2) denominator
# for each quarter-pi gate, keeping all scalar phases even on completed rows.
def _add(table, key, value):
    re, im = table.get(key, (0, 0))
    table[key] = re + value[0], im + value[1]


def _parse(word):
    label = word.lstrip("-")
    x, z = (sum(1 << i for i, p in enumerate(label) if p in letters)
            for letters in ("XY", "ZY"))
    return (-1 if word.startswith("-") else 1), x, z


def _evaluate(a, gates, form, source):
    # Sparse amplitudes keyed by (classical record, active bits + logical).
    state = {(0, source << a): (1, 0)}
    for j, (pauli, quarters) in enumerate(gates):
        sign, x, z = form.transform_pauli(*pauli)
        retire = sum(1 << q for q, span in enumerate(form.intervals)
                     if span is not None and span[1] == j)
        rotated = {}
        for (bits, word), (re, im) in state.items():
            assert not (bits & word or bits & x)
            if quarters == 1:
                _add(rotated, (bits, word), (re, im))
            else:
                assert quarters == 2
            parity = ((bits | word) & z).bit_count()
            power = (x & z).bit_count() - 1 + 2 * (parity + (sign < 0))
            hop = ((re, im), (-im, re), (-re, -im), (im, -re))[power % 4]
            _add(rotated, (bits, word ^ x), hop)
        state = {(bits | (word & retire), word & ~retire): value
                 for (bits, word), value in rotated.items()}
    return {(apply_rows(form.inverse, bits), word >> a): value
            for (bits, word), value in state.items()}


def phase_traps():
    """Return scaled Kraus blocks indexed by syndrome, output, input, Re/Im."""
    cases = [
        (1, ("X", "Z", "-Y", "X"), (1, 1, 1, 2), [[[0]], [[-2-2j]]]),
        (1, ("XI", "ZX", "-IX", "IZ"), (1, 1, 1, 1),
         [[[2-2j, 0], [0, 2+2j]], [[0, 2-2j], [2+2j, 0]]]),
        (2, ("YY", "IX", "XX"), (1, 1, 1), [[[2]], [[0]], [[-2j]], [[0]]]),
    ]
    records = []
    for a, labels, angles, target in cases:
        k = len(labels[0]) - a
        gates = tuple(zip(map(_parse, labels), angles, strict=True))
        form = minimal_span(a, tuple(p[1] % (1 << a) for p, _ in gates))
        basis = range(1 << k)
        outputs = [_evaluate(a, gates, form, b) for b in basis]
        blocks = []
        for s, matrix in enumerate(target):
            block = [[outputs[b].get((s, c), (0, 0)) for b in basis] for c in basis]
            expected = [[(int(z.real), int(z.imag)) for z in row] for row in matrix]
            assert block == expected, (labels, angles, form.change, s, block, expected)
            blocks.append(block)
        records.append(dict(a=a, k=k, paulis=labels, pi_over_4=angles,
                            R=form.change, scaled_blocks=blocks))
    return records


def _resources(start):
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    if sys.platform != "darwin":
        rss *= 1024
    return dict(wall_seconds=round(time.monotonic() - start, 6), peak_rss_bytes=rss)


def _check_limits(usage):
    if not (0 <= usage["wall_seconds"] < MAX_SECONDS and
            0 < usage["peak_rss_bytes"] < MAX_BYTES):
        raise RuntimeError(f"INCONCLUSIVE: resource limit {usage}")


def exhaustive():
    if not __debug__:
        raise RuntimeError("verification requires assertions enabled")
    start = time.monotonic()
    shapes = []
    seen = set()
    actions = cuts = matrices = 0
    for a, m in itertools.product(range(4), range(6)):
        counts = Counter()
        for columns in itertools.product(range(1 << a), repeat=m):
            form = minimal_span(a, columns)
            try:
                peak = _check_matrix(columns, form)
                if form.change not in seen:
                    actions += _check_paulis(form)
                    seen.add(form.change)
            except AssertionError as error:
                raise AssertionError((a, columns, form, error.args)) from error
            counts[max(form.widths), peak] += 1
            cuts += m + 1
            matrices += 1
            if matrices % 1024 == 0:
                _check_limits(_resources(start))
        assert sum(counts.values()) == 1 << (a * m)
        shapes.append(dict(a=a, m=m, width_peak_count=[
            [w, p, n] for (w, p), n in sorted(counts.items())]))
    return dict(matrices=matrices, cuts=cuts, basis_changes=len(seen),
                signed_basis_actions=actions, shapes=shapes, traps=phase_traps())


def _hashes():
    files = (PROTOCOL, PROTOCOL.with_name("algebra.md"), Path(__file__).resolve(),
             ROOT / "tests/test_syndrome_memory_algebra.py")
    return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in files}


def _record():
    start = time.monotonic()
    hashes = _hashes()
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    checks = exhaustive()
    if hashes != _hashes():
        raise RuntimeError("source changed during enumeration")
    usage = _resources(start)
    _check_limits(usage)
    return dict(bead="mathgraph-9br0.2", command=COMMAND + " --record",
                replay=COMMAND + " --verify", sha256=hashes,
                inputs="All GF(2) column tuples, heights 0..3, lengths 0..5 and traps A-C",
                budget=dict(seconds=MAX_SECONDS, rss_bytes=MAX_BYTES, cores=2),
                workers=1, run=dict(revision=revision, python=sys.version,
                                    platform=platform.platform(), usage=usage),
                checks=checks, verdict="PASS", scope="Constructive proof and exact finite checks")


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
        print(fresh["verdict"], {k: v for k, v in fresh["checks"].items()
                                 if isinstance(v, int)}, fresh["run"]["usage"])


if __name__ == "__main__":
    main()

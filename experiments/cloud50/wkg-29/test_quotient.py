"""Exact checks for the diamond quotient, its oracle and the ground truths."""

import random
import sys
from itertools import combinations
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from run import grid, layered, minimise, oracle, order_h1, quotient, raw, shortcuts  # noqa: E402


def test_hand_cases():
    path = frozenset({(0, 1), (1, 2), (2, 3)})
    assert (raw(4, path), quotient(4, path)) == (0, 0)
    assert quotient(4, path | {(0, 3)}) == 1          # long shortcut opens a hole
    assert quotient(4, path | {(0, 2)}) == 0          # triangle fills its own cycle
    square = frozenset({(0, 1), (0, 2), (1, 3), (2, 3)})
    assert (raw(4, square), quotient(4, square)) == (1, 0)
    bowtie = frozenset({(0, 2), (0, 3), (1, 2), (1, 3)})  # order complex is a circle
    assert order_h1(4, bowtie) == quotient(4, bowtie) == 1


def test_punctured_3x3_grid():
    cells = [(i, j) for i in range(3) for j in range(3) if (i, j) != (1, 1)]
    label = {c: x for x, c in enumerate(cells)}
    edges = frozenset((label[i, j], label[t]) for i, j in cells
                      for t in ((i + 1, j), (i, j + 1)) if t in label)
    assert quotient(8, edges) == oracle(8, edges) == 1
    assert order_h1(8, edges) == 0                    # minimum present: cone


def test_quotient_matches_oracle_exhaustively():
    for n in range(5):
        pairs = list(combinations(range(n), 2))
        for mask in range(1 << len(pairs)):
            edges = frozenset(p for i, p in enumerate(pairs) if mask >> i & 1)
            assert quotient(n, edges) == oracle(n, edges), (n, sorted(edges))
            for e in shortcuts(n, edges):
                assert quotient(n, edges | {e}) == oracle(n, edges | {e})
                assert raw(n, edges | {e}) == raw(n, edges) + 1


def test_relabeling_and_generators():
    for make in (grid, layered):
        for seed in range(4):
            _, n, edges, truth, _ = make(seed)
            perm = list(range(n))
            random.Random(seed).shuffle(perm)
            moved = frozenset((perm[a], perm[b]) for a, b in edges)
            for f in (raw, quotient, order_h1):
                assert f(n, edges) == f(n, moved)
    _, n, edges, truth, _ = grid(0)
    assert quotient(n, edges) == truth


def test_minimise_finds_path_witness():
    path = frozenset({(0, 1), (1, 2), (2, 3), (3, 4)})
    w = minimise(5, path, (0, 4))
    assert w["q_after"] != w["q_before"]
    assert w["n"] <= 5

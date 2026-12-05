"""Independent checks for run.py (mathgraph-wkg.37).

Run: uv run python -m pytest experiments/cloud50/wkg-37/test_oracle.py
"""
from collections import deque
from itertools import permutations
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run  # noqa: E402


def canon(g):
    return g[0], run.canonical(g)


def neighbors(g, max_n):
    """The four unit-cost operations of the edit model."""
    n, arcs = g
    for u, v in permutations(range(n), 2):
        yield n, arcs ^ {(u, v)}
    if n < max_n:
        yield n + 1, arcs
    used = {x for a in arcs for x in a}
    for x in range(n):
        if x not in used:  # delete isolated x, shift higher ids down
            yield n - 1, frozenset((u - (u > x), v - (v > x)) for u, v in arcs)


def test_lemma1_matches_bfs():
    """BFS over iso classes on <= 4 vertices equals Lemma 1 for all pairs on <= 3."""
    reps = run.classes(4)
    by_key = {canon(g): g for g in reps}
    adj = {k: {canon(h) for h in neighbors(g, 4)} for k, g in by_key.items()}
    small = [g for g in reps if g[0] <= 3]
    assert len(small) == 1 + 1 + 3 + 16
    for g in small:
        dist, queue = {canon(g): 0}, deque([canon(g)])
        while queue:
            k = queue.popleft()
            for nk in adj[k]:
                if nk not in dist:
                    dist[nk] = dist[k] + 1
                    queue.append(nk)
        for h in small:
            assert dist[canon(h)] == run.exact(g, h), (g, h)


def test_motif_known_values():
    assert run.motif((3, frozenset()), 3) == (3, 3, 3)
    assert run.motif((3, frozenset({(0, 1), (1, 2)})), 3) == (1, 1, 1)
    assert run.motif((3, frozenset({(0, 1), (1, 2), (2, 0)})), 3) == (1, 1, 1)
    assert run.motif((3, frozenset({(0, 1), (0, 2)})), 3) == (1, 1, 2)
    assert run.motif((4, frozenset({(0, 1), (1, 0)})), 4) == (3, 3, 3)


def test_bounds_admissible_and_lemma2_small():
    checked, violations = run.lemma2_check(3)
    assert checked > 0 and not violations
    reps = [g for g in run.classes(3)]
    for g in reps:
        for h in reps:
            b, c, _, _ = run.bounds(g, h)
            assert b <= c <= run.exact(g, h)


def test_generator_deterministic_and_planted_bound():
    for family in run.FAMILIES:
        assert run.generate(family, 3) == run.generate(family, 3)
    for seed in range(10):
        g, h, k = run.generate("planted_dag", seed)
        assert run.exact(g, h) <= k
        arcs, alive = set(h[1]), set(range(h[0]))  # Kahn: H must be acyclic
        while alive:
            free = [v for v in alive if not any(b == v and a in alive for a, b in arcs)]
            assert free, (seed, h)
            alive -= set(free)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
    print("OK")

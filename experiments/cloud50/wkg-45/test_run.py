"""Exact-oracle checks for wkg.45 (prereg.md, 'Checks and bounds')."""
import itertools
import random
from fractions import Fraction

import networkx as nx

from run import dominator_loss, evaluate, exact_loss, inclusion

PAIRS = [(i, j) for i in range(4) for j in range(i + 1, 4)]


def brute_loss(n, edges):
    def reach(es):
        G = nx.DiGraph()
        G.add_nodes_from(range(n))
        G.add_edges_from(es)
        return {(x, y) for x in range(n) for y in nx.descendants(G, x)}
    before = reach(edges)
    return {e: len(before - reach([f for f in edges if f != e])) for e in edges}


def test_all_four_vertex_dags():
    for mask in range(64):
        edges = [p for b, p in enumerate(PAIRS) if mask >> b & 1]
        want = brute_loss(4, edges)
        got = {e: sum(bin(b).count("1") for b in v.values()) for e, v in exact_loss(4, edges).items()}
        assert got == want, (edges, got, want)
        assert dominator_loss(4, edges, range(4)) == want, edges


def test_tie_inclusion_matches_permutation_average():
    scores = {"a": 3, "b": 2, "c": 2, "d": 2, "e": 1}
    for k in range(1, 6):
        avg = {e: Fraction(0) for e in scores}
        perms = list(itertools.permutations(scores))
        for p in perms:
            for e in sorted(p, key=lambda e: -scores[e])[:k]:  # stable sort = one tie order
                avg[e] += Fraction(1, len(perms))
        w = inclusion(scores, k)
        assert {e: w.get(e, 0) for e in scores} == avg, k


def test_relabeling_transports_metrics():
    rng = random.Random(0)
    n = 9
    edges = sorted({tuple(sorted(rng.sample(range(n), 2))) for _ in range(16)})
    perm = list(range(n))
    rng.shuffle(perm)
    moved = [(perm[u], perm[v]) for u, v in edges]
    a, La, _ = evaluate(n, edges, range(n))
    b, Lb, _ = evaluate(n, moved, range(n))
    assert {(perm[u], perm[v]): x for (u, v), x in La.items()} == Lb
    for m in ("candidate", "betweenness"):
        assert a[m]["capture"] == b[m]["capture"]
    assert a["optimum"] == b["optimum"]


def test_chain_and_diamond():
    # chain 0->1->2: deleting 0->1 loses (0,1),(0,2); 1->2 loses (0,2),(1,2)
    assert brute_loss(3, [(0, 1), (1, 2)]) == {(0, 1): 2, (1, 2): 2}
    out, L, _ = evaluate(4, [(0, 1), (0, 2), (1, 3), (2, 3)], range(4))
    assert set(L.values()) == {1} and out["optimum"] == 1


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
    print("ok")

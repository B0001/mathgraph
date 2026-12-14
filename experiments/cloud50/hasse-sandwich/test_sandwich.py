import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location("sandwich", Path(__file__).with_name("run.py"))
run = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(run)


def poset(n, rels):
    """down masks from generating relations (transitively closed here)."""
    down = [0] * n
    for a, b in rels:
        down[b] |= 1 << a
    for _ in range(n):
        for b in range(n):
            for a in range(n):
                if down[b] >> a & 1:
                    down[b] |= down[a]
    return tuple(down)


def test_counts_match_a006455():
    assert [sum(1 for _ in run.posets(n)) for n in range(6)] == run.EXPECTED[:6]


def test_long_and_short_chain_hexagon():
    # a=0 < x0=1 < b=2 < w=3, a < x=4 < w: Hasse cycle unfilled, Delta(P) a cone.
    r = run.evaluate(poset(5, [(0, 1), (1, 2), (2, 3), (0, 4), (4, 3)]))
    assert (r["order_beta1"], r["glmy"], r["upper"]) == (0, 1, 1)


def test_diamond_is_filled():
    r = run.evaluate(poset(4, [(0, 1), (0, 2), (1, 3), (2, 3)]))
    assert (r["order_beta1"], r["glmy"], r["upper"]) == (0, 0, 0)


def test_crown_has_one_cycle_everywhere():
    # 2+2 crown: minima 0,1 below maxima 2,3; no open intervals.
    r = run.evaluate(poset(4, [(0, 2), (0, 3), (1, 2), (1, 3)]))
    assert (r["order_beta1"], r["glmy"], r["upper"]) == (1, 1, 1)


def test_sandwich_exhaustive_n5():
    for n in range(6):
        for down in run.posets(n):
            r = run.evaluate(down)
            assert r["glmy"] == r["quotient"]
            assert r["order_beta1"] <= r["glmy"] <= r["upper"]

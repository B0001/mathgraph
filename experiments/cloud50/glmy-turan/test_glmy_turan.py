import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location("glmy_turan", Path(__file__).with_name("run.py"))
run = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(run)


def test_turan_values():
    assert [run.turan(1, n) for n in range(2, 10)] == [(n - 2) ** 2 // 4 for n in range(2, 10)]
    assert [run.turan(2, n) for n in range(5, 11)] == [0, 1, 2, 4, 8, 12]
    assert run.turan(3, 8) == 1 and run.turan(3, 7) == 0 and run.turan(0, 5) == 4


def test_directed_triangle_and_joins():
    assert run.betti(*run.C3, kmax=1) == {2: [0, 1], 3: [0, 1]}
    for m in range(1, 5):
        b = run.betti(*run.join(run.C3, run.discrete(m)), kmax=3)
        assert b[2] == b[3] == [0, 0, m - 1, 0]
    assert run.betti(*run.join(run.C3, run.C3), kmax=3)[2] == [0, 0, 0, 1]


def test_layered_products_and_nonlocality():
    n, arcs = run.layered([2, 2, 2, 2])
    assert run.betti(n, arcs)[3][:4] == [0, 0, 0, 1]
    assert max(len(x) for x in run.neighbours(n, arcs)) == 4
    n, arcs = run.layered([5, 2, 2])
    assert run.betti(n, arcs)[2][:3] == [0, 0, 4]
    assert run.betti(*run.delete(n, arcs, n - 1))[2][:3] == [0, 0, 0]


def test_extremal_family():
    n, arcs = run.layered([3, 4])
    assert run.betti(n, arcs)[2][1] == 6 and run.in_family(n, arcs)
    reversed_one = [(arcs[0][1], arcs[0][0])] + arcs[1:]
    assert run.betti(n, reversed_one)[2][1] == 6 and run.in_family(n, reversed_one)
    assert run.one_way_or_one_reversed(n, reversed_one)
    square = [(0, 1), (1, 3), (0, 2), (2, 3)]  # a diamond: beta1 = 0, not in the family
    assert run.betti(4, square)[2][1] == 0 and not run.in_family(4, square)
    digon = [(0, 2), (2, 0), (0, 3), (1, 2), (1, 3)]  # B spanned by the digon, still extremal
    assert run.betti(4, digon, kmax=1)[2] == [0, 1] and run.in_family(4, digon)


def test_field_dependence_rp2():
    n, arcs = run.rp2_face_poset()
    b = run.betti(n, arcs, kmax=2)
    assert b[2] == [0, 1, 1] and b[3] == [0, 0, 0]


def test_induced_c3_matches_definition_on_every_labelled_triple():
    pairs = [(a, b) for a in range(3) for b in range(3) if a != b]
    hits = set()
    for mask in range(1 << len(pairs)):
        arcs = [pair for i, pair in enumerate(pairs) if mask >> i & 1]
        if run.induced_c3(3, arcs):
            hits.add(frozenset(arcs))
    assert hits == {frozenset({(0, 1), (1, 2), (2, 0)}), frozenset({(0, 2), (2, 1), (1, 0)})}
    assert not run.induced_c3(4, [(0, 2), (2, 0), (0, 3), (1, 2), (1, 3)])  # bipartite, regression for run 1


def test_c3_predicates_and_link_classes():
    assert run.induced_c3(*run.C3)
    assert not run.induced_c3(3, [(0, 1), (1, 2), (2, 0), (1, 0)])  # the extra arc fills it
    windmill = [(0, 1), (1, 2), (2, 0), (0, 3), (3, 4), (4, 0)]
    assert run.link_classes(5, windmill, 0) == 4 and run.link_classes(5, windmill, 1) == 2
    n, arcs = run.layered([2, 3])
    assert [run.link_classes(n, arcs, u) for u in range(n)] == [3, 3, 2, 2, 2]


def test_wkg24_oracle_agrees_on_small_dags():
    oracle = run.load_oracle()
    for n in range(1, 6):
        for _, arcs in run.stream(n, 0, 1, True):
            assert oracle(n, frozenset(arcs)).beta1 == (run.betti(n, arcs)[2][1] if n > 1 else 0)

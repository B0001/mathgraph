"""Checks for the wkg.29 shortcut-law run, plus a verifier for the recorded witnesses."""

import importlib.util
import json
import random
from itertools import combinations
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("diamond_shortcut_law", HERE / "run.py")
experiment = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(experiment)


def all_dags(n):
    pairs = list(combinations(range(n), 2))
    for mask in range(1 << len(pairs)):
        yield frozenset(p for i, p in enumerate(pairs) if mask >> i & 1)


def shortcuts(n, edges):
    reach = experiment.reach_masks(n, edges)
    return [(u, v) for u in range(n) for v in range(n) if reach[u] >> v & 1 and (u, v) not in edges]


def test_hand_cases():
    path = frozenset({(0, 1), (1, 2), (2, 3)})
    c = experiment.case(4, path, (0, 3))            # nothing spans the long shortcut
    assert (c["q1"] - c["q0"], c["L"], c["new_generators"]) == (1, False, 0)
    c = experiment.case(4, path, (0, 2))            # one triangle fills the new cycle
    assert (c["q1"] - c["q0"], c["L"], c["pred_dq"]) == (0, True, 0)
    bead = frozenset({(0, 1), (1, 2), (2, 3), (0, 4), (4, 5), (3, 5)})
    c = experiment.case(6, bead, (0, 3))            # wkg.29 note: square 0-3-5 / 0-4-5
    assert (c["q0"], c["q1"], c["L"]) == (1, 1, True)


def test_order_complex():
    for n, edges, h in [(3, {(0, 1), (1, 2)}, 0),
                        (4, {(0, 2), (0, 3), (1, 2), (1, 3)}, 1),           # bowtie = circle
                        (6, {(0, 2), (0, 3), (1, 2), (1, 3), (2, 4), (2, 5),
                             (3, 4), (3, 5)}, 0),                           # suspension of S^1 = S^2
                        (4, set(), 0)]:
        assert experiment.order_complex_h1(n, experiment.reach_masks(n, edges)) == h


def test_identity_and_closure_small():
    """dq = 1 - rank_B(N) and q(TC) = beta1(Delta) on every DAG with n <= 4."""
    for n in range(5):
        for edges in all_dags(n):
            reach = experiment.reach_masks(n, edges)
            closure = experiment.closure_edges(n, reach)
            assert experiment.quotient(n, closure) == experiment.order_complex_h1(n, reach)
            basis = experiment.filled(n, edges)
            for e in shortcuts(n, edges):
                c = experiment.case(n, edges, e, basis)
                assert c["q0"] == c["o0"] and c["q1"] == c["o1"]
                assert c["pred_dq"] == c["q1"] - c["q0"], (sorted(edges), e)


def test_relabeling():
    rng = random.Random(0)
    for edges in list(all_dags(5))[::37]:
        perm = list(range(5))
        rng.shuffle(perm)
        pe = frozenset((perm[a], perm[b]) for a, b in edges)
        for u, v in shortcuts(5, edges):
            x = experiment.case(5, edges, (u, v))
            y = experiment.case(5, pe, (perm[u], perm[v]))
            assert (x["q0"], x["q1"], x["L"]) == (y["q0"], y["q1"], y["L"])


def verify_shortcut_witness(witness):
    n = witness["n"]
    edges = frozenset(map(tuple, witness["base_edges"]))
    e = tuple(witness["shortcut"])
    assert e in shortcuts(n, edges)
    scored = experiment.case(n, edges, e)
    before, after = witness["q_before"], witness["q_after"]
    assert (scored["q0"], scored["q1"]) == (scored["o0"], scored["o1"]) == (before, after)
    assert (witness["oracle_before"], witness["oracle_after"]) == (before, after)
    assert scored["L"] == witness["L"]
    assert scored["new_generators"] == witness["new_generators"]
    assert scored["pred_dq"] == witness["predicted_dq"] == after - before
    if "S" in witness:
        basis = experiment.filled(n, edges)
        generators = experiment.new_generators(n, edges, e)
        reach = experiment.reach_masks(n, edges)
        assert experiment.literal(n, edges, e, basis, generators, reach) == witness["S"]
    return after - before


def test_recorded_witnesses():
    """Verifier: recompute every recorded minimal witness with both oracles."""
    path = HERE / "result.json"
    if not path.exists():
        return
    result = json.loads(path.read_text())
    witnesses = {name: stmt["minimal_witness"] for name, stmt in result["statements"].items()}
    if w := witnesses["a"]:
        assert verify_shortcut_witness(w) not in (0, 1)
    if w := witnesses["b"]:
        assert (verify_shortcut_witness(w) == 0) != w["L"]
    if w := witnesses["c"]:
        n, t = w["n"], frozenset(map(tuple, w["edges"]))
        assert experiment.quotient(n, t) == experiment.oracle(n, t) == w["q_tc"] == w["oracle_tc"]
        h1 = experiment.order_complex_h1(n, experiment.reach_masks(n, t))
        assert h1 == w["order_complex_h1"] and h1 != w["q_tc"]
    literal = result["secondary"]["literal_b_reading_S"]
    if w := literal["minimal_dq0_but_not_S"]:
        assert verify_shortcut_witness(w) == 0 and not w["S"]
    if w := literal["minimal_S_but_dq_nonzero"]:
        assert verify_shortcut_witness(w) != 0 and w["S"]

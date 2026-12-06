import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('w8j_joint', HERE / 'run.py')
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)
msz, prior = run.msz, run.prior


def instance(edges, cycle):
    edges, idx, _, triangles = prior.flag_complex(edges)
    return edges, triangles, prior.cycle_mask(idx, cycle)


def test_joint_matches_exact_packing_through_four_vertices():
    checked = 0
    for n in (3, 4):
        for length in range(3, n + 1):
            for _, edges, cycle in msz.exhaustive(n, length):
                row = msz.score(edges, cycle)
                if row['opt'] is None:
                    continue
                e, t, c = instance(edges, cycle)
                assert run.joint(e, t, c, length, row['pack'])[0] == 0
                assert run.joint(e, t, c, length, row['pack'] + 1)[0] == 2
                assert run.joint_pack(edges, cycle, row['opt'], 0)[0] == row['pack']
                checked += 1
    assert checked > 0


def test_k4_square_and_collection_checks():
    # Four-cycle in K4: OPT = 2 and two disjoint certificates exist.
    edges = [(0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3)]
    e, t, c = instance(edges, [0, 1, 2, 3])
    status, phis = run.joint(e, t, c, 4, 2)
    assert status == 0 and run.valid_collection(phis, t, c)
    assert run.joint(e, t, c, 4, 3)[0] == 2
    assert not run.valid_collection([phis[0], phis[0]], t, c)  # overlapping supports
    assert not run.valid_collection([0], t, c)  # even pairing, empty support

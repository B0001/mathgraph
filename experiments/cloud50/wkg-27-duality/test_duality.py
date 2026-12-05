import importlib.util
import itertools
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
spec = importlib.util.spec_from_file_location('msz_duality', HERE / 'run.py')
duality = importlib.util.module_from_spec(spec)
spec.loader.exec_module(duality)
sys.path.pop(0)


def test_exact_models_against_independent_oracle():
    for n in (3, 4):
        for length in range(3, n + 1):
            for _, edges, cycle in duality.exhaustive(n, length):
                row = duality.score(edges, cycle)
                assert (row['opt'], row.get('pack')) == duality.verify(edges, cycle)
                if row['opt'] is not None:
                    restricted = duality.score(edges, cycle, restricted=True)
                    assert restricted['pack_lower_bound'] == row['pack']
                    assert 'pack' not in restricted


def test_cycle_multiplicity_by_literal_labeled_enumeration():
    for n in (3, 4, 5):
        all_edges = list(itertools.combinations(range(n), 2))
        for length in range(3, n + 1):
            cycles = [set(duality.boundary_edges(p)) for p in itertools.permutations(range(n), length)
                      if p[0] == min(p) and p[1] < p[-1]]
            count = 0
            for mask in range(1 << len(all_edges)):
                edges = {e for i, e in enumerate(all_edges) if mask >> i & 1}
                count += sum(c <= edges for c in cycles)
            weight = next(m for size, l, m in duality.strata() if (size, l) == (n, length))
            assert count == weight * sum(1 for _ in duality.exhaustive(n, length))


def test_gauge_enumeration_matches_all_edge_cochains():
    edges = list(itertools.combinations(range(4), 2))
    edges, idx, _, triangles = duality.prior.flag_complex(edges)
    c = duality.prior.cycle_mask(idx, [0, 1, 2, 3])
    masks = set()
    for phi in range(1 << len(edges)):
        if (phi & c).bit_count() % 2:
            masks.add(sum(((phi & t).bit_count() % 2) << j for j, t in enumerate(triangles)))
    family, visits = duality.certificate_family(edges, duality.prior.edge_rows(len(edges), triangles),
                                                c, False)
    assert set(family) == {d for d in masks if not any(e != d and e & d == e for e in masks)}
    assert visits == 8


def test_templates_and_cycle_order():
    for kind, size, expected in ((0, 4, 6), (1, 6, 12), (2, 5, 8)):
        edges = duality.template(kind, list(range(size)))
        assert len(edges) == expected
        cycles = [p for p in itertools.permutations(range(size)) if p[0] == 0 and p[1] < p[-1]
                  and duality.boundary_edges(p) <= edges]
        assert tuple(duality.longest_cycle(size, edges)) == min(cycles)

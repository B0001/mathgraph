"""Controls for run.py: lpo5 book values and family membership."""
import importlib.util
from itertools import combinations
from pathlib import Path

spec = importlib.util.spec_from_file_location('gap_run', Path(__file__).with_name('run.py'))
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)


def test_lpo5_values():
    k5 = [(1 << u | 1 << v) & 15 for u, v in combinations(range(5), 2)]
    for points, r, opt, pack in ((range(1, 8), 3, 18, 14), (range(1, 16), 4, 24, 16), (k5, 4, 24, 20)):
        rec = run.score(list(points), r)
        assert (rec['opt'], rec['pack']) == (opt, pack)


def test_family_and_mu():
    fam = run.seeded(6, 7)
    assert run.mu(fam.points, 6) == 7 and run.mu([1, 2], 3) is None
    assert run.mu(run.frame(5), 4) == 5
    assert not fam.addable(1 | 2) and not run.seeded(5, 5).addable(1 | 2 | 4 | 8)


def test_verify_fano():
    _, x = run.pack(list(range(1, 8)), 3)
    w = run.verify(list(range(1, 8)), 3, x)
    assert (w['opt'], w['pack_lower_replayed'], w['pack_upper']) == (18, 14, 14)

"""Scorer controls for mathgraph-ab9z (imports run.py; needs SciPy)."""
from collections import Counter
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('ab9z_run', HERE / 'run.py')
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)


def test_region_ilp_on_fano_book_stops_at_pack():
    book = json.loads((HERE.parent / 'wkg-27-fano' / 'result.json').read_text())['fano_book']
    geom, statuses = run.Geometry([tuple(e) for e in book['edges']]), Counter()
    c = run.prior.cycle_mask(geom.index, tuple(book['cycle']))
    f0, _ = run.prior.gf2_solve(geom.erows, [c >> e & 1 for e in range(len(geom.edges))],
                                len(geom.columns))
    assert geom.d == 3 and geom.polygon(tuple(book['cycle'])) is None
    opt, fill = geom.opt(f0, statuses, c)
    phis = geom.region(f0, opt, statuses)
    assert (opt, len(phis)) == (18, 14)  # region ILP is exact here; equality is not certified
    assert run.prior.verify_fill(fill, geom.columns, c)
    assert run.w8j.valid_collection(phis, geom.columns, c)

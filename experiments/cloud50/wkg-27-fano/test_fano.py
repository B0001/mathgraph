import importlib.util
import json
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location('wkg27_fano_verify', HERE / 'verify.py')
fano = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fano)


def test_fano_book_gap_from_stored_witness():
    stored = json.loads((HERE / 'result.json').read_text())['fano_book']
    n, edges, cycle = fano.book(*fano.INSTANCES['fano'])
    assert (n, [list(e) for e in edges], cycle) == (stored['n'], stored['edges'], stored['cycle'])
    bounds = fano.generic_bounds(n, edges, cycle)
    assert (bounds['opt'], bounds['pack_upper']) == (18, 14)
    index = {tuple(e): 1 << i for i, e in enumerate(edges)}
    certificates = [sum(index[tuple(e)] for e in cert) for cert in stored['certificates']]
    assert fano.replay(n, edges, cycle, certificates) == 14
    for e in range(len(edges)):  # toggling any edge of a certificate must break the replay
        with pytest.raises(AssertionError):
            fano.replay(n, edges, cycle, [certificates[0] ^ 1 << e] + certificates[1:])

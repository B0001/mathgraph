"""Independent controls for the recorded gaps and all deletion trials."""
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from replay import oracle
from witness import RESULT, certificate
sys.path.pop(0)


@pytest.mark.parametrize("s,expected", [(6, (10, 8)), (7, (12, 10))])
def test_gap_and_deletions(s, expected):
    part = json.loads(RESULT.read_text())["shards"][s]
    gap = part["gap"]
    w = gap["minimal"]
    assert w == gap["original"]
    edges, cycle = w["edges"], w["cycle"]
    assert oracle.decode(part["g6"]) == (10, list(map(tuple, edges)))
    result = certificate(w)
    assert (result["opt"], result["pack"]) == oracle.verify(edges, cycle) == expected
    boundary = {tuple(sorted((cycle[i-1], v))) for i, v in enumerate(cycle)}
    assert [t["deleted"] for t in gap["trace"]] == [e for e in edges if tuple(e) not in boundary]
    for trial in gap["trace"]:
        value = oracle.verify([e for e in edges if e != trial["deleted"]], cycle)
        assert value == (trial["opt"], trial["pack"]) and value[0] == value[1]
    for bad in (dict(fill=w["fill"] ^ 1), dict(phis=w["phis"][:-1]),
                dict(phis=w["phis"][:1] * w["pack"]), dict(opt=w["opt"] + 2)):
        with pytest.raises(ValueError):
            certificate(dict(w, **bad))

"""Controls for the independent support search in mathgraph-ah62."""
from itertools import combinations
import json
from pathlib import Path
import sys

import networkx as nx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import timeouts
from witness import RESULT, certificate
sys.path.pop(0)


@pytest.mark.parametrize("s", [6, 7])
def test_known_gaps(s):
    part = json.loads(RESULT.read_text())["shards"][s]
    w = part["gap"]["original"]
    row = timeouts.resolve(part["g6"], w["cycle"])
    assert row["verdict"] == "PASS"
    assert certificate(dict(row, cycle=w["cycle"])) == certificate(w)


def test_loose_bound():
    # Add one dummy coordinate to the known 23-triangle fill family as
    # an always-absent coordinate in the fills. It cannot help a packing,
    # but raises the parity-rounded counting bound from eight to ten.
    w = json.loads(RESULT.read_text())["shards"][6]["gap"]["original"]
    bit = {tuple(e): 1 << i for i, e in enumerate(w["edges"])}
    cols = [sum(bit[e] for e in combinations(t, 2)) for t in combinations(range(10), 3)
            if all(e in bit for e in combinations(t, 2))]
    target = 0
    for i, x in enumerate(cols):
        if w["fill"] >> i & 1:
            target ^= x
    fills = timeouts.all_fills(cols, target)
    result = timeouts.packing(fills, 24, 8)
    assert result["counting_bound"] == 10 and result["excluded"] == [10]
    assert len(result["supports"]) == 8


def test_falsifiers():
    square = (0, 1, 2, 3)
    row = timeouts.resolve("I|???????", square)
    assert row["opt"] == row["pack"] == 2 and row["verdict"] == "FALSIFIED"
    row = timeouts.resolve("Il???????", square)
    assert row["opt"] is row["pack"] is None and row["verdict"] == "FALSIFIED"
    assert row["obstruction"].bit_count() % 2 == 1
    with pytest.raises(ValueError, match="simple cycle"):
        timeouts.resolve("Il???????", (0, 1, 0))
    with pytest.raises(ValueError, match="K4"):
        timeouts.resolve("I~???????", square)


def test_interrupted_cycles():
    # One-based cycle offsets of the first unconsumed '?' in each iixy log.
    for (_, g6, cycle), position in zip(timeouts.CASES, (4297, 2274, 654), strict=True):
        edges = sorted(nx.from_graph6_bytes(g6.encode()).edges)
        assert timeouts.oracle.decode(g6) == (10, edges)
        assert timeouts.oracle.cycles(10, edges)[position-1] == cycle

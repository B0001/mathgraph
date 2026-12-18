"""Controls for the independent support search in mathgraph-ah62."""
from collections import Counter, defaultdict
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


def half_boundaries(cols):
    boundaries = [0]
    for x in cols:
        boundaries += [b ^ x for b in boundaries]
    return boundaries


def test_saved_proofs():
    """Check exactness without elimination, region search or packing search."""
    record = json.loads(RESULT.with_name("mathgraph-ah62.json").read_text())
    assert record["verdict"] == "PASS"
    assert record["protocol_sha256"] == timeouts.digest(timeouts.PROTOCOL)
    for w, (s, g6, cycle) in zip(record["cases"], timeouts.CASES, strict=True):
        assert (w["shard"], w["g6"], tuple(w["cycle"])) == (s, g6, cycle)
        assert w["verdict"] == "PASS" and w["n"] == 10
        assert w["seconds"] <= 300 and w["peak_bytes"] <= 2**30
        g = nx.from_graph6_bytes(g6.encode())
        assert all(len(q) < 4 for q in nx.find_cliques(g))
        edges = sorted(g.edges)
        assert list(map(tuple, w["edges"])) == edges
        bits = {e: 1 << i for i, e in enumerate(edges)}
        target = sum(bits[tuple(sorted((cycle[j-1], v)))] for j, v in enumerate(cycle))
        cols = [sum(bits[e] for e in combinations(t, 2)) for t in combinations(range(10), 3)
                if g.subgraph(t).number_of_edges() == 3]
        assert len(cols) == w["triangles"]

        # Join complementary half-boundaries to recover every fill exactly once.
        mid = len(cols) // 2
        left = defaultdict(list)
        for i, x in enumerate(half_boundaries(cols[:mid])):
            left[x].append(i)
        fills = [i | (j << mid) for j, y in enumerate(half_boundaries(cols[mid:]))
                 for i in left.get(target ^ y, ())]
        assert Counter(str(f.bit_count()) for f in fills) == w["fill_sizes"]
        assert w["fill"] in fills and w["fill"].bit_count() == min(map(int.bit_count, fills))
        assert w["opt"] == w["fill"].bit_count() == 10

        used = 0
        assert len(w["phis"]) == w["pack"] == 8
        for p, y in zip(w["phis"], w["supports"], strict=True):
            assert 0 < p < 1 << len(edges) and (p & target).bit_count() % 2
            assert y == sum(1 << i for i, x in enumerate(cols) if (p & x).bit_count() % 2)
            assert y and not used & y
            used |= y

        ones = (1 << len(fills)) - 1
        counts = Counter(sum(1 << j for j, f in enumerate(fills) if f >> i & 1)
                         for i in range(len(cols)))
        assert counts[ones] == w["singles"] == 0
        # Remove every possible complementary pair, retaining excess copies.
        rem = counts - Counter({u ^ ones: n for u, n in counts.items()})
        b = (len(cols) - rem.total()) // 2
        assert b == w["pairs"]
        bound = (len(cols) + b) // 3
        assert bound - bound % 2 == w["counting_bound"]
        if s != 1:
            assert w["counting_bound"] == 8 and w["excluded"] == []
            continue
        # Ten supports would use all seven pairs and three disjoint triples.
        assert w["excluded"] == [10] and b == 7 and rem.total() == 9
        triples = [(a, b, c) for a, b, c in combinations(rem.elements(), 3)
                   if a ^ b ^ c == ones]
        assert len(triples) == 3 and all(0xff00 in t for t in triples)
        assert rem[0xff00] == 1

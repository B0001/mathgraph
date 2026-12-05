"""Recompute both optima for a witness edge list using only the standard library."""
import argparse
from collections import deque
from itertools import combinations
import json
from pathlib import Path


def verify(edges, cycle):
    edges = [tuple(sorted(edge)) for edge in edges]
    assert len(cycle) >= 3 and len(cycle) == len(set(cycle))
    assert len(set(edges)) == len(edges) and all(a < b for a, b in edges)
    bit = {edge: 1 << i for i, edge in enumerate(edges)}
    target = sum(bit[tuple(sorted((v, cycle[i - 1])))] for i, v in enumerate(cycle))
    vertices = sorted({v for edge in edges for v in edge})
    triangles = []
    for triple in combinations(vertices, 3):
        pairs = list(combinations(triple, 2))
        if all(pair in bit for pair in pairs):
            triangles.append(sum(bit[pair] for pair in pairs))

    # Shortest path in the graph of boundary syndromes. Recover one minimum fill.
    parent = {0: None}
    queue = deque([0])
    while queue and target not in parent:
        boundary = queue.popleft()
        for i, triangle in enumerate(triangles):
            nxt = boundary ^ triangle
            if nxt not in parent:
                parent[nxt] = i
                queue.append(nxt)
    if target not in parent:
        return None, None
    fill = []
    boundary = target
    while boundary:
        i = parent[boundary]
        fill.append(1 << i)
        boundary ^= triangles[i]

    # Generate the entire image of p -> (D(p), <p,C>) by row addition.
    image = {0}
    for edge_bit in bit.values():
        row = int(bool(edge_bit & target))
        for i, triangle in enumerate(triangles, 1):
            if triangle & edge_bit:
                row |= 1 << i
        if row not in image:
            image.update([value ^ row for value in image])
    supports = sorted(value >> 1 for value in image if value & 1)
    assert supports and all(supports)
    by_triangle = {t: [d for d in supports if d & t] for t in fill}
    fill.sort(key=lambda t: len(by_triangle[t]))

    def attainable(remaining, used, need):
        if not need:
            return True
        free = [t for t in remaining if not used & t]
        if len(free) < need:
            return False
        t, *tail = free
        # A collection either avoids t, or exactly one member contains t.
        if attainable(tail, used | t, need):
            return True
        for d in by_triangle[t]:
            if not used & d and attainable(tail, used | d, need - 1):
                return True
        return False

    # Every certificate meets the recovered fill, so its size is an upper bound.
    for count in range(len(fill), -1, -1):
        if attainable(fill, 0, count):
            return len(fill), count


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('witness', type=Path)
    record = json.loads(parser.parse_args().witness.read_text())
    opt, pack = verify(record['edges'], record['cycle'])
    if (opt, pack) != (record['opt'], record['pack']) or not pack < opt:
        raise SystemExit('Witness check failed')
    print(f'Verified OPT={opt}, PACK={pack}')

"""Independently replay a weighted gap using only the standard library."""
import argparse
from collections import Counter
from functools import lru_cache
from itertools import combinations, permutations
import json
from pathlib import Path
from time import monotonic


def edge(a, b):
    return (a, b) if a < b else (b, a)


def bits(mask):
    while mask:
        low = mask & -mask
        yield low.bit_length() - 1
        mask ^= low


def geometry(n, edges, cycle):
    edges = [tuple(e) for e in edges]
    assert edges == sorted(set(edges))
    assert all(0 <= a < b < n for a, b in edges)
    assert len(cycle) >= 3 and len(cycle) == len(set(cycle))
    index = {pair: 1 << i for i, pair in enumerate(edges)}
    boundary = sum(index[edge(a, b)] for a, b in zip(cycle, cycle[1:] + cycle[:1]))
    triangles, columns = [], []
    for triple in combinations(range(n), 3):
        pairs = list(combinations(triple, 2))
        if all(pair in index for pair in pairs):
            triangles.append(triple)
            columns.append(sum(index[pair] for pair in pairs))
    return triangles, columns, boundary


def subsets(columns, weights):
    """Enumerate subsets without solving any linear equations."""
    values = [(0, 0)]
    for column, weight in zip(columns, weights):
        values += [(boundary ^ column, cost + weight) for boundary, cost in values]
    return values


def minimum_fill(columns, weights, boundary):
    split = len(columns) // 2
    left = {}
    for partial, cost in subsets(columns[:split], weights[:split]):
        left[partial] = min(left.get(partial, cost), cost)
    return min(left[boundary ^ partial] + cost
               for partial, cost in subsets(columns[split:], weights[split:])
               if boundary ^ partial in left)


def support(phi, columns):
    return sum(1 << j for j, col in enumerate(columns) if (col & phi).bit_count() % 2)


def all_admissible_supports(edge_count, columns, boundary, weights):
    # Pairing fixes the bit on one cycle edge. Every assignment to the other
    # edges is tried directly, with no forest gauge or row-space reduction.
    pivot = boundary & -boundary
    low_mask = pivot - 1
    forbidden = [col for col, weight in zip(columns, weights) if weight == 0]
    allowed = [(j, col) for j, (col, weight) in enumerate(zip(columns, weights)) if weight]
    masks = set()
    for i in range(1 << (edge_count - 1)):
        phi = ((i & ~low_mask) << 1) | (i & low_mask)
        if (phi & boundary).bit_count() % 2 == 0:
            phi |= pivot
        if any((phi & col).bit_count() % 2 for col in forbidden):
            continue
        mask = sum(1 << j for j, col in allowed if (phi & col).bit_count() % 2)
        assert mask
        masks.add(mask)
    return masks


def maximum_packing(masks, weights):
    # On a remaining capacity state, consider every usable next support.
    @lru_cache(maxsize=None)
    def best(positive, twice):
        return max((1 + best(positive ^ (mask & ~twice), twice & ~mask)
                    for mask in masks if mask & positive == mask), default=0)

    return best(sum(1 << j for j, w in enumerate(weights) if w > 0),
                sum(1 << j for j, w in enumerate(weights) if w == 2))


def verify_case(case):
    n, edges, cycle, weights = (case[key] for key in ('n', 'edges', 'cycle', 'weights'))
    triangles, columns, boundary = geometry(n, edges, cycle)
    assert triangles == [tuple(t) for t in case['triangles']]
    assert len(weights) == len(columns) and all(w in (0, 1, 2) for w in weights)
    fill = case['fill_mask']
    assert 0 <= fill < 1 << len(columns)
    actual = 0
    for j in bits(fill):
        actual ^= columns[j]
    assert actual == boundary
    assert sum(weights[j] for j in bits(fill)) == case['opt']
    load = Counter()
    for phi in case['packing_phis']:
        assert 0 < phi < (1 << len(edges)) and (phi & boundary).bit_count() % 2 == 1
        d = support(phi, columns)
        assert d
        load.update(bits(d))
    assert len(case['packing_phis']) == case['pack']
    assert all(load[j] <= w for j, w in enumerate(weights))
    masks = all_admissible_supports(len(edges), columns, boundary, weights)
    opt = minimum_fill(columns, weights, boundary)
    pack = maximum_packing(masks, weights)
    assert opt == case['opt'] and pack == case['pack'] and pack < opt
    return {'opt': opt, 'pack': pack, 'admissible_supports': len(masks)}


def minimal(masks):
    result = []
    for mask in sorted(set(masks), key=lambda d: (d.bit_count(), d)):
        if not any(mask & small == small for small in result):
            result.append(mask)
    return tuple(result)


K4_EDGES = list(combinations(range(4), 2))
Q6 = {sum(1 << K4_EDGES.index(pair) for pair in combinations(triple, 2))
      for triple in combinations(range(4), 3)}


def q6_mapping(family, active):
    if len(family) != 4 or any(mask.bit_count() != 3 for mask in family):
        return None
    coordinates = tuple(bits(active))
    for labels in permutations(coordinates):
        translated = {sum(1 << i for i, j in enumerate(labels) if mask >> j & 1)
                      for mask in family}
        if translated == Q6:
            return dict(zip(labels, K4_EDGES))
    return None


def q6_minor(masks, weights):
    """Search after deleting zero-capacity coordinates, which filters members."""
    limit = monotonic() + 60
    active = sum(1 << j for j, w in enumerate(weights) if w)
    seen = set()

    def visit(family, remaining):
        state = (family, remaining)
        if state in seen:
            return None
        if len(seen) == 100_000 or monotonic() >= limit:
            raise TimeoutError
        seen.add(state)
        if remaining.bit_count() == 6:
            mapping = q6_mapping(family, remaining)
            return ([], mapping) if mapping else None
        if remaining.bit_count() < 6 or not family or family == (0,):
            return None
        for operation in ('contract', 'delete'):
            for j in bits(remaining):
                coordinate = 1 << j
                if operation == 'contract':
                    child = minimal(mask & ~coordinate for mask in family)
                else:
                    child = tuple(mask for mask in family if not mask & coordinate)
                found = visit(child, remaining ^ coordinate)
                if found:
                    steps, mapping = found
                    return ([(operation, j), *steps], mapping)
        return None

    try:
        found = visit(minimal(masks), active)
    except TimeoutError:
        return {'status': 'budget exhausted', 'visited': len(seen)}
    if found is None:
        return {'status': 'no Q6 in the zero-capacity deletion minor', 'visited': len(seen)}
    steps, mapping = found
    return {'status': 'found', 'visited': len(seen),
            'steps': [('delete', j) for j, w in enumerate(weights) if w == 0] + steps,
            'triangle_to_k4_edge': mapping}


def verify_minor(case, minor):
    if minor['status'] != 'found':
        return
    _, columns, boundary = geometry(case['n'], case['edges'], case['cycle'])
    remaining = (1 << len(columns)) - 1
    # Reconstruct the certificate clutter with every coordinate allowed, then
    # directly replay the reported deletions and contractions.
    masks = minimal(all_admissible_supports(len(case['edges']), columns, boundary,
                                            [1] * len(columns)))
    for operation, j in minor['steps']:
        coordinate = 1 << j
        assert remaining & coordinate
        remaining ^= coordinate
        if operation == 'delete':
            masks = tuple(mask for mask in masks if not mask & coordinate)
        else:
            assert operation == 'contract'
            masks = minimal(mask & ~coordinate for mask in masks)
    mapping = {int(j): tuple(pair) for j, pair in minor['triangle_to_k4_edge'].items()}
    assert set(mapping) == set(bits(remaining)) and sorted(mapping.values()) == K4_EDGES
    translated = {sum(1 << K4_EDGES.index(mapping[j]) for j in bits(mask)) for mask in masks}
    assert translated == Q6


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('witness', type=Path)
    args = parser.parse_args()
    data = json.loads(args.witness.read_text())
    actual = {key: verify_case(data[key]) for key in ('original', 'minimized')}
    verify_minor(data['minimized'], data['q6_minor'])
    assert actual == data['independent']
    print(json.dumps(actual, sort_keys=True))


if __name__ == '__main__':
    main()

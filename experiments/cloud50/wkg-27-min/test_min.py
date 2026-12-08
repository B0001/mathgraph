"""Independent replay and tests for mathgraph-ab9z. Standard library only; never imports run.py.

    python test_min.py replay ART SHARD [ORDER SHARDS]  # verify cases-ORDER-SHARD.jsonl.gz -> replay-SHARD.json
    python test_min.py summarize ART GRAPHS RESULT  # coverage + shard and replay totals -> result.json
"""
from collections import Counter
from functools import lru_cache
import gzip
import hashlib
from itertools import combinations
import json
from math import factorial
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from verify import verify, solve  # noqa: E402  (standard library only)
sys.path.pop(0)
ORDER, CLASSES, SHARDS = 9, 274668, 8  # A000088(9)


def decode(g6):
    n = ord(g6[0]) - 63
    bits = [(ord(ch) - 63) >> (5 - k) & 1 for ch in g6[1:] for k in range(6)]
    pairs = [(i, j) for j in range(n) for i in range(j)]
    return n, sorted(p for p, b in zip(pairs, bits) if b)


def cycles(n, edges):
    """Simple cycles as tuples from their least vertex with second < last, sorted."""
    adj = [set() for _ in range(n)]
    for a, b in edges:
        adj[a].add(b)
        adj[b].add(a)
    out = []
    for s in range(n):
        path, on = [s], {s}

        def extend(v):
            for w in adj[v]:
                if w == s and len(path) >= 3 and path[1] < path[-1]:
                    out.append(tuple(path))
                elif w > s and w not in on:
                    path.append(w), on.add(w)
                    extend(w)
                    path.pop(), on.discard(w)
        extend(s)
    return sorted(out)


def polygon(adjacent, cycle):
    @lru_cache(maxsize=None)
    def ok(i, j):
        return j - i < 2 or any(
            (k == i + 1 or (cycle[i], cycle[k]) in adjacent) and
            (k == j - 1 or (cycle[k], cycle[j]) in adjacent) and ok(i, k) and ok(k, j)
            for k in range(i + 1, j))
    return ok(0, len(cycle) - 1)


def check_graph(header, records):
    """Replay one graph against its log records. Returns per-route counts."""
    n, edges = decode(header['g6'])
    bit = {e: 1 << i for i, e in enumerate(edges)}
    adjacent = set(edges) | {(b, a) for a, b in edges}
    triangles = [bit[(a, b)] | bit[(a, c)] | bit[(b, c)] for a, b, c in combinations(range(n), 3)
                 if (a, b) in bit and (a, c) in bit and (b, c) in bit]
    rows = [sum(1 << t for t, m in enumerate(triangles) if m >> e & 1) for e in range(len(edges))]
    _, kernel = solve(rows, [0] * len(edges), len(triangles))
    assert len(kernel) == header['d'], f"graph {header['graph']}: d"
    found = cycles(n, edges)
    assert len(found) == header['cycles'], f"graph {header['graph']}: cycle count"
    tally = Counter(cycles=len(found))
    if header['d'] <= 2:
        tally['t1_cycles'] += len(found)
        assert not records, 'records on a T1 graph'
        return tally
    for cycle in found:
        if polygon(adjacent, cycle):
            tally['polygon'] += 1
            continue
        target = sum(bit[tuple(sorted((v, cycle[i - 1])))] for i, v in enumerate(cycle))
        fill, _ = solve(rows, [target >> e & 1 for e in range(len(edges))], len(triangles))
        if fill is None:
            tally['unfillable'] += 1
            continue
        r = records.pop(cycle, None)
        assert r is not None, f'missing record {cycle}'
        boundary = 0
        for t in range(len(triangles)):
            if r['fill'] >> t & 1:
                boundary ^= triangles[t]
        assert boundary == target and r['fill'].bit_count() == r['opt'], f'fill {cycle}'
        used = 0
        for p in r['phis']:
            assert (p & target).bit_count() % 2 == 1, f'even certificate {cycle}'
            support = sum(((p & m).bit_count() % 2) << t for t, m in enumerate(triangles))
            assert support and not support & used, f'support {cycle}'
            used |= support
        assert len(r['phis']) == r['pack'] == r['opt'], f'gap or count {cycle}'
        tally[r['route']] += 1
    assert not records, f"graph {header['graph']}: unmatched records"
    return tally


def replay(art, shard, order=ORDER, shards=SHARDS):
    path = art / f'cases-{order}-{shard}.jsonl.gz'
    tally, header, records = Counter(graphs=0), None, {}
    with gzip.open(path, 'rt') as stream:
        for line in stream:
            r = json.loads(line)
            if 'g6' in r:
                if header:
                    tally += check_graph(header, records)
                assert r['graph'] % shards == shard and (header is None or r['graph'] == header['graph'] + shards)
                header, records = r, {}
                tally['graphs'] += 1
                tally['t1_graphs'] += r['d'] <= 2
            else:
                assert r['graph'] == header['graph']
                records[tuple(r['cycle'])] = r
    tally += check_graph(header, records)
    out = dict(shard=shard, cases_sha256=hashlib.sha256(path.read_bytes()).hexdigest(), counts=tally)
    (art / f'replay-{shard}.json').write_text(json.dumps(out, indent=1, sort_keys=True) + '\n')
    return out


def coverage(graphs):
    """nauty: pairwise distinct canonical forms and sum 9!/|Aut| = 2^36 labeled graphs."""
    lines = graphs.read_bytes().split()
    canon = subprocess.run(['labelg', '-q', str(graphs)], capture_output=True, check=True).stdout.split()
    assert len(lines) == len(set(canon)) == CLASSES
    out = subprocess.run(['countg', '--a', str(graphs)], capture_output=True, text=True, check=True)
    groups = [tuple(map(int, m)) for m in re.findall(r'(\d+) graphs? : groupsize=(\d+)', out.stdout)]
    labeled = sum(c * factorial(ORDER) // a for c, a in groups)
    assert sum(c for c, _ in groups) == CLASSES and labeled == 2 ** (ORDER * (ORDER - 1) // 2)
    return dict(classes=CLASSES, labeled=labeled)


def summarize(art, graphs, result):
    parts = [json.loads((art / f'shard-{s}.json').read_text()) for s in range(SHARDS)]
    replays = [json.loads((art / f'replay-{s}.json').read_text()) for s in range(SHARDS)]
    assert all(p['verdict'] == 'PASS' and p['timeouts'] == 0 for p in parts)
    assert len({json.dumps(p['hashes'], sort_keys=True) for p in parts}) == 1
    assert all(p['cases_sha256'] == r['cases_sha256'] for p, r in zip(parts, replays))
    total = lambda key: sum((Counter(p[key]) for p in parts), Counter())  # noqa: E731
    counts, routes = total('counts'), total('routes')
    replayed = sum((Counter(r['counts']) for r in replays), Counter())
    assert counts['graphs'] == replayed['graphs'] == CLASSES
    assert counts['cycles'] == replayed['cycles']
    for route in ('polygon', 'unfillable', 'fan', 'region', 'joint'):
        assert routes[route] == replayed[route], route
    out = dict(bead='mathgraph-ab9z', verdict='EXHAUSTIVE PASS', order=ORDER,
               graphs_sha256=hashlib.sha256(graphs.read_bytes()).hexdigest(),
               coverage=coverage(graphs), counts=counts, routes=routes, by_d=total('by_d'),
               solver_status=total('solver_status'), replay=replayed, hashes=parts[0]['hashes'],
               revision=parts[0]['revision'], dirty=parts[0]['dirty'],
               versions={k: parts[0][k] for k in ('python', 'scipy', 'numpy', 'networkx', 'platform')},
               shard_elapsed_s=[p['elapsed_s'] for p in parts],
               shard_peak_rss_bytes=[p['peak_rss_bytes'] for p in parts])
    result.write_text(json.dumps(out, indent=1, sort_keys=True) + '\n')
    return out


# ------------------------------------------------------------ pytest

def test_decode_cycles_polygon():
    assert decode('C~') == (4, [(0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3)])
    k4 = decode('C~')[1]
    assert len(cycles(4, k4)) == 7  # 4 triangles + 3 squares
    assert polygon(set(k4) | {(b, a) for a, b in k4}, (0, 1, 2, 3))
    c4 = [(0, 1), (1, 2), (2, 3), (0, 3)]
    assert cycles(4, c4) == [(0, 1, 2, 3)] and not polygon(set(c4) | {(b, a) for a, b in c4}, (0, 1, 2, 3))


def test_cycle_counts_match_complete_graphs():
    # K_n has sum_k C(n,k)(k-1)!/2 simple cycles
    for n in range(3, 8):
        expected = sum(factorial(n) // factorial(n - k) // (2 * k) for k in range(3, n + 1))
        assert len(cycles(n, list(combinations(range(n), 2)))) == expected


def test_verifier_reproduces_fano_gap():
    book = json.loads((HERE.parent / 'wkg-27-fano' / 'result.json').read_text())['fano_book']
    assert verify(book['edges'], book['cycle']) == (18, 14)


def test_verifier_small_cases():
    k4 = list(combinations(range(4), 2))
    assert verify(k4, (0, 1, 2)) == (1, 1) and verify(k4, (0, 1, 2, 3)) == (2, 2)
    assert verify([(0, 1), (1, 2), (2, 3), (0, 3)], (0, 1, 2, 3)) == (None, None)


# Graph 3732 of the b6a order-8 list with its one region record, from the order-8 validation log.
HEADER = dict(graph=3732, g6='GwqgFW', d=4, cycles=91)
RECORD = dict(graph=3732, cycle=[1, 2, 5, 4], route='region', opt=4, pack=4, fill=3840,
              phis=[32, 64, 5120, 2944])


def rejected(header, records):
    try:
        check_graph(header, records)
    except AssertionError:
        return True
    return False


def test_check_graph_accepts_log_and_rejects_tampering():
    assert check_graph(dict(graph=0, g6='C~', d=1, cycles=7), {})['t1_cycles'] == 7
    assert check_graph(HEADER, {(1, 2, 5, 4): RECORD})['region'] == 1
    assert rejected(dict(HEADER, cycles=90), {(1, 2, 5, 4): RECORD})
    assert rejected(dict(HEADER, d=2), {(1, 2, 5, 4): RECORD})
    assert rejected(HEADER, {})  # missing record
    assert rejected(HEADER, {(1, 2, 5, 4): dict(RECORD, fill=3840 ^ 1)})
    assert rejected(HEADER, {(1, 2, 5, 4): dict(RECORD, phis=[32, 64, 5120], pack=3)})
    assert rejected(HEADER, {(1, 2, 5, 4): dict(RECORD, phis=[32, 32, 5120, 2944])})


if __name__ == '__main__':
    mode, art = sys.argv[1], Path(sys.argv[2])
    if mode == 'replay':  # optional ORDER SHARDS for the order-8 validation log
        print(json.dumps(replay(art, *map(int, sys.argv[3:]))['counts']))
    else:
        print(summarize(art, Path(sys.argv[3]), Path(sys.argv[4]))['verdict'])

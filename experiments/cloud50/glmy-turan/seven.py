"""Seven-vertex Mantel bound for regular GLMY homology (mathgraph-3cfx)."""

import argparse
from collections import Counter
import hashlib
from itertools import combinations, permutations
import json
from math import factorial
from multiprocessing import Pool, TimeoutError as PoolTimeout
from pathlib import Path
import platform
import resource
import subprocess
import sys
import time

import run

ROOT = Path(__file__).resolve().parents[3]
PREREG = ROOT / 'sandbox-handoffs/mathgraph-3cfx-prereg.md'
BASE = ROOT / 'results/mathgraph-xdt1.json'
PINS = {
    PREREG: '90f9c8e4b100a07dc3a26143bff19a8c57eed98aa5f313a6b557a1965514be41',
    BASE: '4bcbe383e516680b2143a10146f32a04bbfaca80bda84d27d97a5504f23051f7',
    Path(run.__file__): '9e35fb3632fc40f545fda2e45e146f10e17c0a3f19131e3bd2794c0c27fdf01b',
}
WORKERS, SECONDS, RSS_LIMIT = 6, 900, 1 << 30


def edges(g6):
    """Decode small graph6, in column order."""
    n = ord(g6[0]) - 63
    bits = ''.join(f'{ord(c)-63:06b}' for c in g6[1:])
    pairs = ((i, j) for j in range(n) for i in range(j))
    return {(i, j) for (i, j), b in zip(pairs, bits) if b == '1'}


def automorphisms(n, pairs):
    return [p for p in permutations(range(n))
            if all((p[i], p[j]) in pairs or (p[j], p[i]) in pairs for i, j in pairs)]


def burnside(pairs, group):
    """Count orientation and digraph orbits under Aut(H) by fixed colourings."""
    oriented = digraphs = 0
    for p in group:
        todo = pairs.copy()
        cycles = flips = 0
        while todo:
            i, j = next(iter(todo))
            a, b = i, j
            while (min(a, b), max(a, b)) in todo:
                todo.remove((min(a, b), max(a, b)))
                a, b = p[a], p[b]
            cycles += 1
            flips += a != i  # return to the same unordered edge with endpoints swapped
        oriented += 0 if flips else 2**cycles
        digraphs += 3**(cycles-flips)  # a flipped cycle forces digons
    run.require(oriented % len(group) == digraphs % len(group) == 0, 'nonintegral orbit count')
    return oriented // len(group), digraphs // len(group)


def cycle_type(p):
    seen, lengths = set(), []
    for i in range(len(p)):
        if i not in seen:
            start = len(seen)
            while i not in seen:
                seen.add(i)
                i = p[i]
            lengths.append(len(seen) - start)
    return tuple(sorted(lengths))


def global_counts(n, degree):
    """Independent Burnside sum on S_n, without geng or support stabilizers."""
    types = {}
    for p in permutations(range(n)):
        types.setdefault(cycle_type(p), []).append(p)
    oriented = digraphs = 0
    for conjugates in types.values():
        p = conjugates[0]
        # An ordered pair orbit either includes its reverse or has a disjoint
        # reverse orbit. Group them by the unordered edges they cover.
        orbits = Counter()
        todo = set(permutations(range(n), 2))
        while todo:
            a, b = next(iter(todo))
            covered = set()
            while (a, b) in todo:
                todo.remove((a, b))
                covered.add(frozenset((a, b)))
                a, b = p[a], p[b]
            orbits[frozenset(covered)] += 1

        blocks = [(Counter(v for e in block for v in e), k) for block, k in orbits.items()]

        def visit(i, missing, one, both):
            nonlocal oriented, digraphs
            if i == len(blocks):
                oriented += one * len(conjugates)
                digraphs += both * len(conjugates)
                return
            inc, k = blocks[i]
            # Present: select one ordered orbit (only if k=2), or both directions.
            visit(i + 1, missing, one * (2 if k == 2 else 0), both * (2**k - 1))
            # Absent: omit the entire unordered edge orbit.
            if all(missing[v] + d <= n - 1 - degree for v, d in inc.items()):
                visit(i + 1, missing + inc, one, both)

        visit(0, Counter(), 1, 1)
    run.require(oriented % factorial(n) == digraphs % factorial(n) == 0, 'nonintegral S_n count')
    return oriented // factorial(n), digraphs // factorial(n)


def direct(g6, oriented, deadline):
    command = ['directg', '-q', '-T'] + (['-o'] if oriented else [])
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as proc:
        try:
            proc.stdin.write(g6 + '\n')
            proc.stdin.close()
            for line in proc.stdout:
                if time.monotonic() >= deadline:
                    raise TimeoutError(g6)
                n, m, *ends = map(int, line.split())
                run.require(n == ord(g6[0])-63 and len(ends) == 2*m, 'bad directg record')
                yield list(zip(ends[::2], ends[1::2]))
            run.require(proc.wait() == 0, 'directg error')
        finally:
            if proc.poll() is None:
                proc.kill()


def peak_bytes():
    scale = 1 if sys.platform == 'darwin' else 1024
    return scale * max(resource.getrusage(who).ru_maxrss
                       for who in (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN))


def score(job):
    g6, deadline = job
    pairs = edges(g6)
    group = automorphisms(7, pairs)
    expected, total = burnside(pairs, group)
    # Bit i records the increasing orientation of edge i. Zero means decreasing.
    bits = {e: 1 << i for i, e in enumerate(sorted(pairs))}
    bits.update({(j, i): 0 for i, j in pairs})
    seen = bytearray(1 << len(pairs))
    hist = {p: Counter() for p in run.PRIMES}
    links = Counter()
    maxima, witnesses = {}, {}
    for arcs in direct(g6, True, deadline):
        run.require(len(arcs) == len(pairs) and {tuple(sorted(e)) for e in arcs} == pairs,
                    f'wrong support {g6}')
        for p in group:
            seen[sum(bits[p[a], p[b]] for a, b in arcs)] = 1
        b = run.betti(7, arcs, kmax=1)
        for prime in run.PRIMES:
            value = b[prime][1]
            hist[prime][value] += 1
            if value > maxima.get(prime, -1):
                maxima[prime], witnesses[prime] = value, arcs
        links[min(run.link_classes(7, arcs, u) for u in range(7))] += 1
    run.require(links.total() == expected and all(seen), f'incomplete orbits {g6}')
    return dict(graph6=g6, edges=len(pairs), aut=len(group), orientations=expected,
                labelled_covered=len(seen), digraphs=total, beta1=hist, min_link=links,
                maxima=maxima, witnesses=witnesses, rss=peak_bytes())


def link_failures(row, deadline):
    if max(row['min_link']) <= 3:
        return 0
    count = bad = 0
    for arcs in direct(row['graph6'], False, deadline):
        count += 1
        bad += all(run.link_classes(7, arcs, u) > 3 for u in range(7))
    run.require(count == row['digraphs'], 'link recount incomplete')
    return bad


def measure(result, deadline):
    graphs = subprocess.check_output(['geng', '-d4', '-q', '7'], text=True).splitlines()
    run.require(len(graphs) == 29, 'support count')
    canonical = set()
    for g in graphs:
        degree = Counter(x for e in edges(g) for x in e)
        run.require(g[0] == 'F' and len(degree) == 7 and min(degree.values()) >= 4, g)
        missing = set(combinations(range(7), 2)) - edges(g)
        canonical.add(min(tuple(sorted(tuple(sorted((p[a], p[b]))) for a, b in missing))
                          for p in permutations(range(7))))
    run.require(len(canonical) == len(graphs), 'isomorphic supports')
    independent = global_counts(7, 4)
    run.require(independent == (303453, 320628607), 'pilot count mismatch')
    with Pool(WORKERS) as pool:
        jobs = pool.map_async(score, [(g, deadline) for g in graphs], chunksize=1)
        rows = jobs.get(timeout=max(0, deadline - time.monotonic()))
    totals = {k: sum(row[k] for row in rows)
              for k in ('orientations', 'digraphs', 'labelled_covered')}
    run.require((totals['orientations'], totals['digraphs']) == independent, 'global gate')
    peak = max(peak_bytes(), *(row.pop('rss') for row in rows))
    run.require(peak <= RSS_LIMIT and time.monotonic() < deadline, 'primary budget')
    maxima, witnesses = {}, {}
    for prime in run.PRIMES:
        row = max(rows, key=lambda r: r['maxima'][prime])
        maxima[prime] = row['maxima'][prime]
        witnesses[prime] = row['witnesses'][prime]
    for row in rows:
        del row['witnesses'], row['maxima']
    result.update(totals, supports=rows, global_burnside=independent,
                  dense_max_beta1=maxima, dense_argmax=witnesses,
                  peak_process_bytes=peak, gate='matched per support and globally',
                  verdict='FALSIFIED' if max(maxima.values()) > 6 else 'PASS')
    try:
        result['link_failures'] = sum(link_failures(row, deadline) for row in rows)
    except (TimeoutError, RuntimeError) as exc:
        result['link_incomplete'] = str(exc)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT / 'results/mathgraph-3cfx.json')
    args = parser.parse_args()
    if args.output.exists():
        parser.error('use a fresh output path')
    start = time.monotonic()
    hashes = {path: hashlib.sha256(path.read_bytes()).hexdigest() for path in [*PINS, Path(__file__)]}
    run.require(all(hashes[p] == sha for p, sha in PINS.items()), 'input pin mismatch')
    base = json.loads(BASE.read_text())['S2']
    run.require(base['verdict_conjecture_F'].startswith('PASS') and all(base['gates'].values()), 'S2')
    result = dict(bead='mathgraph-3cfx', statement='Regular GLMY beta1 <= 6, n=7, GF(2) and GF(3)',
                  domain='Minimum degree >= 4. Orientation histograms, all digraphs by digon monotonicity.',
                  revision=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
                  sha256={str(p.relative_to(ROOT)): h for p, h in hashes.items()},
                  command='uv run python experiments/cloud50/glmy-turan/seven.py',
                  generators=['geng -d4 -q 7', 'directg -q -T -o per support'],
                  nauty={cmd: subprocess.check_output([cmd, '--version'], text=True).strip()
                         for cmd in ('geng', 'directg')},
                  python=platform.python_version(), workers=WORKERS, seconds_limit=SECONDS,
                  rss_limit_bytes=RSS_LIMIT, verdict='INCONCLUSIVE')
    try:
        measure(result, start + SECONDS)
    except (RuntimeError, TimeoutError, PoolTimeout, subprocess.SubprocessError) as exc:
        result['error'] = repr(exc)
    result['seconds'] = round(time.monotonic() - start, 3)
    with args.output.open('x') as f:
        json.dump(result, f, indent=1, sort_keys=True)
        f.write('\n')
    print({k: v for k, v in result.items() if k not in ('supports', 'sha256', 'dense_argmax')})
    if result['verdict'] == 'INCONCLUSIVE' or 'link_incomplete' in result:
        sys.exit(1)


if __name__ == '__main__':
    main()

"""Exhaustive comparison of greedy, minimum and two-hop DAG quotients (rb4)."""

import argparse
from collections import Counter
from fractions import Fraction
import gzip
import hashlib
import importlib.util
from itertools import combinations
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
from time import monotonic

START = monotonic()
HERE = Path(__file__).resolve().parent
CONFLUENCE = HERE.with_name("wkg-08-confluence")
TWO_HOP = HERE.with_name("wkg-08")


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


exact = load("confluence", CONFLUENCE / "run.py")
independent = exact.independent
local = load("two_hop", TWO_HOP / "run.py")
PROTOCOL = "1ebbd7fe15b3479022745a642d635c245580a760d206d71ede888adfea60ddce"
CASE_FIELDS = ["n", "mask", "min", "greedy", "local_min", "local_greedy"]


def require(condition, message):
    if not condition:
        raise exact.OracleMismatch(message)


def class_name(block):
    return (block & -block).bit_length() - 1


def named_pair(state, pair):
    i, j = pair
    return tuple(sorted((class_name(state[i]), class_name(state[j]))))


def discrete(n):
    return tuple(1 << i for i in range(n))


def exact_search(rows):
    """Return the parent explorer's memo plus its checked greedy size."""
    n = len(rows)
    edges = exact.reduction_edges(rows)
    original = exact.bfs_pairs(n, edges)
    require(original == {(u, v) for u, row in enumerate(rows) for v in exact.bits(row)},
            "closure differs from BFS")

    def check_terminal(state, pairs):
        if not pairs:
            exact.oracle_check(n, edges, original, state, pairs)

    memo = exact.search(n, rows, check_terminal)
    state = discrete(n)
    greedy = []
    while pairs := exact.safe_pairs(state, rows):
        pair = min(pairs, key=lambda p: named_pair(state, p))
        greedy.append(named_pair(state, pair))
        state = exact.merge(state, *pair)
    return memo, greedy


def partition_edges(state, edges):
    owners = {v: i for i, block in enumerate(state) for v in exact.bits(block)}
    return owners, {(owners[u], owners[v]) for u, v in edges}


def restricted_search(n, edges, rows):
    """Exhaust the raw edge quotient's two-hop moves; keep paths for replay."""
    original = {(u, v) for u, row in enumerate(rows) for v in exact.bits(row)}
    memo = {}
    start = discrete(n)

    def visit(state):
        if state in memo:
            return memo[state]
        owner, mapped = partition_edges(state, edges)
        signatures, _ = local.local_signatures(*local.neighborhood_rows(len(state), mapped))
        pairs = [p for p in combinations(range(len(state)), 2)
                 if signatures[p[0]] == signatures[p[1]]]
        # Each visited child must realize the projected strict relation, including
        # its diagonal. At a fixpoint this is also the required terminal BFS.
        if state != start or not pairs:
            reach = exact.bfs_pairs(len(state), mapped)
            require(reach == {(owner[u], owner[v]) for u, v in original}
                    and all(i != j for i, j in reach), "unsafe local state")

        if pairs:
            pairs.sort(key=lambda p: named_pair(state, p))
            best_path = None
            for index, pair in enumerate(pairs):
                best_tail, greedy_tail = visit(exact.merge(state, *pair))
                step = (named_pair(state, pair),)
                if best_path is None or 1 + len(best_tail) > len(best_path):
                    best_path = step + best_tail
                if index == 0:
                    greedy_path = step + greedy_tail
            memo[state] = best_path, greedy_path
        else:
            memo[state] = (), ()
        return memo[state]

    return visit(start)


def literal_local_pairs(blocks, edges):
    """Independent set-based signature oracle on a witness's current quotient."""
    mapped = independent.quotient_edges(blocks, edges)
    pred = {a: {x for x, y in mapped if y == a} for a in blocks}
    succ = {a: {y for x, y in mapped if x == a} for a in blocks}

    def layer(a):
        return max((layer(x) + 1 for x in pred[a]), default=0)

    def neighbors(a, adj):
        return adj[a].union(*(adj[x] for x in adj[a]))

    sig = {a: (layer(a), neighbors(a, pred), neighbors(a, succ)) for a in blocks}
    return [(a, b) for a, b in combinations(sorted(blocks, key=min), 2)
            if sig[a] == sig[b]]


def replay(n, edges, path, restricted, greedy):
    blocks = frozenset(frozenset([i]) for i in range(n))
    candidates = literal_local_pairs if restricted else independent.safe_steps
    for i, j in path:
        pairs = candidates(blocks, edges)
        by_name = {(min(a), min(b)): (a, b) for a, b in pairs}
        key = tuple(sorted((i, j)))
        require(key in by_name and (not greedy or key == min(by_name)), "invalid witness move")
        a, b = by_name[key]
        require(independent.step_safe(blocks, edges, a, b) is True, "unsafe witness move")
        blocks = (blocks - {a, b}) | {a | b}
    require(not candidates(blocks, edges), "nonmaximal witness")
    return len(blocks)


def verify_witness(n, edges, sizes):
    reach = independent.reachable(range(n), edges)
    rows = tuple(sum(1 << j for j in reach[i]) for i in range(n))
    memo, greedy = exact_search(rows)
    best, _ = exact.sequence(memo, discrete(n), "min")
    local_best, local_greedy = restricted_search(n, edges, rows)
    paths = (best, greedy, local_best, local_greedy)
    checked = tuple(replay(n, edges, p, i >= 2, i % 2 == 1) for i, p in enumerate(paths))
    require(checked == tuple(sizes), "witness sizes disagree")
    require(min(map(len, independent.terminal_partitions(n, edges))) == sizes[0],
            "independent minimum differs")
    terminals = set()

    def visit(blocks):
        pairs = literal_local_pairs(blocks, edges)
        if not pairs:
            terminals.add(len(blocks))
        for a, b in pairs:
            require(independent.step_safe(blocks, edges, a, b) is True, "unsafe restricted branch")
            visit((blocks - {a, b}) | {a | b})

    visit(frozenset(frozenset([i]) for i in range(n)))
    require(min(terminals) == sizes[2], "independent restricted minimum differs")
    return dict(n=n, edges=edges, sizes=dict(zip(CASE_FIELDS[2:], sizes)),
                sequences=dict(zip(CASE_FIELDS[2:], paths)), restricted_terminal_sizes=sorted(terminals))


class Level:
    def __init__(self, n):
        self.n = n
        self.planned = 1 << (n * (n - 1) // 2)
        self.count = self.closures = self.independent = 0
        self.double_fail = self.local_fail = 0
        self.local_hist = Counter()
        self.records = {}
        self.complete = False

    def record(self, label, score, edges, sizes):
        prev = self.records.get(label)
        if prev is None or score > prev[0] or (
                score == prev[0] and (len(edges), edges) < (len(prev[1]), prev[1])):
            self.records[label] = score, edges, sizes

    def add(self, edges, sizes):
        best, greedy, local_best, local_greedy = sizes
        self.record("max_gap", greedy - best, edges, sizes)
        if best:
            self.record("max_ratio", Fraction(greedy, best), edges, sizes)
        if greedy > 2 * best:
            self.double_fail += 1
            self.record("double_failure", 1, edges, sizes)
        if local_best != best:
            self.local_fail += 1
            self.record("local_failure", 1, edges, sizes)
        self.local_hist[local_greedy - best] += 1
        self.count += 1

    def summary(self):
        return dict(n=self.n, complete=self.complete, masks=self.count, planned=self.planned,
                    closures=self.closures, independent_masks=self.independent,
                    double_failures=self.double_fail, local_failures=self.local_fail,
                    local_greedy_minus_min_histogram=dict(sorted(self.local_hist.items())),
                    max_gap=self.records.get("max_gap", (None,))[0],
                    max_ratio=str(self.records["max_ratio"][0]) if "max_ratio" in self.records else None)


def run_level(level, cases):
    n = level.n
    off = exact.offsets(n)
    positions = tuple(combinations(range(n), 2))
    cache = {}
    for mask in range(level.planned):
        rows = exact.closure_rows(n, mask, off)
        if rows not in cache:
            memo, greedy = exact_search(rows)
            best, _, terms, _, _ = memo[discrete(n)]
            cache[rows] = best, n - len(greedy), terms if n <= 5 else None
            level.closures += 1
        best, greedy, terms = cache[rows]
        edges = tuple(positions[i] for i in exact.bits(mask))
        if n <= 5:
            independent_terms = independent.terminal_partitions(n, edges)
            converted = {tuple(sorted(sum(1 << v for v in block) for block in state))
                         for state in independent_terms}
            require(converted == terms, f"terminal partitions differ: n={n} mask={mask}")
            level.independent += 1
        local_best, local_greedy = restricted_search(n, edges, rows)
        sizes = best, greedy, n - len(local_best), n - len(local_greedy)
        require(best <= sizes[2] <= sizes[3], f"invalid local sizes: n={n} mask={mask}")
        cases.write(f"[{n},{mask},{best},{greedy},{sizes[2]},{sizes[3]}]\n")
        level.add(edges, sizes)
        if mask % 8192 == 0:
            exact.check_memory()
            if n == 7 and mask % 131072 == 0:
                print(f"n=7 mask={mask}/{level.planned}", flush=True)
    require(level.closures == exact.A006455[n], "unexpected number of labeled closures")


def verdicts(levels, error):
    through = max((lev.n for lev in levels if lev.complete), default=-1)
    invalid = through < 6 or (error and error["type"] not in ("MemoryError", "TimeoutError"))
    return {label: ("INCONCLUSIVE" if invalid else
                    "FALSIFIED" if any(getattr(lev, field) for lev in levels) else "PASS")
            for label, field in (("greedy_le_double_min", "double_fail"),
                                 ("two_hop_attains_min", "local_fail"))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=HERE / "result.json")
    args = parser.parse_args()
    art = Path(os.environ["MATHGRAPH_ARTIFACT_DIR"])
    art.mkdir(parents=True, exist_ok=True)
    sources = [HERE / name for name in ("preregistration.md", "run.py", "test_minquotient.py")]
    sources += [CONFLUENCE / "run.py", CONFLUENCE / "independent.py", TWO_HOP / "run.py"]
    hashes = {str(f.relative_to(HERE.parent)): hashlib.sha256(f.read_bytes()).hexdigest() for f in sources}
    require(hashes[f"{HERE.name}/preregistration.md"] == PROTOCOL, "protocol hash mismatch")
    memory_enforcement = exact.apply_memory_limit()
    if "address_space_limit_error" in memory_enforcement:
        memory_enforcement["method"] = "peak RSS checked every 8192 masks and after each level"
    result = dict(bead="mathgraph-rb4", checkout_sha=subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=HERE, text=True).strip(), file_sha256=hashes,
        python=sys.version.split()[0], settings=dict(max_n=7, required_n=6, independent_max_n=5,
        wall_seconds=5400, memory_bytes=4 * 1024**3, memory_enforcement=memory_enforcement),
        case_fields=CASE_FIELDS, reproduction='MATHGRAPH_ARTIFACT_DIR="$(mktemp -d)" uv run python '
        'experiments/cloud50/wkg-08-minquotient/run.py')
    levels, witnesses, error = [], {}, None
    signal.signal(signal.SIGALRM, exact.on_alarm)
    signal.setitimer(signal.ITIMER_REAL, 5400 - (monotonic() - START))
    try:
        with gzip.open(art / "cases.jsonl.gz", "wt", compresslevel=1) as cases:
            for n in range(8):
                level = Level(n)
                levels.append(level)
                run_level(level, cases)
                witnesses[n] = {k: verify_witness(n, edges, sizes)
                                for k, (_, edges, sizes) in level.records.items()}
                exact.check_memory()
                level.complete = True
                print(level.summary(), flush=True)
    except (exact.OracleMismatch, TimeoutError, MemoryError, AssertionError) as exc:
        error = dict(type=type(exc).__name__, message=str(exc))
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
    # A violation only counts with an independently replayed witness.
    verdict = verdicts(levels, error)
    for statement, key in (("greedy_le_double_min", "double_failure"),
                           ("two_hop_attains_min", "local_failure")):
        if verdict[statement] == "FALSIFIED" and not any(key in w for w in witnesses.values()):
            verdict[statement] = "INCONCLUSIVE"
    (art / "witnesses.json").write_text(json.dumps(witnesses, indent=2) + "\n")
    result.update(verdicts=verdict, levels=[lev.summary() for lev in levels], witnesses=witnesses,
                  error=error, peak_rss_bytes=exact.peak_rss_bytes(), elapsed_seconds=round(monotonic()-START, 3))
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(verdict, error, flush=True)
    return 2 if "INCONCLUSIVE" in verdict.values() else 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Confluence of safe reachability-preserving contraction on ordered DAGs (mathgraph-1at).

See preregistration.md in this directory for the frozen protocol.
"""

import argparse
from collections import Counter, deque
import gzip
from hashlib import sha256
from itertools import permutations, product
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
from time import monotonic

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import independent  # noqa: E402  (second enumerator; used for n <= 5 and witness replay)

WALL_SECONDS = 5400
MEMORY_BYTES = 4 * 1024**3
SIZES = range(8)
REQUIRED_N = 6
INDEPENDENT_MAX_N = 5
A006455 = (1, 1, 2, 7, 40, 357, 4824, 96428)  # naturally labeled posets
START = monotonic()


class OracleMismatch(RuntimeError):
    pass


def bits(mask):
    while mask:
        low = mask & -mask
        yield low.bit_length() - 1
        mask ^= low


def offsets(n):
    out, total = [], 0
    for i in range(n):
        out.append(total)
        total += n - 1 - i
    return out


def closure_rows(n, mask, off):
    """Strict descendant bitmask of every vertex of the upper-triangular mask."""
    rows = [0] * n
    for i in range(n - 2, -1, -1):
        out = ((mask >> off[i]) & ((1 << (n - 1 - i)) - 1)) << (i + 1)
        reach = out
        while out:
            low = out & -out
            reach |= rows[low.bit_length() - 1]
            out ^= low
        rows[i] = reach
    return tuple(rows)


def reduction_edges(rows):
    n = len(rows)
    return [
        (i, j)
        for i in range(n)
        for j in bits(rows[i])
        if not any(rows[k] >> j & 1 for k in bits(rows[i]) if k != j)
    ]


# --- main enumerator: safety via anc(X) x desc(Y) on the projected relation ---

def class_relations(classes, rows):
    vdesc = []
    for cls in classes:
        reach = 0
        for v in bits(cls):
            reach |= rows[v]
        vdesc.append(reach)
    desc = [sum(1 << j for j, other in enumerate(classes) if other & reach) for reach in vdesc]
    anc = [0] * len(classes)
    for i, row in enumerate(desc):
        for j in bits(row):
            anc[j] |= 1 << i
    return desc, anc


def safe_pairs(classes, rows):
    desc, anc = class_relations(classes, rows)
    found = []
    for i in range(len(classes)):
        for j in range(i + 1, len(classes)):
            if desc[i] >> j & 1 or desc[j] >> i & 1:
                continue
            if all(not desc[j] & ~desc[u] for u in bits(anc[i])) and all(
                not desc[i] & ~desc[u] for u in bits(anc[j])
            ):
                found.append((i, j))
    return found


def merge(classes, i, j):
    rest = [cls for k, cls in enumerate(classes) if k not in (i, j)]
    return tuple(sorted(rest + [classes[i] | classes[j]]))


def search(n, rows, on_state):
    """Explore all states reachable by safe steps. Returns memo: state -> (min, max, terminals, argmin, argmax)."""
    memo = {}

    def visit(state):
        if state in memo:
            return memo[state]
        pairs = safe_pairs(state, rows)
        on_state(state, pairs)
        if not pairs:
            info = (len(state), len(state), frozenset([state]), None, None)
        else:
            terminals, lo, hi = set(), None, None
            for i, j in pairs:
                nxt = merge(state, i, j)
                low, high, terms, _, _ = visit(nxt)
                terminals |= terms
                if lo is None or low < lo[0]:
                    lo = (low, nxt)
                if hi is None or high > hi[0]:
                    hi = (high, nxt)
            info = (lo[0], hi[0], frozenset(terminals), lo[1], hi[1])
        memo[state] = info
        return info

    visit(tuple(1 << v for v in range(n)))
    return memo


def sequence(memo, start, which):
    steps, state = [], start
    while True:
        nxt = memo[state][3 if which == "min" else 4]
        if nxt is None:
            return steps, state
        a, b = sorted(cls for cls in state if cls not in nxt)
        steps.append([min(bits(a)), min(bits(b))])
        state = nxt


# --- oracle: BFS reachability of the quotient vs projected original reachability ---

def bfs_pairs(k, edges):
    succ = [[] for _ in range(k)]
    for a, b in edges:
        succ[a].append(b)
    pairs = set()
    for s in range(k):
        seen, queue = set(succ[s]), deque(succ[s])
        while queue:
            for w in succ[queue.popleft()]:
                if w not in seen:
                    seen.add(w)
                    queue.append(w)
        pairs.update((s, t) for t in seen)
    return pairs


def quotient_matches(labels, k, edges, original):
    quotient = bfs_pairs(k, {(labels[u], labels[v]) for u, v in edges})
    projected = {(labels[u], labels[v]) for u, v in original}
    return quotient == projected, quotient


def oracle_check(n, edges, original, state, main_pairs):
    labels = [0] * n
    for idx, cls in enumerate(state):
        for v in bits(cls):
            labels[v] = idx
    k = len(state)
    ok, quotient = quotient_matches(labels, k, edges, original)
    if not ok:
        raise OracleMismatch(f"state {state}: quotient reachability differs from projection")
    safe, decisions = set(), 0
    for i in range(k):
        for j in range(i + 1, k):
            if (i, j) in quotient or (j, i) in quotient:
                continue
            decisions += 1
            merged = [i if lab == j else lab for lab in labels]
            if quotient_matches(merged, k, edges, original)[0]:
                safe.add((i, j))
    if safe != set(main_pairs):
        raise OracleMismatch(f"state {state}: oracle safe {sorted(safe)} vs main {sorted(main_pairs)}")
    return decisions


# --- secondary: isomorphism of terminal quotient posets ---

def canonical_poset(classes, rows):
    desc, anc = class_relations(classes, rows)
    k = len(classes)
    sig = [(bin(desc[i]).count("1"), bin(anc[i]).count("1")) for i in range(k)]
    groups = [[i for i in range(k) if sig[i] == s] for s in sorted(set(sig))]
    best = None
    for parts in product(*(permutations(g) for g in groups)):
        order = [v for part in parts for v in part]
        pos = {old: new for new, old in enumerate(order)}
        code = tuple(sorted((pos[i], pos[j]) for i in range(k) for j in bits(desc[i])))
        if best is None or code < best:
            best = code
    return k, tuple(sorted(sig)), best


# --- driver ---

def peak_rss_bytes():
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak if sys.platform == "darwin" else peak * 1024


def apply_memory_limit():
    try:
        soft, hard = resource.getrlimit(resource.RLIMIT_AS)
        limits = [x for x in (soft, hard, MEMORY_BYTES) if x != resource.RLIM_INFINITY]
        resource.setrlimit(resource.RLIMIT_AS, (min(limits), hard))
    except (OSError, ValueError) as exc:
        return {"method": "peak RSS checked at closure boundaries", "address_space_limit_error": str(exc)}
    return {"method": "RLIMIT_AS and peak RSS checks"}


def check_memory():
    if peak_rss_bytes() > MEMORY_BYTES:
        raise MemoryError("process peak RSS exceeded 4 GiB")


def on_alarm(_signal, _frame):
    raise TimeoutError(f"{WALL_SECONDS}-second wall limit expired")


def to_blocks(state):
    return [sorted(bits(cls)) for cls in state]


def run_level(n, cases, secondary, log):
    """Process one size. Returns (stats, counterexample or None, main terminals by closure for n <= 5)."""
    m = n * (n - 1) // 2
    off = offsets(n)
    mask_counts = Counter(closure_rows(n, mask, off) for mask in range(1 << m))
    stats = Counter(masks=1 << m, closures=len(mask_counts))
    if len(mask_counts) != A006455[n]:
        raise OracleMismatch(f"n={n}: {len(mask_counts)} closures, A006455 gives {A006455[n]}")
    ordered = []
    for rows, count in mask_counts.items():
        red = reduction_edges(rows)
        closure_edges = sum(bin(r).count("1") for r in rows)
        if count != 1 << (closure_edges - len(red)):
            raise OracleMismatch(f"n={n}: closure {rows} has {count} masks")
        ordered.append((len(red), red, rows, count))
    ordered.sort(key=lambda item: (item[0], item[1]))
    terminal_sizes = Counter()
    by_closure = {}
    for index, (_, red, rows, count) in enumerate(ordered):
        original = bfs_pairs(n, red)
        if original != {(i, j) for i in range(n) for j in bits(rows[i])}:
            raise OracleMismatch(f"n={n}: BFS reachability of reduction differs from closure")
        decisions = Counter()
        memo = search(n, rows, lambda s, p: decisions.update(d=oracle_check(n, red, original, s, p)))
        start = tuple(1 << v for v in range(n))
        low, high, terminals, _, _ = memo[start]
        canon = {canonical_poset(t, rows) for t in terminals} if len(terminals) > 1 else {0}
        confluent = low == high
        stats.update(
            states=len(memo), decisions=decisions["d"],
            confluent_closures=confluent, confluent_masks=count * confluent,
            unique_partition_closures=len(terminals) == 1,
            unique_partition_masks=count * (len(terminals) == 1),
            isomorphic_terminal_closures=len(canon) == 1,
            isomorphic_terminal_masks=count * (len(canon) == 1),
        )
        stats["max_states"] = max(stats["max_states"], len(memo))
        if confluent:
            terminal_sizes[low] += count
        case = {
            "n": n, "reduction_edges": red, "masks": count, "states": len(memo),
            "decisions": decisions["d"], "min": low, "max": high,
            "terminal_partitions": sorted(to_blocks(t) for t in terminals),
            "terminals_isomorphic": len(canon) == 1,
        }
        cases.write(json.dumps(case) + "\n")
        for key, flag in (("several_terminal_partitions", len(terminals) > 1),
                          ("nonisomorphic_terminals", len(canon) > 1)):
            if flag and key not in secondary:
                secondary[key] = case
        if n <= INDEPENDENT_MAX_N:
            by_closure[rows] = {tuple(t) for t in terminals}
        check_memory()
        if index % 10000 == 0:
            log({"n": n, "closure_index": index, "of": len(ordered), "elapsed": round(monotonic() - START, 1)})
        if not confluent:
            seq_min, end_min = sequence(memo, start, "min")
            seq_max, end_max = sequence(memo, start, "max")
            replayed = (independent.replay(n, red, seq_min), independent.replay(n, red, seq_max))
            if replayed != (low, high):
                raise OracleMismatch(f"independent replay gave sizes {replayed}, main {(low, high)}")
            stats["closures_processed"] = index + 1
            return stats, {
                "n": n, "edges": red, "edge_count": len(red), "masks_with_same_closure": count,
                "min_size": low, "max_size": high,
                "min_sequence": seq_min, "min_terminal_partition": to_blocks(end_min),
                "max_sequence": seq_max, "max_terminal_partition": to_blocks(end_max),
                "independent_replay_sizes": list(replayed),
            }, by_closure
    stats["closures_processed"] = len(ordered)
    stats["terminal_size_histogram_by_masks"] = dict(sorted(terminal_sizes.items()))
    return stats, None, by_closure


def independent_check(n, by_closure):
    off = offsets(n)
    m = n * (n - 1) // 2
    for mask in range(1 << m):
        expected = by_closure[closure_rows(n, mask, off)]
        got = independent.terminal_partitions(n, independent.edges_of_mask(n, mask))
        got = {tuple(sorted(sum(1 << v for v in block) for block in blocks)) for blocks in got}
        if got != expected:
            raise OracleMismatch(f"n={n} mask={mask}: independent terminals differ")
    return 1 << m


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=HERE / "result.json")
    args = parser.parse_args()
    artifact_dir = os.environ.get("MATHGRAPH_ARTIFACT_DIR")
    if not artifact_dir:
        sys.exit("MATHGRAPH_ARTIFACT_DIR must be set")
    artifact_dir = Path(artifact_dir)
    artifact_dir.mkdir(parents=True, exist_ok=True)

    def log(record):
        print(json.dumps(record), flush=True)

    result = {
        "bead": "mathgraph-1at",
        "checkout_sha": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True, cwd=HERE).strip(),
        "file_sha256": {
            name: sha256((HERE / name).read_bytes()).hexdigest()
            for name in ("preregistration.md", "run.py", "independent.py", "test_confluence.py")
        },
        "reproduction": 'MATHGRAPH_ARTIFACT_DIR="$(mktemp -d)" uv run python '
                        "experiments/cloud50/wkg-08-confluence/run.py",
        "versions": {"python": sys.version.split()[0], "third_party_packages": {}},
        "settings": {"sizes": list(SIZES), "required_n": REQUIRED_N,
                     "independent_max_n": INDEPENDENT_MAX_N, "wall_seconds_limit": WALL_SECONDS,
                     "memory_bytes_limit": MEMORY_BYTES},
        "artifact_dir": str(artifact_dir),
    }
    log({k: result[k] for k in ("checkout_sha", "file_sha256", "artifact_dir")})
    result["settings"]["memory_enforcement"] = apply_memory_limit()
    signal.signal(signal.SIGALRM, on_alarm)
    signal.setitimer(signal.ITIMER_REAL, WALL_SECONDS - (monotonic() - START))
    levels, secondary, counterexample, error = {}, {}, None, None
    try:
        with gzip.open(artifact_dir / "cases.jsonl.gz", "wt") as cases:
            for n in SIZES:
                try:
                    stats, counterexample, by_closure = run_level(n, cases, secondary, log)
                    if n <= INDEPENDENT_MAX_N and counterexample is None:
                        stats["independent_masks_checked"] = independent_check(n, by_closure)
                    levels[n] = dict(stats, status="falsified" if counterexample else "complete")
                except (TimeoutError, MemoryError) as exc:
                    error = {"n": n, "type": type(exc).__name__, "message": str(exc)}
                    levels[n] = {"status": "incomplete"}
                log({"n": n, "level": levels[n], "elapsed": round(monotonic() - START, 1)})
                if counterexample or error:
                    break
    except OracleMismatch as exc:
        error = {"type": "OracleMismatch", "message": str(exc)}
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)

    complete = [n for n in SIZES if levels.get(n, {}).get("status") == "complete"]
    through = max((n for n in SIZES if all(x in complete for x in range(n + 1))), default=-1)
    if error and error["type"] == "OracleMismatch":
        verdict = "INCONCLUSIVE"
    elif counterexample:
        verdict = "FALSIFIED"
    elif through >= REQUIRED_N:
        verdict = "PASS"
    else:
        verdict = "INCONCLUSIVE"
    witnesses = {"counterexample": counterexample, **secondary}
    (artifact_dir / "witnesses.json").write_text(json.dumps(witnesses, indent=2) + "\n")
    result.update(
        verdict=verdict, exhaustive_pass_through_n=through if verdict == "PASS" else None,
        error=error, levels=levels, counterexample=counterexample,
        secondary_witnesses=secondary,
        runtime={"elapsed_seconds": round(monotonic() - START, 3), "peak_rss_bytes": peak_rss_bytes()},
    )
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    log({"verdict": verdict, "through": through, "error": error, "output": str(args.output)})
    return {"PASS": 0, "FALSIFIED": 1}.get(verdict, 2)


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Compare single-pair DAG contraction rules to exact projected reachability."""

import argparse
from collections import Counter, deque
from hashlib import sha256
from itertools import combinations
import json
from math import comb
from pathlib import Path
import resource
import signal
import subprocess
import sys
from time import monotonic


WALL_SECONDS = 1500
MEMORY_BYTES = 4 * 1024**3
EXHAUSTIVE_SIZES = range(7)
SAMPLE_SIZES = (8, 12, 20, 32)
EDGE_THRESHOLDS = (32, 64, 128, 192)
SEEDS = range(128)
METRICS = (
    "graphs", "pairs", "comparable", "incomparable", "safe", "unsafe",
    "candidate_accepted", "baseline_accepted", "candidate_false_positives",
    "baseline_false_positives", "baseline_pairs_missed_by_candidate",
    "safe_candidate_only", "safe_rejected",
    "relabel_graphs", "relabel_pairs",
)


def vertices(mask):
    while mask:
        bit = mask & -mask
        yield bit.bit_length() - 1
        mask ^= bit


def neighborhood_rows(n, edges):
    incoming, outgoing = [0] * n, [0] * n
    for left, right in edges:
        outgoing[left] |= 1 << right
        incoming[right] |= 1 << left
    return incoming, outgoing


def longest_path_layers(incoming, outgoing):
    pending = [row.bit_count() for row in incoming]
    queue = deque(i for i, count in enumerate(pending) if count == 0)
    layers = [0] * len(incoming)
    visited = 0
    while queue:
        left = queue.popleft()
        visited += 1
        for right in vertices(outgoing[left]):
            layers[right] = max(layers[right], layers[left] + 1)
            pending[right] -= 1
            if not pending[right]:
                queue.append(right)
    if visited != len(incoming):
        raise ValueError("input graph has a cycle")
    return layers


def two_hop_rows(rows):
    expanded = rows.copy()
    for i, neighbors in enumerate(rows):
        for j in vertices(neighbors):
            expanded[i] |= rows[j]
    return expanded


def local_signatures(incoming, outgoing):
    layers = longest_path_layers(incoming, outgoing)
    baseline = list(zip(layers, incoming, outgoing))
    candidate = list(zip(layers, two_hop_rows(incoming), two_hop_rows(outgoing)))
    return candidate, baseline


def strict_reachability(outgoing):
    """Search from each source, leaving its own bit unset unless on a cycle."""
    closure = []
    for neighbors in outgoing:
        seen = 0
        frontier = neighbors
        while frontier:
            bit = frontier & -frontier
            seen |= bit
            frontier = (frontier | outgoing[bit.bit_length() - 1]) & ~seen
        closure.append(seen)
    return closure


def project_rows(rows, keep, drop):
    projected = rows.copy()
    projected[keep] |= projected[drop]
    projected[drop] = 0
    drop_bit = 1 << drop
    for i, row in enumerate(projected):
        if row & drop_bit:
            projected[i] = (row ^ drop_bit) | (1 << keep)
    return projected


def contraction_relations(outgoing, closure, pair):
    """Return projected reachability and reachability of the edge quotient."""
    # Keep a zero row and column for the removed label to simplify comparison.
    keep, drop = pair
    return (
        project_rows(closure, keep, drop),
        strict_reachability(project_rows(outgoing, keep, drop)),
    )


def classify(outgoing, closure, signatures, pair):
    candidate, baseline = signatures
    left, right = pair
    accepted = candidate[left] == candidate[right]
    twin = baseline[left] == baseline[right]
    if (closure[left] & (1 << right)) or (closure[right] & (1 << left)):
        return accepted, twin, None
    projected, quotient = contraction_relations(outgoing, closure, pair)
    return accepted, twin, projected == quotient


def classify_graph(n, edges):
    incoming, outgoing = neighborhood_rows(n, edges)
    closure = strict_reachability(outgoing)
    signatures = local_signatures(incoming, outgoing)
    return {
        pair: classify(outgoing, closure, signatures, pair)
        for pair in combinations(range(n), 2)
    }


def ordered_graphs(n):
    positions = tuple(combinations(range(n), 2))
    for mask in range(1 << len(positions)):
        yield tuple(positions[i] for i in vertices(mask))


def generated_graph(seed):
    n = SAMPLE_SIZES[seed % len(SAMPLE_SIZES)]
    threshold = EDGE_THRESHOLDS[(seed // len(SAMPLE_SIZES)) % len(EDGE_THRESHOLDS)]
    edges = tuple(
        (i, j) for i, j in combinations(range(n), 2)
        if sha256(f"edge:{seed}:{i}:{j}".encode("ascii")).digest()[0] < threshold
    )
    return n, edges


def relabel(n, edges, seed):
    order = sorted(range(n), key=lambda i: sha256(f"label:{seed}:{i}".encode("ascii")).digest())
    labels = dict(zip(order, range(n)))
    return labels, tuple(sorted((labels[i], labels[j]) for i, j in edges))


def graph_metrics(classifications):
    counts = Counter(graphs=1, pairs=len(classifications))
    for accepted, twin, safe in classifications.values():
        counts["candidate_accepted"] += accepted
        counts["baseline_accepted"] += twin
        counts["candidate_false_positives"] += accepted and safe is not True
        counts["baseline_false_positives"] += twin and safe is not True
        counts["baseline_pairs_missed_by_candidate"] += twin and not accepted
        if safe is None:
            counts["comparable"] += 1
        else:
            counts["incomparable"] += 1
            counts["safe"] += safe
            counts["unsafe"] += not safe
            counts["safe_candidate_only"] += safe and accepted and not twin
            counts["safe_rejected"] += safe and not accepted
    return counts


def update_witnesses(witnesses, n, edges, seed, classifications):
    for pair, (accepted, twin, safe) in classifications.items():
        if not accepted or (safe and twin):
            continue
        kind = "added_value" if safe else "false_positive"
        key = n, len(edges), edges, pair
        if kind not in witnesses or key < witnesses[kind][0]:
            witnesses[kind] = key, seed


def failing(n, edges, pair):
    incoming, outgoing = neighborhood_rows(n, edges)
    accepted, _, safe = classify(
        outgoing, strict_reachability(outgoing), local_signatures(incoming, outgoing), pair
    )
    return accepted and safe is not True


def single_deletions(n, edges, pair):
    for drop in range(n):
        if drop in pair:
            continue
        labels = {i: i - (i > drop) for i in range(n) if i != drop}
        reduced = tuple((labels[i], labels[j]) for i, j in edges if drop not in (i, j))
        yield n - 1, reduced, (labels[pair[0]], labels[pair[1]])
    for i in range(len(edges)):
        yield n, edges[:i] + edges[i + 1:], pair


def minimize_failure(n, edges, pair):
    for _ in range(n + len(edges) + 1):
        for trial in single_deletions(n, edges, pair):
            if failing(*trial):
                n, edges, pair = trial
                break
        else:
            return n, edges, pair
    raise RuntimeError("failure minimization exceeded its deletion bound")


def describe_witness(n, edges, pair, seed):
    incoming, outgoing = neighborhood_rows(n, edges)
    closure = strict_reachability(outgoing)
    projected, quotient = contraction_relations(outgoing, closure, pair)
    return {
        "n": n,
        "edges": edges,
        "pair": pair,
        "origin_seed": seed,
        "layers": longest_path_layers(incoming, outgoing),
        "quotient_only": [(i, j) for i, row in enumerate(quotient) for j in vertices(row & ~projected[i])],
        "projected_only": [(i, j) for i, row in enumerate(projected) for j in vertices(row & ~quotient[i])],
    }


def render_witnesses(witnesses, minimize):
    rendered = {}
    for kind, ((n, _, edges, pair), seed) in witnesses.items():
        observed = describe_witness(n, edges, pair, seed)
        rendered[kind] = observed
        if minimize and kind == "false_positive" and seed is not None:
            reduced = minimize_failure(n, edges, pair)
            rendered["minimized_false_positive"] = describe_witness(*reduced, seed)
    return rendered


def peak_rss_bytes():
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return rss if sys.platform == "darwin" else rss * 1024


def apply_memory_limit(settings):
    try:
        soft, hard = resource.getrlimit(resource.RLIMIT_AS)
        limits = [limit for limit in (soft, hard, MEMORY_BYTES) if limit != resource.RLIM_INFINITY]
        resource.setrlimit(resource.RLIMIT_AS, (min(limits), hard))
    except (OSError, ValueError) as exc:
        settings["memory_enforcement"] = {
            "method": "peak RSS checked at graph boundaries", "address_space_limit_error": str(exc),
        }
    else:
        settings["memory_enforcement"] = {"method": "RLIMIT_AS and peak RSS checks"}


def check_memory():
    if peak_rss_bytes() > MEMORY_BYTES:
        raise MemoryError("process peak RSS exceeded four GiB")


def deadline_expired(_signal, _frame):
    raise TimeoutError("1500-second wall limit expired")


def sum_counts(groups):
    total = Counter()
    for counts in groups:
        total.update(counts)
    return total


def make_result(output):
    here = Path(__file__).resolve().parent
    command = ["python3", "-B", "experiments/cloud50/wkg-08/run.py", "--output", str(output)]
    return {
        "bead": "mathgraph-wkg.8",
        "checkout_sha": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True, cwd=here
        ).strip(),
        "file_sha256": {
            name: sha256((here / name).read_bytes()).hexdigest()
            for name in ("preregistration.md", "run.py", "test_oracle.py")
        },
        "reproduction_argv": command,
        "versions": {"python": sys.version.split()[0], "third_party_packages": {}},
        "settings": {
            "generator_version": 1,
            "exhaustive_sizes": list(EXHAUSTIVE_SIZES),
            "sample_sizes": SAMPLE_SIZES,
            "edge_thresholds_out_of_256": EDGE_THRESHOLDS,
            "sample_seeds_inclusive": [SEEDS.start, SEEDS.stop - 1],
            "wall_seconds_limit": WALL_SECONDS,
            "memory_bytes_limit": MEMORY_BYTES,
        },
    }


def checked_graph(n, edges, seed=None):
    primary = classify_graph(n, edges)
    counts = graph_metrics(primary)
    if seed is not None:
        labels, relabeled_edges = relabel(n, edges, seed)
        relabeled = classify_graph(n, relabeled_edges)
        for (left, right), expected in primary.items():
            pair = tuple(sorted((labels[left], labels[right])))
            if relabeled[pair] != expected:
                raise ValueError(f"relabel mismatch at seed {seed}, original pair {(left, right)}")
        counts["relabel_graphs"] = 1
        counts["relabel_pairs"] = len(primary)
    return primary, counts


def report_counts(counts, planned):
    return {metric: counts[metric] for metric in METRICS} | {
        "planned": planned,
        "skipped": {metric: target - counts[metric] for metric, target in planned.items()},
    }


def run(output):
    started = monotonic()
    result = make_result(output)
    print(json.dumps({"checkout_sha": result["checkout_sha"], "file_sha256": result["file_sha256"]}),
          flush=True)
    per_size = {n: Counter() for n in EXHAUSTIVE_SIZES}
    larger = Counter()
    witnesses = {}
    error = None
    progress = {}
    signal.signal(signal.SIGALRM, deadline_expired)
    signal.setitimer(signal.ITIMER_REAL, max(0.001, WALL_SECONDS - (monotonic() - started)))
    try:
        apply_memory_limit(result["settings"])
        for n, counts in per_size.items():
            for index, edges in enumerate(ordered_graphs(n)):
                progress = {"arm": "exhaustive", "n": n, "graph_index": index}
                classifications, graph_counts = checked_graph(n, edges)
                check_memory()
                update_witnesses(witnesses, n, edges, None, classifications)
                counts.update(graph_counts)
            print(json.dumps({"n": n, "counts": counts}), flush=True)
        for seed in SEEDS:
            n, edges = generated_graph(seed)
            progress = {"arm": "generated", "seed": seed, "n": n}
            classifications, counts = checked_graph(n, edges, seed)
            check_memory()
            update_witnesses(witnesses, n, edges, seed, classifications)
            larger.update(counts)
            print(json.dumps({"seed": seed, "n": n, "edge_count": len(edges), "counts": counts}),
                  flush=True)
        progress = {"phase": "witness verification and minimization"}
        result["witnesses"] = render_witnesses(witnesses, minimize=True)
        check_memory()
    except (TimeoutError, MemoryError, ValueError, RuntimeError) as exc:
        error = progress | {"type": type(exc).__name__, "message": str(exc)}
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)

    exhaustive = sum_counts(per_size.values())
    planned_by_size = {
        n: {"graphs": 1 << comb(n, 2), "pairs": (1 << comb(n, 2)) * comb(n, 2)}
        for n in EXHAUSTIVE_SIZES
    }
    sample_pairs = sum(comb(SAMPLE_SIZES[s % len(SAMPLE_SIZES)], 2) for s in SEEDS)
    planned_sample = {
        "graphs": len(SEEDS), "pairs": sample_pairs,
        "relabel_graphs": len(SEEDS), "relabel_pairs": sample_pairs,
    }
    counts = sum_counts((exhaustive, larger))
    if error is None and (counts["baseline_false_positives"] or counts["baseline_pairs_missed_by_candidate"]):
        error = {"type": "baseline validity", "message": "baseline safety or containment check failed"}
    if "false_positive" in witnesses:
        verdict = "FAIL_FALSE_POSITIVE"
    elif error:
        verdict = "INCONCLUSIVE"
    elif counts["candidate_accepted"] > counts["baseline_accepted"]:
        verdict = "PASS"
    else:
        verdict = "FAIL_NO_ADDED_VALUE"

    if "witnesses" not in result:
        result["witnesses"] = render_witnesses(witnesses, minimize=False)
    result.update(
        verdict=verdict,
        error=error,
        exhaustive_by_n={n: report_counts(counts, planned_by_size[n]) for n, counts in per_size.items()},
        exhaustive=report_counts(exhaustive, sum_counts(planned_by_size.values())),
        generated=report_counts(larger, planned_sample),
        combined=report_counts(counts, sum_counts((*planned_by_size.values(), planned_sample))),
        runtime={"elapsed_seconds": round(monotonic() - started, 6), "peak_rss_bytes": peak_rss_bytes()},
    )
    output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"verdict": verdict, "error": error, "output": str(output)}), flush=True)
    return {"PASS": 0, "INCONCLUSIVE": 2}.get(verdict, 1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    sys.exit(run(parser.parse_args().output))

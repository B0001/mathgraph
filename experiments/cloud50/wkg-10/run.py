#!/usr/bin/env python3
"""Bounded, standard-library experiment for interval topological repair."""

from contextlib import nullcontext
from heapq import heapify, heappop, heappush
from itertools import chain, permutations, product
import json
import os
from pathlib import Path
import platform
import random
import signal
from statistics import median
import subprocess
import sys
import traceback


N = 256
REQUESTS = 512
FAMILIES = {"sparse": 24, "reverse": 8, "forced_cycle": 8}
METHODS = ("bidirectional", "forward", "fresh")
EXACT_REQUESTS = 25_025
HERE = Path(__file__).resolve().parent
COMMAND = "(ulimit -v 4194304 && timeout 1500s python -B experiments/cloud50/wkg-10/run.py)"


def sort_prefix(values, length, rank):
    """In-place heapsort by old rank with constant auxiliary storage."""
    def sift(root, stop):
        while 2 * root + 1 < stop:
            child = 2 * root + 1
            if child + 1 < stop and rank[values[child]] < rank[values[child + 1]]:
                child += 1
            if rank[values[root]] >= rank[values[child]]:
                break
            values[root], values[child] = values[child], values[root]
            root = child

    for root in range(length // 2 - 1, -1, -1):
        sift(root, length)
    for stop in range(length - 1, 0, -1):
        values[0], values[stop] = values[stop], values[0]
        sift(0, stop)


class Incremental:
    """The two repairs share the representation and preallocated workspace."""

    def __init__(self, order, edges, method):
        self.method = method
        self.n = len(order)
        self.order = list(order)
        self.rank = [0] * self.n
        # Adjacency iteration follows insertion order under an ID bijection.
        self.out = [dict() for _ in order]
        self.inc = [dict() for _ in order]
        self.forward = [0] * self.n
        self.backward = [0] * self.n
        self.forward_seen = [False] * self.n
        self.backward_seen = [False] * self.n
        self.replacement = [0] * self.n
        self.slots = [0] * self.n
        for position, vertex in enumerate(order):
            self.rank[vertex] = position
        for u, v in edges:
            self.add(u, v)

    def workspace_slots(self):
        return sum(map(len, (self.forward, self.backward, self.forward_seen,
                            self.backward_seen, self.replacement, self.slots)))

    def add(self, u, v):
        self.out[u][v] = None
        self.inc[v][u] = None

    def insert(self, u, v):
        touched = {u, v}
        if u == v:
            return False, len(touched), 0
        if v in self.out[u]:
            return True, len(touched), 0
        lo, hi = self.rank[v], self.rank[u]
        if hi < lo:
            self.add(u, v)
            return True, len(touched), 0

        bidirectional = self.method == "bidirectional"
        self.forward[0] = v
        self.forward_seen[v] = True
        f_head, f_tail = 0, 1
        b_head, b_tail = 0, 0
        if bidirectional:
            self.backward[0] = u
            self.backward_seen[u] = True
            b_tail = 1

        cycle = False
        while f_head < f_tail or b_head < b_tail:
            if f_head < f_tail:
                vertex = self.forward[f_head]
                f_head += 1
                for neighbor in self.out[vertex]:
                    touched.add(neighbor)
                    if not lo <= self.rank[neighbor] <= hi:
                        continue
                    if neighbor == u or self.backward_seen[neighbor]:
                        cycle = True
                        break
                    if not self.forward_seen[neighbor]:
                        self.forward_seen[neighbor] = True
                        self.forward[f_tail] = neighbor
                        f_tail += 1
            if not cycle and b_head < b_tail:
                vertex = self.backward[b_head]
                b_head += 1
                for neighbor in self.inc[vertex]:
                    touched.add(neighbor)
                    if not lo <= self.rank[neighbor] <= hi:
                        continue
                    if self.forward_seen[neighbor]:
                        cycle = True
                        break
                    if not self.backward_seen[neighbor]:
                        self.backward_seen[neighbor] = True
                        self.backward[b_tail] = neighbor
                        b_tail += 1
            if cycle:
                break

        relabeled = 0
        if not cycle:
            if bidirectional:
                sort_prefix(self.backward, b_tail, self.rank)
                sort_prefix(self.forward, f_tail, self.rank)
                count = b_tail + f_tail
                for index in range(count):
                    if index < b_tail:
                        vertex = self.backward[index]
                    else:
                        vertex = self.forward[index - b_tail]
                    self.replacement[index] = vertex
                    self.slots[index] = vertex
                sort_prefix(self.slots, count, self.rank)
                # Capture all source ranks before modifying any of them.
                for index in range(count):
                    self.slots[index] = self.rank[self.slots[index]]
            else:
                count = hi - lo + 1
                other, reachable = 0, count - f_tail
                for index in range(lo, hi + 1):
                    vertex = self.order[index]
                    touched.add(vertex)
                    self.slots[index - lo] = index
                    if self.forward_seen[vertex]:
                        self.replacement[reachable] = vertex
                        reachable += 1
                    else:
                        self.replacement[other] = vertex
                        other += 1

            for index in range(count):
                position = self.slots[index]
                vertex = self.replacement[index]
                relabeled += self.order[position] != vertex
                self.order[position] = vertex
                self.rank[vertex] = position
            self.add(u, v)

        for index in range(f_tail):
            self.forward_seen[self.forward[index]] = False
        for index in range(b_tail):
            self.backward_seen[self.backward[index]] = False
        return not cycle, len(touched), relabeled


def kahn(out):
    indegree = [0] * len(out)
    for neighbors in out:
        for v in neighbors:
            indegree[v] += 1
    ready = [v for v, degree in enumerate(indegree) if not degree]
    heapify(ready)
    order = []
    while ready:
        v = heappop(ready)
        order.append(v)
        for w in out[v]:
            indegree[w] -= 1
            if not indegree[w]:
                heappush(ready, w)
    return order if len(order) == len(out) else None


class Mismatch(Exception):
    """Correctness failure with a stable key for witness reduction."""

    def __init__(self, kind, **details):
        super().__init__(kind)
        self.kind = kind
        self.details = details


class Replay:
    def __init__(self, order, edges):
        self.engines = [Incremental(order, edges, method) for method in METHODS[:2]]
        self.out = [set() for _ in order]
        for u, v in edges:
            self.out[u].add(v)
        self.order = list(order)
        self.n = len(order)

    def step(self, u, v, exact=None):
        had_edge = v in self.out[u]
        self.out[u].add(v)
        fresh = kahn(self.out)
        accepted = fresh is not None
        if exact is not None and accepted != exact:
            raise Mismatch("fresh_cycle", expected=exact, observed=accepted)
        if not accepted and not had_edge:
            self.out[u].remove(v)
        if accepted:
            rank = {vertex: index for index, vertex in enumerate(fresh)}
            if len(rank) != self.n or any(rank[a] >= rank[b]
                                         for a in range(self.n) for b in self.out[a]):
                raise Mismatch("fresh_order", order=fresh)
        metrics = {}
        for engine in self.engines:
            previous = engine.order.copy()
            decision, touched, relabeled = engine.insert(u, v)
            if decision != accepted:
                raise Mismatch(engine.method + "_cycle", expected=accepted, observed=decision)
            if (len(set(engine.order)) != self.n
                    or any(engine.rank[w] != index for index, w in enumerate(engine.order))
                    or any(engine.rank[a] >= engine.rank[b]
                           for a in range(self.n) for b in self.out[a])):
                raise Mismatch(engine.method + "_order", order=engine.order)
            if (any(left.keys() != right for left, right in zip(engine.out, self.out))
                    or any(a not in engine.inc[b] for a in range(self.n) for b in self.out[a])
                    or sum(map(len, engine.inc)) != sum(map(len, self.out))):
                raise Mismatch(engine.method + "_edges")
            if not decision and previous != engine.order:
                raise Mismatch(engine.method + "_rejected_order")
            if relabeled != sum(a != b for a, b in zip(previous, engine.order)):
                raise Mismatch(engine.method + "_relabel_count")
            metrics[engine.method] = {"touched": touched, "relabeled": relabeled}

        if accepted:
            changes = sum(a != b for a, b in zip(self.order, fresh))
            self.order = fresh
        else:
            changes = 0
        metrics["fresh"] = {"touched": self.n, "relabeled": changes}
        return accepted, metrics


def sparse(seed):
    rng = random.Random(seed)
    latent = []
    for start in range(0, N, 16):
        block = list(range(start, start + 16))
        rng.shuffle(block)
        latent.extend(block)
    rank = {v: i for i, v in enumerate(latent)}
    pairs = [(u, v) for u in range(N) for v in range(u + 1, min(u + 17, N))]
    return [(u, v) if rank[u] < rank[v] else (v, u)
            for u, v in rng.sample(pairs, REQUESTS)]


def stream(family, seed):
    if family == "sparse":
        return sparse(seed)
    if family == "forced_cycle":
        pairs = sparse(seed)[:255]
        return [(0, 0), *chain.from_iterable((edge, edge[::-1]) for edge in pairs), pairs[-1]]
    chain_edges = [(u, u - 1) for u in range(N - 1, 0, -1)]
    extra = [(u, v) for u in range(N) for v in range(u - 1)]
    return chain_edges + random.Random(seed).sample(extra, REQUESTS - len(chain_edges))


def execute(order, initial, requests, paired=False, exact=None, on_step=None):
    """Return the first failure with its request prefix, or None."""
    original = Replay(order, initial)
    if paired:
        rename = {v: len(order) - 1 - v for v in order}
        mapped = Replay([rename[v] for v in order],
                        [(rename[u], rename[v]) for u, v in initial])
    for index, (u, v) in enumerate(requests):
        try:
            expected = None if exact is None else exact(u, v)
            accepted, metrics = original.step(u, v, expected)
            if paired:
                decision, other = mapped.step(rename[u], rename[v], expected)
                if decision != accepted:
                    raise Mismatch("mapped_cycle")
                for left, right in zip(original.engines, mapped.engines):
                    if [rename[w] for w in left.order] != right.order:
                        raise Mismatch(left.method + "_mapped_order")
                    if metrics[left.method] != other[left.method]:
                        raise Mismatch(left.method + "_mapped_metrics")
            if on_step is not None:
                on_step(index, u, v, accepted, metrics)
        except Mismatch as error:
            return {"kind": error.kind, "details": error.details, "order": list(order),
                    "initial": list(initial), "requests": list(requests[:index + 1]),
                    "paired": paired, "permutation_oracle": exact is not None}
    return None


def permutation_oracle(n, initial):
    orders = [dict(zip(order, range(n))) for order in permutations(range(n))]
    compatible = [rank for rank in orders if all(rank[a] < rank[b] for a, b in initial)]
    return compatible, lambda u, v: any(rank[u] < rank[v] for rank in compatible)


def exact_cases():
    for n in range(1, 5):
        possible = [(u, v) for u, v in product(range(n), repeat=2) if u != v]
        for mask in range(1 << len(possible)):
            initial = [edge for i, edge in enumerate(possible) if mask & (1 << i)]
            orders, oracle = permutation_oracle(n, initial)
            for rank in orders:
                order = sorted(rank, key=rank.get)
                for u, v in product(range(n), repeat=2):
                    yield order, initial, [(u, v)], oracle


def minimize(witness):
    attempts = 0
    for field in ("requests", "initial"):
        index = 0
        while index < len(witness[field]) and attempts < 64:
            trial = dict(witness)
            trial[field] = witness[field][:index] + witness[field][index + 1:]
            if not trial["requests"]:
                break
            oracle = None
            if trial["permutation_oracle"]:
                _, oracle = permutation_oracle(len(trial["order"]), trial["initial"])
            attempts += 1
            failure = execute(trial["order"], trial["initial"], trial["requests"],
                              trial["paired"], oracle)
            if failure is not None and failure["kind"] == witness["kind"]:
                witness = failure
            else:
                index += 1
    return dict(witness, reduction_attempts=attempts)


def run(result, log):
    counts = result["counts"]
    for order, initial, requests, oracle in exact_cases():
        failure = execute(order, initial, requests, exact=oracle)
        if failure:
            return failure
        counts["exact_verified"] += 1

    for family, seeds in FAMILIES.items():
        for seed in range(seeds):
            requests = stream(family, seed)
            assert len(requests) == REQUESTS
            summary = {"family": family, "seed": seed, "accepted": 0, "rejected": 0,
                       "metrics": {method: {"touched": 0, "relabeled": 0}
                                   for method in METHODS}}

            def observe(index, u, v, accepted, metrics):
                outcome = "accepted" if accepted else "rejected"
                summary[outcome] += 1
                for method, values in metrics.items():
                    for key, value in values.items():
                        summary["metrics"][method][key] += value
                counts["stream_requests_verified"] += 1
                counts["mapped_requests_verified"] += 1
                if log is not None:
                    print(json.dumps(dict(family=family, seed=seed, index=index,
                                          edge=[u, v], accepted=accepted, metrics=metrics)), file=log)

            failure = execute(range(N), [], requests, paired=True, on_step=observe)
            if failure:
                return failure
            result["streams"].append(summary)
            counts["streams_completed"] += 1
    if (counts["exact_verified"] != counts["exact_planned"]
            or counts["streams_completed"] != counts["streams_planned"]
            or counts["stream_requests_verified"] != counts["requests_planned_per_labeling"]
            or counts["mapped_requests_verified"] != counts["requests_planned_per_labeling"]):
        raise RuntimeError("verification denominator mismatch")
    return None


def deadline(_signal, _frame):
    raise TimeoutError("internal wall-clock limit reached")


def main():
    signal.signal(signal.SIGALRM, deadline)
    signal.alarm(1470)
    result = {
        "source_revision": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        "reproduction": COMMAND,
        "versions": {"python": platform.python_version(), "implementation": platform.python_implementation(),
                     "third_party_packages": []},
        "settings": {"generator": "v1", "vertices": N, "requests_per_stream": REQUESTS,
                     "seed_range_by_family": {key: [0, size - 1] for key, size in FAMILIES.items()},
                     "initial_id_distance_max": 16, "latent_block_size": 16,
                     "exact_vertex_range": [1, 4], "mapped_label": "n - 1 - v",
                     "minimum_touched_reduction": 0.25, "wall_seconds": 1500,
                     "internal_alarm_seconds": 1470, "memory_limit_kib": 4194304,
                     "workspace_slots": {method: Incremental(range(N), [], method).workspace_slots()
                                         for method in METHODS[:2]}},
        "counts": {"exact_verified": 0, "exact_planned": EXACT_REQUESTS,
                   "streams_completed": 0, "streams_planned": sum(FAMILIES.values()),
                   "stream_requests_verified": 0, "mapped_requests_verified": 0,
                   "requests_planned_per_labeling": sum(FAMILIES.values()) * REQUESTS},
        "verdict": "INCONCLUSIVE", "streams": [], "witness": None, "error": None,
    }
    try:
        artifact = os.environ.get("MATHGRAPH_ARTIFACT_DIR")
        log_context = (Path(artifact) / "wkg-10-requests.jsonl").open("w") if artifact else nullcontext()
        with log_context as log:
            failure = run(result, log)
            if failure:
                result.update(verdict="REJECTED", reason="correctness failure", witness=failure)
                result["witness"] = minimize(failure)
            else:
                sparse_rows = [row for row in result["streams"] if row["family"] == "sparse"]
                primary = {method: median(row["metrics"][method]["touched"] for row in sparse_rows)
                           for method in METHODS}
                reduction = 1 - primary["bidirectional"] / primary["forward"]
                equal_workspace = len(set(result["settings"]["workspace_slots"].values())) == 1
                passed = 4 * primary["bidirectional"] <= 3 * primary["forward"] and equal_workspace
                result.update(verdict="PASS" if passed else "REJECTED",
                              reason="threshold met" if passed else "efficiency gate failed",
                              primary={"sparse_median_stream_touched": primary,
                                       "fractional_reduction": reduction, "equal_workspace": equal_workspace})
                result["family_totals"] = {
                    family: {
                        method: {key: sum(row["metrics"][method][key] for row in result["streams"]
                                          if row["family"] == family)
                                 for key in ("touched", "relabeled")}
                        for method in METHODS
                    } for family in FAMILIES
                }
    except Exception:
        result["error"] = traceback.format_exc()
    finally:
        signal.alarm(0)
        counts = result["counts"]
        counts["exact_unverified"] = counts["exact_planned"] - counts["exact_verified"]
        for label in ("stream", "mapped"):
            counts[label + "_requests_unverified"] = (counts["requests_planned_per_labeling"]
                                                      - counts[label + "_requests_verified"])
        (HERE / "verdict.json").write_text(json.dumps(result, indent=2) + "\n")
    if result["error"]:
        print(result["error"], file=sys.stderr)
    print(json.dumps({key: value for key, value in result.items() if key != "streams"}, indent=2))
    return int(result["verdict"] == "INCONCLUSIVE" or result["error"] is not None)


if __name__ == "__main__":
    sys.exit(main())

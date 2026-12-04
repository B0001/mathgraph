"""Replay the severe-miss certificates with shortest distances after deletion."""

from collections import deque
import json
from pathlib import Path


def pair_counts(n, edges):
    neighbors = [[] for _ in range(n)]
    for u, v in edges:
        neighbors[u].append(v)
    reachable = local = 0
    for source in range(n):
        distance = {source: 0}
        queue = deque([source])
        while queue:
            u = queue.popleft()
            for v in neighbors[u]:
                if v not in distance:
                    distance[v] = distance[u] + 1
                    queue.append(v)
                    reachable += 1
                    local += distance[v] <= 3
    return reachable, local


def evaluate(n, edges, target):
    full, short = pair_counts(n, edges)
    losses, splits = [], []
    for i in range(len(edges)):
        remaining, nearby = pair_counts(n, edges[:i] + edges[i + 1:])
        losses.append(full - remaining)
        splits.append(short - nearby)
    index = edges.index(target)
    loss, split = losses[index], splits[index]
    k = (len(edges) + 9) // 10
    # Include or exclude the target for every ordering of the boundary ties.
    severe = (loss >= 2 and sum(x >= loss for x in losses) <= k
              and sum(x > split for x in splits) >= k)
    return severe, loss, split, k


def main():
    result = json.loads(Path(__file__).with_name("result.json").read_text())
    for family in ("small_world", "random_recursive"):
        entries = result["families"][family]["severe_witnesses"]
        if len(entries) != 3:
            raise ValueError(f"{family}: expected three saved witnesses")
        for rank, entry in enumerate(entries):
            for kind in (("original", "minimized") if rank == 0 else ("original",)):
                record = entry[kind]
                n, edges, target = record["n"], record["edges"], record["target"]
                if evaluate(n, edges, target) != (
                        True, record["loss"], record["interval_score"], record["k"]):
                    raise ValueError(f"{family} seed {entry['seed']}: invalid {kind} witness")
                if kind == "minimized":
                    for i, edge in enumerate(edges):
                        if edge != target and evaluate(n, edges[:i] + edges[i + 1:], target)[0]:
                            raise ValueError(f"{family}: witness still severe after deleting {edge}")
                print(f"{family} seed {entry['seed']} {kind}: verified")


if __name__ == "__main__":
    main()

"""Second, separately written enumerator for mathgraph-1at.

Applies the per-step definition literally with sets: a step merges two
incomparable nodes X, Y of the current quotient H and is safe when the
reachability of H/{X,Y} equals the projection of H's reachability. Does not
import run.py.
"""

from functools import lru_cache


def edges_of_mask(n, mask):
    pairs = [(i, j) for i in range(n) for j in range(i + 1, n)]
    return [pair for bit, pair in enumerate(pairs) if mask >> bit & 1]


def reachable(nodes, edges):
    """Map each node to the set of nodes it reaches by a path of length >= 1."""
    succ = {u: set() for u in nodes}
    for u, v in edges:
        succ[u].add(v)
    out = {}
    for start in nodes:
        seen, stack = set(), list(succ[start])
        while stack:
            u = stack.pop()
            if u not in seen:
                seen.add(u)
                stack.extend(succ[u])
        out[start] = seen
    return out


def quotient_edges(blocks, edges):
    owner = {v: block for block in blocks for v in block}
    return {(owner[u], owner[v]) for u, v in edges}


def step_safe(blocks, edges, x, y):
    """Return None if x, y are comparable in the current quotient, else safety."""
    h_edges = quotient_edges(blocks, edges)
    h_reach = reachable(blocks, h_edges)
    if y in h_reach[x] or x in h_reach[y]:
        return None
    merged = x | y
    new = lambda node: merged if node in (x, y) else node
    new_blocks = (blocks - {x, y}) | {merged}
    after = reachable(new_blocks, {(new(u), new(v)) for u, v in h_edges})
    after_pairs = {(u, v) for u in after for v in after[u]}
    projected = {(new(u), new(v)) for u in h_reach for v in h_reach[u]}
    return after_pairs == projected


def safe_steps(blocks, edges):
    ordered = sorted(blocks, key=sorted)
    return [
        (x, y)
        for i, x in enumerate(ordered)
        for y in ordered[i + 1:]
        if step_safe(blocks, edges, x, y)
    ]


def terminal_partitions(n, edges):
    """Set of terminal partitions (frozensets of frozensets) of all maximal sequences."""
    edges = tuple(edges)

    @lru_cache(maxsize=None)
    def explore(blocks):
        steps = safe_steps(blocks, edges)
        if not steps:
            return frozenset([blocks])
        found = set()
        for x, y in steps:
            found |= explore((blocks - {x, y}) | {x | y})
        return frozenset(found)

    return explore(frozenset(frozenset([v]) for v in range(n)))


def replay(n, edges, sequence):
    """Check that each merge (a, b), naming original vertices, is a safe step and
    that the end state has no safe step. Returns the terminal block count."""
    blocks = frozenset(frozenset([v]) for v in range(n))
    for a, b in sequence:
        x = next(block for block in blocks if a in block)
        y = next(block for block in blocks if b in block)
        if x == y or step_safe(blocks, edges, x, y) is not True:
            raise AssertionError(f"unsafe or invalid step {(a, b)}")
        blocks = (blocks - {x, y}) | {x | y}
    if safe_steps(blocks, edges):
        raise AssertionError("sequence is not maximal")
    return len(blocks)

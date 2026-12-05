"""Exact H1 of a simple DAG over GF(2)."""

from dataclasses import dataclass

Edge = tuple[int, int]
Edges = frozenset[Edge]


@dataclass(frozen=True)
class Ranks:
    boundary_rank: int
    beta1: int


@dataclass(frozen=True)
class State:
    n: int
    edges: Edges
    parents: list[list[int]]
    children: list[list[int]]
    representatives: dict[Edge, int]
    basis: dict[int, int]
    incidence_rank: int

    @property
    def ranks(self) -> Ranks:
        return ranks(self.basis, len(self.edges), self.incidence_rank)


def adjacency(n: int, edges: Edges) -> tuple[list[list[int]], list[list[int]]]:
    parents = [[] for _ in range(n)]
    children = [[] for _ in range(n)]
    for u, v in sorted(edges):
        parents[v].append(u)
        children[u].append(v)
    return parents, children


def is_dag(parents: list[list[int]], children: list[list[int]]) -> bool:
    indegrees = [len(row) for row in parents]
    ready = [u for u, degree in enumerate(indegrees) if degree == 0]
    visited = 0
    while ready:
        visited += 1
        for v in children[ready.pop()]:
            indegrees[v] -= 1
            if indegrees[v] == 0:
                ready.append(v)
    return visited == len(parents)


def shortcuts(children: list[list[int]]) -> tuple[Edge, ...]:
    missing = []
    for u, neighbors in enumerate(children):
        seen = set(neighbors)
        stack = list(neighbors)
        while stack:
            for v in children[stack.pop()]:
                if v not in seen:
                    seen.add(v)
                    stack.append(v)
        missing.extend((u, v) for v in sorted(seen.difference(neighbors)))
    return tuple(missing)


def ranks(basis: dict[int, int], edge_count: int, incidence_rank: int) -> Ranks:
    return Ranks(len(basis), edge_count - incidence_rank - len(basis))


def insert(basis: dict[int, int], row: int) -> None:
    while row:
        pivot = row.bit_length() - 1
        if pivot not in basis:
            basis[pivot] = row
            return
        row ^= basis[pivot]


def edge_bit(n: int, a: int, b: int) -> int:
    return 1 << (a * n + b)


def wedge(n: int, a: int, b: int, c: int) -> int:
    return edge_bit(n, a, b) | edge_bit(n, b, c)


def rebuild(n: int, edges: Edges) -> State:
    """Build triangle and diamond bases for all endpoint pairs."""
    parents, children = adjacency(n, edges)
    representatives: dict[Edge, int] = {}
    basis: dict[int, int] = {}
    incidence: dict[int, int] = {}
    for a, row in enumerate(children):
        for b in row:
            insert(incidence, (1 << a) | (1 << b))
            for c in children[b]:
                path = wedge(n, a, b, c)
                endpoints = (a, c)
                if endpoints in edges:
                    insert(basis, path | edge_bit(n, a, c))
                else:
                    representative = representatives.setdefault(endpoints, path)
                    insert(basis, path ^ representative)
    return State(n, edges, parents, children, representatives, basis, len(incidence))


def add_wedge(state: State, basis: dict[int, int], a: int, b: int, c: int) -> None:
    path = wedge(state.n, a, b, c)
    if (a, c) in state.edges:
        insert(basis, path | edge_bit(state.n, a, c))
    elif (a, c) in state.representatives:
        insert(basis, path ^ state.representatives[a, c])


def update(state: State, edge: Edge) -> Ranks:
    """Return the ranks after one eligible shortcut, preserving the old state."""
    u, v = edge
    basis = state.basis.copy()
    if edge in state.representatives:
        insert(basis, state.representatives[edge] | edge_bit(state.n, u, v))
    for x in state.parents[u]:
        add_wedge(state, basis, x, u, v)
    for y in state.children[v]:
        add_wedge(state, basis, u, v, y)
    return ranks(basis, len(state.edges) + 1, state.incidence_rank)


def matrix_rank(rows) -> int:
    """Independent row-space reduction with the leftmost nonzero column first."""
    pivots = {}
    for row in rows:
        while row:
            pivot = row & -row
            previous = pivots.get(pivot)
            if previous is None:
                pivots[pivot] = row
                break
            row ^= previous
    return len(pivots)


def oracle(n: int, edges: Edges) -> Ranks:
    """Compute rank(D) - rank(F) from the full and forbidden boundary rows."""
    vertices = [0] * n
    ordered = sorted(edges)
    successors = [[] for _ in range(n)]
    for column, (a, b) in enumerate(ordered):
        vertices[a] |= 1 << column
        vertices[b] |= 1 << column
        successors[a].append(b)

    pair_rows: dict[Edge, int] = {}
    column_bit = 1
    for a, b in ordered:
        for c in successors[b]:
            for pair in ((a, b), (b, c), (a, c)):
                pair_rows[pair] = pair_rows.get(pair, 0) | column_bit
            column_bit <<= 1

    forbidden = (row for pair, row in pair_rows.items() if pair not in edges)
    boundary_rank = matrix_rank(pair_rows.values()) - matrix_rank(forbidden)
    return Ranks(boundary_rank, len(edges) - matrix_rank(vertices) - boundary_rank)

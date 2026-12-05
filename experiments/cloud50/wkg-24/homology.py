"""Exact first path homology of simple DAGs over GF(2)."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Ranks:
    boundary: int
    betti: int


def insert(basis, column):
    """Reduce a packed GF(2) column using highest-bit pivots."""
    while column:
        pivot = column.bit_length() - 1
        if pivot not in basis:
            basis[pivot] = column
            return
        column ^= basis[pivot]


def oracle(n, edges):
    """Rank the unrestricted and forbidden-row boundaries independently."""
    def rank(columns):
        pivots = {}
        for value in columns:
            while value:
                low = value & -value
                if low not in pivots:
                    pivots[low] = value
                    break
                value ^= pivots[low]
        return len(pivots)

    coords = {(a, b): 1 << (n * a + b) for a, b in edges}
    outgoing = [[] for _ in range(n)]
    for a, b in edges:
        outgoing[a].append(b)
    full, forbidden = [], []
    for (a, b), left in coords.items():
        for c in outgoing[b]:
            chord = 1 << (n * a + c)
            full.append(left ^ coords[b, c] ^ chord)
            forbidden.append(0 if (a, c) in edges else chord)
    boundary = rank(full) - rank(forbidden)
    incidence = rank((1 << a) ^ (1 << b) for a, b in edges)
    return Ranks(boundary, len(edges) - incidence - boundary)


class State:
    """Reusable base for independent insertions of reachable missing edges."""

    def __init__(self, n, edges):
        self.n = n
        self.outgoing = [set() for _ in range(n)]
        self.incoming = [set() for _ in range(n)]
        incidence = {}
        for a, b in edges:
            self.outgoing[a].add(b)
            self.incoming[b].add(a)
            insert(incidence, (1 << a) ^ (1 << b))

        self.basis = {}
        self.representative = {}
        for a, b in sorted(edges):
            for c in self.outgoing[b]:
                sides = self.bit(a, b) ^ self.bit(b, c)
                if c in self.outgoing[a]:
                    insert(self.basis, sides ^ self.bit(a, c))
                elif (a, c) in self.representative:
                    insert(self.basis, sides ^ self.representative[a, c])
                else:
                    self.representative[a, c] = sides
        self.cycles = len(edges) - len(incidence)
        self.ranks = Ranks(len(self.basis), self.cycles - len(self.basis))

    def bit(self, a, b):
        return 1 << (self.n * a + b)

    def after(self, u, v):
        """Assumes u→v is missing and v was already reachable from u."""
        basis = self.basis.copy()
        shortcut = self.bit(u, v)
        if (u, v) in self.representative:
            insert(basis, shortcut ^ self.representative[u, v])

        def wedge(a, c, sides):
            if c in self.outgoing[a]:
                insert(basis, sides ^ self.bit(a, c))
            elif (a, c) in self.representative:
                insert(basis, sides ^ self.representative[a, c])

        for x in self.incoming[u]:
            wedge(x, v, self.bit(x, u) ^ shortcut)
        for y in self.outgoing[v]:
            wedge(u, y, shortcut ^ self.bit(v, y))
        return Ranks(len(basis), self.cycles + 1 - len(basis))

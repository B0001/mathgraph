#!/usr/bin/env python3
"""Subgraph compression estimates proof structure beyond degree (mathgraph-wkg.49)."""

from __future__ import annotations

import argparse
import collections
import dataclasses
import gzip
import hashlib
import heapq
import itertools
import json
import math
import os
import platform
import random
import resource
import signal
import statistics
import subprocess
import sys
import time
import tracemalloc
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Set, Tuple, Union

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

BEAD_ID = "mathgraph-wkg.49"
INPUT_REL = "cloud50-wkg/blueprints.json"
EXPECTED_INPUT_SHA256 = "56c0388838ff83d3624ca31669d99452eebb195172133c1e7dbb35184d49cdb4"
PREREG_PATH = HERE / "preregistration.md"
EXPECTED_PREREG_SHA256 = "41a2b1ab0f219103931d15e2eb6267631d051eb86b89485eee7f21894a7e0df6"

PROJECTS: Tuple[Tuple[str, int, int], ...] = (
    ("pfr", 217, 497),
    ("carleson", 178, 220),
    ("FLT", 256, 320),
    ("con-nf", 145, 293),
    ("LeanAPAP", 49, 74),
    ("equational_theories", 150, 195),
)

REWIRE_SEEDS: Tuple[int, ...] = tuple(range(32))
SWAP_FACTOR = 10
TRY_FACTOR = 100

W_STOP_DEFAULT = 32
W_INIT_MOTIF = 16
MAX_MOTIF_WEIGHT = 256
EM_STEPS = 2
MAX_FORWARD_STEPS = 10
MAX_PRUNE_STEPS = 10
MAX_MOTIF_STEPS_PER_VERTEX = 16
MIN_REDUCED_VERTICES = 4

REQUIRED_FEWER_PROJECTS = 4
MEDIAN_GAIN_THRESHOLD = 0.05

WALL_LIMIT_SECONDS = 1500
MEMORY_LIMIT_BYTES = 4 * 1024**3

# 32-bit exact integer arithmetic coder constants
STATE_BITS = 32
WHOLE = 1 << STATE_BITS
HALF = WHOLE >> 1
QUARTER = HALF >> 1
THREE_QUARTERS = QUARTER * 3
STATE_MASK = WHOLE - 1
MAX_TOTAL_WEIGHT = 1 << 28

EdgeIdx = Tuple[int, int]
EdgeStr = Tuple[str, str]
WeightLookup = Union[Sequence[int], Mapping[int, int]]


class WallTimeoutError(RuntimeError):
    """Raised when the wall-clock search deadline expires."""


def _handle_alarm(_signum: int, _frame: Any) -> None:
    raise WallTimeoutError(f"search exceeded {WALL_LIMIT_SECONDS}s wall-clock limit")


@dataclasses.dataclass(frozen=True)
class MotifSpec:
    """Canonical specification of a candidate DAG subgraph motif operator."""

    idx: int
    name: str
    s_nodes: int
    is_closure: bool
    k_emit: int
    template_edges: Tuple[EdgeIdx, ...]
    adj_mask: int
    n_upper_pairs: int


def _upper_adj_mask(s_nodes: int, template_edges: Sequence[EdgeIdx]) -> Tuple[int, int]:
    edge_set = set(template_edges)
    mask = 0
    bit_idx = 0
    for u in range(s_nodes):
        for v in range(u + 1, s_nodes):
            if (u, v) in edge_set:
                mask |= 1 << bit_idx
            bit_idx += 1
    return mask, bit_idx


def _make_spec(
    idx: int,
    name: str,
    s_nodes: int,
    is_closure: bool,
    k_emit: int,
    edges: Sequence[EdgeIdx],
) -> MotifSpec:
    mask, n_pairs = _upper_adj_mask(s_nodes, edges)
    return MotifSpec(
        idx=idx,
        name=name,
        s_nodes=s_nodes,
        is_closure=is_closure,
        k_emit=k_emit,
        template_edges=tuple(edges),
        adj_mask=mask,
        n_upper_pairs=n_pairs,
    )


CATALOG: Tuple[MotifSpec, ...] = (
    _make_spec(0, "M1_FFL3_DIRECT", 3, True, 1, ((0, 1), (0, 2), (1, 2))),
    _make_spec(1, "M2_FFL4_ANC2", 4, True, 1, ((0, 1), (0, 3), (1, 2), (2, 3))),
    _make_spec(2, "M3_DIAMOND4", 4, True, 1, ((0, 1), (0, 2), (1, 3), (2, 3))),
    _make_spec(3, "M4_DEEP_DIAMOND5", 5, True, 1, ((0, 1), (0, 2), (1, 3), (2, 4), (3, 4))),
    _make_spec(4, "M5_MULTI_CLOSURE", 4, True, 1, ((0, 1), (0, 2), (0, 3), (1, 3), (2, 3))),
    _make_spec(5, "M6_PEER_BIFAN2", 4, False, 2, ((0, 2), (0, 3), (1, 2), (1, 3))),
    _make_spec(6, "M7_PEER_BIFAN3", 5, False, 3, ((0, 2), (0, 3), (0, 4), (1, 2), (1, 3), (1, 4))),
    _make_spec(7, "M8_EXACT_TWIN", 4, False, 0, ((0, 2), (0, 3), (1, 2), (1, 3))),
    _make_spec(8, "M9_GLOBAL_BIFAN2", 4, False, 2, ((0, 2), (0, 3), (1, 2), (1, 3))),
    _make_spec(9, "M10_GLOBAL_BIFAN3", 5, False, 3, ((0, 2), (0, 3), (0, 4), (1, 2), (1, 3), (1, 4))),
)
N_CATALOG = len(CATALOG)


# ---------------------------------------------------------------------------
# Universal Elias delta prefix coding & BitReader
# ---------------------------------------------------------------------------


def encode_elias_delta_pos(x: int) -> str:
    """Strictly prefix-free Elias delta code for positive integer x >= 1."""
    if x < 1:
        raise ValueError(f"Elias delta requires x >= 1, got {x}")
    bin_x = bin(x)[2:]
    length_n = len(bin_x)
    bin_len = bin(length_n)[2:]
    prefix_zeros = "0" * (len(bin_len) - 1)
    return prefix_zeros + bin_len + bin_x[1:]


def encode_nonneg_int(x: int) -> str:
    """Prefix-free Elias delta encoding for non-negative integer x >= 0 via x + 1."""
    if x < 0:
        raise ValueError(f"expected non-negative integer, got {x}")
    return encode_elias_delta_pos(x + 1)


class BitReader:
    """Sequential bit-by-bit cursor over a '0'/'1' bitstring."""

    def __init__(self, bits: str) -> None:
        self.bits = bits
        self.pos = 0

    def remaining(self) -> int:
        return len(self.bits) - self.pos

    def read_bit(self) -> int:
        if self.pos >= len(self.bits):
            raise EOFError("unexpected end of bitstream")
        ch = self.bits[self.pos]
        self.pos += 1
        if ch == "0":
            return 0
        if ch == "1":
            return 1
        raise ValueError(f"invalid bit character: {ch!r}")

    def read_bits(self, count: int) -> str:
        if count < 0:
            raise ValueError(f"negative bit count: {count}")
        if self.pos + count > len(self.bits):
            raise EOFError(f"need {count} bits at pos {self.pos}, len={len(self.bits)}")
        chunk = self.bits[self.pos : self.pos + count]
        self.pos += count
        return chunk

    def read_uint(self, width: int) -> int:
        if width == 0:
            return 0
        chunk = self.read_bits(width)
        if any(c not in ("0", "1") for c in chunk):
            raise ValueError("non-binary character in bitstream")
        return int(chunk, 2)

    def read_elias_delta_pos(self) -> int:
        zeros = 0
        while self.read_bit() == 0:
            zeros += 1
        len_tail = self.read_uint(zeros)
        length_n = (1 << zeros) | len_tail
        val_tail = self.read_uint(length_n - 1)
        return (1 << (length_n - 1)) | val_tail

    def read_nonneg_int(self) -> int:
        return self.read_elias_delta_pos() - 1


# ---------------------------------------------------------------------------
# Exact 32-bit Integer Arithmetic Encoder & Decoder
# ---------------------------------------------------------------------------


def scale_weights(weights: Sequence[int]) -> List[int]:
    """Ensure positive integer weights sum to at most MAX_TOTAL_WEIGHT identically."""
    if not weights:
        raise ValueError("weights must be non-empty")
    out = [int(w) for w in weights]
    if any(w < 1 for w in out):
        raise ValueError(f"all weights must be >= 1, got min={min(out)}")
    total = sum(out)
    while total > MAX_TOTAL_WEIGHT:
        scale = (total + MAX_TOTAL_WEIGHT - 1) // MAX_TOTAL_WEIGHT
        out = [max(1, w // scale) for w in out]
        total = sum(out)
    return out


class ArithmeticEncoder:
    """Exact 32-bit integer arithmetic encoder."""

    def __init__(self) -> None:
        self.low = 0
        self.high = STATE_MASK
        self.pending = 0
        self._chunks: List[str] = []

    def _emit(self, bit: int) -> None:
        if bit == 0:
            self._chunks.append("0")
            if self.pending:
                self._chunks.append("1" * self.pending)
                self.pending = 0
        else:
            self._chunks.append("1")
            if self.pending:
                self._chunks.append("0" * self.pending)
                self.pending = 0

    def encode_symbol(self, weights: Sequence[int], sym_idx: int) -> None:
        if len(weights) == 1:
            if sym_idx != 0:
                raise IndexError("symbol index out of range for singleton distribution")
            return
        scaled = scale_weights(weights)
        if not (0 <= sym_idx < len(scaled)):
            raise IndexError(f"symbol index {sym_idx} out of range 0..{len(scaled) - 1}")
        total = sum(scaled)
        cum_low = sum(scaled[:sym_idx])
        cum_high = cum_low + scaled[sym_idx]

        span = self.high - self.low + 1
        self.high = self.low + (span * cum_high) // total - 1
        self.low = self.low + (span * cum_low) // total

        while True:
            if self.high < HALF:
                self._emit(0)
            elif self.low >= HALF:
                self._emit(1)
                self.low -= HALF
                self.high -= HALF
            elif self.low >= QUARTER and self.high < THREE_QUARTERS:
                self.pending += 1
                self.low -= QUARTER
                self.high -= QUARTER
            else:
                break
            self.low = (self.low << 1) & STATE_MASK
            self.high = ((self.high << 1) | 1) & STATE_MASK

    def finish(self) -> str:
        self.pending += 1
        if self.low < QUARTER:
            self._emit(0)
        else:
            self._emit(1)
        return "".join(self._chunks)


class ArithmeticDecoder:
    """Exact 32-bit integer arithmetic decoder."""

    def __init__(self, payload_bits: str) -> None:
        self.bits = payload_bits
        self.idx = 0
        self.low = 0
        self.high = STATE_MASK
        self.value = 0
        for _ in range(STATE_BITS):
            self.value = (self.value << 1) | self._next_bit()

    def _next_bit(self) -> int:
        if self.idx < len(self.bits):
            ch = self.bits[self.idx]
            self.idx += 1
            return 1 if ch == "1" else 0
        return 0

    def decode_symbol(self, weights: Sequence[int]) -> int:
        if len(weights) == 1:
            return 0
        scaled = scale_weights(weights)
        total = sum(scaled)
        span = self.high - self.low + 1
        offset = self.value - self.low
        target = ((offset + 1) * total - 1) // span

        cum = 0
        chosen = len(scaled) - 1
        cum_low = 0
        cum_high = total
        for i, w in enumerate(scaled):
            nxt = cum + w
            if target < nxt:
                chosen = i
                cum_low = cum
                cum_high = nxt
                break
            cum = nxt

        self.high = self.low + (span * cum_high) // total - 1
        self.low = self.low + (span * cum_low) // total

        while True:
            if self.high < HALF:
                pass
            elif self.low >= HALF:
                self.low -= HALF
                self.high -= HALF
                self.value -= HALF
            elif self.low >= QUARTER and self.high < THREE_QUARTERS:
                self.low -= QUARTER
                self.high -= QUARTER
                self.value -= QUARTER
            else:
                break
            self.low = (self.low << 1) & STATE_MASK
            self.high = ((self.high << 1) | 1) & STATE_MASK
            self.value = ((self.value << 1) | self._next_bit()) & STATE_MASK

        return chosen


# ---------------------------------------------------------------------------
# Graph validation, Kahn peeling layers, and DAG-preserving rewiring
# ---------------------------------------------------------------------------


def validate_simple_dag(n: int, edges: Sequence[EdgeIdx]) -> Tuple[List[int], List[List[int]], List[List[int]]]:
    """Verify simple DAG on 0..n-1 and return Kahn topological order, succ, pred."""
    if n < 0:
        raise ValueError("negative vertex count")
    succ: List[List[int]] = [[] for _ in range(n)]
    pred: List[List[int]] = [[] for _ in range(n)]
    seen: Set[EdgeIdx] = set()
    indeg = [0] * n
    for u, v in edges:
        if not (0 <= u < n and 0 <= v < n):
            raise ValueError(f"edge {(u, v)} out of range for n={n}")
        if u == v:
            raise ValueError(f"self-loop at {u}")
        if (u, v) in seen:
            raise ValueError(f"duplicate edge {(u, v)}")
        seen.add((u, v))
        succ[u].append(v)
        pred[v].append(u)
        indeg[v] += 1
    for u in range(n):
        succ[u].sort()
        pred[u].sort()
    heap = [u for u in range(n) if indeg[u] == 0]
    heapq.heapify(heap)
    topo: List[int] = []
    while heap:
        u = heapq.heappop(heap)
        topo.append(u)
        for v in succ[u]:
            indeg[v] -= 1
            if indeg[v] == 0:
                heapq.heappush(heap, v)
    if len(topo) != n:
        raise ValueError("graph contains a directed cycle")
    return topo, succ, pred


def _has_directed_path(succ_sets: Sequence[Set[int]], start: int, goal: int) -> bool:
    if start == goal:
        return True
    stack = [start]
    visited = {start}
    while stack:
        u = stack.pop()
        nbrs = succ_sets[u]
        if goal in nbrs:
            return True
        for w in nbrs:
            if w not in visited:
                visited.add(w)
                stack.append(w)
    return False


def rewire_dag(n: int, edges: Sequence[EdgeIdx], seed: int) -> Tuple[List[EdgeIdx], int, int]:
    """Exact DAG-preserving directed double-edge swaps matching null_bench.rewire dynamics."""
    validate_simple_dag(n, edges)
    rng = random.Random(seed)
    edge_list: List[EdgeIdx] = sorted(edges)
    m = len(edge_list)
    if m < 2:
        return edge_list, 0, 0
    succ_sets: List[Set[int]] = [set() for _ in range(n)]
    for u, v in edge_list:
        succ_sets[u].add(v)

    done = 0
    tries = 0
    target_swaps = SWAP_FACTOR * m
    max_tries = TRY_FACTOR * m
    while done < target_swaps and tries < max_tries:
        tries += 1
        i, j = rng.sample(range(m), 2)
        a, b = edge_list[i]
        c, d = edge_list[j]
        if a == c or b == d or a == d or c == b or (d in succ_sets[a]) or (b in succ_sets[c]):
            continue
        succ_sets[a].remove(b)
        succ_sets[c].remove(d)
        succ_sets[a].add(d)
        succ_sets[c].add(b)
        if _has_directed_path(succ_sets, d, a) or _has_directed_path(succ_sets, b, c):
            succ_sets[a].remove(d)
            succ_sets[c].remove(b)
            succ_sets[a].add(b)
            succ_sets[c].add(d)
            continue
        edge_list[i] = (a, d)
        edge_list[j] = (c, b)
        done += 1

    return sorted(edge_list), done, tries


# ---------------------------------------------------------------------------
# Shared composition header and Wallenius subset coding
# ---------------------------------------------------------------------------


def encode_weak_composition(enc: ArithmeticEncoder, seq: Sequence[int], total_sum: int) -> None:
    """Encode non-negative integer sequence of length n summing to total_sum via stars-and-bars."""
    n = len(seq)
    if n == 0:
        return
    bars_rem = n - 1
    stars_rem = total_sum
    for idx, count in enumerate(seq):
        for _ in range(count):
            if bars_rem > 0:
                enc.encode_symbol((bars_rem, stars_rem), 1)
            stars_rem -= 1
        if idx < n - 1:
            if stars_rem > 0:
                enc.encode_symbol((bars_rem, stars_rem), 0)
            bars_rem -= 1
    if bars_rem != 0 or stars_rem != 0:
        raise AssertionError("composition stars-and-bars count mismatch")


def decode_weak_composition(dec: ArithmeticDecoder, n: int, total_sum: int) -> List[int]:
    """Decode non-negative integer sequence of length n summing to total_sum."""
    if n == 0:
        return []
    seq = [0] * n
    bars_rem = n - 1
    stars_rem = total_sum
    idx = 0
    while bars_rem > 0 or stars_rem > 0:
        if bars_rem == 0:
            seq[idx] += stars_rem
            stars_rem = 0
        elif stars_rem == 0:
            idx += 1
            bars_rem -= 1
        else:
            sym = dec.decode_symbol((bars_rem, stars_rem))
            if sym == 1:
                seq[idx] += 1
                stars_rem -= 1
            else:
                idx += 1
                bars_rem -= 1
    return seq


def _sorted_active_targets(
    unpeeled: Sequence[int],
    r_minus: Sequence[int],
    d_plus: Sequence[int],
    excluded: Set[int],
) -> List[int]:
    cands = [v for v in unpeeled if r_minus[v] > 0 and v not in excluded]
    cands.sort(key=lambda v: (-r_minus[v], -d_plus[v], v))
    return cands


def encode_wallenius_subset(
    enc: ArithmeticEncoder,
    active_targets: Sequence[int],
    chosen_set: Set[int],
    k_rem: int,
    target_weights: WeightLookup,
) -> None:
    """Encode exact k_rem-subset of active_targets weighted by target_weights odds."""
    m_cands = len(active_targets)
    if k_rem < 0 or k_rem > m_cands:
        raise ValueError(f"invalid subset size k_rem={k_rem} for {m_cands} active targets")
    suffix_r = [0] * (m_cands + 1)
    for j in range(m_cands - 1, -1, -1):
        suffix_r[j] = suffix_r[j + 1] + target_weights[active_targets[j]]

    rem_need = k_rem
    for j, v in enumerate(active_targets):
        rem_slots = m_cands - j
        is_hit = v in chosen_set
        if rem_need == 0:
            if is_hit:
                raise AssertionError("target hit after k_rem reached 0")
            continue
        if rem_need == rem_slots:
            if not is_hit:
                raise AssertionError("target miss when all remaining slots are required")
            rem_need -= 1
            continue
        m_other = rem_slots - 1
        w_other = suffix_r[j + 1]
        w_no = (rem_slots - rem_need) * w_other
        w_yes = rem_need * m_other * target_weights[v]
        enc.encode_symbol((w_no, w_yes), 1 if is_hit else 0)
        if is_hit:
            rem_need -= 1
    if rem_need != 0:
        raise AssertionError("unplaced targets left after Wallenius scan")


def decode_wallenius_subset(
    dec: ArithmeticDecoder,
    active_targets: Sequence[int],
    k_rem: int,
    target_weights: WeightLookup,
) -> List[int]:
    """Decode exact k_rem-subset of active_targets weighted by target_weights odds."""
    m_cands = len(active_targets)
    if k_rem < 0 or k_rem > m_cands:
        raise ValueError(f"invalid subset size k_rem={k_rem} for {m_cands} active targets")
    suffix_r = [0] * (m_cands + 1)
    for j in range(m_cands - 1, -1, -1):
        suffix_r[j] = suffix_r[j + 1] + target_weights[active_targets[j]]

    chosen: List[int] = []
    rem_need = k_rem
    for j, v in enumerate(active_targets):
        rem_slots = m_cands - j
        if rem_need == 0:
            break
        if rem_need == rem_slots:
            chosen.append(v)
            rem_need -= 1
            continue
        m_other = rem_slots - 1
        w_other = suffix_r[j + 1]
        w_no = (rem_slots - rem_need) * w_other
        w_yes = rem_need * m_other * target_weights[v]
        sym = dec.decode_symbol((w_no, w_yes))
        if sym == 1:
            chosen.append(v)
            rem_need -= 1
    return chosen


def ideal_wallenius_bits(
    active_targets: Sequence[int],
    chosen_set: Set[int],
    k_rem: int,
    target_weights: WeightLookup,
) -> float:
    """Exact Shannon code length of encode_wallenius_subset for MDL lookahead."""
    m_cands = len(active_targets)
    if k_rem < 0 or k_rem > m_cands:
        return float("inf")
    suffix_r = [0] * (m_cands + 1)
    for j in range(m_cands - 1, -1, -1):
        suffix_r[j] = suffix_r[j + 1] + target_weights[active_targets[j]]

    bits = 0.0
    rem_need = k_rem
    for j, v in enumerate(active_targets):
        rem_slots = m_cands - j
        is_hit = v in chosen_set
        if rem_need == 0:
            break
        if rem_need == rem_slots:
            rem_need -= 1
            continue
        m_other = rem_slots - 1
        w_other = suffix_r[j + 1]
        w_no = (rem_slots - rem_need) * w_other
        w_yes = rem_need * m_other * target_weights[v]
        sc_no, sc_yes = scale_weights((w_no, w_yes))
        tot = sc_no + sc_yes
        bits -= math.log2((sc_yes if is_hit else sc_no) / tot)
        if is_hit:
            rem_need -= 1
    return bits


# ---------------------------------------------------------------------------
# Candidate Motif Operators M1..M10 (strictly from G_past and current r_minus)
# ---------------------------------------------------------------------------


@dataclasses.dataclass
class VertexPastPrecomp:
    """Precomputed past-graph witness counts and peer sets at the moment vertex u is peeled."""

    u: int
    unpeeled: Tuple[int, ...]
    c1: Dict[int, int]
    c2: Dict[int, int]
    c3: Dict[int, int]
    c4: Dict[int, int]
    c5: Dict[int, int]
    peers: Tuple[int, ...]
    done_vertices: Tuple[int, ...]
    past_succ: Mapping[int, Tuple[int, ...]]


def build_vertex_past_context(
    u: int,
    unpeeled: Sequence[int],
    done_list: Sequence[int],
    done_set: Set[int],
    past_pred: Sequence[Sequence[int]],
    past_succ: Mapping[int, Tuple[int, ...]],
) -> VertexPastPrecomp:
    """Compute M1..M5 witness counts and 2-hop peer list strictly from G_past."""
    unpeeled_set = set(unpeeled)
    preds_u = past_pred[u]

    c1: Dict[int, int] = collections.defaultdict(int)
    c2: Dict[int, int] = collections.defaultdict(int)
    c3: Dict[int, int] = collections.defaultdict(int)
    c4: Dict[int, int] = collections.defaultdict(int)
    peer_set: Set[int] = set()

    for p in preds_u:
        if p in done_set and p != u:
            peer_set.add(p)
        for v in past_succ.get(p, ()):
            if v in unpeeled_set:
                c1[v] += 1
            if v in done_set and v != u:
                peer_set.add(v)
                for dst in past_succ.get(v, ()):
                    if dst in unpeeled_set:
                        c3[dst] += 1
        for a in past_pred[p]:
            if a in done_set and a != u:
                peer_set.add(a)
            for v in past_succ.get(a, ()):
                if v in unpeeled_set:
                    c2[v] += 1
                if v in done_set and v != p and v != u:
                    for dst in past_succ.get(v, ()):
                        if dst in unpeeled_set:
                            c4[dst] += 1

    c5: Dict[int, int] = {}
    for v in set(c1.keys()) | set(c3.keys()):
        tot = c1.get(v, 0) + c3.get(v, 0)
        if tot >= 2:
            c5[v] = tot

    return VertexPastPrecomp(
        u=u,
        unpeeled=tuple(unpeeled),
        c1=dict(c1),
        c2=dict(c2),
        c3=dict(c3),
        c4=dict(c4),
        c5=c5,
        peers=tuple(sorted(peer_set)),
        done_vertices=tuple(done_list),
        past_succ=dict(past_succ),
    )


def get_closure_pool(
    mu: int,
    ctx: VertexPastPrecomp,
    active_set: Set[int],
    r_minus: Sequence[int],
    d_plus: Sequence[int],
) -> Optional[Tuple[List[int], Dict[int, int]]]:
    """Return sorted closure pool C_mu and effective weight map r_tilde for mu in 0..4."""
    cmap = (ctx.c1, ctx.c2, ctx.c3, ctx.c4, ctx.c5)[mu]
    items: List[Tuple[Tuple[int, int, int, int], int, int]] = []
    for v, count in cmap.items():
        if v in active_set and r_minus[v] > 0:
            rt = count * r_minus[v]
            items.append(((-rt, -r_minus[v], -d_plus[v], v), v, rt))
    if not items:
        return None
    items.sort(key=lambda it: it[0])
    c_list = [it[1] for it in items]
    rt_map = {it[1]: it[2] for it in items}
    return c_list, rt_map


def enumerate_macro_instances(
    mu: int,
    ctx: VertexPastPrecomp,
    active_set: Set[int],
    k_rem: int,
    r_minus: Sequence[int],
) -> Optional[Tuple[List[Tuple[int, ...]], List[int]]]:
    """Return deterministic (instances, positive_weights) for macro motif mu in 5..9."""
    if k_rem < 2 or not active_set:
        return None

    if mu in (5, 8):
        w_pool = ctx.peers if mu == 5 else ctx.done_vertices
        pair_acc: Dict[Tuple[int, int], int] = collections.defaultdict(int)
        for w in w_pool:
            sw = [v for v in ctx.past_succ.get(w, ()) if v in active_set and r_minus[v] > 0]
            s_len = len(sw)
            if 2 <= s_len <= 24:
                sw.sort()
                n_pairs = (s_len * (s_len - 1)) // 2
                unit = max(1, 252 // n_pairs)
                for i in range(s_len):
                    v1 = sw[i]
                    for j in range(i + 1, s_len):
                        pair_acc[(v1, sw[j])] += unit
        if not pair_acc:
            return None
        scored_p = []
        for (v1, v2), base_w in pair_acc.items():
            w_val = base_w * r_minus[v1] * r_minus[v2]
            scored_p.append(((-w_val, v1, v2), (v1, v2), w_val))
        scored_p.sort(key=lambda item: item[0])
        return [it[1] for it in scored_p], [it[2] for it in scored_p]

    if mu in (6, 9):
        if k_rem < 3:
            return None
        w_pool = ctx.peers if mu == 6 else ctx.done_vertices
        triple_acc: Dict[Tuple[int, int, int], int] = collections.defaultdict(int)
        for w in w_pool:
            sw = [v for v in ctx.past_succ.get(w, ()) if v in active_set and r_minus[v] > 0]
            s_len = len(sw)
            if 3 <= s_len <= 12:
                sw.sort()
                n_triples = (s_len * (s_len - 1) * (s_len - 2)) // 6
                unit = max(1, 220 // n_triples)
                for v1, v2, v3 in itertools.combinations(sw, 3):
                    triple_acc[(v1, v2, v3)] += unit
        if not triple_acc:
            return None
        scored_t = []
        for (v1, v2, v3), base_w in triple_acc.items():
            w_val = base_w * r_minus[v1] * r_minus[v2] * r_minus[v3]
            scored_t.append(((-w_val, v1, v2, v3), (v1, v2, v3), w_val))
        scored_t.sort(key=lambda item: item[0])
        return [it[1] for it in scored_t], [it[2] for it in scored_t]

    if mu == 7:
        peer_lookup = set(ctx.peers)
        twin_counts: Dict[Tuple[int, ...], int] = collections.defaultdict(int)
        twin_is_peer: Set[Tuple[int, ...]] = set()
        for w in ctx.done_vertices:
            full_sw = ctx.past_succ.get(w, ())
            if len(full_sw) == k_rem and all(v in active_set and r_minus[v] > 0 for v in full_sw):
                tup = tuple(sorted(full_sw))
                twin_counts[tup] += 1
                if w in peer_lookup:
                    twin_is_peer.add(tup)
        if not twin_counts:
            return None
        scored_tw = []
        for tup, mult in twin_counts.items():
            bonus = 4 if tup in twin_is_peer else 1
            w_val = mult * bonus * sum(r_minus[v] for v in tup)
            scored_tw.append(((-w_val, tup), tup, w_val))
        scored_tw.sort(key=lambda item: item[0])
        return [it[1] for it in scored_tw], [it[2] for it in scored_tw]

    raise ValueError(f"unknown macro motif index: {mu}")


def _motif_is_feasible(
    mu: int,
    ctx: VertexPastPrecomp,
    active_set: Set[int],
    k_rem: int,
    r_minus: Sequence[int],
    d_plus: Sequence[int],
) -> bool:
    if CATALOG[mu].is_closure:
        return k_rem >= 1 and get_closure_pool(mu, ctx, active_set, r_minus, d_plus) is not None
    return enumerate_macro_instances(mu, ctx, active_set, k_rem, r_minus) is not None


# ---------------------------------------------------------------------------
# Per-vertex greedy MDL parser, full bitstream encoders, and standalone decoder
# ---------------------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class ChosenStep:
    """One chosen action at vertex u (mu=None denotes STOP)."""

    mu: Optional[int]
    macro_idx: int
    targets: Tuple[int, ...]
    excluded_delta: Tuple[int, ...]


def choose_vertex_motif_steps(
    ctx: VertexPastPrecomp,
    true_targets: Set[int],
    active_motifs: Sequence[int],
    w_stop: int,
    w_motifs: Mapping[int, int],
    r_minus_init: Sequence[int],
    d_plus: Sequence[int],
) -> Tuple[List[ChosenStep], Dict[int, int], Dict[int, int]]:
    """Select greedy MDL-improving motif steps at vertex u under frozen dictionary weights."""
    r_work = list(r_minus_init)
    excluded: Set[int] = set()
    rem_targets = set(true_targets)
    k_rem = len(rem_targets)
    steps: List[ChosenStep] = []
    avail_counts: Dict[int, int] = collections.defaultdict(int)
    used_counts: Dict[int, int] = collections.defaultdict(int)

    if not active_motifs or k_rem == 0:
        return steps, dict(avail_counts), dict(used_counts)

    for step_idx in range(MAX_MOTIF_STEPS_PER_VERTEX):
        if k_rem == 0:
            break
        active_list = _sorted_active_targets(ctx.unpeeled, r_work, d_plus, excluded)
        active_set = set(active_list)

        feasible: List[int] = []
        closure_pools: Dict[int, Tuple[List[int], Dict[int, int]]] = {}
        macro_cands: Dict[int, Tuple[List[Tuple[int, ...]], List[int]]] = {}

        for mu in active_motifs:
            if CATALOG[mu].is_closure:
                cp = get_closure_pool(mu, ctx, active_set, r_work, d_plus)
                if cp is not None:
                    feasible.append(mu)
                    closure_pools[mu] = cp
                    avail_counts[mu] += 1
            else:
                mc = enumerate_macro_instances(mu, ctx, active_set, k_rem, r_work)
                if mc is not None:
                    feasible.append(mu)
                    macro_cands[mu] = mc
                    avail_counts[mu] += 1

        if not feasible:
            break

        act_weights = scale_weights([w_stop] + [w_motifs[mu] for mu in feasible])
        w_act_tot = sum(act_weights)
        stop_bits = -math.log2(act_weights[0] / w_act_tot) + ideal_wallenius_bits(
            active_list, rem_targets, k_rem, r_work
        )

        best_cand: Optional[Tuple[float, int, int, ChosenStep]] = None

        for f_pos, mu in enumerate(feasible):
            act_cost = -math.log2(act_weights[1 + f_pos] / w_act_tot)

            if CATALOG[mu].is_closure:
                c_list, rt_map = closure_pools[mu]
                hit_set = rem_targets & set(c_list)
                if not hit_set:
                    continue
                k_max = min(k_rem, len(c_list))
                k_hit = len(hit_set)
                size_bits = 0.0 if k_max == 1 else math.log2(float(k_max))
                sub_bits = ideal_wallenius_bits(c_list, hit_set, k_hit, rt_map)
                arg_cost = size_bits + sub_bits

                next_rem = rem_targets - hit_set
                next_k = len(next_rem)
                if next_k == 0:
                    after_cost = 0.0
                else:
                    next_excl = excluded | set(c_list)
                    for v in hit_set:
                        r_work[v] -= 1
                    next_active_list = _sorted_active_targets(ctx.unpeeled, r_work, d_plus, next_excl)
                    next_active_set = set(next_active_list)
                    wall_after = ideal_wallenius_bits(next_active_list, next_rem, next_k, r_work)
                    if step_idx + 1 >= MAX_MOTIF_STEPS_PER_VERTEX:
                        after_cost = wall_after
                    else:
                        next_feas = [
                            m2
                            for m2 in active_motifs
                            if _motif_is_feasible(m2, ctx, next_active_set, next_k, r_work, d_plus)
                        ]
                        if not next_feas:
                            after_cost = wall_after
                        else:
                            next_act_w = scale_weights([w_stop] + [w_motifs[m2] for m2 in next_feas])
                            after_cost = -math.log2(next_act_w[0] / sum(next_act_w)) + wall_after
                    for v in hit_set:
                        r_work[v] += 1

                tot_cost = act_cost + arg_cost + after_cost
                step_obj = ChosenStep(
                    mu=mu,
                    macro_idx=0,
                    targets=tuple(sorted(hit_set)),
                    excluded_delta=tuple(c_list),
                )
                key_tuple = (tot_cost, mu, 0, step_obj)
                if best_cand is None or key_tuple[:3] < best_cand[:3]:
                    best_cand = key_tuple
            else:
                insts, weights = macro_cands[mu]
                scaled_inst_w = scale_weights(weights)
                w_inst_tot = sum(scaled_inst_w)
                for idx, inst in enumerate(insts):
                    if not all(v in rem_targets for v in inst):
                        continue
                    inst_cost = (
                        0.0
                        if len(scaled_inst_w) == 1
                        else -math.log2(scaled_inst_w[idx] / w_inst_tot)
                    )
                    next_rem = rem_targets - set(inst)
                    next_k = len(next_rem)
                    if next_k == 0:
                        after_cost = 0.0
                    else:
                        next_excl = excluded | set(inst)
                        for v in inst:
                            r_work[v] -= 1
                        next_active_list = _sorted_active_targets(ctx.unpeeled, r_work, d_plus, next_excl)
                        next_active_set = set(next_active_list)
                        wall_after = ideal_wallenius_bits(next_active_list, next_rem, next_k, r_work)
                        if step_idx + 1 >= MAX_MOTIF_STEPS_PER_VERTEX:
                            after_cost = wall_after
                        else:
                            next_feas = [
                                m2
                                for m2 in active_motifs
                                if _motif_is_feasible(m2, ctx, next_active_set, next_k, r_work, d_plus)
                            ]
                            if not next_feas:
                                after_cost = wall_after
                            else:
                                next_act_w = scale_weights([w_stop] + [w_motifs[m2] for m2 in next_feas])
                                after_cost = -math.log2(next_act_w[0] / sum(next_act_w)) + wall_after
                        for v in inst:
                            r_work[v] += 1

                    tot_cost = act_cost + inst_cost + after_cost
                    step_obj = ChosenStep(
                        mu=mu,
                        macro_idx=idx,
                        targets=inst,
                        excluded_delta=inst,
                    )
                    key_tuple = (tot_cost, mu, idx, step_obj)
                    if best_cand is None or key_tuple[:3] < best_cand[:3]:
                        best_cand = key_tuple

        if best_cand is not None and best_cand[0] < stop_bits - 1e-9:
            chosen = best_cand[3]
            assert chosen.mu is not None
            steps.append(chosen)
            used_counts[chosen.mu] += 1
            for v in chosen.targets:
                rem_targets.remove(v)
                r_work[v] -= 1
            excluded.update(chosen.excluded_delta)
            k_rem -= len(chosen.targets)
        else:
            steps.append(ChosenStep(mu=None, macro_idx=0, targets=(), excluded_delta=()))
            break

    return steps, dict(avail_counts), dict(used_counts)


@dataclasses.dataclass
class PreparedDAG:
    """Precomputed peeling order and per-vertex past contexts for fast exact encoding."""

    n: int
    m: int
    edges: Tuple[EdgeIdx, ...]
    d_plus: Tuple[int, ...]
    d_minus: Tuple[int, ...]
    succ_sets: Tuple[Set[int], ...]
    peel_steps: Tuple[Tuple[VertexPastPrecomp, Set[int]], ...]


def prepare_dag_for_encoding(n: int, edges: Sequence[EdgeIdx]) -> PreparedDAG:
    """Validate DAG and precompute deterministic Kahn layer contexts."""
    validate_simple_dag(n, edges)
    d_plus = [0] * n
    d_minus = [0] * n
    succ_sets: List[Set[int]] = [set() for _ in range(n)]
    for u, v in edges:
        d_plus[u] += 1
        d_minus[v] += 1
        succ_sets[u].add(v)

    r_minus = list(d_minus)
    peeled = [False] * n
    remaining_nodes = n
    done_list: List[int] = []
    done_set: Set[int] = set()
    past_pred: List[List[int]] = [[] for _ in range(n)]
    past_succ: Dict[int, Tuple[int, ...]] = {}
    peel_steps: List[Tuple[VertexPastPrecomp, Set[int]]] = []

    while remaining_nodes > 0:
        layer = [u for u in range(n) if not peeled[u] and r_minus[u] == 0]
        if not layer:
            raise ValueError("Kahn peeling stalled: graph is not a DAG")
        for u in layer:
            peeled[u] = True
        remaining_nodes -= len(layer)
        layer.sort(key=lambda u: (-d_plus[u], -d_minus[u], u))
        unpeeled = [v for v in range(n) if not peeled[v]]

        for u in layer:
            if d_plus[u] > 0:
                ctx = build_vertex_past_context(
                    u=u,
                    unpeeled=unpeeled,
                    done_list=done_list,
                    done_set=done_set,
                    past_pred=past_pred,
                    past_succ=past_succ,
                )
                true_targets = set(succ_sets[u])
                peel_steps.append((ctx, true_targets))
                sorted_t = tuple(sorted(true_targets))
                past_succ[u] = sorted_t
                for v in sorted_t:
                    r_minus[v] -= 1
                    past_pred[v].append(u)
            else:
                past_succ[u] = ()
            done_list.append(u)
            done_set.add(u)

    if any(x != 0 for x in r_minus):
        raise AssertionError("nonzero remaining in-degree after peeling")

    return PreparedDAG(
        n=n,
        m=len(edges),
        edges=tuple(sorted(edges)),
        d_plus=tuple(d_plus),
        d_minus=tuple(d_minus),
        succ_sets=tuple(succ_sets),
        peel_steps=tuple(peel_steps),
    )


def encode_degree_baseline_prepared(prep: PreparedDAG) -> Tuple[str, Dict[str, Any]]:
    """Encode prepared DAG with degree_coded_baseline and return (bits, breakdown)."""
    header = "0" + encode_nonneg_int(prep.n) + encode_nonneg_int(prep.m)
    if prep.m == 0:
        return header, {
            "header_bits": len(header),
            "dictionary_bits": 0,
            "payload_len_bits": 0,
            "payload_bits": 0,
            "total_bits": len(header),
            "bits_per_edge": 0.0,
        }

    enc = ArithmeticEncoder()
    encode_weak_composition(enc, prep.d_plus, prep.m)
    encode_weak_composition(enc, prep.d_minus, prep.m)

    r_minus = list(prep.d_minus)
    for ctx, true_targets in prep.peel_steps:
        active_list = _sorted_active_targets(ctx.unpeeled, r_minus, prep.d_plus, set())
        encode_wallenius_subset(enc, active_list, true_targets, len(true_targets), r_minus)
        for v in true_targets:
            r_minus[v] -= 1

    payload = enc.finish()
    len_prefix = encode_nonneg_int(len(payload))
    full_bits = header + len_prefix + payload
    return full_bits, {
        "header_bits": len(header),
        "dictionary_bits": 0,
        "payload_len_bits": len(len_prefix),
        "payload_bits": len(payload),
        "total_bits": len(full_bits),
        "bits_per_edge": len(full_bits) / prep.m,
    }


def encode_degree_baseline(n: int, edges: Sequence[EdgeIdx]) -> Tuple[str, Dict[str, Any]]:
    """Losslessly encode simple DAG with degree_coded_baseline."""
    return encode_degree_baseline_prepared(prepare_dag_for_encoding(n, edges))


def _encode_dictionary_header(
    active_motifs: Sequence[int],
    w_motifs: Mapping[int, int],
) -> str:
    active_set = set(active_motifs)
    chunks = ["".join("1" if mu in active_set else "0" for mu in range(N_CATALOG))]
    for mu in sorted(active_set):
        spec = CATALOG[mu]
        w_mu = int(w_motifs[mu])
        if not (1 <= w_mu <= MAX_MOTIF_WEIGHT):
            raise ValueError(f"w_mu out of 1..{MAX_MOTIF_WEIGHT} for motif {mu}: {w_mu}")
        chunks.append(format(spec.s_nodes - 3, "02b"))
        chunks.append(format(spec.adj_mask, f"0{spec.n_upper_pairs}b"))
        chunks.append(format(w_mu - 1, "08b"))
    return "".join(chunks)


def encode_motif_dictionary_prepared(
    prep: PreparedDAG,
    active_motifs: Sequence[int],
    w_motifs: Mapping[int, int],
    w_stop: int = W_STOP_DEFAULT,
) -> Tuple[str, Dict[str, Any]]:
    """Encode prepared DAG with frozen motif dictionary and return (bits, stats)."""
    if w_stop != W_STOP_DEFAULT:
        raise ValueError(f"protocol fixes W_STOP={W_STOP_DEFAULT}, got {w_stop}")
    sorted_active = tuple(sorted(set(active_motifs)))
    base_header = "1" + encode_nonneg_int(prep.n) + encode_nonneg_int(prep.m)
    if prep.m == 0:
        return base_header, {
            "header_bits": len(base_header),
            "dictionary_bits": 0,
            "payload_len_bits": 0,
            "payload_bits": 0,
            "total_bits": len(base_header),
            "bits_per_edge": 0.0,
            "motif_edges_covered": 0,
            "residual_edges": 0,
            "motif_avail_counts": {},
            "motif_used_counts": {},
        }

    dict_header = _encode_dictionary_header(sorted_active, w_motifs)
    enc = ArithmeticEncoder()
    encode_weak_composition(enc, prep.d_plus, prep.m)
    encode_weak_composition(enc, prep.d_minus, prep.m)

    r_minus = list(prep.d_minus)
    total_avail: Dict[int, int] = collections.defaultdict(int)
    total_used: Dict[int, int] = collections.defaultdict(int)
    motif_edges_covered = 0
    residual_edges = 0

    for ctx, true_targets in prep.peel_steps:
        actions, avail_c, used_c = choose_vertex_motif_steps(
            ctx=ctx,
            true_targets=true_targets,
            active_motifs=sorted_active,
            w_stop=w_stop,
            w_motifs=w_motifs,
            r_minus_init=r_minus,
            d_plus=prep.d_plus,
        )
        for mu, c in avail_c.items():
            total_avail[mu] += c
        for mu, c in used_c.items():
            total_used[mu] += c

        placed: Set[int] = set()
        excluded: Set[int] = set()
        k_rem = len(true_targets)

        for step in actions:
            active_list = _sorted_active_targets(ctx.unpeeled, r_minus, prep.d_plus, excluded)
            active_set = set(active_list)

            feasible: List[int] = []
            closure_pools: Dict[int, Tuple[List[int], Dict[int, int]]] = {}
            macro_cands: Dict[int, Tuple[List[Tuple[int, ...]], List[int]]] = {}
            for mu in sorted_active:
                if CATALOG[mu].is_closure:
                    cp = get_closure_pool(mu, ctx, active_set, r_minus, prep.d_plus)
                    if cp is not None:
                        feasible.append(mu)
                        closure_pools[mu] = cp
                else:
                    mc = enumerate_macro_instances(mu, ctx, active_set, k_rem, r_minus)
                    if mc is not None:
                        feasible.append(mu)
                        macro_cands[mu] = mc

            act_weights = [w_stop] + [w_motifs[mu] for mu in feasible]
            if step.mu is None:
                enc.encode_symbol(act_weights, 0)
                break

            f_pos = feasible.index(step.mu)
            enc.encode_symbol(act_weights, 1 + f_pos)

            if CATALOG[step.mu].is_closure:
                c_list, rt_map = closure_pools[step.mu]
                k_max = min(k_rem, len(c_list))
                hit_set = set(step.targets)
                k_hit = len(hit_set)
                enc.encode_symbol((1,) * k_max, k_hit - 1)
                encode_wallenius_subset(enc, c_list, hit_set, k_hit, rt_map)
                for v in step.targets:
                    placed.add(v)
                    r_minus[v] -= 1
                excluded.update(c_list)
                k_rem -= k_hit
                motif_edges_covered += k_hit
            else:
                insts, inst_weights = macro_cands[step.mu]
                if insts[step.macro_idx] != step.targets:
                    raise AssertionError("macro motif instance mismatch during encoding")
                enc.encode_symbol(inst_weights, step.macro_idx)
                for v in step.targets:
                    placed.add(v)
                    excluded.add(v)
                    r_minus[v] -= 1
                k_rem -= len(step.targets)
                motif_edges_covered += len(step.targets)

        if k_rem > 0:
            rem_targets = true_targets - placed
            active_list = _sorted_active_targets(ctx.unpeeled, r_minus, prep.d_plus, excluded)
            encode_wallenius_subset(enc, active_list, rem_targets, k_rem, r_minus)
            for v in rem_targets:
                r_minus[v] -= 1
            residual_edges += k_rem

    if any(x != 0 for x in r_minus):
        raise AssertionError("nonzero remaining in-degree after motif encoding")

    payload = enc.finish()
    len_prefix = encode_nonneg_int(len(payload))
    full_bits = base_header + dict_header + len_prefix + payload
    return full_bits, {
        "header_bits": len(base_header),
        "dictionary_bits": len(dict_header),
        "payload_len_bits": len(len_prefix),
        "payload_bits": len(payload),
        "total_bits": len(full_bits),
        "bits_per_edge": len(full_bits) / prep.m,
        "body_plus_len_bits_per_edge": (len(base_header) + len(len_prefix) + len(payload)) / prep.m,
        "motif_edges_covered": motif_edges_covered,
        "motif_edge_fraction": motif_edges_covered / prep.m,
        "residual_edges": residual_edges,
        "motif_avail_counts": {CATALOG[mu].name: c for mu, c in sorted(total_avail.items())},
        "motif_used_counts": {CATALOG[mu].name: c for mu, c in sorted(total_used.items())},
    }


def encode_motif_dictionary(
    n: int,
    edges: Sequence[EdgeIdx],
    active_motifs: Sequence[int],
    w_motifs: Mapping[int, int],
    w_stop: int = W_STOP_DEFAULT,
) -> Tuple[str, Dict[str, Any]]:
    """Losslessly encode simple DAG with frozen motif dictionary."""
    return encode_motif_dictionary_prepared(
        prepare_dag_for_encoding(n, edges),
        active_motifs=active_motifs,
        w_motifs=w_motifs,
        w_stop=w_stop,
    )


def decode_from_reader(reader: BitReader) -> Tuple[int, Set[EdgeIdx]]:
    """Decode one self-delimiting DAG bitstream from reader with zero external side information."""
    codec_flag = reader.read_bit()
    n = reader.read_nonneg_int()
    m = reader.read_nonneg_int()
    if m == 0:
        return n, set()

    active_motifs: List[int] = []
    w_stop = W_STOP_DEFAULT
    w_motifs: Dict[int, int] = {}
    if codec_flag == 1:
        mask_str = reader.read_bits(N_CATALOG)
        for mu, ch in enumerate(mask_str):
            if ch == "1":
                spec = CATALOG[mu]
                s_dec = reader.read_uint(2) + 3
                if s_dec != spec.s_nodes:
                    raise ValueError(f"decoded motif vertex count {s_dec} != {spec.s_nodes} for {spec.name}")
                n_pairs = (s_dec * (s_dec - 1)) // 2
                adj_dec = reader.read_uint(n_pairs)
                if adj_dec != spec.adj_mask:
                    raise ValueError(f"decoded motif template mask {adj_dec} != {spec.adj_mask} for {spec.name}")
                w_mu = reader.read_uint(8) + 1
                active_motifs.append(mu)
                w_motifs[mu] = w_mu

    payload_len = reader.read_nonneg_int()
    payload_bits = reader.read_bits(payload_len)
    dec = ArithmeticDecoder(payload_bits)

    d_plus = decode_weak_composition(dec, n, m)
    d_minus = decode_weak_composition(dec, n, m)
    r_minus = list(d_minus)
    peeled = [False] * n
    remaining_nodes = n
    done_list: List[int] = []
    done_set: Set[int] = set()
    past_pred: List[List[int]] = [[] for _ in range(n)]
    past_succ: Dict[int, Tuple[int, ...]] = {}
    decoded_edges: Set[EdgeIdx] = set()

    while remaining_nodes > 0:
        layer = [u for u in range(n) if not peeled[u] and r_minus[u] == 0]
        if not layer:
            raise ValueError("decoder Kahn peeling stalled")
        for u in layer:
            peeled[u] = True
        remaining_nodes -= len(layer)
        layer.sort(key=lambda u: (-d_plus[u], -d_minus[u], u))
        unpeeled = [v for v in range(n) if not peeled[v]]

        for u in layer:
            k_rem = d_plus[u]
            if k_rem > 0:
                placed: Set[int] = set()
                excluded: Set[int] = set()
                if codec_flag == 1 and active_motifs:
                    ctx = build_vertex_past_context(
                        u=u,
                        unpeeled=unpeeled,
                        done_list=done_list,
                        done_set=done_set,
                        past_pred=past_pred,
                        past_succ=past_succ,
                    )
                    for _step in range(MAX_MOTIF_STEPS_PER_VERTEX):
                        if k_rem == 0:
                            break
                        active_list = _sorted_active_targets(unpeeled, r_minus, d_plus, excluded)
                        active_set = set(active_list)

                        feasible: List[int] = []
                        closure_pools: Dict[int, Tuple[List[int], Dict[int, int]]] = {}
                        macro_cands: Dict[int, Tuple[List[Tuple[int, ...]], List[int]]] = {}
                        for mu in active_motifs:
                            if CATALOG[mu].is_closure:
                                cp = get_closure_pool(mu, ctx, active_set, r_minus, d_plus)
                                if cp is not None:
                                    feasible.append(mu)
                                    closure_pools[mu] = cp
                            else:
                                mc = enumerate_macro_instances(mu, ctx, active_set, k_rem, r_minus)
                                if mc is not None:
                                    feasible.append(mu)
                                    macro_cands[mu] = mc
                        if not feasible:
                            break

                        act_weights = [w_stop] + [w_motifs[mu] for mu in feasible]
                        act_sym = dec.decode_symbol(act_weights)
                        if act_sym == 0:
                            break
                        chosen_mu = feasible[act_sym - 1]
                        if CATALOG[chosen_mu].is_closure:
                            c_list, rt_map = closure_pools[chosen_mu]
                            k_max = min(k_rem, len(c_list))
                            k_hit = dec.decode_symbol((1,) * k_max) + 1
                            hit_targets = decode_wallenius_subset(dec, c_list, k_hit, rt_map)
                            for v in hit_targets:
                                placed.add(v)
                                r_minus[v] -= 1
                            excluded.update(c_list)
                            k_rem -= k_hit
                        else:
                            insts, inst_weights = macro_cands[chosen_mu]
                            inst_idx = dec.decode_symbol(inst_weights)
                            chosen_inst = insts[inst_idx]
                            for v in chosen_inst:
                                placed.add(v)
                                excluded.add(v)
                                r_minus[v] -= 1
                            k_rem -= len(chosen_inst)

                if k_rem > 0:
                    active_list = _sorted_active_targets(unpeeled, r_minus, d_plus, excluded)
                    res_chosen = decode_wallenius_subset(dec, active_list, k_rem, r_minus)
                    for v in res_chosen:
                        placed.add(v)
                        r_minus[v] -= 1

                sorted_t = tuple(sorted(placed))
                past_succ[u] = sorted_t
                for v in sorted_t:
                    decoded_edges.add((u, v))
                    past_pred[v].append(u)
            else:
                past_succ[u] = ()

            done_list.append(u)
            done_set.add(u)

    if len(decoded_edges) != m or any(x != 0 for x in r_minus):
        raise ValueError("decoded edge count or degree balance mismatch")
    return n, decoded_edges


def decode_bitstream(bits: str) -> Tuple[int, Set[EdgeIdx]]:
    """Decode an entire standalone bitstream and verify zero trailing unread bits."""
    reader = BitReader(bits)
    n, edges = decode_from_reader(reader)
    if reader.remaining() != 0:
        raise ValueError(f"bitstream has {reader.remaining()} unread trailing bits")
    return n, edges


# ---------------------------------------------------------------------------
# Cross-project Motif Dictionary Learner (leave-one-project-out, zero leakage)
# ---------------------------------------------------------------------------


def fit_weights_for_subset(
    train_preps: Sequence[PreparedDAG],
    subset: Sequence[int],
    w_stop: int = W_STOP_DEFAULT,
) -> Tuple[Dict[int, int], float]:
    """Run EM_STEPS deterministic weight refinements and return (weights, mean_bits_per_edge)."""
    sorted_sub = tuple(sorted(set(subset)))
    n_train = len(train_preps)
    if n_train == 0:
        raise ValueError("train_preps must be non-empty")
    if not sorted_sub:
        scores = [
            encode_motif_dictionary_prepared(p, (), {}, w_stop=w_stop)[1]["bits_per_edge"]
            for p in train_preps
        ]
        return {}, sum(scores) / n_train

    weights: Dict[int, int] = {mu: W_INIT_MOTIF for mu in sorted_sub}
    for _em in range(EM_STEPS):
        weighted_used: Dict[int, float] = {mu: 0.0 for mu in sorted_sub}
        weighted_avail: Dict[int, float] = {mu: 0.0 for mu in sorted_sub}
        weighted_steps = 0.0
        weighted_any_motif = 0.0

        for prep in train_preps:
            if prep.m == 0:
                continue
            proj_scale = 1.0 / (n_train * prep.m)
            r_minus = list(prep.d_minus)
            for ctx, true_targets in prep.peel_steps:
                actions, avail_c, used_c = choose_vertex_motif_steps(
                    ctx=ctx,
                    true_targets=true_targets,
                    active_motifs=sorted_sub,
                    w_stop=w_stop,
                    w_motifs=weights,
                    r_minus_init=r_minus,
                    d_plus=prep.d_plus,
                )
                for mu, c in avail_c.items():
                    weighted_avail[mu] += proj_scale * c
                for mu, c in used_c.items():
                    weighted_used[mu] += proj_scale * c
                weighted_steps += proj_scale * max(1, len(actions))
                weighted_any_motif += proj_scale * sum(1 for a in actions if a.mu is not None)
                for v in true_targets:
                    r_minus[v] -= 1

        q_any = min(0.95, (weighted_any_motif + 0.5) / (weighted_steps + 2.0))
        denom_stop = max(0.05, 1.0 - q_any)
        new_weights: Dict[int, int] = {}
        for mu in sorted_sub:
            q_mu = (weighted_used[mu] + 0.5) / (weighted_avail[mu] + 2.0)
            raw_w = round(w_stop * (q_mu / denom_stop))
            new_weights[mu] = max(1, min(MAX_MOTIF_WEIGHT, int(raw_w)))
        weights = new_weights

    bpe_list = [
        encode_motif_dictionary_prepared(p, sorted_sub, weights, w_stop=w_stop)[1]["bits_per_edge"]
        for p in train_preps
    ]
    return weights, sum(bpe_list) / n_train


def learn_motif_dictionary(train_preps: Sequence[PreparedDAG]) -> Dict[str, Any]:
    """Learn motif dictionary subset and quantized weights on training projects via bounded MDL search."""
    current_set: Set[int] = set()
    current_weights, current_obj = fit_weights_for_subset(train_preps, ())
    eval_count = 1
    history: List[Dict[str, Any]] = [
        {"phase": "init", "motifs": [], "mean_train_bpe": current_obj}
    ]

    for _step in range(MAX_FORWARD_STEPS):
        best_cand: Optional[Tuple[float, int, Dict[int, int]]] = None
        for mu in range(N_CATALOG):
            if mu in current_set:
                continue
            cand_sub = sorted(current_set | {mu})
            cand_w, cand_obj = fit_weights_for_subset(train_preps, cand_sub)
            eval_count += 1
            if best_cand is None or (cand_obj, mu) < (best_cand[0], best_cand[1]):
                best_cand = (cand_obj, mu, cand_w)
        if best_cand is not None and best_cand[0] < current_obj - 1e-6:
            current_obj, chosen_mu, current_weights = best_cand
            current_set.add(chosen_mu)
            history.append(
                {
                    "phase": "forward_add",
                    "added": CATALOG[chosen_mu].name,
                    "motifs": [CATALOG[m].name for m in sorted(current_set)],
                    "mean_train_bpe": current_obj,
                }
            )
        else:
            break

    for _step in range(MAX_PRUNE_STEPS):
        if not current_set:
            break
        best_prune: Optional[Tuple[float, int, Dict[int, int]]] = None
        for mu in sorted(current_set):
            cand_sub = sorted(current_set - {mu})
            cand_w, cand_obj = fit_weights_for_subset(train_preps, cand_sub)
            eval_count += 1
            if best_prune is None or (cand_obj, mu) < (best_prune[0], best_prune[1]):
                best_prune = (cand_obj, mu, cand_w)
        if best_prune is not None and best_prune[0] <= current_obj + 1e-12:
            current_obj, removed_mu, current_weights = best_prune
            current_set.remove(removed_mu)
            history.append(
                {
                    "phase": "backward_prune",
                    "removed": CATALOG[removed_mu].name,
                    "motifs": [CATALOG[m].name for m in sorted(current_set)],
                    "mean_train_bpe": current_obj,
                }
            )
        else:
            break

    active_sorted = sorted(current_set)
    return {
        "active_motifs": active_sorted,
        "active_motif_names": [CATALOG[m].name for m in active_sorted],
        "w_stop": W_STOP_DEFAULT,
        "w_motifs": {m: int(current_weights[m]) for m in active_sorted},
        "w_motifs_named": {CATALOG[m].name: int(current_weights[m]) for m in active_sorted},
        "mean_train_bpe": current_obj,
        "subset_evaluations": eval_count,
        "search_history": history,
    }


# ---------------------------------------------------------------------------
# Audits, witness minimization, and benchmark runner
# ---------------------------------------------------------------------------


def graph_from_named_data(nodes: Sequence[str], edges: Sequence[EdgeStr]) -> Tuple[List[str], List[EdgeIdx]]:
    node_list = sorted(set(str(x) for x in nodes))
    if len(node_list) != len(nodes):
        raise ValueError("duplicate vertex names in input graph")
    idx_of = {name: i for i, name in enumerate(node_list)}
    edge_idx = sorted((idx_of[str(u)], idx_of[str(v)]) for u, v in edges)
    validate_simple_dag(len(node_list), edge_idx)
    return node_list, edge_idx


def run_holdout_audits(
    project: str,
    nodes: Sequence[str],
    edges_str: Sequence[EdgeStr],
    prep_holdout: PreparedDAG,
    train_preps: Sequence[PreparedDAG],
    learned: Mapping[str, Any],
    deg_bits: str,
    motif_bits: str,
) -> Dict[str, Any]:
    """Run L1 (standalone decode), L2 (target isolation), L3 (stateless encode), and relabeling checks."""
    expected_edge_set = set(prep_holdout.edges)

    dec_n_deg, dec_e_deg = decode_bitstream(deg_bits)
    dec_n_mot, dec_e_mot = decode_bitstream(motif_bits)
    if (dec_n_deg, dec_e_deg) != (prep_holdout.n, expected_edge_set):
        raise AssertionError(f"{project}: baseline decode mismatch")
    if (dec_n_mot, dec_e_mot) != (prep_holdout.n, expected_edge_set):
        raise AssertionError(f"{project}: motif dictionary decode mismatch")

    concat_reader = BitReader(deg_bits + motif_bits)
    c1 = decode_from_reader(concat_reader)
    c2 = decode_from_reader(concat_reader)
    if concat_reader.remaining() != 0 or c1 != (prep_holdout.n, expected_edge_set) or c2 != c1:
        raise AssertionError(f"{project}: concatenated stream prefix check failed")

    for tp in train_preps:
        if tp is prep_holdout:
            raise AssertionError(f"{project}: holdout graph leaked into train_preps")
    refit = learn_motif_dictionary(list(train_preps))
    if refit["active_motifs"] != learned["active_motifs"] or refit["w_motifs"] != learned["w_motifs"]:
        raise AssertionError(f"{project}: L2 dictionary learning non-determinism or target leak")

    _, fresh_idx = graph_from_named_data(nodes, edges_str)
    fresh_deg_bits, _ = encode_degree_baseline(len(nodes), fresh_idx)
    fresh_mot_bits, _ = encode_motif_dictionary(
        len(nodes),
        fresh_idx,
        active_motifs=learned["active_motifs"],
        w_motifs=learned["w_motifs"],
        w_stop=learned["w_stop"],
    )
    if fresh_deg_bits != deg_bits or fresh_mot_bits != motif_bits:
        raise AssertionError(f"{project}: L3 stateless bitstring reproduction mismatch")

    rng = random.Random(f"relabel:{project}")
    perm_names = [f"v_{i:04d}" for i in range(len(nodes))]
    rng.shuffle(perm_names)
    rename_map = dict(zip(sorted(nodes), perm_names))
    relab_nodes = [rename_map[x] for x in nodes]
    relab_edges = [(rename_map[u], rename_map[v]) for u, v in edges_str]
    _, relab_idx = graph_from_named_data(relab_nodes, relab_edges)
    r_deg_bits, r_deg_stats = encode_degree_baseline(len(relab_nodes), relab_idx)
    r_mot_bits, r_mot_stats = encode_motif_dictionary(
        len(relab_nodes),
        relab_idx,
        active_motifs=learned["active_motifs"],
        w_motifs=learned["w_motifs"],
        w_stop=learned["w_stop"],
    )
    if decode_bitstream(r_deg_bits) != (len(relab_nodes), set(relab_idx)):
        raise AssertionError(f"{project}: relabeled baseline decode failed")
    if decode_bitstream(r_mot_bits) != (len(relab_nodes), set(relab_idx)):
        raise AssertionError(f"{project}: relabeled motif decode failed")

    orig_deg_bpe = len(deg_bits) / prep_holdout.m
    orig_mot_bpe = len(motif_bits) / prep_holdout.m
    return {
        "decode_verified_exact": True,
        "prefix_concat_verified": True,
        "L1_standalone_decode_pass": True,
        "L2_target_isolation_pass": True,
        "L3_stateless_encode_pass": True,
        "relabeling_decode_verified": True,
        "relabeling_abs_bpe_diff_degree": abs(r_deg_stats["bits_per_edge"] - orig_deg_bpe),
        "relabeling_abs_bpe_diff_motif": abs(r_mot_stats["bits_per_edge"] - orig_mot_bpe),
    }


def minimize_failing_witness(
    project: str,
    node_list: Sequence[str],
    edges_idx: Sequence[EdgeIdx],
    learned: Mapping[str, Any],
) -> Dict[str, Any]:
    """Single-pass greedy vertex deletion preserving a non-empty failing DAG witness."""
    cur_nodes = list(node_list)
    cur_edges = list(edges_idx)
    n = len(cur_nodes)

    deg_bits0, _ = encode_degree_baseline(n, cur_edges)
    mot_bits0, _ = encode_motif_dictionary(
        n, cur_edges, learned["active_motifs"], learned["w_motifs"], learned["w_stop"]
    )
    started_worse_than_baseline = len(mot_bits0) >= len(deg_bits0)

    trials = 0
    candidate_names = list(cur_nodes)
    for target_name in candidate_names:
        if len(cur_nodes) <= MIN_REDUCED_VERTICES:
            break
        if target_name not in cur_nodes:
            continue
        rem_idx = cur_nodes.index(target_name)
        smaller_nodes = [nm for i, nm in enumerate(cur_nodes) if i != rem_idx]
        relabel = {i: i - (1 if i > rem_idx else 0) for i in range(len(cur_nodes)) if i != rem_idx}
        smaller_edges = [(relabel[u], relabel[v]) for u, v in cur_edges if rem_idx not in (u, v)]
        trials += 1
        if not smaller_edges:
            continue
        d_bits, _ = encode_degree_baseline(len(smaller_nodes), smaller_edges)
        m_bits, _ = encode_motif_dictionary(
            len(smaller_nodes),
            smaller_edges,
            learned["active_motifs"],
            learned["w_motifs"],
            learned["w_stop"],
        )
        gain = 1.0 - (len(m_bits) / len(d_bits))
        still_fails = (
            (len(m_bits) >= len(d_bits)) if started_worse_than_baseline else (gain < MEDIAN_GAIN_THRESHOLD)
        )
        if still_fails:
            cur_nodes = smaller_nodes
            cur_edges = smaller_edges

    final_deg_bits, final_deg_stats = encode_degree_baseline(len(cur_nodes), cur_edges)
    final_mot_bits, final_mot_stats = encode_motif_dictionary(
        len(cur_nodes),
        cur_edges,
        learned["active_motifs"],
        learned["w_motifs"],
        learned["w_stop"],
    )
    if decode_bitstream(final_deg_bits) != (len(cur_nodes), set(cur_edges)):
        raise AssertionError("minimized witness baseline decode failed")
    if decode_bitstream(final_mot_bits) != (len(cur_nodes), set(cur_edges)):
        raise AssertionError("minimized witness motif decode failed")

    return {
        "source_project": project,
        "started_worse_than_baseline": started_worse_than_baseline,
        "deletion_trials": trials,
        "nodes": cur_nodes,
        "edges_idx": [list(e) for e in cur_edges],
        "edges_named": [[cur_nodes[u], cur_nodes[v]] for u, v in cur_edges],
        "n_nodes": len(cur_nodes),
        "n_edges": len(cur_edges),
        "active_motifs": list(learned["active_motifs"]),
        "active_motif_names": list(learned["active_motif_names"]),
        "w_stop": int(learned["w_stop"]),
        "w_motifs": {str(k): int(v) for k, v in learned["w_motifs"].items()},
        "degree_baseline_bits": final_deg_stats["total_bits"],
        "motif_dictionary_bits": final_mot_stats["total_bits"],
        "degree_bpe": final_deg_stats["bits_per_edge"],
        "motif_bpe": final_mot_stats["bits_per_edge"],
        "relative_gain": 1.0 - (final_mot_stats["total_bits"] / final_deg_stats["total_bits"]),
        "decode_verified_exact": True,
    }


def current_rss_bytes() -> int:
    usage = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    if sys.platform == "darwin":
        return int(usage)
    return int(usage) * 1024


def git_head_sha() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    except Exception:
        return "unknown"


def package_versions() -> Dict[str, str]:
    out = {
        "python": platform.python_version(),
        "implementation": platform.python_implementation(),
        "platform": platform.platform(),
    }
    for pkg in ("numpy", "networkx", "mathgraph"):
        try:
            out[pkg] = version(pkg)
        except PackageNotFoundError:
            out[pkg] = "not-installed"
    return out


def _percentile(sorted_vals: Sequence[float], q: float) -> float:
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return float(sorted_vals[0])
    pos = (len(sorted_vals) - 1) * (q / 100.0)
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return float(sorted_vals[lo])
    frac = pos - lo
    return float(sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac)


def run_benchmark(output_path: Path) -> int:
    started = time.monotonic()
    tracemalloc.start()

    address_space_limit_error: Optional[str] = None
    try:
        soft, hard = resource.getrlimit(resource.RLIMIT_AS)
        limit = MEMORY_LIMIT_BYTES if hard == resource.RLIM_INFINITY else min(MEMORY_LIMIT_BYTES, hard)
        if soft >= 0:
            limit = min(soft, limit)
        resource.setrlimit(resource.RLIMIT_AS, (limit, hard))
    except (ValueError, OSError) as exc:
        address_space_limit_error = f"{type(exc).__name__}: {exc}"

    expected_projects = [p for p, _, _ in PROJECTS]
    completed_projects: List[str] = []
    rewired_completed = 0
    rewired_expected = len(PROJECTS) * len(REWIRE_SEEDS)
    decode_checks_passed = 0
    decode_checks_expected = len(PROJECTS) * 2 + rewired_expected * 2

    holdout_results: Dict[str, Any] = {}
    audits_by_project: Dict[str, Any] = {}
    worst_project_record: Optional[Dict[str, Any]] = None
    failing_candidates: List[Tuple[Tuple[int, int, str], str, List[str], List[EdgeIdx], Dict[str, Any]]] = []
    minimized_witness: Optional[Dict[str, Any]] = None
    error: Optional[str] = None

    artifact_dir = Path(
        os.environ.get(
            "MATHGRAPH_ARTIFACT_DIR",
            str(ROOT / ".gc" / "artifacts" / BEAD_ID / "host-run"),
        )
    )

    report: Dict[str, Any] = {
        "bead": BEAD_ID,
        "source_revision": git_head_sha(),
        "reproduction_command": (
            "MATHGRAPH_DATA=\"${MATHGRAPH_DATA:-$PWD/mathgraph-data}\" "
            "MATHGRAPH_ARTIFACT_DIR=\"${MATHGRAPH_ARTIFACT_DIR:-$PWD/.gc/artifacts/mathgraph-wkg.49/host-run}\" "
            "PYTHONDONTWRITEBYTECODE=1 uv run --locked python experiments/cloud50/wkg-49/run.py "
            "--output experiments/cloud50/wkg-49/result.json"
        ),
        "versions": package_versions(),
        "settings": {
            "input": INPUT_REL,
            "expected_input_sha256": EXPECTED_INPUT_SHA256,
            "preregistration": str(PREREG_PATH.relative_to(ROOT)),
            "expected_prereg_sha256": EXPECTED_PREREG_SHA256,
            "projects": [{"name": p, "nodes": n, "edges": e} for p, n, e in PROJECTS],
            "rewire_seeds": [REWIRE_SEEDS[0], REWIRE_SEEDS[-1]],
            "rewire_controls_per_project": len(REWIRE_SEEDS),
            "swap_factor": SWAP_FACTOR,
            "try_factor": TRY_FACTOR,
            "catalog_motifs": [
                {
                    "idx": s.idx,
                    "name": s.name,
                    "s_nodes": s.s_nodes,
                    "is_closure": s.is_closure,
                    "k_emit": s.k_emit,
                    "template_edges": [list(e) for e in s.template_edges],
                }
                for s in CATALOG
            ],
            "w_stop": W_STOP_DEFAULT,
            "max_motif_weight": MAX_MOTIF_WEIGHT,
            "em_steps": EM_STEPS,
            "max_forward_steps": MAX_FORWARD_STEPS,
            "max_prune_steps": MAX_PRUNE_STEPS,
            "max_motif_steps_per_vertex": MAX_MOTIF_STEPS_PER_VERTEX,
            "required_fewer_projects": REQUIRED_FEWER_PROJECTS,
            "median_gain_threshold": MEDIAN_GAIN_THRESHOLD,
            "wall_limit_seconds": WALL_LIMIT_SECONDS,
            "memory_limit_bytes": MEMORY_LIMIT_BYTES,
            "address_space_limit_error": address_space_limit_error,
        },
    }

    try:
        signal.signal(signal.SIGALRM, _handle_alarm)
        signal.setitimer(signal.ITIMER_REAL, float(WALL_LIMIT_SECONDS))

        if not PREREG_PATH.is_file():
            raise FileNotFoundError(f"missing preregistration file: {PREREG_PATH}")
        prereg_sha = hashlib.sha256(PREREG_PATH.read_bytes()).hexdigest()
        report["prereg_sha256"] = prereg_sha
        if prereg_sha != EXPECTED_PREREG_SHA256:
            raise ValueError(
                f"preregistration SHA-256 mismatch: got {prereg_sha}, expected {EXPECTED_PREREG_SHA256}"
            )

        data_dir = os.environ.get("MATHGRAPH_DATA", str(ROOT / "mathgraph-data"))
        input_path = Path(data_dir) / INPUT_REL
        if not input_path.is_file():
            raise FileNotFoundError(f"missing frozen input: {input_path}")
        raw_bytes = input_path.read_bytes()
        input_sha = hashlib.sha256(raw_bytes).hexdigest()
        report["input_sha256"] = input_sha
        if input_sha != EXPECTED_INPUT_SHA256:
            raise ValueError(
                f"frozen input SHA-256 mismatch: got {input_sha}, expected {EXPECTED_INPUT_SHA256}"
            )

        payload = json.loads(raw_bytes)
        projects_blob = payload["projects"]
        if set(projects_blob.keys()) != set(expected_projects):
            raise ValueError("frozen project set differs from ablation_bench.PROJECTS")

        artifact_dir.mkdir(parents=True, exist_ok=True)
        controls_archive = artifact_dir / "wkg-49-controls.jsonl.gz"
        streams_archive = artifact_dir / "wkg-49-bitstreams.jsonl.gz"
        report["artifact_controls_path"] = str(controls_archive)
        report["artifact_bitstreams_path"] = str(streams_archive)

        raw_graphs: Dict[str, Tuple[List[str], List[EdgeStr], List[str], List[EdgeIdx], Dict[str, Any]]] = {}
        preps: Dict[str, PreparedDAG] = {}

        for project, exp_nodes, exp_edges in PROJECTS:
            entry = projects_blob[project]
            nodes_raw = [str(x) for x in entry["nodes"]]
            edges_raw: List[EdgeStr] = [(str(u), str(v)) for u, v in entry["edges"]]
            if (len(nodes_raw), len(edges_raw)) != (exp_nodes, exp_edges):
                raise ValueError(
                    f"{project}: count mismatch {(len(nodes_raw), len(edges_raw))} != {(exp_nodes, exp_edges)}"
                )
            node_list, edge_idx = graph_from_named_data(nodes_raw, edges_raw)
            raw_graphs[project] = (nodes_raw, edges_raw, node_list, edge_idx, entry)
            preps[project] = prepare_dag_for_encoding(len(node_list), edge_idx)

        with (
            gzip.open(controls_archive, "wt", encoding="utf-8") as gz_ctrl,
            gzip.open(streams_archive, "wt", encoding="utf-8") as gz_streams,
        ):
            for holdout, _, _ in PROJECTS:
                train_projects = [p for p, _, _ in PROJECTS if p != holdout]
                train_preps = [preps[tp] for tp in train_projects]
                learned = learn_motif_dictionary(train_preps)

                nodes_raw, edges_raw, node_list, edge_idx, entry = raw_graphs[holdout]
                prep_h = preps[holdout]

                deg_bits, deg_stats = encode_degree_baseline_prepared(prep_h)
                mot_bits, mot_stats = encode_motif_dictionary_prepared(
                    prep_h,
                    active_motifs=learned["active_motifs"],
                    w_motifs=learned["w_motifs"],
                    w_stop=learned["w_stop"],
                )

                audits = run_holdout_audits(
                    project=holdout,
                    nodes=nodes_raw,
                    edges_str=edges_raw,
                    prep_holdout=prep_h,
                    train_preps=train_preps,
                    learned=learned,
                    deg_bits=deg_bits,
                    motif_bits=mot_bits,
                )
                audits_by_project[holdout] = audits
                decode_checks_passed += 2

                gz_streams.write(
                    json.dumps(
                        {
                            "project": holdout,
                            "nodes": prep_h.n,
                            "edges": prep_h.m,
                            "degree_baseline_bits": deg_bits,
                            "motif_dictionary_bits": mot_bits,
                        }
                    )
                    + "\n"
                )

                null_gains: List[float] = []
                null_deg_bpes: List[float] = []
                null_mot_bpes: List[float] = []
                null_motif_fracs: List[float] = []
                unique_edge_sets: Set[Tuple[EdgeIdx, ...]] = set()
                min_swap_frac = 1.0

                for r_seed in REWIRE_SEEDS:
                    rw_edges, swaps_done, tries_used = rewire_dag(prep_h.n, edge_idx, r_seed)
                    unique_edge_sets.add(tuple(rw_edges))
                    swap_frac = swaps_done / (SWAP_FACTOR * prep_h.m)
                    min_swap_frac = min(min_swap_frac, swap_frac)

                    rw_prep = prepare_dag_for_encoding(prep_h.n, rw_edges)
                    if rw_prep.d_plus != prep_h.d_plus or rw_prep.d_minus != prep_h.d_minus:
                        raise AssertionError(f"{holdout} seed {r_seed}: rewire altered degree sequence")

                    rw_deg_bits, rw_deg_stats = encode_degree_baseline_prepared(rw_prep)
                    rw_mot_bits, rw_mot_stats = encode_motif_dictionary_prepared(
                        rw_prep,
                        active_motifs=learned["active_motifs"],
                        w_motifs=learned["w_motifs"],
                        w_stop=learned["w_stop"],
                    )
                    if decode_bitstream(rw_deg_bits) != (prep_h.n, set(rw_edges)):
                        raise AssertionError(f"{holdout} seed {r_seed}: rewired baseline decode failed")
                    if decode_bitstream(rw_mot_bits) != (prep_h.n, set(rw_edges)):
                        raise AssertionError(f"{holdout} seed {r_seed}: rewired motif decode failed")
                    decode_checks_passed += 2
                    rewired_completed += 1

                    rw_gain = 1.0 - (rw_mot_stats["total_bits"] / rw_deg_stats["total_bits"])
                    null_gains.append(rw_gain)
                    null_deg_bpes.append(rw_deg_stats["bits_per_edge"])
                    null_mot_bpes.append(rw_mot_stats["bits_per_edge"])
                    null_motif_fracs.append(rw_mot_stats["motif_edge_fraction"])

                    gz_ctrl.write(
                        json.dumps(
                            {
                                "project": holdout,
                                "seed": r_seed,
                                "swaps_done": swaps_done,
                                "tries_used": tries_used,
                                "degree_bits": rw_deg_stats["total_bits"],
                                "motif_bits": rw_mot_stats["total_bits"],
                                "degree_bpe": rw_deg_stats["bits_per_edge"],
                                "motif_bpe": rw_mot_stats["bits_per_edge"],
                                "relative_gain": rw_gain,
                                "motif_edge_fraction": rw_mot_stats["motif_edge_fraction"],
                            }
                        )
                        + "\n"
                    )

                rss_now = current_rss_bytes()
                _, peak_traced = tracemalloc.get_traced_memory()
                if rss_now > MEMORY_LIMIT_BYTES or peak_traced > MEMORY_LIMIT_BYTES:
                    raise MemoryError(
                        f"exceeded 4 GiB memory cap (rss={rss_now}, traced={peak_traced})"
                    )

                gain = 1.0 - (mot_stats["total_bits"] / deg_stats["total_bits"])
                fewer_bits = mot_stats["total_bits"] < deg_stats["total_bits"]
                sorted_ng = sorted(null_gains)
                null_q025 = _percentile(sorted_ng, 2.5)
                null_q50 = _percentile(sorted_ng, 50.0)
                null_q975 = _percentile(sorted_ng, 97.5)

                proj_summary = {
                    "nodes": prep_h.n,
                    "edges": prep_h.m,
                    "source_commit": entry.get("commit"),
                    "tex_sha256": entry.get("tex_sha256"),
                    "learned_dictionary": learned,
                    "degree_baseline": deg_stats,
                    "motif_dictionary": mot_stats,
                    "fewer_bits_than_baseline": fewer_bits,
                    "bits_saved_total": deg_stats["total_bits"] - mot_stats["total_bits"],
                    "bpe_saved": deg_stats["bits_per_edge"] - mot_stats["bits_per_edge"],
                    "relative_gain": gain,
                    "rewired_controls": {
                        "count": len(REWIRE_SEEDS),
                        "effective_unique_graphs": len(unique_edge_sets),
                        "min_swap_target_fraction": min_swap_frac,
                        "mean_degree_bpe": statistics.mean(null_deg_bpes),
                        "mean_motif_bpe": statistics.mean(null_mot_bpes),
                        "mean_motif_edge_fraction": statistics.mean(null_motif_fracs),
                        "gain_mean": statistics.mean(null_gains),
                        "gain_median": null_q50,
                        "gain_q025": null_q025,
                        "gain_q975": null_q975,
                        "real_minus_null_median_gain": gain - null_q50,
                        "exceeds_null_q975": gain > null_q975,
                    },
                }
                holdout_results[holdout] = proj_summary
                completed_projects.append(holdout)

                if worst_project_record is None or (gain, holdout) < (
                    worst_project_record["relative_gain"],
                    worst_project_record["project"],
                ):
                    worst_project_record = {
                        "project": holdout,
                        "nodes": prep_h.n,
                        "edges": prep_h.m,
                        "degree_bits": deg_stats["total_bits"],
                        "motif_bits": mot_stats["total_bits"],
                        "degree_bpe": deg_stats["bits_per_edge"],
                        "motif_bpe": mot_stats["bits_per_edge"],
                        "relative_gain": gain,
                    }

                if gain < MEDIAN_GAIN_THRESHOLD or not fewer_bits:
                    failing_candidates.append(
                        ((prep_h.n, prep_h.m, holdout), holdout, node_list, edge_idx, dict(learned))
                    )

        if failing_candidates:
            failing_candidates.sort(key=lambda item: item[0])
            _, f_proj, f_nodes, f_edges, f_learned = failing_candidates[0]
            minimized_witness = minimize_failing_witness(f_proj, f_nodes, f_edges, f_learned)
            decode_checks_passed += 2
            decode_checks_expected += 2

    except (Exception, KeyboardInterrupt) as exc:
        error = f"{type(exc).__name__}: {exc}"
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0.0)

    elapsed = time.monotonic() - started
    _, peak_traced_final = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    max_rss_final = current_rss_bytes()

    skipped_projects = [p for p in expected_projects if p not in completed_projects]
    report["denominators"] = {
        "projects_expected": len(expected_projects),
        "projects_completed": len(completed_projects),
        "projects_skipped": len(skipped_projects),
        "skipped_project_names": skipped_projects,
        "rewired_controls_expected": rewired_expected,
        "rewired_controls_completed": rewired_completed,
        "rewired_controls_skipped": rewired_expected - rewired_completed,
        "exact_decode_verifications_expected": decode_checks_expected,
        "exact_decode_verifications_passed": decode_checks_passed,
    }
    report["runtime"] = {
        "wall_seconds": elapsed,
        "tracemalloc_peak_bytes": peak_traced_final,
        "max_rss_bytes": max_rss_final,
    }
    report["audits"] = audits_by_project
    report["holdouts"] = holdout_results
    report["witnesses"] = {
        "worst_holdout_project": worst_project_record,
        "minimized_failing_witness": minimized_witness,
    }
    report["error"] = error

    if completed_projects and len(completed_projects) == len(expected_projects):
        gains = [holdout_results[p]["relative_gain"] for p in expected_projects]
        deg_bpes = [holdout_results[p]["degree_baseline"]["bits_per_edge"] for p in expected_projects]
        mot_bpes = [holdout_results[p]["motif_dictionary"]["bits_per_edge"] for p in expected_projects]
        null_med_gains = [holdout_results[p]["rewired_controls"]["gain_median"] for p in expected_projects]
        n_fewer = sum(1 for p in expected_projects if holdout_results[p]["fewer_bits_than_baseline"])
        n_above_null = sum(
            1 for p in expected_projects if holdout_results[p]["rewired_controls"]["exceeds_null_q975"]
        )
        med_gain = statistics.median(gains)
        report["summary"] = {
            "projects_with_fewer_bits": n_fewer,
            "required_fewer_projects": REQUIRED_FEWER_PROJECTS,
            "median_relative_gain": med_gain,
            "mean_relative_gain": statistics.mean(gains),
            "required_median_gain": MEDIAN_GAIN_THRESHOLD,
            "mean_degree_bpe": statistics.mean(deg_bpes),
            "mean_motif_bpe": statistics.mean(mot_bpes),
            "median_rewired_null_gain": statistics.median(null_med_gains),
            "projects_exceeding_rewired_q975": n_above_null,
        }
    else:
        report["summary"] = None

    if error is not None or skipped_projects or rewired_completed != rewired_expected:
        report["verdict"] = "INCONCLUSIVE"
    else:
        assert report["summary"] is not None
        passes_count = report["summary"]["projects_with_fewer_bits"] >= REQUIRED_FEWER_PROJECTS
        passes_gain = report["summary"]["median_relative_gain"] >= MEDIAN_GAIN_THRESHOLD
        report["verdict"] = "PASS" if (passes_count and passes_gain) else "FAIL"

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "verdict": report["verdict"],
                "summary": report["summary"],
                "denominators": report["denominators"],
                "runtime": report["runtime"],
                "error": report["error"],
            }
        )
    )
    return 1 if report["verdict"] == "INCONCLUSIVE" else 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=HERE / "result.json",
        help="Path to write compact JSON verdict and metrics.",
    )
    args = parser.parse_args(argv)
    return run_benchmark(args.output)


if __name__ == "__main__":
    raise SystemExit(main())

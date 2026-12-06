#!/usr/bin/env python3
"""Shortcut laws for the diamond cycle quotient q (mathgraph-lgb).

(a) dq in {0, 1}; (b) dq == 0 iff local criterion L; (c) q(TC) == beta1(order complex).
Exhaustive over fixed-order labeled DAGs; see preregistration.md.
"""

import gzip
import hashlib
import importlib.util
import json
import os
import platform
import random
import resource
import subprocess
import sys
import time
from collections import Counter
from itertools import combinations
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("wkg29", HERE.parent / "wkg-29" / "run.py")
wkg29 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(wkg29)
quotient, oracle = wkg29.quotient, wkg29.oracle  # reused definition and GLMY oracle

PROTOCOL_SHA = "7c2ec379ed546c7fe187baf39806286fe540935e1a811f26c403a7db0d939966"
REPRODUCTION = 'MATHGRAPH_ARTIFACT_DIR="$(mktemp -d)" uv run python experiments/cloud50/wkg-29-law/run.py'
N_REQUIRED, N_ATTEMPT = 6, 7
SECONDS = 6600
MEMORY = 4 * 1024**3
SEED = 20261205
RELABEL_RATE = 0.01
LITERAL_MAX_N = 6
CAP = 2000


# --- GF(2) helpers (independent of wkg.29) --------------------------------

def reduce(basis, row):
    while row:
        pivot = row.bit_length() - 1
        if pivot not in basis:
            return row
        row ^= basis[pivot]
    return 0


def add(basis, row):
    row = reduce(basis, row)
    if row:
        basis[row.bit_length() - 1] = row
    return bool(row)


def rank(rows):
    basis = {}
    return sum(add(basis, r) for r in rows)


def bit(n, a, b):
    return 1 << (a * n + b)


def reach_masks(n, edges):
    """reach[u]: bitmask of vertices reachable from u by a path of length >= 1 (Warshall)."""
    r = [0] * n
    for a, b in edges:
        r[a] |= 1 << b
    for k in range(n):
        for i in range(n):
            if r[i] >> k & 1:
                r[i] |= r[k]
    return r


def adjacency(n, edges):
    ch, pa = [[] for _ in range(n)], [[] for _ in range(n)]
    for a, b in sorted(edges):
        ch[a].append(b)
        pa[b].append(a)
    return ch, pa


# --- (b) local criterion ---------------------------------------------------

def filled(n, edges):
    """Basis of B(G): transitive triangles and differences of 2-paths with non-adjacent ends."""
    ch, _ = adjacency(n, edges)
    basis, first = {}, {}
    for a in range(n):
        for b in ch[a]:
            for c in ch[b]:
                path = bit(n, a, b) | bit(n, b, c)
                if (a, c) in edges:
                    add(basis, path | bit(n, a, c))
                elif (a, c) in first:
                    add(basis, path ^ first[a, c])
                else:
                    first[a, c] = path
    return basis


def new_generators(n, edges, e):
    """N(G,e): triangles containing u->v and squares pairing a 2-path through u->v."""
    u, v = e
    aug = edges | {e}
    ch, pa = adjacency(n, aug)
    uv = bit(n, u, v)
    gens = []
    for x in ch[u]:
        if (x, v) in aug:                                   # u->x->v, chord u->v
            gens.append(uv | bit(n, u, x) | bit(n, x, v))
    for w in ch[v]:
        if (u, w) in aug:                                   # u->v->w, chord u->w
            gens.append(uv | bit(n, v, w) | bit(n, u, w))
        else:                                               # square u->v->w / u->x->w
            gens += [uv | bit(n, v, w) | bit(n, u, x) | bit(n, x, w)
                     for x in ch[u] if x != v and (x, w) in aug]
    for w in pa[u]:
        if (w, v) in aug:                                   # w->u->v, chord w->v
            gens.append(uv | bit(n, w, u) | bit(n, w, v))
        else:                                               # square w->u->v / w->y->v
            gens += [uv | bit(n, w, u) | bit(n, w, y) | bit(n, y, v)
                     for y in ch[w] if y != u and (y, v) in aug]
    return gens


def law(basis, gens):
    """(L, predicted dq). L: N nonempty and every g + g0 already filled. dq = 1 - rank_B(N)."""
    if not gens:
        return False, 1
    b, k = dict(basis), 0
    for g in gens[1:]:
        k += add(b, g ^ gens[0])
    return k == 0, -k


def literal(n, edges, e, basis, gens, reach):
    """S: some directed u~>v path P in G has e + P in B(G) + span N."""
    u, v = e
    b = dict(basis)
    for g in gens:
        add(b, g)
    ch, _ = adjacency(n, edges)
    stack = [(u, bit(n, u, v))]
    while stack:
        x, chain = stack.pop()
        for y in ch[x]:
            step = chain | bit(n, x, y)
            if y == v:
                if not reduce(b, step):
                    return True
            elif reach[y] >> v & 1:
                stack.append((y, step))
    return False


# --- (c) order complex, separate implementation ---------------------------

def order_complex_h1(n, reach):
    less = [(a, b) for a in range(n) for b in range(n) if reach[a] >> b & 1]
    index = {p: i for i, p in enumerate(less)}
    d1 = [(1 << a) | (1 << b) for a, b in less]
    d2 = [(1 << index[a, b]) | (1 << index[b, c]) | (1 << index[a, c])
          for a, b in less for c in range(n) if reach[b] >> c & 1]
    return len(less) - rank(d1) - rank(d2)


def closure_edges(n, reach):
    return frozenset((a, b) for a in range(n) for b in range(n) if reach[a] >> b & 1)


# --- Exhaustive scan --------------------------------------------------------

def case(n, edges, e, basis=None):
    """All per-shortcut values from scratch (used for witnesses, relabeling and tests)."""
    aug = edges | {e}
    basis = filled(n, edges) if basis is None else basis
    gens = new_generators(n, edges, e)
    ok, pred = law(basis, gens)
    return {"q0": quotient(n, edges), "q1": quotient(n, aug), "o0": oracle(n, edges),
            "o1": oracle(n, aug), "L": ok, "pred_dq": pred, "new_generators": len(gens)}


def better(old, key):
    return old is None or key < old["key"]


def scan(n, deadline, rng, state, rows, fails):
    pairs = list(combinations(range(n), 2))
    s = Counter()
    hist = Counter()
    tc = {}
    for mask in range(1 << len(pairs)):
        if time.monotonic() > deadline:
            return False, dict(s), hist
        edges = frozenset(p for i, p in enumerate(pairs) if mask >> i & 1)
        s["graphs"] += 1
        q0, o0 = quotient(n, edges), oracle(n, edges)
        s["graph_oracle_mismatch"] += q0 != o0
        reach = reach_masks(n, edges)
        key = tuple(reach)
        if key not in tc:
            t = closure_edges(n, reach)
            tq, to, h = quotient(n, t), oracle(n, t), order_complex_h1(n, reach)
            tc[key] = (tq, h)
            s["closures"] += 1
            s["tc_oracle_mismatch"] += tq != to
            if tq != h:
                s["c_fail"] += 1
                fail(fails, "c", n, {"edges": sorted(t), "q_tc": tq, "oracle_tc": to, "h1": h})
                k = (n, len(t), sorted(t), ())
                if better(state["c"], k):
                    state["c"] = {"key": k, "n": n, "edges": sorted(t), "q_tc": tq,
                                  "oracle_tc": to, "order_complex_h1": h, "verified": tq == to}
        tq, h = tc[key]
        basis = filled(n, edges)
        cuts = []
        for u in range(n):
            for v in range(n):
                if not reach[u] >> v & 1 or (u, v) in edges:
                    continue
                e = (u, v)
                aug = edges | {e}
                q1, o1 = quotient(n, aug), oracle(n, aug)
                dq = q1 - q0
                gens = new_generators(n, edges, e)
                ok, pred = law(basis, gens)
                s["shortcuts"] += 1
                s["aug_oracle_mismatch"] += q1 != o1
                hist[dq] += 1
                s["identity_mismatch"] += pred != dq
                verified = q0 == o0 and q1 == o1
                k = (n, len(edges), sorted(edges), e)
                info = {"n": n, "base_edges": sorted(edges), "shortcut": list(e), "q_before": q0,
                        "q_after": q1, "oracle_before": o0, "oracle_after": o1, "L": ok,
                        "predicted_dq": pred, "new_generators": len(gens), "verified": verified}
                if dq not in (0, 1):
                    s["a_fail"] += 1
                    fail(fails, "a", n, info)
                    if better(state["a"], k):
                        state["a"] = {"key": k, **info}
                if (dq == 0) != ok:
                    s["b_fail"] += 1
                    fail(fails, "b", n, info)
                    if better(state["b"], k):
                        state["b"] = {"key": k, **info}
                lit = None
                if n <= LITERAL_MAX_N:
                    lit = literal(n, edges, e, basis, gens, reach)
                    s["literal_checked"] += 1
                    for name, bad in (("dq0_but_not_S", dq == 0 and not lit),
                                      ("S_but_dq_nonzero", lit and dq != 0)):
                        if bad:
                            s[f"literal_{name}"] += 1
                            if better(state[name], k):
                                state[name] = {"key": k, **info, "S": lit}
                if rng.random() < RELABEL_RATE:
                    perm = list(range(n))
                    rng.shuffle(perm)
                    pe = frozenset((perm[a], perm[b]) for a, b in edges)
                    pc = case(n, pe, (perm[u], perm[v]))
                    s["relabel_sampled"] += 1
                    s["relabel_mismatch"] += (pc["q0"], pc["q1"], pc["L"]) != (q0, q1, ok)
                    s["relabel_h_mismatch"] += order_complex_h1(n, reach_masks(n, pe)) != h
                cuts.append([u, v, dq, int(ok), lit])
        if rows is not None:
            rows.write(json.dumps([n, mask, q0, tq, h, cuts]) + "\n")
    return True, dict(s), hist


def fail(fails, stmt, n, info):
    count = fails["counts"]
    count[stmt, n] += 1
    if count[stmt, n] <= CAP:
        fails["log"].write(json.dumps({"statement": stmt, **info}) + "\n")


# --- Main -------------------------------------------------------------------

def peak_rss():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == "darwin" else 1024)


def git_sha():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=HERE, text=True).strip()
    except Exception as error:  # noqa: BLE001
        return f"unavailable: {error}"


def verdict(stmt, witness, mismatches, complete):
    if witness and witness["verified"]:
        return "FALSIFIED"
    if witness or mismatches or not all(complete.get(n) for n in range(N_REQUIRED + 1)):
        return "INCONCLUSIVE"
    top = max(n for n in complete if complete[n] and all(complete.get(m) for m in range(n + 1)))
    return f"PASS (exhaustive through n={top})"


def main():
    started = time.monotonic()
    deadline = started + SECONDS
    try:
        resource.setrlimit(resource.RLIMIT_AS, (MEMORY, MEMORY))
        memory_cap = "RLIMIT_AS set"
    except (ValueError, OSError) as error:
        memory_cap = f"not enforced: {error}"
    protocol = hashlib.sha256((HERE / "preregistration.md").read_bytes()).hexdigest()
    if protocol != PROTOCOL_SHA:
        sys.exit(f"preregistration hash {protocol} != frozen {PROTOCOL_SHA}")
    artifacts = Path(os.environ.get("MATHGRAPH_ARTIFACT_DIR") or HERE / "artifacts")
    artifacts.mkdir(parents=True, exist_ok=True)

    rng = random.Random(SEED)
    state = dict.fromkeys(("a", "b", "c", "dq0_but_not_S", "S_but_dq_nonzero"))
    sizes, complete, errors = {}, {}, []
    with gzip.open(artifacts / "cases.jsonl.gz", "wt") as rows, \
            gzip.open(artifacts / "failures.jsonl.gz", "wt") as flog:
        fails = {"counts": Counter(), "log": flog}
        for n in range(N_ATTEMPT + 1):
            t0 = time.monotonic()
            done, stats, hist = scan(n, deadline, rng, state, rows if n <= N_REQUIRED else None, fails)
            complete[n] = done
            sizes[n] = {"complete": done, "seconds": round(time.monotonic() - t0, 1),
                        **stats, "dq_histogram": {str(k): hist[k] for k in sorted(hist)}}
            print(json.dumps({"n": n, **sizes[n]}), flush=True)
            if not done:
                errors.append(f"wall budget reached during n={n}; partial counts are descriptive")
                break

    total = Counter()
    for st in sizes.values():
        total.update({k: v for k, v in st.items() if isinstance(v, int) and not isinstance(v, bool)})
    ab_mism = total["graph_oracle_mismatch"] + total["aug_oracle_mismatch"] + total["relabel_mismatch"]
    c_mism = total["tc_oracle_mismatch"] + total["relabel_h_mismatch"]
    for w in state.values():
        if w:
            w.pop("key")
    statements = {
        "a": {"statement": "dq in {0,+1} for every DAG and transitive shortcut",
              "verdict": verdict("a", state["a"], ab_mism, complete), "counterexamples": total["a_fail"],
              "minimal_witness": state["a"]},
        "b": {"statement": "dq == 0 iff L: N(G,e) nonempty and all pairwise sums of N lie in B(G)",
              "verdict": verdict("b", state["b"], ab_mism, complete), "counterexamples": total["b_fail"],
              "minimal_witness": state["b"]},
        "c": {"statement": "q(TC(G)) == beta1(order complex of reachability poset)",
              "verdict": verdict("c", state["c"], c_mism, complete), "counterexamples": total["c_fail"],
              "minimal_witness": state["c"]},
    }
    witnesses = {"a": state["a"], "b": state["b"], "c": state["c"],
                 "literal_dq0_but_not_S": state["dq0_but_not_S"],
                 "literal_S_but_dq_nonzero": state["S_but_dq_nonzero"]}
    result = {
        "bead": "mathgraph-lgb",
        "statements": statements,
        "secondary": {
            "identity_dq_equals_1_minus_rank_B_N": {"mismatches": total["identity_mismatch"],
                                                     "cases": total["shortcuts"]},
            "literal_b_reading_S": {"max_n": LITERAL_MAX_N, "checked": total["literal_checked"],
                                    "dq0_but_not_S": total["literal_dq0_but_not_S"],
                                    "S_but_dq_nonzero": total["literal_S_but_dq_nonzero"],
                                    "minimal_dq0_but_not_S": state["dq0_but_not_S"],
                                    "minimal_S_but_dq_nonzero": state["S_but_dq_nonzero"]},
        },
        "checks": {"graph_oracle_mismatch": total["graph_oracle_mismatch"],
                   "aug_oracle_mismatch": total["aug_oracle_mismatch"],
                   "tc_oracle_mismatch": total["tc_oracle_mismatch"],
                   "relabel_sampled": total["relabel_sampled"],
                   "relabel_mismatch": total["relabel_mismatch"],
                   "relabel_h_mismatch": total["relabel_h_mismatch"]},
        "sizes": sizes,
        "settings": {"n_required": N_REQUIRED, "n_attempt": N_ATTEMPT, "wall_seconds": SECONDS,
                     "memory_bytes": MEMORY, "memory_cap": memory_cap, "relabel_seed": SEED,
                     "relabel_rate": RELABEL_RATE, "literal_max_n": LITERAL_MAX_N,
                     "failure_log_cap": CAP},
        "errors": errors,
        "provenance": {"checkout": git_sha(), "protocol_sha256": protocol,
                       "run_py_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                       "wkg29_run_py_sha256": hashlib.sha256(
                           (HERE.parent / "wkg-29" / "run.py").read_bytes()).hexdigest(),
                       "python": sys.version, "platform": platform.platform(),
                       "packages": "stdlib only", "reproduction": REPRODUCTION,
                       "artifacts": str(artifacts),
                       "elapsed_seconds": round(time.monotonic() - started, 1),
                       "peak_rss_bytes": peak_rss()},
    }
    text = json.dumps(result, indent=1) + "\n"
    (HERE / "result.json").write_text(text)
    (artifacts / "result.json").write_text(text)
    (artifacts / "witnesses.json").write_text(json.dumps(witnesses, indent=1) + "\n")
    print(json.dumps({k: v["verdict"] for k, v in statements.items()}))


if __name__ == "__main__":
    main()

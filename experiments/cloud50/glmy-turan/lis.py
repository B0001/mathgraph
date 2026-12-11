#!/usr/bin/env python3
"""GLMY beta_1 of locally in-semicomplete and semicomplete digraphs (mathgraph-t1ez).

T  every tournament, 3 <= n <= 9, and S every semicomplete digraph, 3 <= n <= 7:
   beta_1 in {0, 1}, GF(2) = GF(3), beta_1 = kappa, and beta_1 = 1 iff round_quotient (Theorem S).
L  every connected LiS digraph, 2 <= n <= 6, digons allowed; O every connected oriented LiS digraph, n = 7;
   R seeded random connected LiS digraphs with digons, n = 7, 8, 9: beta_1 <= 1 (Theorem L) and its lemmas.
See sandbox-handoffs/mathgraph-t1ez-prereg.md.
"""

import argparse
import itertools
import json
import platform
import random
import resource
import shutil
import subprocess
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import run  # betti, link_classes, induced_c3_triple, require, keep, sha, git_sha, peak_rss

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PREREG = ROOT / "sandbox-handoffs" / "mathgraph-t1ez-prereg.md"
PROTOCOL_SHA = "1c2156c085f29b8af9c394c8add42689e34bc088b31ebc5c19f1c567c66e4769"
RESULT = ROOT / "results" / "mathgraph-t1ez.json"
GENTOURNG = shutil.which("gentourng")
PRIMES = (2, 3)
PROCS = 8
SECONDS = 4 * 3600
A000568 = {3: 2, 4: 4, 5: 12, 6: 56, 7: 456, 8: 6880, 9: 191536}  # tournaments
A001174 = {3: 7, 4: 42, 5: 582, 6: 21480, 7: 2142288}  # oriented graphs = semicomplete digraphs (digon <-> non-edge)
A003085 = {2: 2, 3: 13, 4: 199, 5: 9364, 6: 1530843}  # weakly connected digraphs
A086345 = {7: 2120098}  # weakly connected oriented graphs
RANDOM_NS, RANDOM_COUNT, RANDOM_CHUNK = (7, 8, 9), 20000, 1000
SEED = 10 ** 6  # sample i at n uses random.Random(SEED * n + i): disjoint per n, as random_lis(n + 1, s) extends random_lis(n, s)


# ---------------------------------------------------------------- predicates

def adjacency(n, arcs):
    out, inn = [set() for _ in range(n)], [set() for _ in range(n)]
    for a, b in arcs:
        out[a].add(b)
        inn[b].add(a)
    return out, inn


def is_lis(n, arcs):
    """Locally in-semicomplete: any two in-neighbours of a vertex are adjacent."""
    A = set(arcs)
    _, inn = adjacency(n, arcs)
    return all((x, y) in A or (y, x) in A for v in range(n) for x, y in itertools.combinations(sorted(inn[v]), 2))


def reach(nbrs, s):
    seen, stack = {s}, [s]
    while stack:
        for y in nbrs[stack.pop()]:
            if y not in seen:
                seen.add(y)
                stack.append(y)
    return seen


def strong_components(n, arcs):
    out, inn = adjacency(n, arcs)
    comps, done = [], set()
    for v in range(n):
        if v not in done:
            comp = frozenset(reach(out, v) & reach(inn, v))
            comps.append(comp)
            done |= comp
    return comps


def initial_components(n, arcs):
    """Strong components with no arc entering from outside."""
    _, inn = adjacency(n, arcs)
    return [c for c in strong_components(n, arcs) if all(inn[v] <= c for v in c)]


def is_strong(n, arcs):
    return len(strong_components(n, arcs)) == 1


def is_dicycle(n, arcs):
    """A directed cycle of length >= 3: strong with exactly n arcs."""
    return n >= 3 and len(arcs) == n and is_strong(n, arcs)


def hamiltonian(n, arcs):
    """Directed Hamiltonian cycle, by subset DP over paths starting at vertex 0 (n >= 2)."""
    out, _ = adjacency(n, arcs)
    ends = [0] * (1 << n)  # ends[mask]: bitmask of last vertices of paths from 0 that cover mask
    ends[1] = 1
    for mask in range(1, 1 << n, 2):
        for v in range(n):
            if ends[mask] >> v & 1:
                for w in out[v]:
                    if not mask >> w & 1:
                        ends[mask | 1 << w] |= 1 << w
    full = (1 << n) - 1
    return any(ends[full] >> v & 1 and 0 in out[v] for v in range(n))


def induced(n, arcs, keep_vertices):
    label = {v: i for i, v in enumerate(sorted(keep_vertices))}
    return len(label), [(label[a], label[b]) for a, b in arcs if a in label and b in label]


def kappa(n, arcs):
    """Theorem S formula for semicomplete digraphs: components of 'share an arc' on induced C3s
    that contain no killed member. X is killed when some w makes X the only induced C3 face of X + w."""
    A = set(arcs)
    c3 = [t for t in itertools.combinations(range(n), 3) if run.induced_c3_triple(A, *t)]
    is_c3 = set(c3)
    parent = {t: t for t in c3}

    def find(t):
        while parent[t] != t:
            parent[t] = parent[parent[t]]
            t = parent[t]
        return t

    by_pair = {}
    for t in c3:
        for pair in itertools.combinations(t, 2):
            by_pair.setdefault(pair, []).append(t)
    for ts in by_pair.values():
        for t in ts[1:]:
            parent[find(t)] = find(ts[0])

    def killed(t):
        return any(not any(tuple(sorted(pair + (w,))) in is_c3 for pair in itertools.combinations(t, 2))
                   for w in range(n) if w not in t)

    roots = {find(t) for t in c3}
    dead = {find(t) for t in c3 if killed(t)}
    return len(roots - dead)


def relation(A, z, a):
    return (z, a) in A, (a, z) in A


def is_module(n, A, M):
    return all(len({relation(A, z, a) for a in M}) == 1 for z in range(n) if z not in M)


def module_closure(n, A, M):
    """Smallest module containing M."""
    M = set(M)
    grew = True
    while grew:
        grew = False
        for z in range(n):
            if z not in M and len({relation(A, z, a) for a in M}) > 1:
                M.add(z)
                grew = True
    return M


def has_cyclic_triple(out, S):
    return any((a in out[b] and b in out[c] and c in out[a]) or (b in out[a] and c in out[b] and a in out[c])
               for a, b, c in itertools.combinations(sorted(S), 3))


def locally_transitive(out):
    """Tournament given by out-sets: no out- or in-neighbourhood contains a cyclic triple."""
    m = len(out)
    return not any(has_cyclic_triple(out, out[r]) or has_cyclic_triple(out, {s for s in range(m) if r in out[s]})
                   for r in range(m))


def round_quotient(n, arcs):
    """Theorem S's condition, computed from modules rather than from the proof's C3 relation: G strong;
    x ~ y iff the smallest module containing x and y is not all of V; the ~-classes are modules, at
    least 3 of them, joined by single arcs; the quotient tournament is strong and locally transitive."""
    if n < 3 or not is_strong(n, arcs):
        return False
    A = set(arcs)
    cls = {x: frozenset([x] + [y for y in range(n) if y != x and len(module_closure(n, A, {x, y})) < n])
           for x in range(n)}
    classes = sorted(set(cls.values()), key=min)
    if any(cls[y] != c for c in classes for y in c) or len(classes) < 3:
        return False
    if not all(is_module(n, A, c) for c in classes):
        return False
    out = [set() for _ in classes]
    for i, j in itertools.combinations(range(len(classes)), 2):
        forward, backward = relation(A, min(classes[i]), min(classes[j]))
        if forward == backward:
            return False
        out[i if forward else j].add(j if forward else i)
    q = [(a, b) for a in range(len(out)) for b in out[a]]
    return is_strong(len(out), q) and locally_transitive(out)


def random_lis(n, rng):
    """Connected LiS digraph with digons: add vertices one at a time and redraw a vertex's arcs until the
    digraph stays LiS and the vertex has a neighbour. Arc density d ~ U(0.2, 0.8) per sample; an adjacent
    pair is new->old, old->new or a digon with probabilities 0.4, 0.4, 0.2."""
    d = rng.uniform(0.2, 0.8)
    arcs = []
    for v in range(1, n):
        while True:
            new = []
            for u in range(v):
                if rng.random() < d:
                    r = rng.random()
                    if r < 0.6:
                        new.append((v, u))
                    if r >= 0.4:
                        new.append((u, v))
            if new and is_lis(v + 1, arcs + new):
                arcs += new
                break
    return arcs


# ---------------------------------------------------------------- per-graph checks

def betti1(n, arcs):
    b = run.betti(n, arcs, PRIMES, kmax=1)
    return {p: b[p][1] for p in PRIMES}


def check_semicomplete(n, arcs, s):
    """H1. Every check is a statement of Theorem S."""
    b1, k, r = betti1(n, arcs), kappa(n, arcs), round_quotient(n, arcs)
    s["ones"] += b1[2] == 1
    s["round"] += r
    if any(b1[p] not in (0, 1) for p in PRIMES) or b1[2] != b1[3] or b1[2] != k or (b1[2] == 1) != r:
        run.keep(s["violations_H1"], {"arcs": arcs, "beta1": b1, "kappa": k, "round_quotient": r})


def check_lis(n, arcs, s):
    """H2 (beta_1 <= 1) and H3 (the lemmas of Theorem L) on a connected LiS digraph."""
    b1 = betti1(n, arcs)
    s["lis"] += 1
    s["ones"] += b1[2] == 1
    if any(b1[p] > 1 for p in PRIMES):
        run.keep(s["violations_H2"], {"arcs": arcs, "beta1": b1})
    if b1[2] != b1[3]:
        s["field_diff"] += 1
        run.keep(s["field_diff_examples"], {"arcs": arcs, "beta1": b1})
    initial = initial_components(n, arcs)
    if len(initial) != 1:
        run.keep(s["violations_H3"], {"lemma": "unique initial component", "arcs": arcs})
        return
    d1 = initial[0]
    if len(d1) < n:
        sub = betti1(*induced(n, arcs, d1))
        s["reduction_strict"] += sub[2] > b1[2]
        if any(b1[p] > sub[p] for p in PRIMES):
            run.keep(s["violations_H3"], {"lemma": "beta1(G) <= beta1(G[D1])", "arcs": arcs, "beta1": b1,
                                         "beta1_D1": sub, "D1": sorted(d1)})
        check_strong(*induced(n, arcs, d1), s, {"arcs": arcs, "D1": sorted(d1)})
        return
    s["strong"] += 1
    check_strong(n, arcs, s, {"arcs": arcs})


def check_strong(n, arcs, s, witness):
    """Lemmas (c) and (d) on a strong LiS digraph: G itself, or G[D1] when G is not strong."""
    if n >= 2 and not hamiltonian(n, arcs):
        run.keep(s["violations_H3"], {"lemma": "strong => Hamiltonian", **witness})
    if n >= 2 and not is_dicycle(n, arcs) and min(run.link_classes(n, arcs, u) for u in range(n)) != 1:
        run.keep(s["violations_H3"], {"lemma": "strong non-cycle => some c_u = 1", **witness})


# ---------------------------------------------------------------- enumeration

STAGES = {  # stage: (source(n, part, parts), check, filter LiS)
    "T": (lambda n, part, parts: tournaments(n, part, parts), check_semicomplete, False),
    "S": (lambda n, part, parts: stream(n, [f"-d{n - 1}"], [], part, parts), check_semicomplete, False),
    "L": (lambda n, part, parts: stream(n, ["-c"], [], part, parts), check_lis, True),
    "O": (lambda n, part, parts: stream(n, ["-c"], ["-o"], part, parts), check_lis, True),
}
LIST_KEYS = ("violations_H1", "violations_H2", "violations_H3", "field_diff_examples")


def summary(stage, n):
    return {"stage": stage, "n": n, "count": 0, "lis": 0, "ones": 0, "round": 0, "strong": 0, "field_diff": 0,
            "reduction_strict": 0, "timeout": False, **{key: [] for key in LIST_KEYS}}


def stream(n, geng_flags, directg_flags, part, parts):
    """One part (directg -s) of geng | directg -T. run.stream cannot pass -c, -d or -o."""
    geng = subprocess.Popen([run.GENG, "-q", *geng_flags, str(n)], stdout=subprocess.PIPE)
    dig = subprocess.Popen([run.DIRECTG, "-q", "-T", *directg_flags, f"-s{part}/{parts}"],
                           stdin=geng.stdout, stdout=subprocess.PIPE, text=True)
    geng.stdout.close()
    for line in dig.stdout:
        t = list(map(int, line.split()))
        yield [(t[2 + 2 * i], t[3 + 2 * i]) for i in range(t[1])]
    run.require(dig.wait() == 0 and geng.wait() == 0, f"nauty failed: n={n} {geng_flags} {directg_flags} {part}")


def tournaments(n, part, parts):
    """One part (res/mod) of nauty gentourng. Each line is the upper triangle row by row; '1' at (i, j) is i -> j.
    directg -o on K_n needs over an hour of CPU at n = 9, while gentourng takes 0.03 s."""
    gen = subprocess.Popen([GENTOURNG, "-q", str(n), f"{part}/{parts}"], stdout=subprocess.PIPE, text=True)
    pairs = list(itertools.combinations(range(n), 2))
    for line in gen.stdout:
        bits = line.strip()
        run.require(len(bits) == len(pairs), f"gentourng line of length {len(bits)} at n={n}")
        yield [(i, j) if b == "1" else (j, i) for (i, j), b in zip(pairs, bits)]
    run.require(gen.wait() == 0, f"gentourng failed: n={n} {part}/{parts}")


def job(spec):
    stage, n, part, parts, deadline = spec
    s = summary(stage, n)
    if stage == "R":
        for i in range(part * RANDOM_CHUNK, (part + 1) * RANDOM_CHUNK):
            if time.time() > deadline:
                s["timeout"] = True
                break
            s["count"] += 1
            check_lis(n, random_lis(n, random.Random(SEED * n + i)), s)
        return s
    source, check, filter_lis = STAGES[stage]
    for arcs in source(n, part, parts):
        if time.time() > deadline:
            s["timeout"] = True
            break
        s["count"] += 1
        if not filter_lis:
            check(n, arcs, s)
        elif is_lis(n, arcs):
            check(n, arcs, s)
    return s


def merge(parts):
    out = summary(parts[0]["stage"], parts[0]["n"])
    for part in parts:
        for key, value in part.items():
            if key in LIST_KEYS:
                out[key] = (out[key] + value)[:run.WITNESSES]
            elif key == "timeout":
                out[key] = out[key] or value
            elif key not in ("stage", "n"):
                out[key] += value
    return out


def plan(domains, deadline):
    """domains: [(stage, n, parts)]. Random stages split into RANDOM_CHUNK-sized seed ranges."""
    return [(stage, n, part, parts, deadline) for stage, n, parts in domains for part in range(parts)]


def run_domains(domains, deadline):
    by = {(stage, n): [] for stage, n, _ in domains}
    with Pool(PROCS) as pool:
        for part in pool.imap_unordered(job, plan(domains, deadline)):
            by[(part["stage"], part["n"])].append(part)
    return {key: merge(value) for key, value in by.items()}


def verdict(per, expected, violation_keys, label):
    """FALSIFIED on any violation; else PASS when counts match and nothing timed out; else INCONCLUSIVE."""
    if any(per[key][v] for key in per for v in violation_keys):
        return "FALSIFIED"
    counts_ok = all(per[key]["count"] == expected[key] for key in expected)
    if any(per[key]["timeout"] for key in per) or not counts_ok:
        return "INCONCLUSIVE"
    return f"PASS ({label})"


def scored_domains(pilot):
    """The pilot runs only domains already inspected during exploration."""
    if pilot:
        return [("T", n, 1) for n in range(3, 9)] + [("S", n, 4) for n in range(3, 7)] + \
               [("L", n, 8) for n in range(2, 6)]
    # gentourng res/mod emits everything in every part for n <= 5, so T is split only at n = 9
    return [("T", n, 8 if n == 9 else 1) for n in range(3, 10)] + \
           [("S", n, 8 if n == 7 else 4) for n in range(3, 8)] + \
           [("L", n, 8 if n == 6 else 4) for n in range(2, 7)] + [("O", 7, 8)] + \
           [("R", n, RANDOM_COUNT // RANDOM_CHUNK) for n in RANDOM_NS]


def score(per, pilot):
    sub = lambda stage: {n: per[(st, n)] for st, n in per if st == stage}  # noqa: E731
    expected = {"T": A000568, "S": A001174, "L": A003085, "O": A086345, "R": dict.fromkeys(RANDOM_NS, RANDOM_COUNT)}
    verdicts = {}
    for stage, keys, label in (("T", ["violations_H1"], "proof; exhaustive over tournaments 3 <= n <= {}"),
                               ("S", ["violations_H1"], "proof; exhaustive over semicomplete digraphs 3 <= n <= {}"),
                               ("L", ["violations_H2", "violations_H3"],
                                "proof; exhaustive over connected LiS digraphs 2 <= n <= {}"),
                               ("O", ["violations_H2", "violations_H3"],
                                "proof; exhaustive over connected oriented LiS digraphs n = {}"),
                               ("R", ["violations_H2", "violations_H3"],
                                "proof; empirical, seeded random LiS digraphs n <= {}")):
        part = sub(stage)
        if part:
            want = {n: expected[stage][n] for n in part} if stage in expected else {}
            verdicts[stage] = verdict({n: part[n] for n in part}, want, keys, label.format(max(part)))
    return {"verdicts": verdicts,
            "per_domain": {f"{stage}{n}": per[(stage, n)] for stage, n in sorted(per)},
            "oeis": {"A000568": A000568, "A001174": A001174, "A003085": A003085, "A086345": A086345}}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pilot", action="store_true", help="time already-inspected domains; writes nothing")
    args = parser.parse_args()
    run.require(run.GENG and run.DIRECTG and GENTOURNG, "nauty geng/directg/gentourng not on PATH")
    deadline, started = time.time() + SECONDS, time.monotonic()
    if args.pilot:
        out = score(run_domains(scored_domains(True), deadline), True)
        print(json.dumps({"verdicts": out["verdicts"], "seconds": round(time.monotonic() - started, 1),
                          "counts": {k: v["count"] for k, v in out["per_domain"].items()}}), flush=True)
        return
    protocol = run.sha(PREREG)
    if protocol != PROTOCOL_SHA:
        sys.exit(f"preregistration hash {protocol} != frozen {PROTOCOL_SHA}")
    run.require(not RESULT.exists(), f"{RESULT} exists: refusing to overwrite a scored result")
    result = {"bead": "mathgraph-t1ez",
              "statement": "GLMY regular path homology, GF(2) and GF(3). Theorem L: connected locally in- (or out-) "
                           "semicomplete digraphs have beta1 <= 1. Theorem S: semicomplete digraphs have beta1 in "
                           "{0,1}, field-independent, = kappa, and = 1 iff G = R[G_1..G_m] with R a strong locally "
                           "transitive tournament on m >= 3 vertices."}
    result.update(score(run_domains(scored_domains(False), deadline), False))
    result["settings"] = {"primes": PRIMES, "processes": PROCS, "wall_seconds": SECONDS,
                          "witness_cap": run.WITNESSES, "domains": scored_domains(False),
                          "random": {"ns": RANDOM_NS, "count_per_n": RANDOM_COUNT,
                                     "seed": "random.Random(10**6 * n + i), i < count"}}
    result["provenance"] = {
        "checkout": run.git_sha(), "protocol_sha256": protocol, "lis_py_sha256": run.sha(__file__),
        "run_py_sha256": run.sha(HERE / "run.py"),
        "nauty": {"geng": run.GENG, "geng_sha256": run.sha(Path(run.GENG).resolve()), "directg": run.DIRECTG,
                  "directg_sha256": run.sha(Path(run.DIRECTG).resolve()), "gentourng": GENTOURNG,
                  "gentourng_sha256": run.sha(Path(GENTOURNG).resolve()),
                  "version": Path(run.GENG).resolve().parts[-3]},
        "python": sys.version, "platform": platform.platform(), "packages": "stdlib only",
        "reproduction": "uv run python experiments/cloud50/glmy-turan/lis.py",
        "elapsed_seconds": round(time.monotonic() - started, 1), "peak_rss_bytes_driver": run.peak_rss(),
        "peak_rss_bytes_children": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
        * (1 if sys.platform == "darwin" else 1024)}
    RESULT.write_text(json.dumps(result, indent=1, default=str) + "\n")
    print(json.dumps(result["verdicts"]), flush=True)


if __name__ == "__main__":
    main()

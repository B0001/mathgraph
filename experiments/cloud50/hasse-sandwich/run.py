#!/usr/bin/env python3
"""Hasse sandwich for GLMY beta1 (mathgraph-1k1v), exhaustive over posets with n <= 7.

beta1(Delta(P)) <= beta1_GLMY(Hasse(P)) <= beta1(Delta(P)) + sum_{a<b} (c*(a,b) - 1).
See sandbox-handoffs/mathgraph-1k1v-prereg.md.
"""

import hashlib
import importlib.util
import json
import platform
import resource
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
_spec = importlib.util.spec_from_file_location("wkg29law", HERE.parent / "wkg-29-law" / "run.py")
law = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(law)
oracle, quotient = law.wkg29.oracle, law.wkg29.quotient  # GLMY oracle and square quotient
order_complex_h1 = law.order_complex_h1                   # explicit-chain beta1(Delta(P))

PREREG = ROOT / "sandbox-handoffs" / "mathgraph-1k1v-prereg.md"
PROTOCOL_SHA = "524bfb4584bd48f8c1139c4fe3ee3f76386873550d98135187214b2fc74bc480"
RESULT = ROOT / "results" / "mathgraph-1k1v.json"
N_MAX = 7
EXPECTED = [1, 1, 2, 7, 40, 357, 4824, 96428]  # OEIS A006455, naturally labeled posets
SECONDS = 3600
MEMORY = 4 * 1024**3


def posets(n):
    """Every naturally labeled poset on 0..n-1 once, as down[v] = mask of elements below v."""
    if n == 0:
        yield ()
        return
    for down in posets(n - 1):
        for ideal in range(1 << (n - 1)):
            # ideal must be down-closed: x in ideal implies down[x] subset of ideal
            if all(not (ideal >> x & 1) or down[x] & ~ideal == 0 for x in range(n - 1)):
                yield down + (ideal,)


def up_masks(down):
    n = len(down)
    return [sum(1 << b for b in range(n) if down[b] >> a & 1) for a in range(n)]


def hasse(down):
    """Cover pairs a<.b: a < b with no c strictly between."""
    return frozenset((a, b) for b, db in enumerate(down) for a in range(len(down))
                     if db >> a & 1 and not any(db >> c & 1 and down[c] >> a & 1 for c in range(len(down))))


def c_star(down, up, covers, a, b):
    """Comparability components of (a,b), with components holding some a<.w<.b merged."""
    inner = [x for x in range(len(down)) if up[a] >> x & 1 and down[b] >> x & 1]
    parent = {x: x for x in inner}

    def find(x):
        while parent[x] != x:
            x = parent[x]
        return x

    for x in inner:
        for y in inner:
            if down[y] >> x & 1:
                parent[find(x)] = find(y)
    mids = [w for w in inner if (a, w) in covers and (w, b) in covers]
    for w in mids[1:]:
        parent[find(w)] = find(mids[0])
    return len({find(x) for x in inner})


def evaluate(down):
    n, up = len(down), up_masks(down)
    covers = hasse(down)
    glmy, quot = oracle(n, covers), quotient(n, covers)
    lower = order_complex_h1(n, up)
    excess = sum(c_star(down, up, covers, a, b) - 1
                 for a in range(n) for b in range(n)
                 if up[a] >> b & 1 and up[a] & down[b])
    return {"glmy": glmy, "quotient": quot, "order_beta1": lower, "upper": lower + excess,
            "covers": covers}


def relations(down):
    return sorted((a, b) for b, db in enumerate(down) for a in range(len(down)) if db >> a & 1)


def order(info):
    return info["n"], info["relations"]


def git_sha():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=HERE, text=True).strip()
    except Exception as error:  # noqa: BLE001
        return f"unavailable: {error}"


def main():
    started = time.monotonic()
    try:
        resource.setrlimit(resource.RLIMIT_AS, (MEMORY, MEMORY))
        memory_cap = "RLIMIT_AS set"
    except (ValueError, OSError) as error:
        memory_cap = f"not enforced: {error}"
    protocol = hashlib.sha256(PREREG.read_bytes()).hexdigest()
    if protocol != PROTOCOL_SHA:
        sys.exit(f"preregistration hash {protocol} != frozen {PROTOCOL_SHA}")

    counts, slack, tally = [], Counter(), Counter()
    violation = strict = None
    complete = True
    for n in range(N_MAX + 1):
        t0, k = time.monotonic(), 0
        for down in posets(n):
            if time.monotonic() - started > SECONDS:
                complete = False
                break
            k += 1
            r = evaluate(down)
            if r["glmy"] != r["quotient"]:
                tally["oracle_mismatch"] += 1
                continue
            ok = r["order_beta1"] <= r["glmy"] <= r["upper"]
            tally["equal_lower"] += r["glmy"] == r["order_beta1"]
            tally["tight_upper"] += r["glmy"] == r["upper"]
            slack[r["upper"] - r["glmy"]] += 1
            info = {"n": n, "relations": relations(down), "hasse_edges": sorted(r["covers"]),
                    **{key: r[key] for key in ("glmy", "quotient", "order_beta1", "upper")}}
            if not ok:
                tally["violations"] += 1
                violation = min(violation or info, info, key=order)
            elif r["upper"] > r["glmy"]:
                strict = min(strict or info, info, key=order)
        counts.append(k)
        print(json.dumps({"n": n, "posets": k, "seconds": round(time.monotonic() - t0, 1)}), flush=True)
        if not complete:
            break

    if violation:
        verdict = "FALSIFIED"
    elif tally["oracle_mismatch"] or counts != EXPECTED or not complete:
        verdict = "INCONCLUSIVE"
    else:
        verdict = f"PASS (exhaustive through n={N_MAX})"
    result = {
        "bead": "mathgraph-1k1v",
        "statement": "beta1(Delta(P)) <= beta1_GLMY(Hasse(P)) <= beta1(Delta(P)) + sum_{a<b,(a,b) nonempty}"
                     " (c*(a,b) - 1), GF(2), every poset with n <= 7",
        "verdict": verdict,
        "counts": {"posets_by_n": counts, "expected_by_n": EXPECTED, **tally},
        "slack_histogram": {str(s): slack[s] for s in sorted(slack)},
        "minimal_violation": violation,
        "minimal_strict_upper": strict,
        "settings": {"n_max": N_MAX, "wall_seconds": SECONDS, "memory_bytes": MEMORY,
                     "memory_cap": memory_cap},
        "provenance": {"checkout": git_sha(), "protocol_sha256": protocol,
                       "run_py_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                       "wkg29_law_run_py_sha256": hashlib.sha256(
                           (HERE.parent / "wkg-29-law" / "run.py").read_bytes()).hexdigest(),
                       "wkg29_run_py_sha256": hashlib.sha256(
                           (HERE.parent / "wkg-29" / "run.py").read_bytes()).hexdigest(),
                       "python": sys.version, "platform": platform.platform(),
                       "packages": "stdlib only",
                       "reproduction": "uv run python experiments/cloud50/hasse-sandwich/run.py",
                       "elapsed_seconds": round(time.monotonic() - started, 1),
                       "peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
                       * (1 if sys.platform == "darwin" else 1024)},
    }
    RESULT.write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps({"verdict": verdict, "counts": counts, **tally}))


if __name__ == "__main__":
    main()

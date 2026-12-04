#!/usr/bin/env python3
"""Exact three-extension SAT test of the wkg.6 5+5 witness (mathgraph-q8f).

Each input is a labeled height-two poset with bottoms 0..n-1, tops n..2n-1,
and a_i < b_j exactly when row-major bit i*n+j is set, as in wkg-06/search.py.
For each input the script runs one Glucose 4 call on the realizer encoding
with three orders. A SAT model must decode to three linear extensions whose
intersection is the input relation. An UNSAT answer counts only when an
in-process DRUP checker accepts the solver's proof.
"""

import argparse
from collections import Counter
import hashlib
from itertools import permutations
import json
from pathlib import Path
import platform
import resource
import signal
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "wkg-06"))
from search import Family, bit, relations, verify  # noqa: E402

ORDERS = 3
WALL_SECONDS = 600
ADDRESS_SPACE = 4 * 1024**3


def standard_mask(n):
    return sum(bit(n, a, b) for a in range(n) for b in range(n) if a != b)


# (name, n, mask, expected solver answer); the witness has no expectation.
INPUTS = [
    ("control_mask_379", 4, 379, "SAT"),
    ("control_standard_3", 3, standard_mask(3), "SAT"),
    ("control_standard_4", 4, standard_mask(4), "UNSAT"),
    ("witness_2463789", 5, 2463789, None),
]


def encode(size, edges, k):
    """CNF whose models are k linear extensions realizing `edges` exactly."""
    var = {}
    for o in range(k):
        for i in range(size):
            for j in range(i + 1, size):
                var[o, i, j] = len(var) + 1

    def lt(o, i, j):
        return var[o, i, j] if i < j else -var[o, j, i]

    clauses = [[-lt(o, i, j), -lt(o, j, l), lt(o, i, l)]
               for o in range(k) for i, j, l in permutations(range(size), 3)]
    clauses += [[lt(o, u, v)] for o in range(k) for u, v in edges]
    for u in range(size):
        for v in range(u + 1, size):
            if (u, v) not in edges and (v, u) not in edges:
                clauses.append([lt(o, u, v) for o in range(k)])
                clauses.append([lt(o, v, u) for o in range(k)])
    return var, clauses


def decode(size, var, model, k):
    true = {lit for lit in model if lit > 0}
    orders = []
    for o in range(k):
        below = Counter()
        for i in range(size):
            for j in range(i + 1, size):
                below[j if var[o, i, j] in true else i] += 1
        orders.append(sorted(range(size), key=lambda x: below[x]))
    return orders


def rup(db, lemma):
    """True when unit propagation from the negated lemma reaches a conflict."""
    # ponytail: full-scan propagation, O(clauses x passes) per lemma. Fine for
    # these few-thousand-clause inputs; use drat-trim for large proofs.
    true = {-lit for lit in lemma}
    if any(-lit in true for lit in true):
        return True
    changed = True
    while changed:
        changed = False
        for clause in db:
            open_lits = []
            for lit in clause:
                if lit in true:
                    break
                if -lit not in true:
                    open_lits.append(lit)
            else:
                if not open_lits:
                    return True
                if len(open_lits) == 1:
                    true.add(open_lits[0])
                    changed = True
    return False


def check_drup(clauses, proof):
    """Forward DRUP check: every lemma is RUP and the empty clause follows."""
    db = Counter(tuple(sorted(set(c))) for c in clauses)
    for line in proof:
        tokens = line.split()
        delete = tokens[0] == "d"
        lits = [int(t) for t in tokens[delete:]]
        if lits[-1] != 0:
            return False
        clause = tuple(sorted(set(lits[:-1])))
        if delete:
            # ponytail: deleting only weakens the database, so it stays sound.
            if db[clause]:
                db[clause] -= 1
            continue
        if not rup([c for c, m in db.items() if m], clause):
            return False
        if not clause:
            return True
        db[clause] += 1
    return rup([c for c, m in db.items() if m], ())


def sha256(text):
    return hashlib.sha256(text.encode()).hexdigest()


def run_input(name, n, mask, expected, evidence):
    from pysat.solvers import Glucose4

    size = 2 * n
    edges = set(relations(n, mask))
    lower_bound = Family(n).oracle(mask)
    var, clauses = encode(size, edges, ORDERS)
    cnf = "".join(" ".join(map(str, c)) + " 0\n" for c in clauses)
    row = {"name": name, "n": n, "mask": mask, "relations": sorted(edges),
           "expected": expected, "variables": len(var), "clauses": len(clauses),
           "cnf_sha256": sha256(cnf),
           "dimension_gt_two": lower_bound[0], "lower_bound_evidence": lower_bound[1]}
    start = time.monotonic()
    with Glucose4(bootstrap_with=clauses, with_proof=True) as solver:
        satisfiable = solver.solve()
        row["solver_seconds"] = round(time.monotonic() - start, 3)
        if satisfiable:
            orders = decode(size, var, solver.get_model(), ORDERS)
            row.update(answer="SAT", realizer=orders,
                       certificate_verified=verify(n, mask, orders))
        else:
            proof = solver.get_proof()
            text = "".join(line + "\n" for line in proof)
            if evidence:
                (evidence / f"{name}.drup").write_text(text)
            start = time.monotonic()
            row.update(answer="UNSAT", proof_lines=len(proof), proof_sha256=sha256(text),
                       certificate_verified=check_drup(clauses, proof),
                       check_seconds=round(time.monotonic() - start, 3))
    if evidence:
        (evidence / f"{name}.cnf").write_text(
            f"p cnf {len(var)} {len(clauses)}\n" + cnf)
    return row


def decide(rows):
    *controls, witness = rows
    for row in rows:
        if not row["dimension_gt_two"] or not row["certificate_verified"]:
            return "INCONCLUSIVE", f"check failed for {row['name']}"
    for row in controls:
        if row["answer"] != row["expected"]:
            return "INCONCLUSIVE", f"control {row['name']} answered {row['answer']}"
    if witness["answer"] == "SAT":
        return "PASS", "dimension exactly three"
    return "FALSIFIED", "dimension at least four"


def timeout(_signal, _frame):
    raise TimeoutError(f"{WALL_SECONDS}-second wall-clock limit")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, help="Directory for CNF and proof files")
    args = parser.parse_args()
    if args.evidence:
        args.evidence.mkdir(parents=True, exist_ok=True)
    start = time.monotonic()
    result = {
        "bead": "mathgraph-q8f",
        "source_revision": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True).strip(),
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "versions": {"python": platform.python_version(), "platform": platform.platform()},
        "settings": {"orders": ORDERS, "solver": "pysat Glucose4, default options",
                     "seed": 0, "attempts_per_input": 1, "wall_seconds": WALL_SECONDS,
                     "address_space_bytes": ADDRESS_SPACE},
        "inputs": [],
        "verdict": "INCONCLUSIVE",
    }
    signal.signal(signal.SIGALRM, timeout)
    signal.setitimer(signal.ITIMER_REAL, WALL_SECONDS)
    try:
        try:
            resource.setrlimit(resource.RLIMIT_AS, (ADDRESS_SPACE, ADDRESS_SPACE))
        except (ValueError, OSError) as error:
            raise RuntimeError(f"Cannot enforce 4 GiB address-space limit: {error}") from error
        import pysat
        result["versions"]["python_sat"] = pysat.__version__
        for name, n, mask, expected in INPUTS:
            result["inputs"].append(run_input(name, n, mask, expected, args.evidence))
        result["verdict"], result["reason"] = decide(result["inputs"])
    except (ImportError, OSError, ValueError, MemoryError, RuntimeError) as error:
        result["error"] = f"{type(error).__name__}: {error}"
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
    result["wall_seconds"] = round(time.monotonic() - start, 3)
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    result["peak_rss_kib"] = (peak + 1023) // 1024 if sys.platform == "darwin" else peak
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"verdict": result["verdict"], "reason": result.get("reason"),
                      "error": result.get("error")}))
    return int(result["verdict"] == "INCONCLUSIVE")


if __name__ == "__main__":
    raise SystemExit(main())

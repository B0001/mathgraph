"""Recompute every mathgraph-1qqh decision from results/mathgraph-1qqh.json.

    uv run python -m mathgraph.discovery.verify_cascade [--json results/mathgraph-1qqh.json]

Exit 0 when the recorded decisions, endpoint arithmetic and gates agree with this recomputation.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SMALL, LARGE = 5e-4, 1.6e-3      # 0.5 mHa and 1.6 mHa in Ha
NEAR, FAR = .05, .2              # TV thresholds
PRIMARY_N = (10, 15, 25)


def primary(res):
    cells = [c for c in res["systems"]["naphthalene_cas1010"]["S1"]["cells"]
             if c["partition"] == "V" and c["N"] in PRIMARY_N]
    if sorted((c["rule"], c["N"]) for c in cells) != sorted((r, n) for r in ("plain", "effective") for n in PRIMARY_N):
        raise ValueError("primary cells missing")
    return cells


def energies(c, key):
    """|dE| values of one comparison at both levels; key is 'C' or 'S' (all scrambles)."""
    out = []
    for level in ("det", "str"):
        d = c[f"{level}_dE_{key}"]
        out += [abs(x) for x in (d if isinstance(d, list) else [d])]
    return out


def h1(cells):
    if all(c["E1"] <= NEAR and max(energies(c, "C")) <= SMALL for c in cells):
        return "cascade-equivalent at hardware depth"
    if any(c["E1"] >= FAR or max(energies(c, "C")) >= LARGE for c in cells):
        return "not equivalent"
    return "mixed"


def control_passes(controls):
    return all(x["tv"] >= FAR or abs(x["det_dE"]) >= LARGE for x in controls)


def h2(cells, controls):
    if any(c["E2"] >= FAR or max(energies(c, "S")) >= LARGE for c in cells):
        return "not sign-blind"
    if not control_passes(controls):
        return "uninformative"
    if all(c["E2"] <= max(NEAR, 2 * c["noise_tv"]) and max(energies(c, "S")) <= SMALL for c in cells):
        return "sign-blind"
    return "mixed"


def n_pm(res):
    out = {}
    for name, row in res["systems"].items():
        hit = [c for c in row["S2"]["cells"]
               if c["E2"] >= FAR or max(abs(x) for x in c["det_dE_S"]) >= LARGE]
        out[name] = dict(grid=hit[0]["grid"], L=hit[0]["L"]) if hit else "not reached"
    return out


def decide(res):
    cells = primary(res)
    controls = res["systems"]["naphthalene_cas1010"]["S1"]["controls"]
    return dict(H1=h1(cells), H2=h2(cells, controls), control_passes=control_passes(controls),
                N_pm=n_pm(res), primary=[dict(rule=c["rule"], N=c["N"], E1=c["E1"], E2=c["E2"],
                                              noise_tv=c["noise_tv"], det_dE_C=c["det_dE_C"],
                                              str_dE_C=c["str_dE_C"], det_dE_S=c["det_dE_S"],
                                              str_dE_S=c["str_dE_S"]) for c in cells])


def arithmetic(c, tol=1e-15):
    """Endpoints recomputed from the per-arm fields of one cell; returns a list of failures."""
    bad = []
    arms = c["arms"]

    def check(name, got, want):
        if abs(got - want) > tol:
            bad.append(f"{c['kind']} {c.get('system')} j={c['j']} {name}: {got} != {want}")

    check("E2", c["E2"], max(c["tv_S"]))
    for level in ("det", "str"):
        if f"{level}_dE_C" not in c or c[f"{level}_dE_C"] is None:
            continue
        check(f"{level}_dE_C", c[f"{level}_dE_C"], arms["C"][f"{level}_e"] - arms["P"][f"{level}_e"])
        for s, d in enumerate(c[f"{level}_dE_S"], 1):
            check(f"{level}_dE_S{s}", d, arms[f"S{s}"][f"{level}_e"] - arms["P"][f"{level}_e"])
    if c["kind"] == "S1" and not c["bound_ok"]:
        bad.append(f"S1 j={c['j']} theorem bound failed")
    return bad


def gates(res):
    fails = [k for k, v in res["e0"]["gates"].items() if v is not True]
    for row in res["systems"].values():
        for sched in ("S1", "S2"):
            for c in row[sched]["cells"]:
                fails += arithmetic(c)
                if c["max_norm_error"] > (1e-12 if sched == "S1" else 1e-9):
                    fails.append(f"{sched} j={c['j']} norm")
                if sched == "S1" and c["max_law_error"] > 1e-12:
                    fails.append(f"S1 j={c['j']} law norm")
    for c in res["fig7"]:
        if c["max_norm_error"] > 1e-12:
            fails.append(f"fig7 j={c['j']} norm")
    return fails


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--json", type=Path, default=ROOT / "results/mathgraph-1qqh.json")
    res = json.loads(ap.parse_args().json.read_text())
    problems = []
    prereg = ROOT / "sandbox-handoffs/mathgraph-1qqh-prereg.md"
    if hashlib.sha256(prereg.read_bytes()).hexdigest() != res["prereg_sha256"]:
        problems.append("preregistration hash differs from the recorded one")
    fails = gates(res)
    if res["status"] == "complete":
        problems += fails
    elif res["status"] == "killed" and not fails:
        problems.append("recorded as killed, but every gate passes")
    else:
        print("gate failures:", fails)
    if res["status"] == "complete":
        again = decide(res)
        for k in ("H1", "H2", "control_passes", "N_pm"):
            if again[k] != res["decisions"][k]:
                problems.append(f"{k}: recorded {res['decisions'][k]!r}, recomputed {again[k]!r}")
        print(json.dumps({k: again[k] for k in ("H1", "H2", "control_passes", "N_pm")}, indent=1))
    else:
        print("status:", res["status"], res.get("reason"))
    for p in problems:
        print("FAIL", p)
    print("verified" if not problems else f"{len(problems)} problems")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()

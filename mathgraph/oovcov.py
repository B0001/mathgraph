"""mathgraph-ec7: discount coverage by the fraction of query words the index
knows. Pre-registered in sandbox-handoffs/mathgraph-ec7-prereg.md.

Coverage is multiplied by `Aligner.known_fraction ** Aligner.oov_exp`; this
sets the exponent per run. p = 0 is the scorer before the change and p = 1 the
candidate; 0.5 and 2 are the pre-registered exploratory exponents, reported
but never adoptable. The adopt rule is evaluated here, mechanically, for p = 1.

    python -m mathgraph.oovcov <unvalidated-artifacts> [out.json]

<unvalidated-artifacts> is the prereg's second corpus state: an `idx_mathlib`
rebuilt with no `mathlib_elab.jsonl` beside it (ground_truth_decls 0), with
`idx_blueprint` and `blueprint_pairs.jsonl` symlinked in.
"""
from __future__ import annotations

import functools, glob, hashlib, json, os, subprocess, sys

from . import align as A, evaluate, bench_pfr
from .index import load
from .bench_pretrained import wilson

PREREG = os.path.join(os.path.dirname(__file__), "..", "sandbox-handoffs", "mathgraph-ec7-prereg.md")
PREREG_SHA256 = "375181498cd30e8be099de6dc320600e91fc27d1f837a7a789660956820305c5"
EXPONENTS = (0.0, 1.0, 0.5, 2.0)

SET_N = [
    "purple elephants dance quietly under bridges",
    "the recipe calls for two cups of flour and a pinch of salt",
    "my grandmother's cat sleeps on the warm windowsill every afternoon",
    "the football team scored three goals in the second half",
    "please remember to water the tomatoes before the weekend",
    "jazz musicians improvise melodies over familiar chord progressions",
    "the stock market fell sharply after the quarterly earnings report",
    "a dragon guards the golden treasure in the mountain cave",
    "she painted the kitchen walls a pale shade of yellow",
    "the train to the coast leaves at seven every morning",
]
SET_H = [
    "the family tree has deep roots and many branches",
    "a ring of bright flowers surrounds the village field",
    "the river forms a natural boundary between the two kingdoms",
    "the group met at the open space near the lattice fence",
]

_load = functools.lru_cache(None)(load)
evaluate.load = _load          # graph_arms reloads per call otherwise


def measure(p, data, unval):
    from .cli import GRAPH_THRESHOLDS, LEX, bench, verify_bench
    from .graph import build_graph
    from .latex import read_project
    A.Aligner.oov_exp = p
    art = os.path.join(data, "artifacts")
    kw0 = dict(tau_cov=0.0, delta_margin=0.0, **LEX)
    pairs = os.path.join(art, "blueprint_pairs.jsonl")
    val = evaluate.graph_arms(art, pairs, **kw0)
    unv = [r for r in evaluate.graph_arms(unval, pairs, **kw0) if r[0] == "neg"]
    fit = evaluate.sweep_zero_false(val + unv)
    th = dict(tau_cov=fit["tau_cov"], delta_margin=fit["delta_margin"])

    def al(name, **k):
        return A.Aligner(_load(os.path.join(art, name)), **{**LEX, **k})

    out = {"p": p, "refit": fit, "thresholds": th, "shipped_thresholds": dict(GRAPH_THRESHOLDS)}
    # fit-arm counts per corpus state at the refit thresholds
    ok = lambda c, m: c >= th["tau_cov"] and m >= th["delta_margin"]
    for label, rs in (("validated", val), ("unvalidated_neg", unv)):
        out[f"fit_arm_{label}"] = {
            "answered": sum(1 for k, c, m, r in rs if k == "pos" and ok(c, m)),
            "correct": sum(1 for k, c, m, r in rs if k == "pos" and ok(c, m) and r == 1),
            "false": sum(1 for k, c, m, r in rs if k == "neg" and ok(c, m)),
            "n_pos": sum(1 for r in rs if r[0] == "pos"), "n_neg": sum(1 for r in rs if r[0] == "neg")}

    for corpus in ("idx_mathlib", "idx_full"):
        a = al(corpus, **th)
        out[f"nonsense_{corpus}"] = {
            q: {"status": (x := a.align(q)).status, "coverage": round(x.coverage, 4),
                "margin": round(x.margin, 4),
                "top": x.candidates[0].name if x.candidates else None,
                "known": round(a.known_fraction(q), 3)}
            for q in SET_N + SET_H}

    pat = os.path.join(data, "blueprints/pfr/blueprint/src/chapter/*.tex")
    full = al("idx_full")
    blocks, short, counts = bench_pfr.blueprint_blocks(pat, {r["name"] for r in full.rows})
    out["pfr_statements"] = counts
    for label, thr in (("refit", th), ("shipped", GRAPH_THRESHOLDS)):
        absent = bench_pfr.arm_absent(al("idx_mathlib", **thr), blocks)
        del absent["records"]
        fm = absent["status"][A.MATCHED]              # exact; false_match_rate is rounded
        out[f"pfr_absent_at_{label}_thresholds"] = {**absent, "false_match_count": fm,
                                                     "wilson95": wilson(fm, absent["n"])}
    # README's command verbatim: Aligner default thresholds
    readme = bench_pfr.run(A.Aligner(_load(os.path.join(art, "idx_full")), **LEX),
                           A.Aligner(_load(os.path.join(art, "idx_mathlib")), **LEX), blocks)
    out["bench_pfr_readme_cmd"] = {k: readme[k] for k in readme
                                   if k in ("present", "absent", "combined_calibration", "lexical_pool")}
    b = bench(full, blocks, short)
    k1 = round(b["lexical"]["recall@1"] * b["lexical"]["n"])
    out["bench"] = b
    out["bench_lexical_r1"] = {"k": k1, "n": b["lexical"]["n"], "wilson95": wilson(k1, b["lexical"]["n"])}
    out["verify_bench"] = verify_bench(full, blocks)
    out["verify_bench_patterns"] = verify_bench(full, blocks, patterns=True)
    out["graph_pfr"] = build_graph(read_project(sorted(glob.glob(pat))),
                                   al("idx_mathlib", **th))["summary"]
    return out


def strip_records(x):
    """Ranking-only outputs, for the byte-identity prediction."""
    return json.dumps(x, sort_keys=True, default=str)


def decide(runs):
    """The prereg's checks and adopt rule, evaluated on the measured runs."""
    by = {r["p"]: r for r in runs}
    p0, p1 = by[0.0], by[1.0]
    shipped = p0["shipped_thresholds"]
    res = {"baseline_reproduces_shipped": (p0["thresholds"]["tau_cov"], p0["thresholds"]["delta_margin"])
           == (shipped["tau_cov"], shipped["delta_margin"]),
           "baseline_refit": p0["thresholds"], "shipped": shipped}
    # Predictions: ranking-only outputs are identical for every exponent. For
    # bench_pfr the prereg names `present.recall@*`; the rest of that block
    # (`answered`) is a threshold-dependent count, reported separately. Since
    # mathgraph-dr1.1 it counts MATCHED only; results/oovcov.json predates that.
    keys = ("bench", "verify_bench", "verify_bench_patterns")
    ranking = lambda pres: {k: v for k, v in (pres or {}).items() if k != "answered"}
    res["ranking_identical"] = {
        f"p={r['p']}": {k: strip_records(r[k]) == strip_records(p0[k]) for k in keys}
        | {"bench_pfr_present_recall": strip_records(ranking(r["bench_pfr_readme_cmd"].get("present")))
           == strip_records(ranking(p0["bench_pfr_readme_cmd"].get("present"))),
           "lexical_pool": strip_records(r["bench_pfr_readme_cmd"].get("lexical_pool"))
           == strip_records(p0["bench_pfr_readme_cmd"].get("lexical_pool"))}
        for r in runs if r["p"] != 0.0}
    res["bench_pfr_present_answered"] = {
        f"p={r['p']}": (r["bench_pfr_readme_cmd"].get("present") or {}).get("answered") for r in runs}
    # Adopt rule, p = 1 only.
    r1 = p0["bench_lexical_r1"]                        # today's recall@1 (canonical 32/177)
    lo_recall = wilson(r1["k"], r1["n"])[0]
    a0 = p0["pfr_absent_at_shipped_thresholds"]        # today's rate at today's thresholds
    hi_false = wilson(a0["false_match_count"], a0["n"])[1]
    v0 = p0["fit_arm_validated"]                       # today's validated-corpus correct / n_pos
    lo_correct = wilson(v0["correct"], v0["n_pos"])[0] * v0["n_pos"]
    set_n = {q: p1["nonsense_idx_mathlib"][q]["status"] for q in SET_N}
    a1 = p1["pfr_absent_at_refit_thresholds"]
    cond = {
        "set_n_all_unmatched": all(s == A.UNMATCHED for s in set_n.values()),
        "present_recall1_not_below_lower_wilson": p1["bench"]["lexical"]["recall@1"] >= lo_recall,
        "absent_false_rate_not_above_upper_wilson": a1["false_match_count"] / a1["n"] <= hi_false,
        "fit_arm_correct_not_below_lower_wilson": p1["fit_arm_validated"]["correct"] >= lo_correct,
    }
    res["adopt_rule"] = {
        "conditions": cond,
        "bounds": {"present_recall1_lower": lo_recall, "absent_false_rate_upper": hi_false,
                   "fit_arm_correct_lower_count": lo_correct},
        "today": {"present_recall1": f"{r1['k']}/{r1['n']}",
                  "absent_false": f"{a0['false_match_count']}/{a0['n']}",
                  "fit_arm_correct": f"{v0['correct']}/{v0['n_pos']}"},
        "set_n_status_p1": set_n,
        "verdict": "ADOPT" if all(cond.values()) else "NEGATIVE",
    }
    return res


def main():
    data = os.environ.get("MATHGRAPH_DATA", "./mathgraph-data")
    unval = sys.argv[1]
    with open(PREREG, "rb") as fh:
        if hashlib.sha256(fh.read()).hexdigest() != PREREG_SHA256:
            raise SystemExit("mathgraph-ec7 prereg digest mismatch")
    meta = {}
    for label, d in (("validated", os.path.join(data, "artifacts")), ("unvalidated", unval)):
        with open(os.path.join(d, "idx_mathlib", "meta.json")) as fh:
            m = json.load(fh)
        meta[label] = {"ground_truth_decls": m.get("ground_truth_decls"), "n_decls": m.get("n_decls")}
    runs = [measure(p, data, unval) for p in EXPONENTS]
    rev = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True,
                         cwd=os.path.dirname(__file__)).stdout.strip()
    result = {"prereg_sha256": PREREG_SHA256, "source_revision": rev, "corpus_states": meta,
              "decision": decide(runs), "runs": runs}
    s = json.dumps(result, indent=1, default=str)
    if len(sys.argv) > 2:
        with open(sys.argv[2], "w") as fh:
            fh.write(s + "\n")
    print(json.dumps(result["decision"], indent=1, default=str))


if __name__ == "__main__":
    main()

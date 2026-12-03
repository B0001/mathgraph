"""mathgraph-ec7: discount coverage by the fraction of query words the index
knows. Pre-registered in sandbox-handoffs/mathgraph-ec7-prereg.md.

Coverage is multiplied by `Aligner.known_fraction ** Aligner.oov_exp`; this
sets the exponent per run. p = 0 is the scorer before the change, p = 1 the
adopted one; 0.5 and 2 are the pre-registered exploratory exponents.

    python -m mathgraph.oovcov <unvalidated-artifacts> [out.json]
"""
from __future__ import annotations

import functools, glob, json, os, sys

from . import align as A, evaluate, bench_pfr
from .index import load
from .bench_pretrained import wilson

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
    from .cli import LEX, bench, verify_bench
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

    out = {"p": p, "refit": fit, "thresholds": th}
    # fit-arm counts per corpus state at the thresholds used
    for label, rs in (("validated", val), ("unvalidated_neg", unv)):
        ok = lambda c, m: c >= th["tau_cov"] and m >= th["delta_margin"]
        out[f"fit_arm_{label}"] = {
            "answered": sum(1 for k, c, m, r in rs if k == "pos" and ok(c, m)),
            "correct": sum(1 for k, c, m, r in rs if k == "pos" and ok(c, m) and r == 1),
            "false": sum(1 for k, c, m, r in rs if k == "neg" and ok(c, m))}

    for corpus in ("idx_mathlib", "idx_full"):
        a = al(corpus, **th)
        out[f"nonsense_{corpus}"] = {
            q: {"status": (x := a.align(q)).status, "coverage": round(x.coverage, 4),
                "top": x.candidates[0].name if x.candidates else None,
                "known": round(a.known_fraction(q), 3)}
            for q in SET_N + SET_H}

    pat = os.path.join(data, "blueprints/pfr/blueprint/src/chapter/*.tex")
    full = al("idx_full")
    blocks, short, counts = bench_pfr.blueprint_blocks(pat, {r["name"] for r in full.rows})
    absent = bench_pfr.arm_absent(al("idx_mathlib", **th), blocks)
    del absent["records"]
    fm = round(absent["false_match_rate"] * absent["n"])
    out["pfr_absent_at_thresholds"] = {**absent, "wilson95": wilson(fm, absent["n"])}
    # README's command verbatim: Aligner default thresholds
    readme = bench_pfr.run(A.Aligner(_load(os.path.join(art, "idx_full")), **LEX),
                           A.Aligner(_load(os.path.join(art, "idx_mathlib")), **LEX), blocks)
    out["bench_pfr_readme_cmd"] = {"present": readme["present"], "absent": readme["absent"],
                                   "combined_calibration": readme["combined_calibration"]}
    b = bench(full, blocks, short)
    k1 = round(b["lexical"]["recall@1"] * b["lexical"]["n"])
    out["bench"] = b
    out["bench_wilson95_lexical_r1"] = wilson(k1, b["lexical"]["n"])
    out["verify_bench"] = verify_bench(full, blocks)
    out["verify_bench_patterns"] = verify_bench(full, blocks, patterns=True)
    out["graph_pfr"] = build_graph(read_project(sorted(glob.glob(pat))),
                                   al("idx_mathlib", **th))["summary"]
    return out


if __name__ == "__main__":
    data = os.environ.get("MATHGRAPH_DATA", "./mathgraph-data")
    res = [measure(p, data, sys.argv[1]) for p in (0.0, 1.0, 0.5, 2.0)]
    s = json.dumps(res, indent=1)
    if len(sys.argv) > 2:
        open(sys.argv[2], "w").write(s + "\n")
    print(s)

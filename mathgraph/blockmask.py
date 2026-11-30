"""Co-written block masking vs nearest-neighbour controls (mathgraph-6ns).

sd8 (mathgraph/lfo.py) found that a query's name-defined family explains about
40% of the bge-small holdout-vs-time false-match gap. This asks whether the
co-written block explains more: every indexed row of the query's module within
W source lines of it. The answer must hold against equal-k controls that can
actually win:

* (a) the block removed;
* (b) the same number of the highest-cosine rows of the module *outside* the
  window removed;
* (c) the same number of the global top-k rows removed (a per-query ceiling
  for any k-row mask);
* (d) the block or the family removed.

The queries are a fresh holdout arm nobody has scored: docstring theorems of
the xfit control index that are in no arm of `arms.jsonl`, drawn with seed 1.
A query is held out by masking its own row and its lfo link list
(to_additive and alias, `Families.linked`) in the docstring-free xfit
bge-small embedding. No corpus row is re-encoded. The time arm is scored on
the same system, and in NOV coordinates it gets a block-siblings-added
condition from the 13,008 post-pin rows, encoded as `name. head`.

Protocol, gates and kill test were pre-registered in
sandbox-handoffs/mathgraph-blockmask-prereg.md before any score was computed.
`lfo.py` and `timesplit.py` are imported read-only.
"""

from __future__ import annotations

import hashlib
import json
import os
import pickle
import random
import time
from collections import Counter, defaultdict

from .index import safe_load
from .lfo import Families, post_pin
from .timesplit import _jsonl, _rate, clean_doc, fit_threshold, halves, row_text, scan

W = 40              # window half-width in source lines, frozen from existing data
N_FRESH = 1600
SEED = 1
BOOT = 10_000
COVERAGE = 0.10
N_POS_CHECK = 500
PREREG = "sandbox-handoffs/mathgraph-blockmask-prereg.md"
MODEL = "BAAI/bge-small-en-v1.5"
EMB = "emb_BAAI__bge-small-en-v1.5.npy"
CONDS = ("base", "a", "b", "c", "d", "t1")
TIME_CONDS = ("base", "sib_block", "sib_outside", "sib_all")


# -- the fresh arm ---------------------------------------------------------------


def eligible(rows: list[dict], scored: set[str]) -> list[dict]:
    """Docstring theorems of the index, named once, that no arm has scored."""
    once = Counter(r["name"] for r in rows)
    return [r for r in rows if r["kind"] == "theorem" and clean_doc(r.get("doc"))
            and once[r["name"]] == 1 and r["name"] not in scored]


def draw(pool: list[dict], n: int = N_FRESH, seed: int = SEED) -> list[dict]:
    pool = sorted(pool, key=lambda r: r["name"])
    return random.Random(seed).sample(pool, min(n, len(pool)))


def window(lines, line: int, w: int = W):
    """Boolean mask of `lines` within w lines of `line` (inclusive)."""
    import numpy as np
    return np.abs(np.asarray(lines) - line) <= w


# -- one query's conditions ---------------------------------------------------------


def _top(s, idx):
    """(best score, its position) over positions `idx`; (-inf, -1) if empty."""
    import numpy as np
    if not len(idx):
        return -np.inf, -1
    j = int(idx[int(np.argmax(s[idx]))])
    return float(s[j]), j


def _best_k(s, idx, k):
    """The k highest-scoring positions of `idx`, ties by position (stable)."""
    import numpy as np
    idx = np.asarray(idx, dtype=np.int64)
    if k <= 0 or not idx.size:
        return idx[:0]
    order = np.argsort(-s[idx], kind="stable")
    return idx[order[:k]]


def _masked_top(s, mask):
    """Top-1 (score, position) with the positions in `mask` set to -inf."""
    import numpy as np
    mask = np.asarray(sorted(set(int(x) for x in mask)), dtype=np.int64)
    saved = s[mask].copy()
    s[mask] = -np.inf
    j = int(np.argmax(s))
    out = float(s[j]), j
    s[mask] = saved
    return out


def global_top_k(s, base_mask, k):
    """The k highest-scoring positions outside `base_mask`, ties by position."""
    import numpy as np
    if k <= 0:
        return np.zeros(0, dtype=np.int64)
    bm = np.asarray(sorted(set(int(x) for x in base_mask)), dtype=np.int64)
    saved = s[bm].copy()
    s[bm] = -np.inf
    m = min(len(s), k + len(bm))
    cand = np.argpartition(-s, m - 1)[:m] if m < len(s) else np.arange(len(s))
    cand = np.sort(cand)
    cand = cand[np.isfinite(s[cand])]
    out = _best_k(s, cand, k)
    s[bm] = saved
    return out


def conditions(s, base_mask, block, outside, fam) -> dict:
    """Every pre-registered condition for one query.

    `s` is the query's cosine to every row; `base_mask` the positions of its
    own row and links; `block` its window rows (outside the base mask);
    `outside` its module's rows beyond the window (outside the base mask);
    `fam` the positions of its indexed family. Returns score and top-1
    position per condition, the block size k, and (b)'s shortfall."""
    base_mask = set(int(x) for x in base_mask)
    block = [int(x) for x in block if int(x) not in base_mask]
    outside = [int(x) for x in outside if int(x) not in base_mask and int(x) not in set(block)]
    k = len(block)
    sb, jb = _masked_top(s, base_mask)
    out = {"k": k, "base": (sb, jb)}
    out["a"] = _masked_top(s, base_mask | set(block)) if k else (sb, jb)
    bk = _best_k(s, outside, k)
    out["b"] = _masked_top(s, base_mask | set(bk.tolist())) if k else (sb, jb)
    out["short"] = k - len(bk)
    ck = global_top_k(s, base_mask, k)
    out["c"] = _masked_top(s, base_mask | set(ck.tolist())) if k else (sb, jb)
    out["d"] = _masked_top(s, base_mask | set(block) | set(int(x) for x in fam))
    out["t1"] = _masked_top(s, base_mask | {jb})
    out["top1_in_block"] = jb in set(block)
    out["top1_in_fam"] = jb in set(int(x) for x in fam)
    return out


def added(s_base: float, sn, block, outside, every) -> dict:
    """Time-arm conditions: post-pin rows join the index. `sn` is the query's
    cosine to every post-pin row; the position lists already exclude its own
    name and links."""
    k = len(block)
    ok = _best_k(sn, outside, k)
    best = lambda idx: max(s_base, _top(sn, idx)[0])
    return {"k": k, "base": s_base, "sib_block": best(block), "sib_outside": best(ok),
            "sib_all": best(every), "short": k - len(ok)}


# -- statistics ------------------------------------------------------------------


def _r4(x):
    return None if x is None else round(float(x), 4)


def _pct(x) -> list:
    import numpy as np
    x = np.asarray(x, dtype=float)
    x = x[~np.isnan(x)]
    return [_r4(np.percentile(x, 2.5)), _r4(np.percentile(x, 97.5))] if x.size else [None, None]


def paired(x, y, rng, boot: int = BOOT) -> dict:
    """mean(x - y) with a paired percentile bootstrap, its half-width, and
    p = (1 + #{mean d* <= 0}) / (boot + 1) for "x exceeds y"."""
    import numpy as np
    d = np.asarray(x, dtype=float) - np.asarray(y, dtype=float)
    if not d.size:
        return {"diff": None, "bootstrap95": [None, None], "half_width": None, "p": None, "n": 0}
    m = d[rng.integers(0, len(d), (boot, len(d)))].mean(1)
    lo, hi = np.percentile(m, 2.5), np.percentile(m, 97.5)
    return {"diff": _r4(d.mean()), "bootstrap95": [_r4(lo), _r4(hi)],
            "half_width": _r4((hi - lo) / 2), "p": _r4((1 + (m <= 0).sum()) / (boot + 1)),
            "n": int(d.size)}


def kill_test(v: dict, time_base, sub: "list[bool]", rng, boot: int = BOOT) -> dict:
    """The pre-registered C1-C3 from per-query 0/1 answers on the fresh eval
    half (`v[cond]`), the time eval half's base answers, and the C3 subset
    mask (base top-1 outside the block)."""
    import numpy as np
    fb, fa, fbc, fc = (np.asarray(v[c], dtype=float) for c in ("base", "a", "b", "c"))
    tb = np.asarray(time_base, dtype=float)
    sub = np.asarray(sub, dtype=bool)
    i_f = rng.integers(0, len(fb), (boot, len(fb)))
    i_t = rng.integers(0, len(tb), (boot, len(tb)))
    gap = fb.mean() - tb.mean()
    g = fb[i_f].mean(1) - tb[i_t].mean(1)
    gap_ok = bool(gap > 0 and np.percentile(g, 2.5) > 0)
    with np.errstate(divide="ignore", invalid="ignore"):
        cl = lambda x: np.where(g > 0, (fb[i_f].mean(1) - x[i_f].mean(1)) / g, np.nan)
        closure = {c: {"point": _r4((fb.mean() - x.mean()) / gap) if gap > 0 else None,
                       "bootstrap95": _pct(cl(x))}
                   for c, x in (("a", fa), ("b", fbc), ("c", fc),
                                ("d", np.asarray(v["d"], dtype=float)))}
    c1 = closure["a"]["point"]
    c2 = paired(fbc, fa, rng, boot)
    c3 = paired(fb[sub], fa[sub], rng, boot)
    red, hw = c3["diff"], c3["half_width"]
    c3_kill = red is None or red <= 0 or red < hw
    # the ungated equal-k ratio (a) against (c)
    num, den = fb - fa, fb - fc
    with np.errstate(divide="ignore", invalid="ignore"):
        rb = num[i_f].mean(1) / den[i_f].mean(1)
    rb = np.where(np.isfinite(rb), rb, np.nan)
    ratio = {"point": _r4(num.mean() / den.mean()) if den.mean() > 0 else None,
             "bootstrap95": _pct(rb)}
    return {
        "gap_fresh_minus_time": {"point": _r4(gap), "bootstrap95": _pct(g), "positive": gap_ok},
        "closure": closure,
        "C1": {"closure": c1, "needs_at_least": 0.5,
               "kill": (not gap_ok) or c1 is None or c1 < 0.5,
               "reason": None if gap_ok else "no gap to close"},
        "C2": {"b_minus_a": c2, "kill": c2["p"] is None or c2["p"] >= 0.05},
        "C3": {"subset_n": int(sub.sum()), "base_minus_a": c3, "kill": c3_kill,
               "mechanical": "the base top-1 stays unmasked under (a), so the score cannot "
                             "change: reduction is 0 by construction (pre-registered)"},
        "equal_k_ratio_a_over_c": ratio,
    }


def verdict(kt: dict) -> dict:
    c1, c2, c3 = kt["C1"]["kill"], kt["C2"]["kill"], kt["C3"]["kill"]
    return {"killed": c1 or c2 or c3, "C1_kill": c1, "C2_kill": c2, "C3_kill": c3,
            "killed_without_mechanical_C3": c1 or c2}


# -- stages ----------------------------------------------------------------------


def _paths(data: str):
    xf = os.path.join(data, "timesplit-xfit")
    return xf, os.path.join(xf, "idx_ctrl")


def plan(data: str, out: str, nov: str) -> dict:
    """Scans (G1), families (G2 against lfo/plan.jsonl), the fresh draw, and
    every query's masks in idx_ctrl positions (time: post-pin positions)."""
    from .index import load
    os.makedirs(out, exist_ok=True)
    xf, ctrl = _paths(data)
    cache = os.path.join(out, "scans.pkl")
    if os.path.exists(cache):
        with open(cache, "rb") as fh:
            sc = safe_load(fh)
    else:
        sc = {"pin": scan(os.path.join(data, "mathlib4")), "nov": scan(nov)}
        with open(cache, "wb") as fh:
            pickle.dump(sc, fh)
    new = post_pin(sc)
    g1 = {"pin": len(sc["pin"]), "nov": len(sc["nov"]), "post_pin": len(new)}
    g1["passes"] = (g1["pin"], g1["nov"], g1["post_pin"]) == (241_703, 249_877, 13_008)

    rows = load(ctrl)["rows"]
    arms = _jsonl(os.path.join(xf, "arms.jsonl"))
    fam = Families([{"name": r["name"], "module": r["module"]} for r in rows] + new,
                   [(sc["pin"], os.path.join(data, "mathlib4")), (sc["nov"], nov)])
    indexed, new_names = {r["name"] for r in rows}, {r["name"] for r in new}

    # G2: the sd8 plan, rebuilt
    mism, n2 = Counter(), 0
    for p in _jsonl(os.path.join(data, "lfo", "plan.jsonl")):
        f = fam.of(p["name"], p["module"])
        n2 += 1
        mism["fam"] += sorted(f & indexed) != p["fam"]
        if p["arm"] == "time":
            mism["excl"] += sorted(({p["name"]} | fam.linked(p["name"])) & new_names) != p["excl"]
            mism["newfam"] += sorted(f & new_names) != p["newfam"]
    g2 = {"sd8_queries": n2, "mismatches": dict(mism), "passes": not any(mism.values())}

    pool = eligible(rows, {a["name"] for a in arms})
    fresh = draw(pool)
    pos_of = defaultdict(list)
    by_mod = defaultdict(list)
    for j, r in enumerate(rows):
        pos_of[r["name"]].append(j)
        by_mod[r["module"]].append(j)
    at = lambda ns: sorted(j for n in ns for j in pos_of.get(n, ()))
    recs = []
    for r in fresh:
        q = r["name"]
        base = at(({q} | fam.linked(q)) & indexed)
        bm = set(base)
        mod = [j for j in by_mod[r["module"]] if j not in bm]
        near = [j for j in mod if abs(rows[j]["line"] - r["line"]) <= W]
        recs.append({"arm": "fresh", "name": q, "module": r["module"], "line": r["line"],
                     "query": clean_doc(r["doc"]), "provenance": r.get("provenance", "source"),
                     "to_additive": "to_additive" in r.get("attrs", ""),
                     "base_mask": base, "block": near,
                     "outside": [j for j in mod if abs(rows[j]["line"] - r["line"]) > W],
                     "fam": at(fam.of(q, r["module"]) & indexed)})
    nby_mod = defaultdict(list)
    for j, r in enumerate(new):
        nby_mod[r["module"]].append(j)
    for a in arms:
        if a["arm"] != "time":
            continue
        ex = ({a["name"]} | fam.linked(a["name"])) & new_names
        mod = [j for j in nby_mod[a["module"]] if new[j]["name"] not in ex]
        recs.append({"arm": "time", "name": a["name"], "module": a["module"], "line": a["line"],
                     "query": a["query"],
                     "block": [j for j in mod if abs(new[j]["line"] - a["line"]) <= W],
                     "outside": [j for j in mod if abs(new[j]["line"] - a["line"]) > W],
                     "excl": sorted(j for j, x in enumerate(new) if x["name"] in ex)})
    _jsonl(os.path.join(out, "plan.jsonl"), recs)
    info = {"G1": g1, "G2": g2, "eligible_pool": len(pool), "fresh": len(fresh),
            "fresh_provenance": dict(Counter(r.get("provenance", "source") for r in fresh)),
            "time": sum(r["arm"] == "time" for r in recs)}
    with open(os.path.join(out, "plan_meta.json"), "w") as fh:
        json.dump(info, fh, indent=2)
    return info


def _prereg_stamp(path: str) -> dict:
    if not os.path.exists(path):
        raise SystemExit(f"{path} is missing: pre-register before scoring")
    return {"file": path, "sha256": hashlib.sha256(open(path, "rb").read()).hexdigest(),
            "mtime_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(os.path.getmtime(path))),
            "scoring_started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}


def run_dense(data: str, out: str, prereg: str = PREREG) -> dict:
    """Encode the queries (CPU) and the post-pin rows as `name. head`, check
    G3/G4 against the published xfit records, and score every condition."""
    import numpy as np
    from sentence_transformers import SentenceTransformer
    from .bench_pretrained import QUERY_PREFIX
    from .index import load
    meta = {"prereg": _prereg_stamp(prereg), "model": MODEL, "device": "cpu"}
    xf, ctrl = _paths(data)
    rows = load(ctrl)["rows"]
    C = np.load(os.path.join(xf, EMB))
    assert C.shape[0] == len(rows)
    names = [r["name"] for r in rows]
    model = SentenceTransformer(MODEL, device="cpu")
    enc = lambda xs: model.encode(xs, batch_size=64, normalize_embeddings=True,
                                  convert_to_numpy=True).astype(np.float32)
    prefix = next((p for k, p in QUERY_PREFIX.items() if MODEL.startswith(k)), "")
    pl = _jsonl(os.path.join(out, "plan.jsonl"))
    with open(os.path.join(out, "scans.pkl"), "rb") as fh:
        new = post_pin(safe_load(fh))

    published = {(r["arm"], r["name"]): r for r in _jsonl(os.path.join(xf, "dense.jsonl"))}
    pos = sorted(n for (a, n) in published if a == "positive")
    chk = random.Random(SEED).sample(pos, N_POS_CHECK)
    xarms = {(a["arm"], a["name"]): a for a in _jsonl(os.path.join(xf, "arms.jsonl"))}

    t0 = time.time()
    Q = enc([prefix + p["query"] for p in pl])
    Qp = enc([prefix + xarms[("positive", n)]["query"] for n in chk])
    E = enc([row_text(r) for r in new])
    meta["encode_seconds"] = round(time.time() - t0, 1)

    def gate(arm, ns, Qs):
        agree, worst = 0, 0.0
        for s0 in range(0, len(ns), 256):
            S = Qs[s0:s0 + 256] @ C.T
            for i, n in enumerate(ns[s0:s0 + 256]):
                j = int(S[i].argmax())
                ref = published[(arm, n)]
                agree += names[j] == ref["top1"]
                worst = max(worst, abs(float(S[i, j]) - ref["score"]))
        return {"n": len(ns), "top1_agreement": _r4(agree / len(ns)),
                "max_abs_score_diff": float(worst),
                "passes": agree / len(ns) >= 0.99 and worst <= 1e-3}

    tsel = [i for i, p in enumerate(pl) if p["arm"] == "time"]
    meta["G3_time"] = gate("time", [pl[i]["name"] for i in tsel], Q[tsel])
    meta["G4_positives"] = gate("positive", chk, Qp)

    recs = []
    for s0 in range(0, len(pl), 128):
        S = Q[s0:s0 + 128] @ C.T
        Sn = Q[s0:s0 + 128] @ E.T
        for i, p in enumerate(pl[s0:s0 + 128]):
            s = S[i]
            if p["arm"] == "fresh":
                c = conditions(s, p["base_mask"], p["block"], p["outside"], p["fam"])
                rec = {"arm": "fresh", "name": p["name"], "k": c["k"], "short": c["short"],
                       "top1_in_block": c["top1_in_block"], "top1_in_fam": c["top1_in_fam"],
                       **{x: {"score": c[x][0], "top1": names[c[x][1]]} for x in CONDS}}
            else:
                ex = set(p["excl"])
                every = np.array([j for j in range(len(new)) if j not in ex], dtype=np.int64)
                sb = float(s.max())
                rec = {"arm": "time", "name": p["name"], "top1": names[int(s.argmax())],
                       **added(sb, Sn[i], p["block"], p["outside"], every)}
            recs.append(rec)
    _jsonl(os.path.join(out, "dense.jsonl"), recs)
    with open(os.path.join(out, "dense_meta.json"), "w") as fh:
        json.dump(meta, fh, indent=2)
    return meta


def _sizes(ks) -> dict:
    ks = sorted(ks)
    return {"n": len(ks), "share_k_ge_1": _r4(sum(k > 0 for k in ks) / len(ks)),
            "median": ks[len(ks) // 2], "p90": ks[int(0.9 * len(ks))], "max": ks[-1]}


def report(data: str, out: str, results: str) -> dict:
    import numpy as np
    xf, _ = _paths(data)
    pmeta = json.load(open(os.path.join(out, "plan_meta.json")))
    dmeta = json.load(open(os.path.join(out, "dense_meta.json")))
    recs = _jsonl(os.path.join(out, "dense.jsonl"))
    pl = {(p["arm"], p["name"]): p for p in _jsonl(os.path.join(out, "plan.jsonl"))}
    fresh = [r for r in recs if r["arm"] == "fresh"]
    tim = [r for r in recs if r["arm"] == "time"]

    # threshold: the fresh fit half (base) pooled with an equal-size sample of
    # the xfit positives' fit half, published scores
    ffit, fev = halves([r["name"] for r in fresh], SEED)
    pub_pos = [r for r in _jsonl(os.path.join(xf, "dense.jsonl")) if r["arm"] == "positive"]
    pfit = halves([r["name"] for r in pub_pos], 0)[0]
    fit_f = [r["base"]["score"] for r in fresh if r["name"] in ffit]
    fit_p = [r["score"] for r in pub_pos if r["name"] in pfit]
    n = min(len(fit_f), len(fit_p))
    rng = random.Random(SEED)
    pool = rng.sample(fit_f, n) + rng.sample(fit_p, n)
    tau, strict = fit_threshold(pool, COVERAGE)
    ans = (lambda x: x > tau) if strict else (lambda x: x >= tau)

    tev = halves([r["name"] for r in tim], 0)[1]
    fe = sorted((r for r in fresh if r["name"] in fev), key=lambda r: r["name"])
    te = sorted((r for r in tim if r["name"] in tev), key=lambda r: r["name"])
    v = {c: np.array([ans(r[c]["score"]) for r in fe], dtype=float) for c in CONDS}
    vt = {c: np.array([ans(r[c]) for r in te], dtype=float) for c in TIME_CONDS}
    sub = [not r["top1_in_block"] for r in fe]

    nrng = np.random.default_rng(SEED)
    kt = kill_test(v, vt["base"], sub, nrng)
    rates = {"fresh": {c: _rate(int(x.sum()), len(x)) for c, x in v.items()},
             "time": {c: _rate(int(x.sum()), len(x)) for c, x in vt.items()}}

    inb = np.array([r["top1_in_block"] for r in fe])
    diag = {
        "t1_vs_a_where_top1_in_block": paired(v["t1"][inb], v["a"][inb], nrng),
        "a_minus_t1_overall": paired(v["a"], v["t1"], nrng),
        "time_block_add_minus_outside_add": paired(vt["sib_block"], vt["sib_outside"], nrng),
        "time_rise": {c: paired(vt[c], vt["base"], nrng) for c in TIME_CONDS[1:]},
    }
    hit = [r for r in fe if ans(r["base"]["score"])]
    diag["fresh_base_false_matches"] = {
        "n": len(hit), "top1_in_block": sum(r["top1_in_block"] for r in hit),
        "top1_in_family": sum(r["top1_in_fam"] for r in hit),
        "top1_in_block_or_family": sum(r["top1_in_block"] or r["top1_in_fam"] for r in hit)}
    diag["block_sizes"] = {"fresh_eval": _sizes([r["k"] for r in fe]),
                           "time_eval_post_pin": _sizes([r["k"] for r in te])}
    diag["b_shortfall"] = {"queries": sum(r["short"] > 0 for r in fe),
                           "rows": sum(r["short"] for r in fe)}
    diag["time_outside_shortfall"] = {"queries": sum(r["short"] > 0 for r in te),
                                      "rows": sum(r["short"] for r in te)}
    strata = {}
    for label, key in (("generated_twin", lambda p: p["provenance"] != "source"),
                       ("source", lambda p: p["provenance"] == "source"),
                       ("to_additive_attr", lambda p: p["to_additive"]),
                       ("no_to_additive_attr", lambda p: not p["to_additive"])):
        m = np.array([key(pl[("fresh", r["name"])]) for r in fe])
        strata[label] = {c: _rate(int(v[c][m].sum()), int(m.sum())) for c in ("base", "a", "b")}
    diag["strata"] = strata

    res = {"bead": "mathgraph-6ns", "protocol": PREREG, "window_lines": W,
           "seed": SEED, "bootstrap": BOOT, "plan": pmeta, "dense": dmeta,
           "threshold": {"tau": tau, "strict": strict, "coverage": COVERAGE, "fit_per_arm": n,
                         "pool": "fresh fit half (base) + equal-size sample of xfit positives' fit half"},
           "eval_n": {"fresh": len(fe), "time": len(te)},
           "false_match": rates, "kill_test": kt, "verdict": verdict(kt), "diagnostics": diag,
           "gates_pass": all(x["passes"] for x in (pmeta["G1"], pmeta["G2"],
                                                   dmeta["G3_time"], dmeta["G4_positives"])),
           "licence": "Counts and rates only; no mathlib text or names."}
    with open(results, "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=2)
        fh.write("\n")
    return res


def main(argv=None) -> None:
    import argparse
    p = argparse.ArgumentParser(prog="python -m mathgraph.blockmask")
    p.add_argument("stage", choices=["plan", "dense", "report"])
    p.add_argument("--data", default=os.environ.get("MATHGRAPH_DATA", "./mathgraph-data"))
    p.add_argument("--nov", help="mathlib4 checkout at NOV (default: <data>/mathlib4-nov)")
    p.add_argument("--out", default="./mathgraph-data/blockmask")
    p.add_argument("--results", default="results/blockmask.json")
    a = p.parse_args(argv)
    if a.stage == "plan":
        r = plan(a.data, a.out, a.nov or os.path.join(a.data, "mathlib4-nov"))
    elif a.stage == "dense":
        r = run_dense(a.data, a.out)
    else:
        r = report(a.data, a.out, a.results)
        r = {k: r[k] for k in ("threshold", "false_match", "verdict", "gates_pass")}
    print(json.dumps(r, indent=2))


if __name__ == "__main__":
    main()

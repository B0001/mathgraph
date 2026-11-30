"""Pool-size-corrected confidence bake-off on fresh blueprint projects (mathgraph-33z).

Fit every rule's threshold on the six burned replay projects (dev), then score
the rules once, on blueprint projects nobody has scored, chosen by the
mechanical rule in sandbox-handoffs/mathgraph-poolconf-prereg.md. Extraction
and bge ranking are replay.py's, imported read-only; this module only adds a
top-100 score dump, the rules, and the scoring.

    HF_HUB_OFFLINE=1 MATHGRAPH_DATA=... python -m mathgraph.poolconf dev   [dev_clones]   [dev.json]
    MATHGRAPH_DATA=... python -m mathgraph.poolconf census [fresh_clones] [fresh.json]   # selection only, no scores
    HF_HUB_OFFLINE=1 MATHGRAPH_DATA=... python -m mathgraph.poolconf fresh [fresh_clones] [fresh.json]
    python -m mathgraph.poolconf score [dev.json] [fresh.json] [results/poolconf.json]
"""

from __future__ import annotations

import collections
import json
import math
import os
import subprocess
import sys

import numpy as np

from . import replay
from .bench_pretrained import wilson
from .replay import PREFIX, Encoder, Repo, auroc, bge_answer, cut, query, statement_events, tag_events

DATA = replay.DATA
R3 = os.path.join(DATA, "r3")
TOPK = 100
ALPHA = 0.10
FRAC = 0.10
B_GRID = [round(0.005 * i, 3) for i in range(41)]       # 0 .. 0.200
B_PEEK = 0.05                                            # disclosed post-hoc peek, sensitivity only
BASELINES = ("cos", "margin")
TESTED = ("sep", "cosN", "evt")
RULES = BASELINES + TESTED
N_BOOT, SEED = replay.B, replay.SEED
MIN_EVENTS, MIN_PROJECTS, MIN_POOL = 20, 4, 150

# Ordered fresh candidate list, fixed in the pre-registration: (owner/repo, pinned HEAD prefix).
FRESH = [
    ("AlexKontorovich/PrimeNumberTheoremAnd", "471f10c8164d"),
    ("leanprover-community/sphere-eversion", "33ab3d626854"),
    ("leanprover-community/flt-regular", "e66a0cf8a2a9"),
    ("RemyDegenne/brownian-motion", "8fd8dc52830c"),
    ("b-mehta/exponential-ramsey", "2cdad383b323"),
    ("b-mehta/unit-fractions", "10ef71a300cf"),
    ("emilyriehl/infinity-cosmos", "89d7dc3ed861"),
    ("fpvandoorn/BonnAnalysis", "af8a23e0fae8"),
    ("james18lpc/GibbsMeasure", "8543dfaa2223"),
    ("kbuzzard/ClassFieldTheory", "f11a56b6c915"),
    ("leanprover-community/lean-liquid", "ee4795874a99"),
    ("math-inc/strongpnt", "2f5835c32231"),
    ("mo271/FormalBook", "7df264a4d5e5"),
    ("optsuite/optlib", "5da27c5f95aa"),
    ("pitmonticone/FLT3", "a199fa0467f8"),
    ("RemyDegenne/kolmogorov_extension4", "159dbd754dec"),
    ("RemyDegenne/testing-lower-bounds", "6c303c98977b"),
    ("riccardobrasca/flt3", "e7f8239dc11e"),
    ("teorth/expdb", "e5010ca118ad"),
    ("thefundamentaltheor3m/Sphere-Packing-Lean", "03cb63c9bf51"),
    ("YaelDillies/LeanCamCombi", "367dbb28b05d"),
]


# --- extraction and the top-100 dump ---------------------------------------------

def census(repo: Repo, mathlib: set) -> tuple[list, list, collections.Counter]:
    """replay.py's extraction, unchanged, with no ranker: (tags, statement events, drops).
    Each event gets `seq`, its commit's position in replay's `git log --reverse` walk."""
    tags = tag_events(repo, mathlib)
    order = {}
    for t in tags:
        order.setdefault(t["commit"], len(order))
    events, drops = statement_events(repo, tags)
    for e in events:
        e["seq"] = order[e["commit"]]
    return tags, events, drops


def rank_dump(repo: Repo, events: list[dict], enc, topk: int = TOPK) -> None:
    """The bge half of replay.rank, line for line, plus the sorted top-k cosines and
    gold's positions among them. z is not computed (no rule uses it), so `bge.z` is -inf."""
    by_parent = collections.defaultdict(list)
    for e in events:
        by_parent[e["parent"]].append(e)
    for parent, evs in by_parent.items():
        D = repo.decls(parent)
        tagged = repo.tagged(parent)
        names = sorted(n for n in D if n not in tagged)
        pos = {n: i for i, n in enumerate(names)}
        E = enc([f"{n}. {D[n][3]}" if D[n][3] else n for n in names])
        Q = enc([PREFIX + query(e["title"], e["text"]) for e in evs])
        for e, q in zip(evs, Q):
            s = E @ q
            gold = [pos[g] for g in e["gold"] if g in pos]
            e["n_cand"] = len(names)
            e["bge"] = bge_answer(s, names, gold, math.nan, math.nan)
            top = np.argsort(-s, kind="stable")[:topk] if len(names) else np.zeros(0, int)
            gs = set(gold)
            e["top"] = [float(x) for x in s[top]]
            e["gold_pos"] = [j for j, i in enumerate(top.tolist()) if i in gs]
            e["top5"] = [names[i] for i in top[:5].tolist()]


def _mathlib() -> set:
    from .index import load
    ml = load(os.path.join(DATA, "artifacts", "idx_mathlib"))
    return {r["name"] for r in ml["rows"]}


def _encoder() -> Encoder:
    os.makedirs(os.path.join("build", "poolconf"), exist_ok=True)
    return Encoder(os.path.join("build", "poolconf", "emb_cache.npz"))


def _write(obj, path: str) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(replay._json(obj), fh, indent=1, ensure_ascii=False, allow_nan=False)


def _slim(e: dict) -> dict:
    return {k: v for k, v in e.items() if k != "text"}


def dump_dev(clones: str, out: str) -> dict:
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    mathlib, enc, events, heads = _mathlib(), _encoder(), [], {}
    for d in sorted(os.listdir(clones)):
        project = d[:-4] if d.endswith(".git") else d
        repo = Repo(os.path.join(clones, d))
        heads[project] = repo.git("rev-parse", "HEAD").decode().strip()
        _, evs, _ = census(repo, mathlib)
        rank_dump(repo, evs, enc)
        for e in evs:
            e["project"] = project
        events += evs
        enc.save()
        print(f"dev {project:22s} events {len(evs):4d}", file=sys.stderr, flush=True)
    res = {"set": "dev", "heads": heads, "encoder": replay.BGE, "events": [_slim(e) for e in events]}
    _write(res, out)
    return res


# --- fresh projects: fetch, mechanical selection, dump ------------------------------

def _dir(slug: str) -> str:
    return slug.replace("/", "__")


def fetch(slug: str, pin: str, dest: str) -> str:
    """Full bare clone, default branch pinned to the registered SHA."""
    path = os.path.join(dest, _dir(slug))
    if not os.path.exists(path):
        os.makedirs(dest, exist_ok=True)
        subprocess.run(["git", "clone", "--bare", "--quiet", f"https://github.com/{slug}", path], check=True)
    g = lambda *a: subprocess.run(["git", "-C", path, *a], capture_output=True, text=True, check=True).stdout.strip()  # noqa: E731
    if not g("rev-parse", "HEAD").startswith(pin):
        g("update-ref", g("symbolic-ref", "HEAD"), g("rev-parse", pin + "^{commit}"))
    return path


def roots(path: str) -> set:
    return set(subprocess.run(["git", "-C", path, "rev-list", "--max-parents=0", "HEAD"],
                              capture_output=True, text=True, check=True).stdout.split())


def stop(counts: dict) -> bool:
    """The registered stop rule: >= 4 qualifying projects and >= 150 pooled qualifying events."""
    q = [n for n in counts.values() if n >= MIN_EVENTS]
    return len(q) >= MIN_PROJECTS and sum(q) >= MIN_POOL


def select(dest: str, dev_clones: str, mathlib: set, fetcher=None, candidates=None) -> tuple[dict, dict]:
    """The registered mechanical selection: walk FRESH in order, skip shared histories, census each
    (no ranker, no score), stop once the rule holds. Returns (census record, {slug: (repo, events)})."""
    fetcher, candidates = fetcher or fetch, FRESH if candidates is None else candidates
    seen = set().union(*(roots(os.path.join(dev_clones, d)) for d in sorted(os.listdir(dev_clones))))
    walk, counts, kept = [], {}, {}
    for slug, pin in candidates:
        if stop(counts):
            break
        rec = {"project": slug, "pin": pin}
        walk.append(rec)
        try:
            path = fetcher(slug, pin, dest)
        except subprocess.CalledProcessError as err:
            rec["status"] = f"fetch_failed: {err}"
            continue
        r = roots(path)
        rec["head"] = subprocess.run(["git", "-C", path, "rev-parse", "HEAD"], capture_output=True,
                                     text=True, check=True).stdout.strip()
        if r & seen:
            rec["status"] = "duplicate_history"
            continue
        seen |= r
        repo = Repo(path)
        tags, evs, drops = census(repo, mathlib)
        counts[slug] = len(evs)
        rec |= {"status": "qualified" if len(evs) >= MIN_EVENTS else "too_few_events", "events": len(evs),
                "positives": sum(e["positive"] for e in evs), "negatives": sum(not e["positive"] for e in evs),
                "commits": len({e["commit"] for e in evs}),
                "tags": dict(collections.Counter(t["drop"] or t["label"] for t in tags)),
                "statement_drops": dict(drops)}
        if len(evs) >= MIN_EVENTS:
            kept[slug] = (repo, evs)
        print(f"census {slug:45s} events {len(evs):4d}", file=sys.stderr, flush=True)
    rec = {"walk": walk, "stopped_by_rule": stop(counts), "qualified": list(kept),
           "pooled_events": sum(len(v[1]) for v in kept.values())}
    return rec, kept


def dump_fresh(dest: str, out: str, dev_clones: str, rank: bool = True) -> dict:
    """Selection first, written to fresh-census.json before any score exists; then the dump."""
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    census_out, kept = select(dest, dev_clones, _mathlib())
    _write(census_out, os.path.join(os.path.dirname(out) or ".", "fresh-census.json"))
    if not rank:
        return census_out
    enc, events = _encoder(), []
    for slug, (repo, evs) in kept.items():
        rank_dump(repo, evs, enc)
        for e in evs:
            e["project"] = slug
        events += evs
        enc.save()
        print(f"fresh {slug:45s} ranked", file=sys.stderr, flush=True)
    res = {"set": "fresh", "census": census_out, "encoder": replay.BGE, "events": [_slim(e) for e in events]}
    _write(res, out)
    return res


# --- rules ------------------------------------------------------------------------

NEG = -math.inf


def gpd_pwm(y: np.ndarray) -> tuple[float, float]:
    """(xi, sigma) by probability-weighted moments (Hosking & Wallis 1987), xi clipped to [-0.5, 0.5]."""
    y = np.sort(np.asarray(y, float))
    m = len(y)
    p = (np.arange(1, m + 1) - 0.35) / m
    a0, a1 = y.mean(), ((1 - p) * y).mean()
    den = a0 - 2 * a1
    xi = float(np.clip(2 - a0 / den, -0.5, 0.5)) if den > 0 else 0.5
    sigma = 2 * a0 * a1 / den if den > 0 else 0.0
    if not sigma > 0:
        sigma = a0 * (1 - xi)
    return xi, max(float(sigma), 1e-6)


def evt(s: list, n: int) -> float:
    """-log10 p_cond: GPD tail fitted to ranks 2..k-1 above u = s_k, k = min(20, N-1),
    exponential (Gumbel-domain) fallback when N < 40, then corrected for the max of N draws."""
    if n < 5 or len(s) < 4:
        return NEG
    k = min(20, n - 1, len(s))          # len(s) = min(100, N) >= k on real dumps; guards short fixtures
    s = np.asarray(s[:k], float)
    u = s[k - 1]
    y = s[1:k - 1] - u
    m = len(y)
    xi, sigma = gpd_pwm(y) if n >= 40 else (0.0, max(float(y.mean()), 1e-6))
    z = float(s[0] - u)
    if xi == 0.0:
        lp = -z / sigma
    else:
        w, d = 1 + xi * z / sigma, 1e-6
        lw = math.log(w) if w >= d else math.log(d) + (w - d) / d     # tangent past the endpoint
        lp = -lw / xi
    zeta = m / (n - 1)
    lx = math.log(zeta) + lp                                          # log(zeta * p_tail)
    if lx < math.log(1e-8):
        lpc = math.log(n) + lx                                        # 1-(1-x)^N ~ N x
    else:
        lpc = math.log(-math.expm1(n * math.log1p(-min(math.exp(lx), 1 - 1e-16))))
    return -lpc / math.log(10)


def sep(s: list, n: int) -> float:
    if n < 2:
        return NEG
    return float(1 - np.mean(s[1:9]) / s[0])


def features(e: dict, b: float) -> dict:
    s, n = e["top"], e["n_cand"]
    if not n:
        return {r: NEG for r in RULES}
    return {"cos": s[0], "margin": s[0] - s[1] if n > 1 else NEG, "sep": sep(s, n),
            "cosN": s[0] - b * math.log10(n), "evt": evt(s, n)}


def null_score(e: dict) -> float | None:
    """Deletion null: the top-1 cosine once gold is deleted from the candidates."""
    g = set(e["gold_pos"])
    return next((x for j, x in enumerate(e["top"]) if j not in g), None)


def fit_b(dev: list[dict]) -> tuple[float, dict]:
    pos = [e for e in dev if e["positive"]]
    neg = [e for e in dev if not e["positive"]]
    curve = {}
    for b in B_GRID:
        f = lambda e: features(e, b)["cosN"]   # noqa: E731
        curve[b] = auroc([f(e) for e in pos], [f(e) for e in neg])
    best = max(B_GRID, key=lambda b: (round(curve[b], 12), -b))
    return best, curve


def conformal(events: list[dict], alpha: float = ALPHA) -> None:
    """Per-project, past-only deletion-null split-conformal on raw cos. Sets e['dnull'] to
    True (answer), False (refuse at q) or None (fewer than 9 calibration scores)."""
    by = collections.defaultdict(list)
    for e in events:
        by[e["project"]].append(e)
    for evs in by.values():
        for e in evs:
            cal = sorted(x for c in evs if c["positive"] and c["seq"] < e["seq"]
                         for x in [null_score(c)] if x is not None)
            n = len(cal)
            kq = math.ceil((n + 1) * (1 - alpha))
            e["dnull_n"] = n
            if kq > n or not e["n_cand"]:
                e["dnull"] = None if kq > n else False
                continue
            e["q"] = cal[kq - 1]
            e["dnull"] = e["top"][0] > e["q"]


# --- scoring ----------------------------------------------------------------------

def hit(e: dict, target: str) -> bool:
    return e["positive"] if target == "positive" else (e["positive"] and e["bge"]["top"] in e["gold"])


def prec(evs: list[dict], rule: str, target: str = "positive") -> float | None:
    ans = [e for e in evs if e["ans"][rule]]
    return sum(hit(e, target) for e in ans) / len(ans) if ans else None


def roc(evs: list[dict], rule: str, target: str = "positive") -> float | None:
    return auroc([e["conf"][rule] for e in evs if hit(e, target)],
                 [e["conf"][rule] for e in evs if not hit(e, target)])


def at_tau(evs: list[dict], rule: str, target: str = "positive") -> dict:
    ans = [e for e in evs if e["ans"][rule]]
    k = sum(hit(e, target) for e in ans)
    lo, hi = wilson(k, len(ans))
    return {"answered": len(ans), "n": len(evs), "coverage": round(len(ans) / len(evs), 4) if evs else None,
            "hits": k, "precision": round(k / len(ans), 4) if ans else None,
            "wilson95": [round(lo, 4), round(hi, 4)]}


def resample(evs: list[dict], n: int = N_BOOT, seed: int = SEED):
    """replay.bootstrap's commit-cluster resampling, stratified by project, yielding samples."""
    rng = np.random.default_rng(seed)
    clusters = collections.defaultdict(list)
    for e in evs:
        clusters[(e["project"], e["commit"])].append(e)
    strata = collections.defaultdict(list)
    for k in clusters:
        strata[k[0]].append(k)
    for _ in range(n):
        yield [e for p in sorted(strata) for j in rng.integers(0, len(strata[p]), len(strata[p]))
               for e in clusters[strata[p][j]]]


def boot(evs: list[dict], n: int = N_BOOT, seed: int = SEED) -> dict:
    """Per-replicate AUROC and precision of every rule; NaN where undefined."""
    out = collections.defaultdict(list)
    for smp in resample(evs, n, seed):
        for r in RULES:
            for key, v in ((f"auroc/{r}", roc(smp, r)), (f"prec/{r}", prec(smp, r))):
                out[key].append(np.nan if v is None else v)
    return {k: np.asarray(v, float) for k, v in out.items()}


def ci(v: np.ndarray) -> list | None:
    v = v[~np.isnan(v)]
    return [round(float(np.percentile(v, 2.5)), 4), round(float(np.percentile(v, 97.5)), 4)] if len(v) else None


def paired_p(a: np.ndarray, b: np.ndarray) -> float:
    """One-sided: share of replicates with a - b <= 0, an undefined side counting against a."""
    d = a - b
    return float(np.mean(np.isnan(d) | (d <= 0)))


def prepare(evs: list[dict], b: float, taus: dict | None = None) -> dict:
    for e in evs:
        e["conf"] = features(e, b)
    if taus is None:
        taus = {r: cut([e["conf"][r] for e in evs], FRAC) for r in RULES}
    for e in evs:
        e["ans"] = {r: replay.answers(e["conf"][r], *taus[r]) for r in RULES}
    return taus


def dnull_report(evs: list[dict]) -> dict:
    neg = [e for e in evs if not e["positive"]]
    pos = [e for e in evs if e["positive"]]
    dneg = [e for e in neg if e["dnull"] is not None]
    k = sum(e["dnull"] for e in dneg)
    lo, hi = wilson(k, len(dneg))
    k_all = sum(bool(e["dnull"]) for e in neg)
    lo2, hi2 = wilson(k_all, len(neg))
    return {"alpha": ALPHA, "negatives_with_q": len(dneg), "false_matches": k,
            "fmr": round(k / len(dneg), 4) if dneg else None, "wilson95": [round(lo, 4), round(hi, 4)],
            "equivalence_ub_le_1.5alpha": hi <= 1.5 * ALPHA if dneg else False,
            "refused_no_calibration": {"negatives": len(neg) - len(dneg),
                                       "positives": sum(e["dnull"] is None for e in pos)},
            "fmr_refusals_as_abstain": {"k": k_all, "n": len(neg), "wilson95": [round(lo2, 4), round(hi2, 4)]},
            "positive_coverage": round(sum(bool(e["dnull"]) for e in pos) / len(pos), 4) if pos else None,
            "answered_precision_positive": at_tau([dict(e, ans={"d": bool(e["dnull"])}) for e in evs], "d")}


def block(evs: list[dict], bt: dict | None) -> dict:
    out = {}
    for r in RULES:
        out[r] = {"at_tau": at_tau(evs, r), "auroc": _r(roc(evs, r)),
                  "correct_top1": {"at_tau": at_tau(evs, r, "correct"), "auroc": _r(roc(evs, r, "correct"))}}
        if bt:
            out[r]["auroc_ci95"] = ci(bt[f"auroc/{r}"])
            out[r]["at_tau"]["precision_bootstrap95"] = ci(bt[f"prec/{r}"])
    return out


def _r(x):
    return None if x is None else round(x, 4)


def verdicts(fresh: list[dict], res: dict, bt: dict) -> dict:
    counts = res["fresh"]["counts"]
    inconclusive = counts["events"] < MIN_POOL or counts["projects"] < MIN_PROJECTS
    out = {"inconclusive": inconclusive, "rules": {}}
    m = res["fresh"]["rules"]
    for r in RULES:
        a = m[r]["at_tau"]
        row = {"P1_wilson_lb_below_0.50": a["wilson95"][0] < 0.50,
               "P2_coverage_outside_5_20pct": not (0.05 <= (a["coverage"] or 0) <= 0.20)}
        if r in TESTED:
            p = {bl: paired_p(bt[f"prec/{r}"], bt[f"prec/{bl}"]) for bl in BASELINES}
            row["paired_p_vs"] = {bl: round(v, 4) for bl, v in p.items()}
            row["P3_fails_to_beat_cos_and_margin"] = any(v >= 0.05 for v in p.values())
            if r == "evt":
                d = (m["evt"]["auroc"] or 0) - (m["cosN"]["auroc"] or 0)
                row["auroc_minus_cosN"] = round(d, 4)
                row["auroc_minus_cosN_ci95"] = ci(bt["auroc/evt"] - bt["auroc/cosN"])
                row["P4_auroc_gain_below_0.03"] = d < 0.03
            fired = [k for k, v in row.items() if k.startswith("P") and v]
            row["killed"] = None if inconclusive else bool(fired)
            row["fired"] = fired
        else:
            row["role"] = "baseline (checks reported, no verdict)"
        out["rules"][r] = row
    return out


def score(dev_path: str, fresh_path: str, out_path: str, n_boot: int = N_BOOT) -> dict:
    with open(dev_path, encoding="utf-8") as fh:
        dev = json.load(fh)["events"]
    with open(fresh_path, encoding="utf-8") as fh:
        fj = json.load(fh)
    fresh = fj["events"]
    for e in dev + fresh:     # JSON null is an abstention's -inf
        e["bge"] = {k: (NEG if v is None and k in ("cos", "z", "zq", "margin") else v) for k, v in e["bge"].items()}
    b, curve = fit_b(dev)
    taus = prepare(dev, b)
    prepare(fresh, b, taus)
    conformal(dev)
    conformal(fresh)
    projects = sorted({e["project"] for e in fresh})
    bt = boot(fresh, n_boot) if fresh else None
    res = {"registration": "sandbox-handoffs/mathgraph-poolconf-prereg.md",
           "fit": {"b": b, "b_grid_dev_auroc": {str(k): _r(v) for k, v in curve.items()},
                   "tau": {r: {"tau": t, "inclusive": inc} for r, (t, inc) in taus.items()}},
           "dev": {"counts": _counts(dev), "rules": block(dev, None), "dnull": dnull_report(dev),
                   "reproduction_vs_replay_json": reproduction(dev)},
           "fresh": {"census": fj.get("census"), "counts": _counts(fresh),
                     "rules": block(fresh, bt) if fresh else {}, "dnull": dnull_report(fresh) if fresh else None,
                     "per_project": {p: block([e for e in fresh if e["project"] == p], None) for p in projects},
                     "per_project_dnull": {p: dnull_report([e for e in fresh if e["project"] == p])
                                           for p in projects}}}
    res["kill_test"] = verdicts(fresh, res, bt) if fresh else {"inconclusive": True}
    sens = [dict(e) for e in fresh]
    t_peek = prepare(dev_copy := [dict(e) for e in dev], B_PEEK)
    prepare(sens, B_PEEK, t_peek)
    res["sensitivity_b_peek_0.05"] = {"tau": t_peek["cosN"], "dev_auroc": _r(roc(dev_copy, "cosN")),
                                      "fresh": {"at_tau": at_tau(sens, "cosN"), "auroc": _r(roc(sens, "cosN"))}}
    res["fresh_events"] = [{k: e[k] for k in ("project", "commit", "date", "block", "positive", "labels", "gold",
                                              "n_cand", "seq", "dnull")} | {"top1": e["bge"]["top"],
                                                                            "conf": e["conf"], "ans": e["ans"]}
                           for e in fresh]
    _write(res, out_path)
    return res


def _counts(evs: list[dict]) -> dict:
    ps = sorted({e["project"] for e in evs})
    return {"events": len(evs), "positives": sum(e["positive"] for e in evs),
            "negatives": sum(not e["positive"] for e in evs), "projects": len(ps),
            "commits": len({(e["project"], e["commit"]) for e in evs}),
            "by_project": {p: {"positives": sum(e["positive"] for e in evs if e["project"] == p),
                               "negatives": sum(not e["positive"] for e in evs if e["project"] == p),
                               "median_n_cand": float(np.median([e["n_cand"] for e in evs if e["project"] == p]))}
                           for p in ps}}


def reproduction(dev: list[dict], path: str = "results/replay.json") -> dict | None:
    """Agreement of this CPU dump with the 8c3 (MPS) replay events, keyed by (project, commit, block)."""
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as fh:
        old = {(e["project"], e["commit"], e["block"]): e for e in json.load(fh)["events"]}
    ks = [(e, old.get((e["project"], e["commit"], e["block"]))) for e in dev]
    both = [(e, o) for e, o in ks if o is not None]
    d = [abs(e["bge"]["cos"] - o["bge"]["cos"]) for e, o in both if o["bge"]["cos"] is not None
         and e["bge"]["cos"] != NEG]
    return {"dev_events": len(dev), "replay_events": len(old), "matched": len(both),
            "same_label": sum(e["positive"] == o["positive"] for e, o in both),
            "same_n_cand": sum(e["n_cand"] == o["n_cand"] for e, o in both),
            "same_top1": sum(e["bge"]["top"] == o["bge"]["top"] for e, o in both),
            "same_gold_rank": sum(e["bge"]["rank"] == o["bge"]["rank"] for e, o in both),
            "max_abs_cos_diff": round(max(d), 6) if d else None}


def main(argv: list[str]) -> None:
    cmd, rest = (argv[0], argv[1:]) if argv else ("score", [])
    if cmd == "dev":
        dump_dev(*(rest or [os.path.join(DATA, "r2", "clones")]),
                 *([] if len(rest) > 1 else [os.path.join(R3, "poolconf-dev.json")]))
    elif cmd in ("fresh", "census"):
        dest = rest[0] if rest else os.path.join(R3, "fresh-clones")
        out = rest[1] if len(rest) > 1 else os.path.join(R3, "poolconf-fresh.json")
        dump_fresh(dest, out, os.path.join(DATA, "r2", "clones"), rank=cmd == "fresh")
    elif cmd == "score":
        a = rest + [os.path.join(R3, "poolconf-dev.json"), os.path.join(R3, "poolconf-fresh.json"),
                    "results/poolconf.json"][len(rest):]
        res = score(*a[:3])
        print(json.dumps(replay._json(res["kill_test"]), indent=1))
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])

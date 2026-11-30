"""Formalization-frontier forecaster (mathgraph-2xr).

Does retrieval geometry predict when a blueprint node gets its Lean
declaration? Monthly snapshots of each blueprint's history give one row per
untagged node. A row is at risk only if none of the node's eventual tags is
declared yet. It is positive if one of them first enters the tree within 90
days. The question is whether f_cos, the bge top-1 cosine from the node to
the project's existing declarations, adds to the leanblueprint "ready" signal
(f_dag), the Archon effort heuristic, the candidate count and the node age.
Pre-registration: sandbox-handoffs/mathgraph-frontier-prereg.md.

    MATHGRAPH_DATA=... python -m mathgraph.frontier count [clones] [out.json]   # no encoder
    HF_HUB_OFFLINE=1 MATHGRAPH_DATA=... nice -n 19 python -m mathgraph.frontier score [clones] [out.json]

`count` builds the risk set and prints the counts only. It is the
"count genuine positives before scoring" step. `score` adds the features and
the LOPO models. Both write `out.json`, and `score` keeps `count`'s section.
"""

from __future__ import annotations

import collections
import datetime as dt
import json
import math
import os
import pickle
import re
import sys
import tempfile

import numpy as np

from .latex import _strip_comments, parse
from .leanscan import scan_file
from .replay import (IDENT, PREFIX, Encoder, Repo, _json, lexical_aligner, query, root, short)

DATA = os.environ.get("MATHGRAPH_DATA", "./mathgraph-data")
DAY = 86400
WINDOW = 90 * DAY
GRID = [(y, m) for y in range(2022, 2027) for m in range(1, 13) if (y, m) <= (2026, 11)]
MIN_EVENTS = 250                 # INCONCLUSIVE below this many genuine events
GAIN_MIN, COS_MIN = 0.03, 0.65   # kill thresholds
B, SEED = 2000, 20261130
LAM = 1.0
LEX_TOPK = 50
BUILD = os.path.join("build", "frontier")
MATHLIBOK_RE = re.compile(r"\\mathlibok\b")
LABEL_RE = re.compile(r"\\label\{([^}]+)\}")


def month_ts(y: int, m: int) -> int:
    return int(dt.datetime(y, m, 1, tzinfo=dt.timezone.utc).timestamp())


# --- history --------------------------------------------------------------------

def _lean_path(path: str) -> bool:
    return path.endswith(".lean") and not {".lake", "lake-packages"} & set(path.split("/"))


class History:
    """The first-parent walk: commit times, and when each declared name enters and leaves F."""

    def __init__(self, repo: Repo):
        self.repo = repo
        log = repo.git("log", "--first-parent", "--reverse", "--diff-merges=first-parent", "--no-renames",
                       "--root", "--raw", "--no-abbrev", "--format=@@C %H %ct").decode("utf-8", "replace")
        commits, changes, cur = [], [], None
        for ln in log.split("\n"):
            if ln.startswith("@@C "):
                _, sha, ct = ln.split()
                commits.append((sha, int(ct)))
                cur = []
                changes.append(cur)
            elif ln.startswith(":") and cur is not None:
                meta, path = ln.split("\t", 1)
                f = meta.split()
                if _lean_path(path):
                    cur.append((path, f[2], f[3]))
        self.commits = commits
        self.scan({new for ch in changes for _, _, new in ch if set(new) != {"0"}})
        zero = lambda s: set(s) == {"0"}   # noqa: E731
        count: collections.Counter = collections.Counter()
        tree: dict[str, str] = {}
        self.entries: dict[str, list] = collections.defaultdict(list)   # name -> [(ct, sha)]
        self.exits: dict[str, set] = {}                                   # sha -> names leaving F
        for (sha, ct), ch in zip(commits, changes):
            before = {}
            for path, old, new in ch:
                old = tree.get(path) if zero(old) else old    # --root and odd merges: trust the tree
                for n in self.names(old):
                    before.setdefault(n, count[n])
                    count[n] -= 1
                if zero(new):
                    tree.pop(path, None)
                else:
                    tree[path] = new
                    for n in self.names(new):
                        before.setdefault(n, count[n])
                        count[n] += 1
            out = set()
            for n, b in before.items():
                if b <= 0 < count[n]:
                    self.entries[n].append((ct, sha))
                elif b > 0 >= count[n]:
                    out.add(n)
            if out:
                self.exits[sha] = out
        self.head_ct = commits[-1][1] if commits else 0

    def names(self, blob: str | None) -> set:
        if not blob or blob not in self.repo.lean:
            return set()
        return {x[0] for x in self.repo.lean[blob]}

    def scan(self, blobs: set) -> None:
        """leanscan each blob once, into the Repo's cache in replay's format."""
        todo = sorted(b for b in blobs if b not in self.repo.lean)
        with tempfile.TemporaryDirectory() as d:
            tmp = os.path.join(d, "blob.lean")
            for i in range(0, len(todo), 400):
                for s, text in self.repo.read(todo[i:i + 400]).items():
                    with open(tmp, "w", encoding="utf-8") as fh:
                        fh.write(text)
                    self.repo.lean[s] = [(root(x.name), x.kind, x.line, x.head) for x in scan_file(tmp, "")]

    def at(self, t: int) -> str | None:
        """The last first-parent commit with timestamp <= t."""
        snap = None
        for sha, ct in self.commits:
            if ct <= t:
                snap = sha
        return snap

    def first_entry(self, names, t0: int, t1: int):
        """The earliest (ct, sha, name) entry in (t0, t1] among `names`, or None."""
        hits = [(ct, sha, n) for n in names for ct, sha in self.entries.get(n, ()) if t0 < ct <= t1]
        return min(hits) if hits else None


# --- blueprint nodes ------------------------------------------------------------

def _mathlibok_labels(src: str) -> set:
    """Labels whose enclosing environment (from the nearest \\begin before the label to the
    nearest \\end after it) carries \\mathlibok. latex.parse strips the macro."""
    out = set()
    for m in LABEL_RE.finditer(src):
        a = src.rfind("\\begin{", 0, m.start())
        b = src.find("\\end{", m.end())
        if MATHLIBOK_RE.search(src[max(a, 0): b if b >= 0 else len(src)]):
            out.add(m.group(1).strip())
    return out


def parse_nodes(text: str) -> list[dict]:
    """Labelled statement blocks of one .tex source, with their attached proofs folded in."""
    src = _strip_comments(text)
    blocks = parse(text)
    mlok = _mathlibok_labels(src)
    proofs = collections.defaultdict(list)
    for b in blocks:
        if b.kind == "proof" and b.proof_of:
            proofs[b.proof_of].append(b)
    out = []
    for b in blocks:
        if b.kind not in ("theorem", "definition") or not b.label:
            continue
        ps = proofs.get(b.id, [])
        out.append({"label": b.label, "title": b.title, "text": b.text, "tags": list(b.declared_lean),
                    "leanok": b.lean_ok, "mathlibok": b.label in mlok,
                    "uses": sorted(set(b.uses).union(*(p.uses for p in ps))),
                    "chars": len(b.text) + sum(len(p.text) for p in ps)})
    return out


class Blueprint:
    def __init__(self, repo: Repo):
        self.repo, self.cache = repo, {}

    def nodes(self, commit: str) -> dict[str, dict]:
        files = self.repo.blobs(commit, ".tex", ("blueprint",))
        todo = sorted({s for s, _ in files if s not in self.cache})
        for s, text in self.repo.read(todo).items():
            self.cache[s] = parse_nodes(text)
        out = {}
        for s, p in sorted(files, key=lambda x: x[1]):
            for n in self.cache[s]:
                out.setdefault(n["label"], {**n, "path": p})
        return out


def dag_features(node: dict, nodes: dict) -> tuple[float, int]:
    """f_dag (share of resolvable \\uses parents marked \\leanok/\\mathlibok; 1 if none)
    and the Archon count of unproven parents."""
    par = [nodes[u] for u in node["uses"] if u in nodes and u != node["label"]]
    ok = sum(p["leanok"] or p["mathlibok"] for p in par)
    return (ok / len(par) if par else 1.0), len(par) - ok


# --- risk set -------------------------------------------------------------------

def valid_tag(x: str) -> bool:
    return bool(IDENT.fullmatch(x)) and ".." not in x and not x.endswith(".")


def risk_rows(project: str, repo: Repo, hist: History, bp: Blueprint, mathlib: set,
              grid=GRID) -> tuple[list[dict], collections.Counter]:
    """Every untagged labelled node at every used snapshot, classified by the registered rules."""
    head = hist.commits[-1][0]
    snaps = []                                    # (t, sha, nodes) for every grid month with history
    for y, m in grid:
        t = month_ts(y, m)
        sha = hist.at(t)
        if sha:
            nodes = bp.nodes(sha)
            if nodes:
                snaps.append((t, sha, nodes))
    head_nodes = bp.nodes(head)
    later: list[dict] = [dict() for _ in snaps]   # label -> eventual tag union after snapshot i
    acc: dict = collections.defaultdict(set)
    for lab, n in head_nodes.items():
        acc[lab] |= {x for x in n["tags"] if valid_tag(x)}
    for i in range(len(snaps) - 1, -1, -1):
        later[i] = {k: set(v) for k, v in acc.items()}
        for lab, n in snaps[i][2].items():
            acc[lab] |= {x for x in n["tags"] if valid_tag(x)}
    first_seen: dict = {}
    rows, strata = [], collections.Counter()
    for i, (t, sha, nodes) in enumerate(snaps):
        for lab in nodes:
            first_seen.setdefault(lab, t)
        if t + WINDOW > hist.head_ct:
            continue                               # right-censored
        F = repo.decls(sha)
        for lab, n in nodes.items():
            if n["tags"]:
                strata["tagged"] += 1
                continue
            G = sorted(later[i].get(lab, ()))
            row = {"project": project, "label": lab, "t": t, "month": dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%Y-%m"),
                   "snap": sha, "G": G, "y": 0, "stratum": "at_risk"}
            ent = hist.first_entry(G, t, t + WINDOW)
            if n["mathlibok"] or any(g in mathlib for g in G):
                row["stratum"] = "mathlib"
            elif any(g in F for g in G):
                row["stratum"] = "already_formalized"
                row["tagged_within_90d"] = any(
                    lab in nd and nd[lab]["tags"] for tt, _, nd in snaps[i + 1:] if tt <= t + WINDOW)
            elif ent and short(ent[2]) in {short(x) for x in hist.exits.get(ent[1], ())}:
                row["stratum"] = "rename"
            else:
                row["y"] = int(ent is not None)
                row["rename_strict"] = bool(ent and hist.exits.get(ent[1]))
                if ent:
                    row["entry"] = {"name": ent[2], "commit": ent[1], "days": round((ent[0] - t) / DAY, 1)}
                f_dag, unproven = dag_features(n, nodes)
                row.update({"f_dag": f_dag, "unproven": unproven, "log_chars": math.log1p(n["chars"]),
                            "age": (t - first_seen[lab]) / (30.4375 * DAY),
                            "title": n["title"], "text": n["text"]})
            strata[row["stratum"]] += 1
            rows.append(row)
    return rows, strata


def counts(rows: list[dict], strata_by_project: dict) -> dict:
    risk = [r for r in rows if r["stratum"] == "at_risk"]
    events = {(r["project"], r["label"]) for r in risk if r["y"]}
    projects = sorted(strata_by_project)

    def block(rs):
        ev = {(r["project"], r["label"]) for r in rs if r["y"]}
        return {"rows": len(rs), "positive_rows": sum(r["y"] for r in rs), "events": len(ev),
                "nodes": len({(r["project"], r["label"]) for r in rs}),
                "snapshots": len({(r["project"], r["t"]) for r in rs})}

    af = [r for r in rows if r["stratum"] == "already_formalized"]
    return {
        "genuine_events": len(events), "gate_min_events": MIN_EVENTS, "inconclusive": len(events) < MIN_EVENTS,
        "at_risk": block(risk),
        "by_project": {p: {**block([r for r in risk if r["project"] == p]),
                           "strata": dict(strata_by_project[p])} for p in projects},
        "by_year": {y: block([r for r in risk if r["month"][:4] == y]) for y in sorted({r["month"][:4] for r in risk})},
        "strata": dict(sum((collections.Counter(s) for s in strata_by_project.values()), collections.Counter())),
        "already_formalized_stratum": {"rows": len(af), "nodes": len({(r["project"], r["label"]) for r in af}),
                                       "tagged_within_90d_rows": sum(r["tagged_within_90d"] for r in af)},
        "ever_tagged": block([r for r in risk if r["G"]]),
        "rename_strict_positive_rows": sum(r["y"] and r["rename_strict"] for r in risk),
        "entry_days_median": float(np.median([r["entry"]["days"] for r in risk if r["y"]])) if events else None,
    }


# --- scoring features -----------------------------------------------------------

def excluded(G: list, names: list) -> np.ndarray:
    """The pool mask: the eventual gold and every declaration sharing a gold's last component."""
    gold, shorts = set(G), {short(g) for g in G}
    return np.array([n in gold or short(n) in shorts for n in names], bool)


def add_scores(rows: list[dict], repos: dict, enc, trans: dict | None) -> None:
    """f_cos, f_lex and log n_cand for the at-risk rows, one snapshot at a time."""
    by_snap = collections.defaultdict(list)
    for r in rows:
        if r["stratum"] == "at_risk":
            by_snap[(r["project"], r["snap"])].append(r)
    for k, ((project, sha), rs) in enumerate(sorted(by_snap.items())):
        D = repos[project].decls(sha)
        names = sorted(D)
        E = enc([f"{n}. {D[n][3]}" if D[n][3] else n for n in names])
        Q = enc([PREFIX + query(r["title"], r["text"]) for r in rs])
        S = Q @ E.T if len(names) else np.zeros((len(rs), 0), np.float32)
        al = lexical_aligner(names, D, trans) if names and trans is not None else None
        for r, s in zip(rs, S):
            mask = excluded(r["G"], names)
            pool = int((~mask).sum())
            r["n_cand"], r["log_n_cand"] = pool, math.log1p(pool)
            r["f_cos"] = float(np.where(mask, -np.inf, s).max()) if pool else 0.0
            r["f_lex"] = lex_conf(al, r, set(np.asarray(names)[mask].tolist()))
        if k % 20 == 0:
            print(f"  scored {k + 1}/{len(by_snap)} snapshots", file=sys.stderr)
            if hasattr(enc, "save"):
                enc.save()


def lex_conf(al, r: dict, banned: set) -> float:
    """Coverage of the first top-50 lexical hit outside the excluded names; 0 on abstention."""
    if al is None:
        return 0.0
    res = al._score(al.query_weights(r["text"], title=r["title"]), LEX_TOPK)
    if len(res) != 4 or not len(res[0]) or not res[2]:
        return 0.0
    ids, _, mass, raw = res
    for i, rw in zip(ids, raw):
        if al.rows[int(i)]["name"] not in banned:
            return float(rw / mass)
    return 0.0


# --- models ---------------------------------------------------------------------

BASE = ["f_dag", "log_chars", "unproven", "log_n_cand", "age"]
MODELS = {"base": (BASE, True), "full": (BASE + ["f_cos"], True), "cos_only": (["f_cos"], False),
          "base_lex": (BASE + ["f_lex"], True), "full_lex": (BASE + ["f_cos", "f_lex"], True)}


def auroc(score, y) -> float | None:
    """Mann-Whitney AUROC from average ranks (ties count 1/2)."""
    score, y = np.asarray(score, float), np.asarray(y, bool)
    n1, n0 = int(y.sum()), int((~y).sum())
    if not n1 or not n0:
        return None
    _, inv, cnt = np.unique(score, return_inverse=True, return_counts=True)
    ranks = (np.cumsum(cnt) - (cnt - 1) / 2.0)[inv]
    return float((ranks[y].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def fit_logistic(X: np.ndarray, y: np.ndarray, lam: float = LAM, iters: int = 100) -> np.ndarray:
    """L2-penalised logistic regression by Newton's method; column 0 is the unpenalised intercept."""
    w = np.zeros(X.shape[1])
    pen = np.full(X.shape[1], lam)
    pen[0] = 0.0
    for _ in range(iters):
        p = 1 / (1 + np.exp(-np.clip(X @ w, -35, 35)))
        g = X.T @ (p - y) + pen * w
        H = (X * (p * (1 - p))[:, None]).T @ X + np.diag(pen) + 1e-9 * np.eye(X.shape[1])
        step = np.linalg.solve(H, g)
        w -= step
        if np.abs(step).max() < 1e-8:
            break
    return w


def design(rows: list[dict], cols: list, fe: bool, train_mask: np.ndarray) -> np.ndarray:
    """[1, standardised cols (training-fold moments), project-month one-hots seen in training]."""
    Xc = np.array([[r[c] for c in cols] for r in rows], float)
    mu, sd = Xc[train_mask].mean(0), Xc[train_mask].std(0)
    Xc = (Xc - mu) / np.where(sd > 0, sd, 1.0)
    parts = [np.ones((len(rows), 1)), Xc]
    if fe:
        keys = sorted({(r["project"], r["month"]) for r, m in zip(rows, train_mask) if m})
        pos = {k: i for i, k in enumerate(keys)}
        F = np.zeros((len(rows), len(keys)))
        for i, r in enumerate(rows):
            j = pos.get((r["project"], r["month"]))
            if j is not None:
                F[i, j] = 1.0
        parts.append(F)
    return np.hstack(parts)


def lopo(rows: list[dict], cols: list, fe: bool) -> np.ndarray:
    """Out-of-fold predicted logits, each project predicted by a model fitted on the rest."""
    y = np.array([r["y"] for r in rows], float)
    proj = np.array([r["project"] for r in rows])
    out = np.full(len(rows), np.nan)
    for p in sorted(set(proj)):
        tr = proj != p
        if len(set(y[tr])) < 2:
            continue
        X = design(rows, cols, fe, tr)
        out[~tr] = X[~tr] @ fit_logistic(X[tr], y[tr])
    return out


def cluster_boot(groups: list[np.ndarray], stat, n: int = B, seed: int = SEED, strata=None) -> dict:
    """Percentile 95% interval of stat(index array) over resampled clusters. `strata` (one key per
    cluster) resamples within each stratum."""
    rng = np.random.default_rng(seed)
    strata = strata or ["_"] * len(groups)
    by = collections.defaultdict(list)
    for g, s in zip(groups, strata):
        by[s].append(g)
    vals, skipped = [], 0
    for _ in range(n):
        idx = np.concatenate([gs[j] for s in sorted(by) for gs in (by[s],)
                              for j in rng.integers(0, len(gs), len(gs))])
        v = stat(idx)
        if v is None:
            skipped += 1
        else:
            vals.append(v)
    ci = [round(float(np.percentile(vals, 2.5)), 4), round(float(np.percentile(vals, 97.5)), 4)] if vals else None
    return {"ci95": ci, "skipped": skipped}


def evaluate(rows: list[dict], n_boot: int = B) -> dict:
    y = np.array([r["y"] for r in rows], bool)
    proj = np.array([r["project"] for r in rows])
    preds = {m: lopo(rows, cols, fe) for m, (cols, fe) in MODELS.items()}
    preds["raw_f_cos"] = np.array([r["f_cos"] for r in rows], float)
    ok = ~np.isnan(preds["full"]) & ~np.isnan(preds["base"])

    def au(m):
        return lambda i: auroc(preds[m][i], y[i])

    def gain(i):
        a, b = auroc(preds["full"][i], y[i]), auroc(preds["base"][i], y[i])
        return None if a is None or b is None else a - b

    idx_all = np.flatnonzero(ok)
    proj_groups = [idx_all[proj[idx_all] == p] for p in sorted(set(proj[idx_all]))]
    nodes = collections.defaultdict(list)
    for i in idx_all:
        nodes[(rows[i]["project"], rows[i]["label"])].append(i)
    node_keys = sorted(nodes)
    node_groups = [np.array(nodes[k]) for k in node_keys]
    node_strata = [k[0] for k in node_keys]
    out = {"n_rows": int(ok.sum()), "n_pos_rows": int(y[ok].sum()), "models": {}, "per_project": {}}
    for m in list(MODELS) + ["raw_f_cos"]:
        out["models"][m] = {"pooled_lopo_auroc": _r(au(m)(idx_all)),
                            "project_boot": cluster_boot(proj_groups, au(m), n_boot),
                            "node_boot": cluster_boot(node_groups, au(m), n_boot, strata=node_strata)}
        out["per_project"][m] = {p: _r(au(m)(g)) for p, g in zip(sorted(set(proj[idx_all])), proj_groups)}
    g = gain(idx_all)
    out["gain"] = {"point": _r(g), "project_boot": cluster_boot(proj_groups, gain, n_boot),
                   "node_boot": cluster_boot(node_groups, gain, n_boot, strata=node_strata)}
    out["gain_lex_over_base"] = _r(_sub(au("base_lex")(idx_all), au("base")(idx_all)))
    out["gain_lex_over_full"] = _r(_sub(au("full_lex")(idx_all), au("full")(idx_all)))
    return out


def _sub(a, b):
    return None if a is None or b is None else a - b


def _r(x):
    return None if x is None else round(float(x), 4)


def kill_test(ev: dict, inconclusive: bool) -> dict:
    g = ev["gain"]["point"]
    lo = (ev["gain"]["project_boot"]["ci95"] or [0.0])[0]
    cos = ev["models"]["cos_only"]["pooled_lopo_auroc"]
    k_gain = g is None or g < GAIN_MIN
    k_ci = lo <= 0
    k_cos = cos is None or cos < COS_MIN
    killed = k_gain or k_ci or k_cos
    return {"gain_below_0.03": k_gain, "gain_project_ci_includes_0": k_ci, "cos_only_auroc_below_0.65": k_cos,
            "killed": killed, "verdict": "INCONCLUSIVE" if inconclusive else ("KILL" if killed else "SURVIVE")}


def score(rows: list[dict], cnt: dict, n_boot: int = B) -> dict:
    risk = [r for r in rows if r["stratum"] == "at_risk"]
    ev = evaluate(risk, n_boot)
    res = {"primary": ev, "kill_test": kill_test(ev, cnt["inconclusive"]), "sensitivity": {}}
    first = {}
    for r in sorted(risk, key=lambda r: r["t"]):
        first.setdefault((r["project"], r["label"]), r)
    for name, sub in (("ever_tagged", [r for r in risk if r["G"]]),
                      ("rename_strict", [r for r in risk if not (r["y"] and r["rename_strict"])]),
                      ("first_row_per_node", list(first.values()))):
        e = evaluate(sub, n_boot)
        res["sensitivity"][name] = {"n_rows": e["n_rows"], "n_pos_rows": e["n_pos_rows"], "gain": e["gain"],
                                    "cos_only": e["models"]["cos_only"]["pooled_lopo_auroc"],
                                    "full": e["models"]["full"]["pooled_lopo_auroc"],
                                    "base": e["models"]["base"]["pooled_lopo_auroc"]}
    return res


# --- driver ---------------------------------------------------------------------

def build_rows(clones: str, mathlib: set) -> tuple[list, dict, dict, dict]:
    rows, strata, repos, heads = [], {}, {}, {}
    for d in sorted(os.listdir(clones)):
        project = d[:-4] if d.endswith(".git") else d
        repo = Repo(os.path.join(clones, d))
        hist = History(repo)
        rs, st = risk_rows(project, repo, hist, Blueprint(repo), mathlib)
        rows += rs
        strata[project], repos[project], heads[project] = st, repo, hist.commits[-1][0]
        print(f"{project:22s} rows {len(rs):6d}  at-risk {st['at_risk']:6d}  "
              f"pos-rows {sum(r['y'] for r in rs):5d}", file=sys.stderr)
    return rows, strata, repos, heads


def main(cmd: str = "count", clones: str | None = None, out_path: str = "results/frontier.json") -> dict:
    from .index import load

    clones = clones or os.path.join(DATA, "r2", "clones")
    ml = load(os.path.join(DATA, "artifacts", "idx_mathlib"))
    mathlib, trans = {r["name"] for r in ml["rows"]}, ml["trans"]
    del ml
    os.makedirs(BUILD, exist_ok=True)
    rows, strata, repos, heads = build_rows(clones, mathlib)
    cnt = counts(rows, strata)
    prev = {}
    if os.path.exists(out_path):
        with open(out_path, encoding="utf-8") as fh:
            prev = json.load(fh)
    res = {"bead": "mathgraph-2xr", "heads": heads, "encoder": "BAAI/bge-small-en-v1.5",
           "window_days": 90, "grid": [f"{y}-{m:02d}" for y, m in (GRID[0], GRID[-1])], "counts": cnt}
    if cmd == "score":
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        enc = Encoder(os.path.join(BUILD, "emb_cache.npz"))   # cached by node/declaration text
        add_scores(rows, repos, enc, trans)
        enc.save()
        res.update(score(rows, cnt))
        with open(os.path.join(BUILD, "rows.pkl"), "wb") as fh:
            pickle.dump(rows, fh)
    elif prev.get("kill_test"):
        res = {**prev, "counts": cnt}
    else:
        res["kill_test"] = {"verdict": "PENDING", "note": "count only; run `frontier score` (needs bge-small)"}
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(_json(res), fh, indent=1, ensure_ascii=False, allow_nan=False)
    return res


if __name__ == "__main__":
    a = sys.argv[1:]
    out = main(*a[:3])
    print(json.dumps(_json({k: v for k, v in out.items() if k not in ("heads",)}), indent=1))

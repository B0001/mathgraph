"""Coronene SQD energies from replay, cascade and sign-scrambled samples (mathgraph-gfml).

Preregistered in sandbox-handoffs/mathgraph-gfml-prereg.md. Subcommands (key=value options):

  digitize                  Fig. 5a of arXiv:2508.02578v3 from its vector paths (needs pymupdf)
  sqd D=.. arms=.. N=.. readoff=1 out=..
                            Cartesian SCI on the top-m spin-symmetrized strings, m = round(sqrt(D));
                            readoff=1 also reads the paper's nested |c|-ordered energies off the largest D
  cipsi cutoffs=.. out=..   PySCF selected CI from HF at each select_cutoff
  score                     decisions -> results/mathgraph-gfml.json
  check                     self-check of the string ranking and the read-off

sqd and cipsi append one JSON line per solve to `out` and skip solves already there, so an
interrupted run resumes where it stopped.
"""
import hashlib
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get("MATHGRAPH_DATA", ROOT / "mathgraph-data"))
HAM = DATA / "qchem/coronene_cas2424.json"
NPZ = DATA / "coronene-replay"
PDF = DATA / "external/sqdrift/2508.02578v3.pdf"
FIG = ROOT / "results/mathgraph-gfml-fig5a.json"
RESULT = ROOT / "results/mathgraph-gfml.json"
NORB, NEL = 24, 12
TARGETS = (29737, 10**5, 10**6, 4 * 10**6, 10**7)          # preregistered grid
HW_D = (10**3, 5 * 10**3, 10**4, 5 * 10**4, 10**5, 5 * 10**5, 10**6, 5 * 10**6, 10**7)   # Fig. 5a grid
ARMS, NS = ("P", "C", "Pscr"), (5, 10, 15, 20)
DMRG, FCIQMC = -916.2904252842688, -916.290      # mathgraph-b7b5; paper


def digitize():
    """Marker centres of Fig. 5a mapped through its own grid lines (x: decades, y: 0.01 Ha steps)."""
    import fitz
    page = fitz.open(PDF)[12]
    dr = [d for d in page.get_drawings() if d["rect"].x1 < 320]   # panel (a)
    gray = [d for d in dr if d.get("type") == "s" and np.allclose(d["color"], .62, atol=.01)]
    vx = sorted({(d["rect"].x0 + d["rect"].x1) / 2 for d in gray if d["rect"].width < .5})
    hy = sorted({(d["rect"].y0 + d["rect"].y1) / 2 for d in gray if d["rect"].height < .5})
    assert len(vx) == 6 and len(hy) == 8, (vx, hy)
    X, Y = np.polyfit(vx, range(3, 9), 1), np.polyfit(hy, np.linspace(-916.22, -916.29, 8), 1)
    legend_y = 71.31   # legend row, above the plot; the D = 1e3 markers sit above it, clipped
    names = {(.333, .833, .417): "sqdrift_5", (.2, .8, .3): "sqdrift_10", (.167, .667, .25): "sqdrift_15",
             (.133, .533, .2): "sqdrift_20", (.571, .7, .829): "ext_sqdrift_5", (.267, .467, .667): "ext_sqdrift_15",
             (.933, .4, .467): "hci", (.667, .2, .467): "hci_pt2"}
    curves = {v: [] for v in names.values()}
    for d in dr:
        f, r = d.get("fill"), d["rect"]
        key = f and tuple(round(c, 3) for c in f)
        if d.get("type") == "fs" and key in names and r.width < 7 and r.height < 7:
            cx, cy = (r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2
            if abs(cy - legend_y) > .05:
                curves[names[key]].append([float(10 ** np.polyval(X, cx)), float(np.polyval(Y, cy))])
    refs = {}
    for d in dr:   # horizontal reference lines, identified by dash pattern or colour
        r = d["rect"]
        if d.get("type") == "s" and r.height < .5 and r.width > 100 and r.y0 > 86:
            tag = {"[ 3.7 1.6 ] 0": "cisd", "[ 3 1 1 1 ] 0": "ccsd", "[ 1 1 ] 0": "ccsd_t"}.get(d.get("dashes"))
            if np.allclose(d["color"], (.4, .8, .933), atol=.01):
                tag = "fciqmc"
            if tag:
                refs[tag] = float(np.polyval(Y, (r.y0 + r.y1) / 2))
    rec = dict(source="arXiv:2508.02578v3 Fig. 5a (page 13), vector paths read with PyMuPDF " + fitz.__version__,
               pdf_sha256=hashlib.sha256(PDF.read_bytes()).hexdigest(),
               method="marker-centre coordinates mapped linearly (log10 D) through the 6 vertical and 8 "
                      "horizontal grid lines; legend markers dropped; D = 1e3 points lie above the plotted range",
               grid_fit_max_residual_ha=float(np.abs(np.polyval(Y, hy) - np.linspace(-916.22, -916.29, 8)).max()),
               uncertainty_ha=1e-3, references_read=refs,
               curves={k: sorted(v) for k, v in curves.items()})
    FIG.write_text(json.dumps(rec, indent=1) + "\n")
    print({k: len(v) for k, v in curves.items()}, refs)


def hamiltonian():
    d = json.loads(HAM.read_text())
    return np.array(d["h1"]), np.array(d["eri"]), float(d["energy_offset"])


def ranked_strings(arm, N):
    """Alpha and beta strings pooled over k and both spins, by decreasing shot count (ties: string value)."""
    z = np.load(NPZ / f"{arm}-eff-N{N}.npz")
    det, cnt = z["det"].astype(np.uint64), z["count"].astype(np.int64)
    s = np.r_[det & np.uint64((1 << NORB) - 1), det >> np.uint64(NORB)].astype(np.int64)
    u, inv = np.unique(s, return_inverse=True)
    f = np.bincount(inv, weights=np.r_[cnt, cnt])
    order = np.lexsort((u, -f))
    return u[order], f[order]


def done(out):
    return [json.loads(l) for l in Path(out).read_text().splitlines()] if Path(out).exists() else []


def save_weights(path, c, top=10**6):
    """The largest |c|^2 of a solution, in decreasing order."""
    w = np.abs(np.asarray(c).ravel()) ** 2
    np.save(path, -np.sort(-w)[:top])


def embed(c, s):
    """A solution on a nested (top-m') string set, zero-padded onto the sorted strings s, as a Davidson start."""
    from pyscf.fci import selected_ci
    if c is None:
        return None
    i = np.searchsorted(s, c._strs[0])
    assert np.array_equal(s[i], c._strs[0]) and np.array_equal(c._strs[0], c._strs[1])
    g = np.zeros((len(s), len(s)))
    g[np.ix_(i, i)] = c
    return selected_ci._as_SCIvector(g, (s, s))


def readoff(h2e, c, strs, ecore, Ds):
    """Energies of the |c|-ordered nested truncations of one Cartesian solution (Fig. 5a protocol).

    A truncation is evaluated exactly in the Cartesian product of the alpha and beta strings it touches.
    A D at or above the solution's dimension reads the untruncated vector.
    """
    from pyscf.fci import selected_ci
    flat = np.asarray(c).ravel()
    order = np.argsort(-np.abs(flat), kind="stable")
    out = {}
    for D in Ds:
        keep = order[:min(D, len(flat))]
        ia, ib = np.divmod(keep, len(strs))
        ua, ub = np.unique(ia), np.unique(ib)
        v = np.zeros((len(ua), len(ub)))
        v[np.searchsorted(ua, ia), np.searchsorted(ub, ib)] = flat[keep]
        sub = (strs[ua], strs[ub])
        v = selected_ci._as_SCIvector(v, sub)
        hv = selected_ci.contract_2e(h2e, v, NORB, (NEL, NEL), selected_ci._all_linkstr_index(sub, NORB, (NEL, NEL)))
        out[str(D)] = float(np.vdot(v, hv) / np.vdot(v, v) + ecore)
    return out


def sqd(targets=TARGETS, arms=ARMS, Ns=NS, out=DATA / "gfml/sqd.jsonl", read=False):
    from pyscf.fci import direct_spin1, selected_ci
    h1, eri, ecore = hamiltonian()
    h2e = direct_spin1.absorb_h1e(h1, eri, NORB, (NEL, NEL), .5) if read else None
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    have = {(r["arm"], r["N"], r["m"]) for r in done(out)}
    for N in Ns:
        ranked = {arm: ranked_strings(arm, N) for arm in arms}
        last = {}   # arm -> previous solution, the Davidson start for the next (larger, nested) string set
        for D in sorted(targets):   # D-major: a time-out leaves complete arm triples at every finished D
            m = int(round(D ** .5))
            for arm in arms:
                strs, freq = ranked[arm]
                if (arm, N, m) in have:
                    continue
                if m > len(strs):
                    raise SystemExit(f"{arm} N={N}: {len(strs)} strings < m = {m}")
                s = np.sort(strs[:m])
                t, sci = time.time(), selected_ci.SCI()
                e, c = selected_ci.kernel_fixed_space(sci, h1, eri, NORB, (NEL, NEL), ci_strs=(s, s),
                                                      ci0=embed(last.get(arm), s), ecore=ecore)
                last[arm] = c
                rec = dict(arm=arm, N=N, D_target=D, m=m, D=m * m, energy=float(e), seconds=time.time() - t,
                           converged=bool(getattr(sci, "converged", True)),
                           min_freq=float(freq[m - 1]), next_freq=float(freq[m]) if m < len(strs) else None,
                           n_strings=len(strs), rss_gb=_rss())
                if read and D == max(TARGETS):
                    rec["readoff"] = readoff(h2e, c, s, ecore, HW_D)
                if D == max(TARGETS) and arm == "P":   # ground-state weights for mathgraph-tggn
                    save_weights(Path(out).parent / f"weights-P-N{N}.npy", c)
                with open(out, "a") as fh:
                    fh.write(json.dumps(rec) + "\n")
                print(json.dumps(rec), flush=True)


def cipsi(cutoffs=(5e-3, 2e-3, 1e-3, 5e-4, 2e-4), out=DATA / "gfml/cipsi.jsonl"):
    from pyscf.fci import selected_ci
    h1, eri, ecore = hamiltonian()
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    have = {r["cutoff"]: r for r in done(out)}
    for x in cutoffs:
        if any(r["D"] > 2 * 10**7 or r["seconds"] > 8 * 3600 for r in have.values()):
            break   # registered stop: the previous rung passed D = 2e7 or 8 h
        if x in have:
            continue
        sci = selected_ci.SCI()
        sci.select_cutoff = sci.ci_coeff_cutoff = x
        t = time.time()
        e, c = sci.kernel(h1, eri, NORB, (NEL, NEL), ecore=ecore)
        na, nb = (len(v) for v in c._strs)
        rec = dict(cutoff=x, energy=float(e), D=na * nb, na=na, nb=nb, seconds=time.time() - t, rss_gb=_rss())
        have[x] = rec
        save_weights(Path(out).parent / f"weights-cipsi-{x:g}.npy", c)
        with open(out, "a") as fh:
            fh.write(json.dumps(rec) + "\n")
        print(json.dumps(rec), flush=True)


def check():
    """Self-check: the untruncated read-off reproduces the eigenvalue and truncations stay variational."""
    from pyscf.fci import direct_spin1, selected_ci
    h1, eri, ecore = hamiltonian()
    strs, freq = ranked_strings("P", 5)
    assert freq.sum() == 2 * 3 * 1000 * 1024 and np.all(np.diff(freq) <= 0)
    s = np.sort(strs[:24])
    e, c = selected_ci.kernel_fixed_space(selected_ci.SCI(), h1, eri, NORB, (NEL, NEL), ci_strs=(s, s), ecore=ecore)
    h2e = direct_spin1.absorb_h1e(h1, eri, NORB, (NEL, NEL), .5)
    r = readoff(h2e, c, s, ecore, (10, 100, 576, 10**4))
    assert abs(r["576"] - e) < 1e-8 and abs(r["10000"] - e) < 1e-8 and min(r.values()) >= e - 1e-9, (e, r)
    flat = np.asarray(c).ravel()   # the sub-space read-off equals the full-space evaluation
    v = np.zeros_like(flat)
    v[np.argsort(-np.abs(flat), kind="stable")[:100]] = flat[np.argsort(-np.abs(flat), kind="stable")[:100]]
    v = selected_ci._as_SCIvector(v.reshape(c.shape), (s, s))
    assert abs(np.vdot(v, selected_ci.contract_2e(h2e, v, NORB, (NEL, NEL))) / np.vdot(v, v) + ecore - r["100"]) < 1e-10
    s2 = np.sort(strs[:40])   # a warm start from the nested solution converges to the same eigenvalue
    e2 = selected_ci.kernel_fixed_space(selected_ci.SCI(), h1, eri, NORB, (NEL, NEL), ci_strs=(s2, s2), ecore=ecore)[0]
    e3 = selected_ci.kernel_fixed_space(selected_ci.SCI(), h1, eri, NORB, (NEL, NEL), ci_strs=(s2, s2),
                                        ci0=embed(c, s2), ecore=ecore)[0]
    assert abs(e2 - e3) < 1e-8 and e2 <= e + 1e-9, (e, e2, e3)
    print("check ok", e, r, e2 - e3)


def _rss():
    import resource
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1 if sys.platform == "linux" else 1024) / 2**20


def score(sqd_out=DATA / "gfml/sqd.jsonl", cipsi_out=DATA / "gfml/cipsi.jsonl"):
    rows, fig = done(sqd_out), json.loads(FIG.read_text())
    E = {(r["arm"], r["N"], r["D_target"]): r for r in rows}
    gaps = {f"{arm}_N{N}_D{D}": 1e3 * (E[arm, N, D]["energy"] - E["P", N, D]["energy"])
            for arm in ("C", "Pscr") for N in NS for D in TARGETS if (arm, N, D) in E and ("P", N, D) in E}
    complete = len(gaps) == 2 * len(NS) * len(TARGETS)
    worst = max(map(abs, gaps.values()), default=None)
    primary = ("incomplete" if not complete else "equivalent" if worst <= .5 else
               "different" if worst >= 1.6 else "mixed")

    def hw(name, D):   # digitized D carries ~5e-7 relative error; a missing point raises
        return next(e for d, e in fig["curves"][name] if abs(d / D - 1) < .01)

    hardware = {}
    for N in NS:
        cart = {D: E["P", N, D]["energy"] for D in HW_D if ("P", N, D) in E}
        big = E.get(("P", N, max(TARGETS)), {}).get("readoff", {})
        for D in HW_D:
            if D == 10**3:   # D = 1e3 lies outside the plotted range
                continue
            e_hw = hw(f"sqdrift_{N}", D)
            hardware[f"N{N}_D{D}"] = dict(hw=e_hw, cartesian=cart.get(D), readoff=big.get(str(D)),
                                          cartesian_minus_hw_mha=None if D not in cart else 1e3 * (cart[D] - e_hw),
                                          readoff_minus_hw_mha=None if str(D) not in big else 1e3 * (big[str(D)] - e_hw))
    def hw_verdict(key):   # (a) readoff decides the bead's verdict; (b) cartesian is reported separately
        gaps = [v[key] for v in hardware.values()]
        return ("incomplete" if not gaps or None in gaps else "replay at least as good as hardware"
                if max(gaps) <= 1.6 else "replay worse than hardware somewhere")
    rec = dict(bead="mathgraph-gfml", prereg="sandbox-handoffs/mathgraph-gfml-prereg.md",
               verdict=primary, worst_gap_mha=worst, gaps_mha=gaps,
               hardware_verdict=hw_verdict("readoff_minus_hw_mha"),
               hardware_verdict_equal_cost=hw_verdict("cartesian_minus_hw_mha"),
               hardware=hardware, references=dict(dmrg=DMRG, fciqmc=FCIQMC, figure=fig["references_read"]),
               sqd=rows, cipsi=done(cipsi_out), fig5a=FIG.name,
               inputs={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(NPZ.glob("*-eff-N*.npz"))
                       if int(p.stem.split("N")[-1]) in NS} | {HAM.name: hashlib.sha256(HAM.read_bytes()).hexdigest()})
    RESULT.write_text(json.dumps(rec, indent=1) + "\n")
    print(primary, worst, rec["hardware_verdict"], rec["hardware_verdict_equal_cost"])


if __name__ == "__main__":
    cmd, opts = sys.argv[1], dict(a.split("=", 1) for a in sys.argv[2:])
    lists = lambda k, f: tuple(map(f, opts[k].split(","))) if k in opts else None
    if cmd == "digitize":
        digitize()
    elif cmd == "sqd":
        sqd(lists("D", int) or TARGETS, lists("arms", str) or ARMS, lists("N", int) or NS,
            opts.get("out", DATA / "gfml/sqd.jsonl"), opts.get("readoff") == "1")
    elif cmd == "cipsi":
        cipsi(lists("cutoffs", float) or (5e-3, 2e-3, 1e-3, 5e-4, 2e-4), opts.get("out", DATA / "gfml/cipsi.jsonl"))
    elif cmd == "score":
        score()
    elif cmd == "check":
        check()
    else:
        raise SystemExit(__doc__)

"""Figures for the manuscript, from committed results/*.json: python paper/make_figures.py"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "paper/figures"
BLUE, ORANGE, AQUA, GRAY, INK = "#257de0", "#f47230", "#00b894", "#8a8a8a", "#191919"   # validated, light mode
FLOOR = 1e-5   # exact zeros are drawn here (stated in the caption)
plt.rcParams.update({"font.size": 8, "axes.linewidth": .6, "axes.edgecolor": "#666666", "xtick.color": "#666666",
                     "ytick.color": "#666666", "axes.labelcolor": INK, "legend.frameon": False, "pdf.fonttype": 42})


def load(name):
    return json.loads((ROOT / "results" / name).read_text())


def series(ax, x, ys, label, color, marker):
    ax.plot(x, [max(y, FLOOR) for y in ys], color=color, lw=1.5, marker=marker, ms=4.5,
            mec="white", mew=.8, label=label)


def fig_tv():
    naph = [c for c in load("mathgraph-1qqh.json")["systems"]["naphthalene_cas1010"]["S1"]["cells"]
            if c["partition"] == "V" and c["rule"] == "effective"]
    naph.sort(key=lambda c: c["N"])
    cells = [c for c in load("mathgraph-p7qx.json")["cells"] if c["rule"] == "eff"]
    Ns = sorted({c["N"] for c in cells})
    worst = lambda key: [max(c[key] for c in cells if c["N"] == N) for N in Ns]

    fig, axes = plt.subplots(2, 1, figsize=(3.4, 4.1), sharex=True)
    a, b = axes
    x = [c["N"] for c in naph]
    series(a, x, [c["E1"] for c in naph], r"TV($P$, cascade $C$)", BLUE, "o")
    series(a, x, [c["E2"] for c in naph], r"TV($P$, sign scramble $P'$)", ORANGE, "s")
    series(a, x, [c["noise_tv"] for c in naph], r"TV($P$, fresh draws $P_2$)", AQUA, "^")
    a.plot(x, [c["pr_nu_positive"] for c in naph], color=GRAY, lw=1.2, ls="--", label=r"bound $\Pr(\nu>0)$")
    series(b, Ns, worst("tv_P_C"), None, BLUE, "o")
    series(b, Ns, worst("tv_P_Pscr"), None, ORANGE, "s")
    b.plot(Ns, worst("pr_nu_positive"), color=GRAY, lw=1.2, ls="--")
    for ax, title in ((a, "(a) naphthalene, 20 qubits"), (b, "(b) coronene, 48 qubits")):
        ax.set_yscale("log")
        ax.set_ylim(FLOOR * .7, 0.6)
        ax.grid(True, which="major", color="#e6e6e6", lw=.5)
        ax.set_axisbelow(True)
        ax.spines[["top", "right"]].set_visible(False)
        ax.set_ylabel("total variation")
        ax.text(.02, .95, title, transform=ax.transAxes, va="top", color=INK)
    a.legend(loc="lower right", fontsize=6.5, handlelength=2.2)
    b.set_xlabel(r"rotations per circuit $N$")
    b.set_xticks(Ns)
    fig.tight_layout(h_pad=.6)
    OUT.mkdir(exist_ok=True)
    fig.savefig(OUT / "fig_tv.pdf", metadata={"CreationDate": None})   # reproducible bytes
    fig.savefig(OUT / "fig_tv.png", dpi=200)


def fig_energy(gfml=ROOT / "results/mathgraph-gfml.json"):
    """Coronene energies above DMRG against subspace dimension D, one panel per excitation count N."""
    r, fig = json.loads(Path(gfml).read_text()), load("mathgraph-gfml-fig5a.json")
    dmrg = r["references"]["dmrg"]
    mha = lambda e: 1e3 * (e - dmrg)
    E = {(x["arm"], x["N"], x["D_target"]): x for x in r["sqd"]}
    fig_, axes = plt.subplots(1, 4, figsize=(7.0, 2.2), sharey=True)
    hci = fig["curves"]["hci"]
    for ax, N in zip(axes, (5, 10, 15, 20)):
        hw = [(d, e) for d, e in fig["curves"][f"sqdrift_{N}"] if d > 2e3]   # D = 1e3 lies outside the paper's axes
        ax.plot([d for d, _ in hw], [mha(e) for _, e in hw], color=GRAY, lw=1.2, marker="o", ms=3, label="hardware")
        ax.plot([d for d, _ in hci], [mha(e) for _, e in hci], color=INK, lw=.8, ls=":", label="HCI")
        if r["cipsi"]:
            ax.plot([c["D"] for c in r["cipsi"]], [mha(c["energy"]) for c in r["cipsi"]], color=INK, lw=.8, ls="-.",
                    marker=".", ms=3, label="PySCF SCI")
        big = E.get(("P", N, 10**7), {}).get("readoff")
        if big:
            ax.plot(list(map(int, big)), [mha(e) for e in big.values()], color=BLUE, lw=1.5, label="replay read-off")
        for arm, color, marker in (("P", BLUE, "o"), ("C", AQUA, "^"), ("Pscr", ORANGE, "s")):
            pts = sorted((x["D"], mha(x["energy"])) for (a, n, _), x in E.items() if a == arm and n == N)
            ax.plot(*zip(*pts), ls="none", marker=marker, ms=4, mfc="none", mec=color, mew=1,
                    label={"P": "SQD, $P$", "C": "SQD, $C$", "Pscr": "SQD, $P'$"}[arm])
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xlim(2e3, 2e8)
        ax.set_ylim(2, 240)
        ax.set_xticks([1e4, 1e5, 1e6, 1e7, 1e8])
        ax.tick_params(axis="x", labelsize=7)
        ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
        ax.set_yticks([2, 5, 10, 20, 50, 100, 200])
        ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}"))
        ax.yaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
        ax.text(.95, .95, f"$N={N}$", transform=ax.transAxes, ha="right", va="top", color=INK)
        ax.grid(True, which="major", color="#e6e6e6", lw=.5)
        ax.set_axisbelow(True)
        ax.spines[["top", "right"]].set_visible(False)
        ax.set_xlabel("subspace dimension $D$")
    axes[0].set_ylabel(r"$E-E_{\rm DMRG}$ (mHa)")
    fig_.legend(*axes[0].get_legend_handles_labels(), loc="upper center", ncol=7,
                fontsize=7, handlelength=1.8, columnspacing=1.3)
    fig_.tight_layout(w_pad=.3, rect=(0, 0, 1, .90))
    fig_.savefig(OUT / "fig_energy.pdf", metadata={"CreationDate": None})   # reproducible bytes
    fig_.savefig(OUT / "fig_energy.png", dpi=200)


def fig_replicates():
    """Mean SQD energy of the cascade and scrambled laws minus the exact law over ten shot replicates (mathgraph-uzf4)."""
    u = load("mathgraph-uzf4.json")
    tests, margin = u["tests"], u["margin_mha"]
    fig_, ax = plt.subplots(figsize=(3.4, 2.5))
    for i, t in enumerate(tests):
        color, marker = (AQUA, "^") if t["law"] == "C" else (ORANGE, "s")
        lo, hi = t["ci95_mha"]
        ax.errorbar(t["diff_mha"], i, xerr=[[t["diff_mha"] - lo], [hi - t["diff_mha"]]], color=color, marker=marker,
                    ms=3.5, lw=1, capsize=0, label={"C": "cascade $C$", "Pscr": "scramble $P'$"}[t["law"]] if i < 2 else None)
    ax.axvspan(-margin, margin, color="#f2f2f2", zorder=0)
    ax.axvline(0, color=GRAY, lw=.6)
    D = {29737: "29,737", 10**5: "$10^5$", 10**6: "$10^6$"}
    ax.set_yticks([2 * k + .5 for k in range(len(tests) // 2)])
    ax.set_yticklabels([f"$N={t['N']}$, $D=${D[t['D']]}" for t in tests[::2]], fontsize=6.5)
    ax.tick_params(axis="y", length=0)
    ax.invert_yaxis()
    ax.set_xlim(-.6, .6)
    ax.set_xlabel(r"$\bar E_{\rm law}-\bar E_P$ (mHa), mean and 95% CI")
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.legend(loc="upper right", fontsize=6.5, handlelength=1.2)
    fig_.tight_layout()
    fig_.savefig(OUT / "fig_replicates.pdf", metadata={"CreationDate": None})   # reproducible bytes
    fig_.savefig(OUT / "fig_replicates.png", dpi=200)


def sci(x):
    if x is None:
        return "--"
    if x < 1e4:
        return f"{x:g}"
    m, e = f"{x:.1e}".split("e")
    return f"${m}{{\\times}}10^{{{int(e)}}}$"


def tab_regime():
    """Body of Table tab:regime from results/mathgraph-tggn.json. Require the scored coronene inputs."""
    r = load("mathgraph-tggn.json")
    names = {"h2o_cas44": r"H$_2$O CAS(4,4)$^a$", "h4_chain_r1.5": r"H$_4$ chain$^a$", "h2o": r"H$_2$O$^a$",
             "beh2": r"BeH$_2$$^a$", "h6_chain_r2.0": r"H$_6$ chain$^a$", "n2_cas66_r1.6": r"N$_2$ CAS(6,6)$^a$",
             "naphthalene hardware": "naphthalene", "coronene r3 (ibm_boston)": "coronene, Heron r3",
             "coronene r2 (ibm_aachen)": "coronene, Heron r2", "Mn-salen": r"Mn-salen \cite{barison2026mnsalen}",
             "nuclear shell model (48Ca, 28Si, 60Zn)": r"shell model \cite{kardashin2026shell}",
             "Zundel 40q": r"Zundel$^b$ \cite{khandelwal2026zundel}", "Zundel 52q": r"Zundel$^b$"}
    lines = []
    for row in r["rows"]:
        m, g = row["measured"] or {}, row["N_guar"]
        pm = row["N_pm"]
        pending = row["system"] == "coronene_cas2424" and g is None
        cells = [names[row["row"]], str(row["qubits"]), str(row["N_hw"]), sci(row["support_bound"]),
                 f"{m['pr_nu_positive']:.2g}" if m else "--", f"{m['tv_P_C']:.2g}" if m else "--",
                 "n.r.$^c$" if pm == "not reached" else sci(pm),
                 sci(row["N_cl"]["support"]) if row["system"] else "--"]
        if pending:
            raise ValueError("Regenerate the regime table with the coronene SQD weights and read-offs")
        else:
            cells += [sci(g and g["thm1prime"]), sci(g and g["thm1"]),
                      sci(g and row["ratio_N_guar_over_N_hw"]["thm1prime"])]
        lines.append(" & ".join(cells))
    OUT.mkdir(exist_ok=True)
    (OUT / "tab_regime.tex").write_text(" \\\\\n".join(lines) + "\n")   # no \\ after the last row


if __name__ == "__main__":
    fig_tv()
    tab_regime()
    fig_replicates()
    if (ROOT / "results/mathgraph-gfml.json").exists():
        fig_energy()

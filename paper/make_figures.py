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
    fig.savefig(OUT / "fig_tv.pdf")
    fig.savefig(OUT / "fig_tv.png", dpi=200)


if __name__ == "__main__":
    fig_tv()

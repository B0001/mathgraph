# Independent Adversarial Review of the Sign-Blind Cascade Manuscript (`mathgraph-eknd`)

- **Target manuscript:** `paper/main.tex` (`mathgraph-mtci`), reading copy `sandbox-handoffs/mathgraph-mtci-manuscript.md`
- **Base revision audited:** `9614ed32b1d43f29f2d58d558411988d26ef54fc` (`HEAD` at review start)
- **Verdict:** **PASS** — 8 findings identified (2 Major mathematical correctness issues with small counterexamples, 1 Major numerical/comparison inaccuracy, 2 Moderate preregistration/control framing issues, 2 Minor mathematical/citation clarity issues, 1 Editorial bibliography ordering issue). All 8 findings were fixed directly in `paper/` and verified with regression tests in `tests/test_cascade.py`, regenerated `paper/main.pdf` and `sandbox-handoffs/mathgraph-mtci-manuscript.md`, and full test-suite gates. Zero unresolved correctness issues remain.

---

## 1. Blind-Review Protocol and Scope

Per `mathgraph-eknd`, the reviewer examined only the primary sources:

- Manuscript sources (`paper/main.tex`, `paper/sections/*.tex`, `paper/figures/tab_regime.tex`, `paper/make_figures.py`, `paper/make_markdown.py`, `paper/README.md`) and `sandbox-handoffs/mathgraph-mtci-manuscript.md`.
- Theorem notes (`sandbox-handoffs/mathgraph-ks6i-theorem.md`, `sandbox-handoffs/mathgraph-z8kj-parity.md`) and Lean 4 formalization (`sqdrift/SqDriftFormal/**/*.lean`, `sqdrift/checks/AuditAxioms.lean`).
- Preregistrations (`sandbox-handoffs/mathgraph-{1qqh,p7qx,gfml,uzf4,2lwb,n1oc,33ir,zn2s,13ph}-prereg.md`).
- Code and tests (`mathgraph/discovery/{cascade,cascade_study,verify_cascade,cascade_regime,coronene_export,coronene_sqd,coronene_replicates,sqdrift_hw,coherent_floor,fermionic_structure,verify_normal}.py`, `tests/test_*.py`).
- Result JSON records (`results/mathgraph-*.json`) and hardware artifacts (`mathgraph-data/ibm-signscramble/{circuits,job,counts}.json`).
- Primary cited paper `mathgraph-data/external/sqdrift/2508.02578v3.pdf` (Piccinelli *et al.*, v3, 5 Oct 2026) and bibliographic metadata for cited follow-up preprints (`arXiv:2611.18071`, `arXiv:2611.35955`, `arXiv:2611.11084`, `arXiv:2608.05314v2`, `Phys. Rev. Research 8, 023116`, `arXiv:2608.11569`).

Authors' interpretive summary notes (`*-results.md`, `*-novelty.md`, `*-regime.md`, `*-coronene.md`, `*-lean.md`, `mathgraph-g66f-manuscript.md`, `mathgraph-f5t6-manuscript.md`) were **not** read.

---

## 2. Findings Ranked by Severity and Disposition

| ID | Severity | Location | Issue Summary | Disposition |
|---|---|---|---|---|
| F1 | **Major** | `paper/sections/theorem.tex` (Remark `rem:noise`) | Claimed "applying any sign-independent readout channel preserves the equality" on independent-mask circuits; broken by any coherent sign-independent quantum readout channel (e.g., 1-qubit $V=e^{i\alpha X}$ before Z measurement gives $P_+ - P_- = \sin 2\alpha$). | **Fixed** in `paper/sections/theorem.tex` (restricted to classical readout assignment or fixed-flip Kraus readout before computational-basis measurement); regression test added in `tests/test_cascade.py`. |
| F2 | **Major** | `paper/sections/theorem.tex` (T6) | Stated $\mathbb E P_W$ is the cascade with hop probabilities $\mathbb E\sin^2(\theta r)$ without specifying $0$ on inactive blocks; fails when an inactive block ($o=0$) has unequal diagonal entries $a \neq b$ (giving $r = \|\delta\| > 0$ and $\sin^2(\theta r) > 0$ despite zero hop amplitude). | **Fixed** in `paper/sections/theorem.tex` ("hop probabilities $\mathbb E\sin^2(\theta r)$ on active blocks and $0$ elsewhere"); exact 2-qubit 3-step regression test added in `tests/test_cascade.py`. |
| F3 | **Major** | `paper/sections/naphthalene.tex` | Listed `2000 circuits per k` inside the bullet list introduced as "at SqDRIFT's hardware settings" (SqDRIFT hardware runs used 1000 circuits of 1024 shots); small-system shifts reported as "1--2 mHa" when actual maximum is 2.331 mHa (`beh2` $N=10$ plain). | **Fixed** in `paper/sections/naphthalene.tex` (distinguished 2000 exact-law circuits from 1000×1024 hardware runs; corrected to "up to 2.33 mHa"; clarified Fig. 7 scrambled range `0.227--0.231`, `0.403--0.406`). |
| F4 | **Moderate** | `paper/sections/reproduction.tex` | Stated unconditionally "Each preregistration was committed, and its hash pinned, before its scored run." In git history, `p7qx` preregistration (`6164fd0e`) was committed in the same commit `b5dc791` as its worker run (before host verification `b6eb489`), `2lwb` `sqdrift_hw.py` had a post-registration `submit()`/`fetch()` timeout fix in `4da062c` (scoring functions unchanged), and `gfml` added a mid-run replicate addendum (`aa869b4`) after inspecting $D\le 10^5$. | **Fixed** in `paper/sections/reproduction.tex` to state the exact provenance cleanly (citing `p7qx` worker export before host verification and `gfml`'s mid-run addendum before inspecting $D\ge 10^6$). |
| F5 | **Moderate** | `paper/sections/intro.tex`, `paper/sections/scramble.tex` | Described the `ibm_fez` control circuits as "Control circuits of similar depth" (55 mean 2q gates vs 83 across all 200 main circuits), omitting that 62 of 100 main pairs prune to 0 gates while the 38 non-empty main pairs average **219** (median 160, max 1028) 2q gates. | **Fixed** in `paper/sections/intro.tex` ("Two-rotation control circuits") and `paper/sections/scramble.tex` (reported 219 mean 2q gates on the 38 non-empty pairs, and the 38-pair restricted effects $+0.0019$/$+0.0005$ with $p=0.12$/$0.36$). |
| F6 | **Minor** | `paper/sections/theorem.tex` (Paths, T5, `rem:parity`) | (a) "valid prefix" was used without formal definition; (b) $m=0$ amplitudes $d(x)=e^{-i\theta\langle x|G|x\rangle}, u(x)=0$ were left implicit; (c) T5 claimed "$K$ is unchanged" when inserting/removing $m=0$ gates shifts slot indices, and T5 did not state that conditional rejection rules must have sign-independent acceptance; (d) `rem:parity` omitted explicit $m\neq 0$ (required by `z8kj` R1'). | **Fixed** in `paper/sections/theorem.tex`. |
| F7 | **Minor** | `paper/sections/blindness.tex`, `coronene.tex`, `scramble.tex` | (a) `blindness.tex`: stated normal-ordered generator's "coefficient is $H_{DF}$" (signs/phases can enter the generator vs scalar coefficient magnitude $\|H_{DF}\|$); (b) `coronene.tex`: cited HCI at `8.68 mHa` (`9.54e6` dets) without mentioning the lowest HCI point (`3.50 mHa` at `1.32e8` dets); (c) `scramble.tex`: gave only one pooled ideal TV (`0.10`, level) without the strings value (`0.075`). | **Fixed** in `paper/sections/blindness.tex`, `paper/sections/coronene.tex`, and `paper/sections/scramble.tex`. |
| F8 | **Editorial** | `paper/sections/regime.tex`, `paper/sections/refs.tex` | `chen2021concentration` was defined in `refs.tex` (#19) but never cited in the body; `zhai2023block2` (#22), `edmiston1963localized` (#23), `sun2020pyscf` (#21), and `holmes2016hci` (#20) were out of APS PRX first-citation order. | **Fixed** by citing `\cite{chen2021concentration}` on the single-circuit concentration term in `paper/sections/regime.tex` and reordering `#19`–`#23` in `paper/sections/refs.tex` to match exact first-citation order. |

### Detailed Counterexamples and Verification of F1 & F2

- **F1 (Coherent readout counterexample):** Take $n=1$, $F=\ket{0}$, and one rotation $U_1(\pm)=e^{\mp i(\pi/4)X}$ ($\nu=0$). Before computational-basis measurement, apply a fixed, sign-independent unitary readout rotation $V=e^{i\alpha X}$ ($\alpha=0.2$). Direct computation gives $P_+(0)=\cos^2(\pi/4-\alpha)=0.694709$ while $P_-(0)=\cos^2(\pi/4+\alpha)=0.305291$, so $P_+(0)-P_-(0)=\sin(2\alpha)\approx 0.389418\neq 0$. Classical post-measurement readout channels (row-stochastic matrices on computational-basis outcomes) and fixed-flip Kraus channels preserve sign blindness, whereas general CPTP readout channels that mix computational-basis coherences do not.
- **F2 (Inactive block with unequal diagonal entries):** Take $n=2$ and single-mask generator $G$ with $m=1$, $o(x)=1$ on $\{00,01\}$ ($a=b=0$), and $o(x)=0$ with $a(10)=+1, b(11)=-1$ on $\{10,11\}$. On the inactive block $\{10,11\}$, $\delta=(a-b)/2=1$ and $r=\sqrt{\delta^2+|o|^2}=1$, so $\mathbb E\sin^2(\theta r)=\frac{1}{2}>0$ at $\theta=\pm\pi/4$, whereas the true transition amplitude is $u(x)=-ie^{-i\theta\mu}o\frac{\sin\theta r}{r}=0$. Averaging a 3-step circuit `[IX, G, IX]` from $F=0$ over all 8 angle triples $(\theta_1,\theta_2,\theta_3)\in\{-0.7,+0.7\}^3$ agrees with the cascade using $\mathbb E\sin^2(\theta r)$ on active blocks and $0$ on inactive blocks to $1.11\times 10^{-16}$, whereas assigning $\mathbb E\sin^2(\theta r)$ on inactive blocks introduces a TV error of $0.003721$ (and starting directly at $F=10$ gives error $0.5$).

---

## 3. Proof Audit, Lean Check, and Counterexample Probes

- **Equation (2) & T1–T5 (`theorem.tex`, `ks6i-theorem.md`):** Verified directly from $(h-\mu I)^2 = r^2 I$ that $e^{-i\theta h} = e^{-i\theta\mu}(\cos(\theta r)I - i\frac{\sin(\theta r)}{r}(h-\mu I))$, matching Eq. (2) and `cascade.block`. T1–T4 follow by basis resolution, $\mathbb F_2$ fiber coset counting, and Cauchy–Schwarz (`|∑ a(s)|² ≤ n_b ∑ |a(s)|² ≤ 2^ν C_W(b)`). T5's same-draw coupling proof gives $\TV(P_N(H), P_N(H')) \le \Pr(\nu>0)$ cleanly whenever the draw predicate (`plain`, `rails`, `oriented`, `intersects_both`) depends only on indices/masks and not coefficient signs.
- **T6 & Remark 2 (`rem:necessity`):** Verified both the 1-qubit counterexample to unscaled T6 ($G=X/2, \theta=\pi/2$) and the 4-mode cycle ($0\to 1\to 2\to 3\to 0$, $\theta=\pi/4$, $C=5/16$, $P=9/16$ vs $1/16$).
- **Remark 3 (`rem:parity`, `z8kj-parity.md`):** Verified R1' proof with $m\neq 0$, zero diagonal on every block (including inactive blocks), and real $o(x)$. With `m=0` explicitly excluded in the revised text, all hypotheses match `z8kj` R1' and `cascade.real_offdiagonal`.
- **Remark 4 (`rem:noise`):** Verified the fixed-flip Kraus trajectory XOR translation proof (including why independence must cover all non-diagonal circuit gates, not only $K$) and the 2-qubit SWAP counterexample (`test_monomial_permutation_can_destroy_sign_blindness`, return prob $0$ vs $1$).
- **Coverage transfer (Sec. IV) & Coherent floor (Sec. V):** Verified the disjoint first-swap decomposition $\mathbb E C_W(D) \ge a\sin^2\theta \sum_{j=0}^{N-1} f^j g^{N-1-j} \ge a\sin^2\theta N u^{N-1}$ and the PSD inequality $\mathbb E W\ket F\!\bra F W^\dagger \succeq \bar\psi\bar\psi^\dagger$. Note the manuscript properly qualifies that effective drawing changes the draw distribution so iid event probabilities do not apply directly to conditional draws.
- **Lean 4 formalization (`sqdrift/`):** Built `SqDriftFormal` (`6217` jobs) and ran `checks/AuditAxioms.lean` under pinned `leanprover/lean4:v4.37.0-rc2`: `165 SqDriftFormal declarations, standard axioms only` (`propext`, `Classical.choice`, `Quot.sound`). Confirmed `Cascade.lean` formalizes T1 (`amplitude_eq_sum_paths`) and the all-masks form of T3 (`amplitude_norm_sq_eq_cascadeWeight` assuming `LinearIndependent (ZMod 2) (fun i => (U i).mask)`), matching the manuscript's exact description ("T1 and the all-masks form of T3").

---

## 4. Archive Verifier Reproductions

All archive verifiers were rerun independently before and after manuscript edits:

1. **Lean build & axiom audit:**
   - `elan run leanprover/lean4:v4.37.0-rc2 lake --dir sqdrift build SqDriftFormal` → `Build completed successfully (6217 jobs).`
   - `elan run leanprover/lean4:v4.37.0-rc2 lake --dir sqdrift env lean sqdrift/checks/AuditAxioms.lean` → `165 SqDriftFormal declarations, standard axioms only`.
2. **Path-mask theorem verifier (`ks6i`):**
   - `uv run python -m mathgraph.discovery.cascade verify --out /tmp/ks6i-check.json` → `verdict=falsified finite_checks=passed seconds=720.3` (exit 1 for reproduced unscaled T6 counterexample as documented in Appendix A).
3. **Parity-refinement verifier (`z8kj`):**
   - `uv run python -m mathgraph.discovery.cascade parity --out /tmp/z8kj-check.json` → `verdict=falsified as printed; corrected R1' under test finite_checks=passed seconds=819.6` (exit 1 for printed R1 falsification as documented in `z8kj`).
4. **Naphthalene & small-molecule study verifier (`1qqh`):**
   - `uv run python -m mathgraph.discovery.verify_cascade` → exit 0, `H1: "cascade-equivalent at hardware depth"`, `H2: "sign-blind"`, `control_passes: true`, `verified`.
5. **Normal-ordering verifier (`n1oc`):**
   - `uv run python -m mathgraph.discovery.verify_normal` → exit 0, `E0: "pass"`, `H3: "mixed"`, `dE_Mstar: [0.00074741..., 0.0, 0.0029041..., 0.0057675...]`.
6. **Coronene SQD self-check & scorer (`gfml`):**
   - `uv run --offline --no-project --python 3.13 --with numpy==2.4.6 --with scipy==1.15.3 --with pyscf==2.13.1 --with networkx==3.7 python -m mathgraph.discovery.coronene_sqd check` → `check ok -916.0395142873597 ... 1.5916157281026244e-12`.
   - `coronene_sqd score` & `coronene_replicates score` → exact JSON match to `results/mathgraph-gfml.json` and `results/mathgraph-gfml-replicates.json`.
7. **Three-law replicates (`uzf4`):**
   - `uv run python -m mathgraph.discovery.coronene_replicates compare reps=mathgraph-data/gfml/replicates/sqd.jsonl,mathgraph-data/gfml/replicates/sqd-uzf4.jsonl out=/tmp/uzf4-check.json` → `equivalent 0.161143159144558`, exact JSON match to `results/mathgraph-uzf4.json`.
8. **Regime table (`tggn`):**
   - `uv run --offline --no-project --python 3.13 --with numpy==2.4.6 --with scipy==1.15.3 --with pyscf==2.13.1 --with networkx==3.7 python -m mathgraph.discovery.cascade regime --out /tmp/tggn-check.json` → exact match to `results/mathgraph-tggn.json` on all parameters, fits, rows, and summary (differing only in `source_revision`, `dirty_worktree`, and relative vs absolute path formatting of `weights`/`sqd`).
9. **Hardware sign-scramble scorer (`2lwb`):**
   - `sqdrift_hw score` → `device-confirmed sign blindness`, exact match to `results/mathgraph-2lwb.json` on all fields except `revision`.

---

## 5. Table & Inline Number Verification Against `results/*.json`

- **Table I (`tab:naph` from `results/mathgraph-1qqh.json`):** All 6 rows (`plain`/`rails` × $N=10,15,25$) verified identically: `0.00022/0.00028/0.014/0.0015/0.0/0.0` up to `0.00496/0.00395/0.235/0.1133/15.0/23.6`, $M^\ast=2324$, string $|\Delta E| \le 3.02\times 10^{-14}$ Ha, control TVs `0.307, 0.383, 0.496` and $\Delta E$ `3.65, 4.43, 4.67` mHa, 150 S1 cells all satisfy `TV <= Pr(nu>0) + 1e-12`, Fig. 7 Spearman correlations (`0.164, 0.229, 0.405` for $P$; `0.164, 0.230, 0.408` for $C$; `0.164, 0.227--0.231, 0.403--0.406` for $P'$), max relative slope difference `0.66% < 1%`, top-1000 $\rho$ `0.50, 0.57, 0.49` (rounded from `0.495, 0.569, 0.490`), NO/IBM max TVs (`0.00192, 0.00319` and `0.00038, 0.00335`), small systems $N/n \in [0.357, 3.125]$ and max TV `0.02608`, $N_\pm$ values (`205, 119, 84, 615, 348, 3883`, `not reached` for naphthalene), and $r=4$ $H_6/H_4$ cascade TVs (`0.2793, 0.2617`).
- **Table II (`tab:coronene` from `results/mathgraph-p7qx.json`):** All 5 rows ($N=5,10,15,20,25$) verified identically against `p7qx.json` (`eff` rule, 1000 circuits/k): max support `32, 104, 234, 576, 1048`, median ranges across $k=1,2,3$ `3--4, 6, 9--10, 14--15, 18--19.5`, worst $\Pr(\nu=0)$ `0.997, 0.994, 0.986, 0.981, 0.979`, max $\nu \le 2$, worst $\TV(P,C)$ `0.00047, 0.00164, 0.00296, 0.00360, 0.00363`, worst $\TV(P,P')$ `0.00000, 0.00095, 0.00095, 0.00219, 0.00176`. Also verified $K_{\rm mean}$ `2.021` ($N=5$) and `6.831` ($N=25$), `plain`/`ibm` TVs `< 0.001318`, dense checks `450` circuits up to $2^{22}$ determinants with max error `5.31e-14 < 5.4e-14`, CPU time `2973.66 s = 0.8260 h` (`0.83` CPU-h).
- **Coronene Hamiltonian, DMRG & SQD (`c1lh`, `b7b5`, `gfml`, `uzf4`):** Verified `c1lh` diffs (`+0.510 mHa` HF, `-0.055 mHa` CISD, `+0.438 mHa` CCSD, `-0.233 mHa` CCSD(T)), Fig. 5a vector-path ref diff `< 0.2 uHa`, `b7b5` DMRG `-916.290425` Ha ($\sigma = 0.0464$ mHa, discarded weight `9.24e-6`, `-0.425` mHa vs FCIQMC), `gfml` 35/40 within 0.5 mHa, all 5 exceptions at $N=10$, worst `0.6276 mHa` at $P'$ $4\times 10^6$, max at $10^7$ `0.2439 mHa`, read-off excess $>1.6$ mHa at 31/32 points (and Cartesian at 32/32), $N=20$ read-off `1.584--9.456` mHa, $N=10$ $D=10^7$ `30.343` mHa, CIPSI `18.100 mHa` at `75,742,209` dets, best $P$ `41.434 mHa` above DMRG; `gfml-replicates` 5-rep $z$ `-3.482` ($C, N=5$, sd `0.0621`) and `-6.623` ($P', N=10$, sd `0.0544`); `uzf4` 10-rep SDs `0.1253` ($N=5$) and `0.1467` ($N=10$) mHa, all 12 CIs inside $\pm 0.5$ mHa, max $|\text{diff}| = 0.1611$ mHa.
- **Table III (`tab:regime` from `results/mathgraph-tggn.json` via `paper/make_figures.py`):** Verified all 13 rows (`tab_regime.tex` generated byte-for-byte by `make_figures.py`), coronene proxies ($\beta = 6.892\times 10^{-10}$, $|\gamma_0| = 0.8702$, $N_{\rm guar} = 6.639\times 10^{11}$ and $3.699\times 10^{19}$, ratios $3.319\times 10^{10}$ and $2.656\times 10^{10}$, $N_{\rm cl} = 197, 380$), and min ratios (`34,065` $\to 3.4\times 10^4$ and `2.87e8` $\to 2.8\times 10^8$).
- **Table IV (`tab:hw` from `results/mathgraph-2lwb.json`):** Verified all 4 rows (`0.0184/0.0172/+0.0012/0.13/0`, `0.0424/0.0422/+0.0003/0.34/0`, `0.196/0.025/0.172/10^-4/0.5`, `0.188/0.058/0.130/10^-4/0.25`), 66 QPU-s, 62 empty main pairs, mean 2q gates (55 control, 83 all main, 219 non-empty main), SQD with CR (`0.110 mHa` diff, `0.0285` and `0.1384 mHa` from FCI, `94.5%` and `93.7%` of `63,504`), pooled-statistic failure (`p = 0.57, 0.86`, ideal pooled TVs `0.10` and `0.075`).
- **Figures (`paper/make_figures.py`):** Verified `fig_tv.pdf`, `fig_energy.pdf`, `fig_replicates.pdf` plot commands and data filters against captions and `results/*.json`; regenerating them produces zero diff in `paper/figures/`.

---

## 6. Cited Literature Verification

- **SqDRIFT (`arXiv:2508.02578v3`):** Verified all direct quotes verbatim against the PDF:
  - p. 2: `"since both approaches share the same classical diagonalization step, any quantum advantage over classical SCI can originate only from the determinant-selection step"`
  - p. 8: `"identical support"`
  - p. 13 (Fig. 5a caption): single full-space diagonalization, ordered by decreasing $|c_I|$ and split into nested subspaces of dimension $D$
  - p. 23 (Fig. 7 caption): `"the sampling is nearly uniform over a limited set of reachable determinants (flat band)"` and `"the qDRIFT concentration effect re-weights the counts toward the true importance ordering"`
  - Eq. (25) (p. 7), Theorem 1 Eqs. (15)–(18) (p. 5) & Step 4 Eqs. (A27)–(A33) (p. 20) including $c = 11\ln(2^{n+1}/\delta)$ (note the manuscript accurately points out Eq. (17) omits the $[\cdot]_+$ positive part needed when $|\gamma_0|\sqrt{\beta_L}/d < \varepsilon$).
  - Backends and parameters: `ibm_boston` Heron r3 (coronene $N\in\{5,10,15,20\}$, effective excitations, 1000 circuits/k, 1024 shots, p. 12–14), `ibm_aachen` Heron r2 (earlier coronene $N=5\text{--}25$ without rejection, App. D p. 24–27), reference energies HF `-916.015`, CISD `-916.227` ($D=29,737$), CCSD `-916.282`, CCSD(T) `-916.288`, FCIQMC `-916.290`, HCI min `-916.287`.
- **Follow-up citations:** Verified `arXiv:2611.18071` (Mn-salen, 48 qubits, $N\le 15$), `arXiv:2611.35955` (nuclear shell model, 44 qubits, $N\le 20$, $B R 2^K$ bound), `arXiv:2611.11084` (Zundel cation, 40q/52q, $N=2,3$ groups), `arXiv:2608.05314v2`, `Phys. Rev. Research 8, 023116 (2026)`, and `arXiv:2608.11569`.

---

## 7. Preregistration SHA-256 and Chronology Verification

| Study | Prereg Commit (Timestamp) | Pinned Prereg SHA-256 | Result/Run Commit (Timestamp) | Verification |
|---|---|---|---|---|
| `mathgraph-zn2s` | `7b79319` (`2026-12-12 09:24:43 -0500`) | `7eefa0f157a74a6b...` | `00ccfca` (`2026-12-12 09:36:56 -0500`) | Exact match (`results/mathgraph-zn2s.json`) |
| `mathgraph-n1oc` | `abbfebe` (`2026-12-12 11:43:28 -0500`) | `42cac3087a5369a0...` | `ad00f7f` (`2026-12-12 17:26:07 -0500`) | Exact match (`results/mathgraph-n1oc.json`) |
| `mathgraph-33ir` | `4ab2fc0` (`2026-12-12 17:16:30 -0500`) | `89066e419aa97866...` | `ad00f7f` (`2026-12-12 17:26:07 -0500`) | Exact match (`recovery_prereg_sha256`) |
| `mathgraph-13ph` | `a14d68c` (`2026-12-12 11:43:26 -0500`) | `3af9e3f720bc6507...` | `9c59140` (`2026-12-12 17:19:38 -0500`) | Exact match (`results/mathgraph-13ph.json`) |
| `mathgraph-1qqh` | `2df4693` (`2026-12-13 07:34:25 -0500`) | `b8d807bb60e3cc32...` | `d43d8c7` / `7d71251` (`09:25` / `10:57`) | Exact match (`prereg_sha256`) |
| `mathgraph-2lwb` | `7b9ae97` (`2026-12-13 07:55:57 -0500`) | `4eb2750676188ad9...` | `4da062c` (`2026-12-13 07:59:16 -0500`); job `2026-12-13T12:56:16Z` | `circuits.json` & `counts.json` hashes match `2lwb.json`; `sqdrift_hw.py` scoring unchanged after `7b9ae97` |
| `mathgraph-p7qx` | `b5dc791` (`2026-12-13 10:15:27 -0500`) | `6164fd0ed9c8f5e8...` | `b5dc791` worker / `b6eb489` host (`10:45:43`) | Exact input/script/prereg hashes match `p7qx.json` (documented in F4) |
| `mathgraph-gfml` | `979f48d` (`2026-12-13 10:59:33 -0500`); addendum `aa869b4` (`11:20:51`) | `3d376227...` / `b107a4f5...` | `9614ed3` (`2026-12-14 11:15:56 -0500`) | `coronene_sqd.py` (`553cff4d...`) and `fig5a.json` (`077dfe83...`) unchanged since `979f48d` |
| `mathgraph-uzf4` | `552edd4` (`2026-12-13 14:06:48 -0500`) | `a174a8c3b180db72...` | `03d20d2` (`2026-12-13 18:08:09 -0500`) | `coronene_replicates.py` (`1011de71...`) unchanged since `552edd4` |

---

## 8. Over-Claiming Audit

- **Quantum advantage scope:** The manuscript explicitly qualifies that its results hold for SqDRIFT at the tested hardware depths and do not rule out quantum advantage for deeper randomized circuits (`intro.tex`, `limits.tex`).
- **Noiseless replay vs hardware + configuration recovery:** Conflation is avoided in Abstract, `coronene.tex`, and `limits.tex` by explicitly stating that plain noiseless replay omits configuration recovery and hardware noise, and cannot separate noise, recovery, and proposal quality.
- **Conditional effective drawing in guarantee-gap comparisons:** `regime.tex` explicitly states that independent-draw guarantee formulas serve only as a reference scale for effective drawing and that neither the exact-time premise nor the guarantees are established for the conditional draw law.
- **Follow-up papers without staged Hamiltonians:** `regime.tex` and `limits.tex` restrict claims for Mn-salen, the nuclear shell model, and Zundel to the theorem's $2^{N_{\rm hw}}$ support bound.

---

## 9. Final Verification Gates (Post-Edit)

All quality gates passed after the final edits to `paper/` and `tests/test_cascade.py`:
- `uv run python -m pytest tests/test_cascade.py tests/test_cascade_study.py tests/test_cascade_regime.py tests/test_coronene_export.py tests/test_coronene_sqd.py tests/test_verify_normal.py`
- `MATHGRAPH_DATA="$PWD/mathgraph-data" uv run python -m unittest discover -s tests` (zero skips)
- `uv run python -m pytest tests --ignore=tests/test_sqdrift_lookup.py` and `uv run python -m pytest tests/test_sqdrift_lookup.py`
- `latexmk -cd -pdf -interaction=nonstopmode -halt-on-error paper/main.tex` and `python3 paper/make_markdown.py > sandbox-handoffs/mathgraph-mtci-manuscript.md`

# Preregistration for mathgraph-wkg.49: Subgraph compression estimates proof structure beyond degree

## Provenance and pre-outcome freeze

- **Bead:** `mathgraph-wkg.49`
- **Base checkout SHA:** `0d4052432320765691953f3a2e6ac75ed458c04b`
- **Frozen input:** `$MATHGRAPH_DATA/cloud50-wkg/blueprints.json`, verified against SHA-256 `56c0388838ff83d3624ca31669d99452eebb195172133c1e7dbb35184d49cdb4`.
- **Pre-outcome state:** Written and committed before learning any motif dictionary on the blueprint graphs or computing any blueprint compression bit counts. Only the frozen JSON schema, pinned node/edge counts in `mathgraph.discovery.ablation_bench.PROJECTS`, and synthetic small-graph oracle checks are run prior to locking this protocol.
- **Enforcement:** `experiments/cloud50/wkg-49/run.py` verifies the SHA-256 digest of this file and of `blueprints.json` before loading any project graph.

## Hypothesis and scope

**Hypothesis:** A prefix-coded subgraph motif dictionary learned on five formalization blueprint projects losslessly compresses the held-out sixth project's proof DAG adjacency into fewer bits per edge than a degree-conditioned DAG baseline code, without refitting on the target project.

**Scope of verdict:** Empirical evidence on the six frozen statement-collapsed blueprint `\uses` DAGs (`prerequisite -> dependent`) in `cloud50-wkg/blueprints.json` under leave-one-project-out cross-fitting, supplemented by 32 bounded DAG-preserving degree-rewired controls per project. No claim is made about semantic theorem equivalence or Lean proof term size.

## Input graphs and bounded rewired controls

Load the six blueprint snapshots in the canonical order and pinned `(nodes, edges)` counts of `mathgraph.discovery.ablation_bench.PROJECTS`:
`pfr` (217, 497), `carleson` (178, 220), `FLT` (256, 320), `con-nf` (145, 293), `LeanAPAP` (49, 74), and `equational_theories` (150, 195). Map each project's vertices to `{0, ..., n-1}` in sorted node-name order and verify that the directed graph is simple (`u != v`, no duplicate edges) and acyclic.

For each project $p$ and seed $r \in \{0, 1, \dots, 31\}$ ($R = 32$ controls per project, within the $\le 128$ generated-instance bound), generate a DAG-preserving, exact `(in-degree, out-degree)`-preserving rewired control $H_{p,r}$ from `random.Random(r)` using the repository's bounded directed double-edge swap rule (`mathgraph.discovery.null_bench.rewire` dynamics: target `10 * m` accepted swaps, hard cap `100 * m` swap attempts, rejecting self-loops, multi-edges, and cycle-creating swaps $(a \to d, c \to b)$ when $d \to^+ a$ or $b \to^+ c$). Score every $H_{p,r}$ with the exact frozen dictionary $(\mathcal{D}^{(-p)}, \mathbf{w}^{(-p)})$ learned on the five projects $q \ne p$ without refitting, and verify exact lossless decoding on every control.

## Self-delimiting bitstream format and exact integer arithmetic coder

Both `degree_coded_baseline` and `motif_dictionary_codec` emit self-contained, strictly prefix-free binary strings (`'0'`/`'1'`, where total code length is the exact bit length `B = len(bits)` and bits per edge is `B / m`), decoded by `decode_bitstream(bits)` with **zero external side information**:

1. **Universal integer header:** Non-negative integers $x \ge 0$ use Elias delta coding on $x + 1$.
   - Bit 0: codec flag (`'0'` = `degree_coded_baseline`, `'1'` = `motif_dictionary_codec`).
   - Vertex count $n$ via `elias_delta(n + 1)` and edge count $m$ via `elias_delta(m + 1)`. If $m = 0$, encoding terminates (`E = empty`).
2. **Explicit dictionary and motif-type header (when codec flag is `'1'` and $m > 0$):**
   - 10-bit `active_mask` over the ordered 10-motif catalog `M1..M10` (with fixed reference stop weight `W_STOP = 32`),
   - For each active motif $\mu \in \mathcal{D}$ in catalog order:
     - Explicit canonical motif DAG template: 2-bit `(s_mu - 3)` for motif vertex count $s_\mu \in \{3, 4, 5\}$, followed by the $\binom{s_\mu}{2}$-bit upper-triangular adjacency bitmask of $\mu$'s canonical DAG subgraph ($3, 6,$ or $10$ bits, verified on decode),
     - 8-bit quantized motif-type weight `(w_mu - 1)` representing $w_\mu \in \{1, \dots, 256\}$.
3. **32-bit exact integer arithmetic payload (`WHOLE = 2^32`, `HALF = 2^31`, `QUARTER = 2^30`):**
   - Written as `elias_delta(len(payload_bits) + 1)` followed by `payload_bits`.
   - Any positive integer weight vector with sum $> 2^{28}$ is deterministically scaled down (`max(1, w // scale)`) identically in encoder and decoder so interval widths never underflow.
   - **Shared degree header inside payload:** Out-degree weak composition $(d^+(0), \dots, d^+(n-1))$ and in-degree weak composition $(d^-(0), \dots, d^-(n-1))$ summing to $m$ are each encoded via sequential stars-and-bars choices `(BAR, STAR)` with exact remaining counts `(b_rem, s_rem)`, achieving exact combinadic length $\log_2 \binom{m + n - 1}{n - 1}$ per sequence.

## Degree-conditioned Kahn layer peeling (`degree_coded_baseline`)

Given $(n, m, d^+, d^-)$, initialize $r^+(u) = d^+(u)$, $r^-(v) = d^-(v)$, `peeled = [False] * n`, `P_done = []`, and `E_past = empty`. While unpeeled vertices remain:
1. Form exact Kahn layer $S_t = \{u \notin \text{peeled} : r^-(u) = 0\}$ (recovering longest-path depth layer $\ell_+(u) = t$ at zero bit overhead). Mark all $u \in S_t$ peeled and sort $S_t$ by `(-d^+[u], -d^-[u], u)`. Let $C_t = [v \notin \text{peeled}]$.
2. For each $u \in S_t$ with $d^+(u) > 0$:
   - In `degree_coded_baseline`, encode all $k_{\text{rem}} = d^+(u)$ targets in $A_u = [v \in C_t : r^-(v) > 0]$ (sorted by `(-r^-[v], -d^+[v], v)`) via exact sequential Wallenius odds:
     at index $j$, if $0 < k_{\text{rem}} < |A_u| - j$, let $m_{\text{other}} = |A_u| - j - 1$ and $W_{\text{other}} = \sum_{i=j+1}^{|A_u|-1} r^-(v_i)$, and code binary choice `(no, yes)` with positive integer weights
     $$w_{\text{no}} = (|A_u| - j - k_{\text{rem}}) \cdot W_{\text{other}}, \qquad w_{\text{yes}} = k_{\text{rem}} \cdot m_{\text{other}} \cdot r^-(v_j).$$
   - Decrement $r^-(v) \mathrel{-}= 1$ for placed targets, append $u$ to `P_done`, and add $u$'s placed edges to `E_past`.

## Candidate motif grammar (`M1..M10`) and cross-project dictionary learner

At vertex $u \in S_t$ with $k_{\text{rem}} > 0$ and uninspected active targets $A_u = [v \in C_t : r^-(v) > 0 \wedge v \notin X_u]$ (where $X_u$ tracks targets already placed or inspected at $u$), define $\text{Peers}_{\text{past}}(u) = \{w \in P_{\text{done}} \setminus \{u\} : 1 \le \text{dist}_{G_{\text{past}},\text{undir}}(u, w) \le 2\}$ using only $G_{\text{past}} = (V, E_{\text{past}})$:

- **Neighborhood-closure motifs (`M1..M5`):** Each $\mu \in \{\text{M1}, \dots, \text{M5}\}$ defines a candidate closure pool $C_\mu(u) \subseteq A_u$ with witness multiplicity $c_\mu(u, v)$ and effective target weight $\tilde{r}_\mu(v) = c_\mu(u, v) \cdot r^-(v)$, sorted by `(-\tilde{r}_\mu(v), -r^-(v), -d^+(v), v)`. When $\mu$ is invoked, it encodes the exact non-empty intersection $H = N^+_{\text{rem}}(u) \cap C_\mu(u)$ ($1 \le |H| \le \min(k_{\text{rem}}, |C_\mu(u)|)$) by coding $|H|$ uniformly over $\{1, \dots, \min(k_{\text{rem}}, |C_\mu(u)|)\}$ (`0` bits when equal to 1) followed by the $|H|$-subset $H \subseteq C_\mu(u)$ via Wallenius odds on $\tilde{r}_\mu$, places $H$, and adds all of $C_\mu(u)$ to $X_u$ (since all remaining targets of $u$ lie outside $C_\mu(u)$):
  1. **`M1_FFL3_DIRECT`** ($s=3$, transitive triangle $p \to u, p \to v \implies u \to v$): $c_1(u, v) = |\{p \in \text{Pred}_{\text{past}}(u) : (p, v) \in E_{\text{past}}\}| \ge 1$.
  2. **`M2_FFL4_ANC2`** ($s=4$, 2-step ancestor shortcut $a \to p \to u, a \to v \implies u \to v$): $c_2(u, v) = |\{(a, p) : p \in \text{Pred}_{\text{past}}(u), a \in \text{Pred}_{\text{past}}(p), (a, v) \in E_{\text{past}}\}| \ge 1$.
  3. **`M3_DIAMOND4`** ($s=4$, diamond $p \to u, p \to w \to v \implies u \to v$ for $w \in P_{\text{done}} \setminus \{u\}$): $c_3(u, v) \ge 1$.
  4. **`M4_DEEP_DIAMOND5`** ($s=5$, 5-node 2-step diamond $a \to p \to u, a \to w \to v \implies u \to v$ for $w \in P_{\text{done}} \setminus \{p, u\}$): $c_4(u, v) \ge 1$.
  5. **`M5_MULTI_CLOSURE`** ($s=4$, multi-witness closure): $c_5(u, v) = c_1(u, v) + c_3(u, v) \ge 2$.
- **Multi-edge twin / bi-fan macro motifs (`M6..M10`):** Each macro selects a tuple $T \subseteq A_u$ of targets, places $T$, and adds $T$ to $X_u$:
  6. **`M6_PEER_BIFAN2`** ($s=4, k=2$, peer $2\times 2$ bi-fan $\{w, u\} \to \{v_1, v_2\}$): $k_{\text{rem}} \ge 2$; over $w \in \text{Peers}_{\text{past}}(u)$ with $2 \le |S_w| \le 24$ ($S_w = \text{Succ}_{\text{past}}(w) \cap A_u$), sum $\max(1, \lfloor 252 / \binom{|S_w|}{2} \rfloor)$ per pair $v_1 < v_2$ in $S_w$, multiplied by $r^-(v_1) r^-(v_2)$.
  7. **`M7_PEER_BIFAN3`** ($s=5, k=3$, peer $2\times 3$ bi-fan $\{w, u\} \to \{v_1, v_2, v_3\}$): $k_{\text{rem}} \ge 3$; over $w \in \text{Peers}_{\text{past}}(u)$ with $3 \le |S_w| \le 12$, sum $\max(1, \lfloor 220 / \binom{|S_w|}{3} \rfloor)$ per triple $v_1 < v_2 < v_3$ in $S_w$, multiplied by $r^-(v_1) r^-(v_2) r^-(v_3)$.
  8. **`M8_EXACT_TWIN`** ($s=4, k=k_{\text{rem}} \ge 2$, exact out-neighborhood clone $N^+_{\text{rem}}(u) = \text{Succ}_{\text{past}}(w) \subseteq A_u$): deduplicated by target tuple $T$, weighted by $\text{mult}(T) \cdot (4 \text{ if peer else } 1) \cdot \sum_{v \in T} r^-(v)$.
  9. **`M9_GLOBAL_BIFAN2`** ($s=4, k=2$, global $2\times 2$ bi-fan): same as `M6` over all $w \in P_{\text{done}}$ with $2 \le |S_w| \le 24$.
  10. **`M10_GLOBAL_BIFAN3`** ($s=5, k=3$, global $2\times 3$ bi-fan): same as `M7` over all $w \in P_{\text{done}}$ with $3 \le |S_w| \le 12$.

At vertex $u$, `motif_dictionary_codec` runs at most `MAX_MOTIF_STEPS_PER_VERTEX = 16` greedy one-step MDL lookahead steps over feasible $\mu \in \mathcal{D}$, taking a motif step iff its exact ideal bit cost (action token + motif argument bits + residual cost on $N^+_{\text{rem}}(u) \setminus T$ over $A_u \setminus \Delta X_u$) strictly beats immediate `STOP` + Wallenius on $N^+_{\text{rem}}(u)$ over $A_u$ by $> 10^{-9}$ bits; remaining targets are coded via `STOP` + Wallenius.

**Cross-project dictionary learner (leave-one-project-out, zero target tuning):**
For each holdout project $p_{\text{test}}$, fit $(\mathcal{D}^{(-p_{\text{test}})}, \mathbf{w}^{(-p_{\text{test}})})$ using **only** the 5 training projects $p \ne p_{\text{test}}$:
1. For any candidate subset $S \subseteq \{\text{M1}, \dots, \text{M10}\}$, initialize $w_\mu = 16$ ($\mu \in S$), `W_STOP = 32`, and run `EM_STEPS = 2` deterministic frequency-refinement passes (weighting each training project equally by $1 / (5 m_p)$ with Laplace smoothing $+0.5 / +2.0$, clamping $w_\mu \in [1, 256]$).
2. Score $S$ by exact mean bits-per-edge $J(S) = \frac{1}{5} \sum_{p \ne p_{\text{test}}} \frac{\text{len}(\text{encode\_motif}(G_p, S, \mathbf{w}(S)))}{m_p}$ (including full header/dictionary bits).
3. Run bounded greedy forward selection from $S = \emptyset$ (at most 10 additions improving $J$ by $> 10^{-6}$) followed by bounded greedy backward pruning (at most 10 removals with $J(S \setminus \{\mu\}) \le J(S)$).

## Decision rule, audits, oracle, and bounds

- **Decision rule:** Let $B_{\text{deg}}(p)$ and $B_{\text{motif}}(p)$ be exact total bitstream lengths on held-out project $p$, and $g(p) = 1 - B_{\text{motif}}(p) / B_{\text{deg}}(p)$ the relative bits-per-edge reduction.
  - `INCONCLUSIVE` if any SHA-256 check, pinned count/DAG check, exact decode check (on all 6 projects and all 192 rewired controls), leakage/relabeling check, or budget limit (1,500 s wall time, 4 GiB memory) fails, or if any case is skipped.
  - `PASS` if all checks succeed, `B_motif(p) < B_deg(p)` in at least **4** of 6 held-out projects, **and** `median_{p} g(p) >= 0.05`.
  - `FAIL` if all checks succeed and either `sum(B_motif(p) < B_deg(p)) < 4` or `median_{p} g(p) < 0.05`.
- **Oracle, relabeling, and witness:**
  - `test_oracle.py` exhaustively verifies lossless round-trip decoding, prefix-free stream concatenation, Kahn depth-layer equivalence, and brute-force motif candidate parity across all 543 labeled 4-vertex DAGs, checks all 120 $S_5$ relabelings, verifies planted-motif recovery vs degree-rewired controls on synthetic DAGs, and checks L1–L3 leakage isolation.
  - Retain the worst held-out project. If any held-out project fails $g(p) \ge 0.05$, minimize the smallest failing project by $(|V|, |E|, p)$ via one canonical pass of greedy vertex deletion (stopping at $|V| \ge 4$, keeping $|E| \ge 1$ and $g < 0.05$ under the frozen holdout dictionary, or $B_{\text{motif}} \ge B_{\text{deg}}$ if the starting project had $B_{\text{motif}} \ge B_{\text{deg}}$) and verify exact decode of the saved witness.

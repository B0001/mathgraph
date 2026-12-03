# Subgraph compression of proof DAGs beyond degree (mathgraph-wkg.49)

**Empirical verdict: FAIL.** Across the six frozen formalization blueprint `\uses` DAGs evaluated under leave-one-project-out cross-fitting (`398 / 398` standalone lossless `decode_bitstream` checks passed, zero skipped projects or controls), the learned prefix-coded motif dictionary achieved **fewer total bits per edge than `degree_coded_baseline` in 3 of 6 projects** (`pfr`, `FLT`, `con-nf`; at least 4 required) with a **median relative bits-per-edge gain of `-0.15%`** (`-7.28%` to `+3.53%`; at least `+5.0%` required). At the same time, **all 6 of 6 authored blueprint DAGs compressed strictly above the 97.5th percentile (`q975`) of their 32 DAG-preserving `(in-degree, out-degree)`-matched rewired controls** (excess relative gain `+1.61%` to `+5.87%` over the rewired null median), and reduced payload bits (excluding the 23–39 bit self-contained dictionary header) in **6 of 6 projects** (`+0.19%` to `+4.51%`, median `+1.31%`).

| Holdout project | $\|V\|$ / $\|E\|$ | Learned dictionary ($\mathcal{D}^{(-p)}$) | Baseline bits (bpe) | Motif total bits (bpe) | Dict hdr bits | Payload-only bpe | Total gain $g(p)$ | Motif edge cov. | Rewired null gain med `[q025, q975]` | $> q_{975}$ |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|:---:|
| `pfr` | 217 / 497 | `M1_FFL3` ($w=11$) | 3,999 (`8.046`) | 3,987 (`8.022`) | 23 | `7.976` | **+0.30%** | 38 / 497 (`7.6%`) | `-1.80%` `[-1.99%, -1.38%]` | Yes |
| `carleson` | 178 / 220 | `M1_FFL3`, `M3_DIAMOND4` ($11, 11$) | 2,001 (`9.095`) | 2,013 (`9.150`) | 39 | `8.973` | `-0.60%` | 16 / 220 (`7.3%`) | `-2.65%` `[-3.05%, -2.34%]` | Yes |
| `FLT` | 256 / 320 | `M1_FFL3` ($w=11$) | 3,024 (`9.450`) | 2,967 (`9.272`) | 23 | `9.200` | **+1.88%** | 31 / 320 (`9.7%`) | `-1.32%` `[-1.56%, -0.98%]` | Yes |
| `con-nf` | 145 / 293 | `M1_FFL3` ($w=11$) | 2,351 (`8.024`) | 2,268 (`7.741`) | 23 | `7.662` | **+3.53%** | 49 / 293 (`16.7%`) | `-2.34%` `[-2.70%, -1.87%]` | Yes |
| `LeanAPAP` | 49 / 74 | `M1_FFL3`, `M3_DIAMOND4` ($11, 11$) | 522 (`7.054`) | 560 (`7.568`) | 39 | `7.041` | `-7.28%` | 13 / 74 (`17.6%`) | `-8.89%` `[-9.94%, -7.80%]` | Yes |
| `equational_theories` | 150 / 195 | `M1_FFL3`, `M3_DIAMOND4` ($11, 11$) | 1,496 (`7.672`) | 1,516 (`7.774`) | 39 | `7.574` | `-1.34%` | 26 / 195 (`13.3%`) | `-4.00%` `[-4.40%, -3.28%]` | Yes |
| **Summary (6 holdouts)** | — | — | `8.224` *(mean)* | `8.254` *(mean)* | — | `8.070` *(mean)* | **`-0.15%`** *(med)* | `7.3%–17.6%` | **`-2.49%`** *(med)* | **6 / 6** |

Every figure above is read directly from [result.json](result.json):

```sh
uv run --locked python -c "
import json; r = json.load(open('experiments/cloud50/wkg-49/result.json'))
for p, h in r['holdouts'].items():
    db, md, rc = h['degree_baseline'], h['motif_dictionary'], h['rewired_controls']
    print(f\"{p:20s} dict={h['learned_dictionary']['w_motifs_named']} deg={db['total_bits']}({db['bits_per_edge']:.3f}) \"
          f\"mot={md['total_bits']}({md['bits_per_edge']:.3f}) hdr={md['dictionary_bits']} body={md['body_plus_len_bits_per_edge']:.3f} \"
          f\"gain={h['relative_gain']:+.2%} cov={md['motif_edges_covered']}/{h['edges']} \"
          f\"null={rc['gain_median']:+.2%}[{rc['gain_q025']:+.2%},{rc['gain_q975']:+.2%}] >q975={rc['exceeds_null_q975']}\")
print('summary:', r['summary'])"
```

## Scientific interpretation

1. **Proof DAGs carry statistically unambiguous triangle and diamond structure beyond degree and acyclicity.** Across all six leave-one-project-out folds, bounded MDL selection over the 10-motif catalog (`M1..M10`) converged exclusively on **3-node transitive triangles (`M1_FFL3_DIRECT`)** and **4-node diamonds (`M3_DIAMOND4`)**. On the 32 DAG-preserving `(in-degree, out-degree)`-matched rewired controls per project (`192` controls, `32/32` unique graphs and `100%` of `10*m` swaps completed in every project), randomizing higher-order subgraphs causes the frozen motif dictionary to lose `-1.32%` to `-8.89%` relative to `degree_coded_baseline`. Every authored blueprint (`6 / 6`) beats its rewired null's 97.5th percentile by `+1.09%` to `+5.40%` (`+1.61%` to `+5.87%` above the rewired median), and payload-only bits drop in all six projects.
2. **Why whole-graph bits-per-edge gain stays below 5%.** Two quantitative ceilings bound whole-DAG motif compression on statement-collapsed `\uses` graphs:
   - *Degree + Kahn-layer baseline strength:* Encoding `(d^+, d^-)` already unlocks exact longest-path Kahn layers $S_t = \{v : \ell_+(v) = t\}$ at zero bit cost and accounts for ~38%–45% of total description length via stars-and-bars degree compositions, leaving only ~4.5–5.5 bits/edge in the conditional adjacency body.
   - *Motif sparsity + self-contained dictionary overhead:* Closed triangles and diamonds cover `7.3%`–`17.6%` of authored `\uses` edges (`82%`–`93%` are locally tree-like citations). On the three largest graphs (`pfr`, `FLT`, `con-nf`, `293–497` edges), the 23-bit 1-motif header (`0.05–0.08` bpe) is amortized, yielding net total savings up to `+3.53%` (`83` bits on `con-nf`). On the three smaller graphs (`74–220` edges), the five larger training graphs select the 2-motif dictionary (`39` header bits = `0.18–0.53` bpe), outweighing their `1–27` bits of payload savings; even at zero dictionary-header cost, payload-only relative gains peak at `+4.51%` (`con-nf`, median `+1.31%`).

## Worst holdout and minimized failing witness

- **Worst holdout project:** `LeanAPAP` (`49` nodes, `74` edges: `522` baseline bits vs `560` motif bits, `-7.28%` relative gain; `1` bit saved in the arithmetic payload offset by `39` bits of explicit 2-motif dictionary header).
- **Minimized failing witness (`result.json` -> `witnesses.minimized_failing_witness`):** Single-pass greedy vertex deletion on `LeanAPAP` (47 trials, stopping at the preregistered `MIN_REDUCED_VERTICES = 4` floor) reduced it to **4 vertices** (`sift`, `sift_cor`, `unbalancing`, `weight_energy`) and **1 edge** (`sift -> sift_cor`), where `degree_coded_baseline` uses `21` bits while the frozen `{M1_FFL3_DIRECT: 11, M3_DIAMOND4: 11}` stream uses `60` bits (`21` base/payload bits + `39` explicit dictionary-header bits, exact decode verified by `test_saved_result_witness_verifies_when_present`).

## Provenance, audits, and reproduction

- **Pre-outcome commit:** `766fa3e` ([preregistration.md](preregistration.md) SHA-256 `41a2b1ab0f219103931d15e2eb6267631d051eb86b89485eee7f21894a7e0df6`, committed with `run.py` and `test_oracle.py` before any blueprint run).
- **Frozen input:** `$MATHGRAPH_DATA/cloud50-wkg/blueprints.json` (SHA-256 `56c0388838ff83d3624ca31669d99452eebb195172133c1e7dbb35184d49cdb4`).
- **Runtime & memory:** `415.93 s` of the `1,500 s` wall cap; `tracemalloc` peak `11.8 MB`, `/usr/bin/time -l` maximum RSS `54.4 MB` (`9.4 MB` peak memory footprint, within the `4 GiB` cap; macOS `RLIMIT_AS` rejection recorded as `address_space_limit_error`).
- **Automated audits (`6 / 6` holdouts PASS):** `398 / 398` standalone `decode_bitstream` round-trips, prefix-free concatenated stream decoding, L1–L3 leakage/statelessness checks, and vertex-relabeling checks (`0` bits difference on `FLT`, `con-nf`, `LeanAPAP`, and `<= 1` bit / `<= 0.0051` bpe across all projects). Full bitstreams (`wkg-49-bitstreams.jsonl.gz`) and rewired-control rows (`wkg-49-controls.jsonl.gz`) are archived under `.gc/artifacts/mathgraph-wkg.49/host-run/`.

Reproduce from the repository root:

```sh
PYTHONDONTWRITEBYTECODE=1 uv run --locked python -B -m unittest discover -s experiments/cloud50/wkg-49 -v
MATHGRAPH_DATA="${MATHGRAPH_DATA:-$PWD/mathgraph-data}" \
  MATHGRAPH_ARTIFACT_DIR="${MATHGRAPH_ARTIFACT_DIR:-$PWD/.gc/artifacts/mathgraph-wkg.49/host-run}" \
  PYTHONDONTWRITEBYTECODE=1 uv run --locked python experiments/cloud50/wkg-49/run.py \
  --output experiments/cloud50/wkg-49/result.json
```

## Verification gates

- `uv run --locked python -B -m unittest discover -s experiments/cloud50/wkg-49 -v`: `Ran 8 tests in 4.502s`, `OK` (exhaustively checks all 543 four-vertex DAGs across baseline, empty, singleton, and 10-motif dictionaries, concatenated stream prefix-freeness, 120 $S_5$ relabelings, `null_bench.rewire` parity, synthetic planted-motif power vs rewired controls, L1–L3 leakage/header validation, and exact decode of the saved 4-node witness).
- `uv run --locked python -B -m unittest discover -s tests`: `Ran 268 tests in 234.815s`, `OK (expected failures=3)` (0 skips).
- `uv run --locked python -B -m pytest -q tests experiments/cloud50/wkg-49`: `362 passed, 3 xfailed in 272.50s` (0 skips).
- Strict zero-skip corpus verification gate (`MATHGRAPH_DATA="$PWD/mathgraph-data"`): `OK (expected failures=3)` (exit 0, 0 skips; full log saved at `.gc/artifacts/mathgraph-wkg.49/host-run/wkg-49-corpus.log`).

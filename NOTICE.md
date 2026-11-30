# Notices

mathgraph's code is under the Big Time Public License 2.0.0 (LICENSE.md).

The committed data below is statement text and declaration names harvested
from third-party Lean projects. It is not covered by LICENSE.md: each row keeps
its source's licence, reproduced in that repository at the commit given.

| Source | Licence | Commit | Used in |
|---|---|---|---|
| [mathlib4](https://github.com/leanprover-community/mathlib4) | Apache-2.0 | `b44f89d15d463ede557bdf673707a8610210becf` | declaration names and heads in indices, results and audit sheets |
| [pfr](https://github.com/teorth/pfr) | Apache-2.0 | `68730da4cb35f07c6928e3b5b32e177b7ab97c36` | PFR benchmark statements (`freeze_bench` releases) |
| [carleson](https://github.com/fpvandoorn/carleson) | Apache-2.0 | `020d6e5c71d731952eb0379d222eea4049103ca0` | `blueprint_pairs.jsonl` |
| [FLT](https://github.com/ImperialCollegeLondon/FLT) | Apache-2.0 | `4025558e4756e7ab9e1552f957706a7caf86cb42` | `blueprint_pairs.jsonl` |
| [equational_theories](https://github.com/teorth/equational_theories) | Apache-2.0 | `7e276a2d05e84e3eef02432abfd0718e78f7abfa` | `blueprint_pairs.jsonl` |
| [con-nf](https://github.com/leanprover-community/con-nf) | Apache-2.0 OR MIT | `55b939a3acf947793e252ff330800bfe968cc172` | `blueprint_pairs.jsonl` |
| [LeanAPAP](https://github.com/YaelDillies/LeanAPAP) | Apache-2.0 | `afafc42a5326d770d0f853f060b2f63947c13f0f` | `blueprint_pairs.jsonl` |
| [lean4-ergodic-theory](https://github.com/marcmorningstar/lean4-ergodic-theory) | Apache-2.0 | `040fec2e0ddf4fcba49af9f76c866d295308dd7f` | 632 rows of the root `blueprint_pairs.jsonl` |

Commits are the local clones that `mathgraph setup` builds from today, except
lean4-ergodic-theory: its rows were harvested once (root
`blueprint_pairs.jsonl`, committed 2026-07-27). Re-harvesting at `040fec2`,
the last commit before that date, reproduces 630 of the 632 rows exactly.

None of these projects ships a NOTICE file. Apache-2.0 §4 asks that
redistributions carry a copy of the licence and this attribution; keep this
file with any copy of the data.

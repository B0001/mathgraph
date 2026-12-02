# What grounding against elaborated Lean adds: synthesis, juw.5–30

This note is the synthesis for the [Thursday plan](discovery-week-plan-2026-12-03.md).

## Two dependency relations, two kinds of signal

**1. Authored blueprint edges.** These are what mathematicians write as
`\uses`.

Dense statement-text semantics predicts them, and the result has
replicated at every scale tried:
- matched next-commit rows: juw.6 +0.25 AP\*, and juw.7 +0.16 after
  removing mentions and ties;
- held-out projects: juw.9 +0.16;
- 1–180 days ahead: juw.14 +0.15;
- full-candidate review queues: juw.13 ΔR@50 +0.18 at the next commit, and
  juw.15 +0.08 at the horizon.

The text side is saturated. None of these improved on it:
- TF-IDF (juw.16 and juw.20);
- a larger encoder (juw.23);
- CSLS hubness correction (juw.22);
- document locality (juw.21);
- proof text in the queue (juw.19);
- edge direction (juw.18).

Proof-to-statement similarity helps on matched rows (juw.17, +0.08), but
not in the queue.

**2. Lean references.** At four pinned tips, 782 pairs without a direct
blueprint edge have a reference between their elaborated Lean values,
allowing auxiliary declarations along the path. Among 1,137 authored
edges between mapped statements, 67.5% have a Lean reference under the
same rule. [Certificate experiment](mathgraph-juw.24.md)
- The replay verified all 782 certificates. Adding each edge individually,
  267 would extend blueprint reachability, 514 preserve it, and one would
  create a cycle. The greatest extension adds 511 ordered prerequisite
  relations. In the Brownian-motion proof, `ProbabilityTheory.continuousPart`
  reaches `ProbabilityTheory.instCompleteSpaceSquareIntegrable` through an
  auxiliary proof. The cycle uses a Doob–Meyer theorem admitted with `sorry`
  at the pinned revision. The witness audit certifies references in the
  environment. Proof completion requires a transitive axiom check.
  [Witness and reachability audit](mathgraph-juw.29.md)
- The transitive check found 698 recorded paths using only standard axioms
  and 84 using `sorryAx`. The 511-relation example inherits `sorryAx`.
  Of the 698 paths, 225 would extend reachability. The largest adds 99
  relations through the Brownian-motion submodule of continuous
  square-integrable martingales and its ambient space. [Axiom audit](mathgraph-juw.32.md)
- **Statement text does not find these omissions** (juw.24 MT − M0:
  ΔR@50 = −0.051).
- Dense embeddings of elaborated types (+0.002 Recall@50) and of proof text
  against types (+0.004) missed their registered gains. [Statement and type](mathgraph-juw.25.md) ·
  [Proof and type](mathgraph-juw.27.md)
- **Symbolic name cross-references improve recovery:**
  - scanned Lean signatures, M1 − M0 = +0.068 (juw.24);
  - In a held-out comparison trained on the certified labels, elaborated
    signatures beat scanned ones by +0.039 Recall@50 (95% interval
    [+0.015, +0.065]) and +0.122 AP\*. The exploratory model that also uses
    proof-to-statement cosine gained another +0.006 Recall@50 (interval
    [0, +0.013]). [Elaborated signature ablation](mathgraph-juw.30.md)
  - On the same full rankings, recall limited to the 698 paths using only
    standard axioms improved by +0.054 (interval [+0.037, +0.070]). All four
    projects improved. Adding proof prose to the elaborated signatures
    again gained +0.006 (interval [0, +0.013]). [Fixed-ranking sensitivity](mathgraph-juw.33.md)

## What "grounded against elaborated Lean types" buys

- **A reproducible reference label set,** with declaration witnesses.
  Each label records a reference in an elaborated value and an absent direct
  link in the pinned blueprint. `results/mathgraph-juw.24-certified.jsonl`
  can support blueprint review alongside each theorem's proof status.
- **Better symbolic features.** Fully qualified, notation-expanded type
  text exposes more declaration names to the suffix-matching feature.
  The witness check uses full Lean names and references extracted from
  elaborated values. [Signature ablation](mathgraph-juw.30.md) ·
  [Witness audit](mathgraph-juw.29.md)
- **Caveat on circularity.** juw.24's M1 and juw.30's gains are measured on
  Lean-derived labels using Lean-derived features. A statement whose type
  names a definition will usually have a proof term that uses it. The
  clean test of elaborated features on *authored* edges is juw.12, which
  was INCONCLUSIVE at 63.4% coverage, and its re-run juw.28.

**Next authored edges, juw.28: SURVIVE.** The comparison used per-parent
elaboration with 89.2% coverage. Elaborated signatures beat scanned ones
at predicting the next *authored* edge by **+0.033 AP\* [+0.007, +0.055]**,
just clearing the 0.03 bar. The per-project gains:

| Project | ΔAP\* |
|---|---:|
| pfr | +0.037 |
| FLT | +0.055 |
| brownian-motion | +0.007 |

Dropping `sig_xref_elab`, the declaration-name suffix comparison, reduced
the gain over structure from +0.260 to +0.147 AP*. Eight percent of
within-commit label permutations matched or exceeded the primary gain.
The gain on rows covered at both ends was +0.029 AP*. Adding dense
statement/type and type/type cosine to M1_elab on the same 1,472 authored
rows yielded −0.010 AP* (95% interval [−0.063, +0.039]). That missed the
registered margin. The Spearman correlation between type/type cosine and
statement cosine was 0.306.

[Per-parent re-run](mathgraph-juw.28.md) · [Authored type embeddings](mathgraph-juw.34.md)

## Practical split

The two signals are complementary, not competing:
- the text queue for "what will the authors connect next" (juw.13 and
  juw.15, and the `review-queue` CLI);
- Lean constant references for "what does the formalization already
  depend on that the blueprint does not say" (juw.24 and juw.30).

A blueprint tool should show both, labelled separately.

## Open items

- **Replicating juw.28 beyond three projects.** Its margin is thin.
  carleson, con-nf and the other text-cohort projects have too few
  Lean-resolved endpoints today. Full-candidate queues with
  `sig_xref_elab` at past parents would be the next, larger test.
- **juw.26:** the prospective queue frozen on 2026-12-02 (600 suggestions
  at 12 upstream HEADs), scored on or after 2027-03-02.
- **Not tried:**
  - Lean-certified labels at *past* snapshots, to ask whether Lean uses
    anticipate later authored edges. This needs `DumpUses` at each
    parent, which is a juw.28-scale build.
  - Upstreaming the certified omissions to the blueprints. That is an
    outward-facing action and needs the user's decision.

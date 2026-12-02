# What grounding against elaborated Lean adds: synthesis, juw.5–30

This note is track E of `discovery-week-plan-2026-12-03.md`. Every number
comes from a preregistered bead whose note and JSON are linked. KILL and
INCONCLUSIVE results are included.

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

**2. Lean proof-term dependencies.** These are what the kernel-checked
proofs actually use (juw.24). At four project tips, the blueprint omits
**782 direct uses**, each certified by an elaborated value, while
recording 1,137 edges, of which 67.5% are direct uses.
- juw.29 replayed all 782 certificates. 267 of them would each add new
  prerequisite relations to the blueprint, and one closes a cycle.
- **Statement text does not find these omissions** (juw.24 MT − M0:
  ΔR@50 = −0.051).
- Dense embeddings of elaborated types (juw.25, +0.002) and of proof text
  against types (juw.27, +0.004) add nothing.
- **Exact symbolic cross-reference does find them:**
  - scanned Lean signatures, M1 − M0 = +0.068 (juw.24);
  - *elaborated* signatures beat scanned ones by a further +0.039 R@50 and
    +0.122 AP\* (juw.30, SURVIVE).

## What "grounded against elaborated Lean types" buys

- **A second, machine-checked label set,** with exact witnesses. It turns
  "missing dependency" from a judgement into a fact that can be checked.
  `results/mathgraph-juw.24-certified.jsonl` is directly usable as a
  blueprint-maintenance queue.
- **Better symbolic features.** Elaboration makes signatures fully
  qualified and notation-free. That improves exact constant matching
  (juw.30), but not dense similarity (juw.25 and juw.27).
- **Caveat on circularity.** juw.24's M1 and juw.30's gains are measured on
  Lean-derived labels using Lean-derived features. A statement whose type
  names a definition will usually have a proof term that uses it. The
  clean test of elaborated features on *authored* edges is juw.12, which
  was INCONCLUSIVE at 63.4% coverage, and its re-run juw.28.

## Practical split

The two signals are complementary, not competing:
- the text queue for "what will the authors connect next" (juw.13 and
  juw.15, and the `review-queue` CLI);
- Lean constant references for "what does the formalization already
  depend on that the blueprint does not say" (juw.24 and juw.30).

A blueprint tool should show both, labelled separately.

## Open items

- **juw.28:** elaborated against scanned L on authored next-commit edges,
  with per-parent builds. It is rebuilding the 17 parents that failed on
  the network. Its result is appended below when scored.
- **juw.26:** the prospective queue frozen on 2026-12-02 (600 suggestions
  at 12 upstream HEADs), scored on or after 2027-03-02.
- **Not tried:**
  - Lean-certified labels at *past* snapshots, to ask whether Lean uses
    anticipate later authored edges. This needs `DumpUses` at each
    parent, which is a juw.28-scale build.
  - Upstreaming the certified omissions to the blueprints. That is an
    outward-facing action and needs the user's decision.

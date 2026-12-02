# Discovery plan to Thursday night, 2026-12-03

**Goal.** Mathematical discovery from semantic statement and proof
representations that are grounded against elaborated Lean types.

## Where the evidence stands (juw.5–23)

**What holds.**
- Semantic text predicts authored blueprint `\uses` edges:
  - at the next commit: juw.6, juw.7 and juw.9;
  - 1–180 days ahead: juw.14 gives +0.153 AP\*;
  - as a full-candidate review queue: juw.13 gives ΔR@50 +0.180 at the next
    commit, and juw.15 gives +0.081 at the horizon.
- Proof-to-statement similarity helps on matched rows (juw.17, +0.082).
- Line-scanned Lean signatures carry most of the next-commit gain
  (juw.7, ML against M0: +0.179).

**What adds nothing beyond the text model, or is killed.**
- Edge direction against document order (juw.18).
- Proof text in the full queue (juw.19).
- TF-IDF in place of bge (juw.16 and juw.20).
- Document locality (juw.21).
- CSLS hubness correction (juw.22).
- A larger encoder, bge-base (juw.23).

The text side is saturated. Varying the encoder or its lexical variants no
longer moves the queue.

**What is untested.** Whether *elaborated* Lean types add anything beyond
scanned text:
- juw.8 was INCONCLUSIVE on coverage.
- juw.12 is building per-parent dumps now, in a Linux container: 40 of the
  first 58 parents are OK.

**The gap.** Every label so far comes from authors' blueprint edges. Lean
itself records a second, machine-checked dependency relation: the constants
each proof term uses. Nothing has used it.

## Plan

The tracks run in parallel. "Host" means the laptop plus its Docker
container. "Cloud" means the `cloud-ready` convoy. The other mathgraph
session keeps the text-only line (juw.22–23); this plan does not touch it.

### A. juw.12: finish, score, write up (host; Wednesday)

1. Let `build-parents` finish all 69 parents. Run `--retry-failed` only for
   mechanical failures; a commit that does not compile stays FAILED.
2. Run `score-parents`. Write the note with every deviation:
   - the macOS dyld failure;
   - the Linux container;
   - the case-sensitive work volume;
   - the 10 GB cache cap;
   - the named-def dumper shim;
   - the import list taken from built `.olean`s;
   - fallback causes limited to two categories.
3. Close the bead. If coverage falls below 70% because pfr's WIP commits do
   not compile, the verdict is INCONCLUSIVE and must be reported as such.

### B. juw.24: missing blueprint edges certified by Lean proof terms (host; Wednesday–Thursday)

This is the discovery step. At each Lean project's current tip, dump every
project theorem's **proof-term constants** together with its elaborated
type. A blueprint pair {a, b} that is not linked in the blueprint, but
where a's Lean proof term directly uses b's declaration, is a dependency the
mathematics already has and the blueprint omits.

- The **output** is a list of certified missing edges per project. Each
  carries its exact witness: a's declaration, the constant of b, and the
  module. Lean's kernel term verifies it, and anyone can recheck it.
- The **test**, preregistered, asks whether the semantic queue (MT, M1)
  ranks Lean-certified pairs above structure alone (M0), using full-candidate
  R@50 at the tip. A pass means the text representation, grounded against
  Lean, surfaces real unrecorded dependencies.
- The **grounding ablation**: does adding elaborated-type features (constant
  overlap of elaborated types, IDF-weighted) beat scanned-head L on the same
  labels?

### C. juw.25: elaborated-type semantics as a feature (host; Thursday)

This depends on A.
- Embed the elaborated type strings from the juw.12 dumps with the cached
  bge-small, on the host, with no model call in the scoring harness.
- Add cross-modal features: the cosine of text(a) against type(b), and of
  type against type.
- Test M1 + E against M1 on juw.12's rows, under AP\*.

This is the direct test of "semantic representations grounded against
elaborated types". If juw.12 is INCONCLUSIVE, C runs on the tip dumps from
B instead, with B's Lean-proof labels.

### D. Prospective record (host; Thursday, 30 min)

- Freeze the MT queue's top 50 unlinked pairs at the current tip of every
  active project, with the commit hashes and a timestamp:
  `results/prospective-2026-12-03.jsonl`.
- File a deferred bead to score them against authored edges on 2027-03-03.

Nothing about these pairs can leak, because their outcome does not exist
yet.

### E. Synthesis (Thursday night)

- Update the README discovery section for juw.12–25.
- Write one note on what grounding in elaborated Lean types does and does
  not add, with every falsified and inconclusive result included.

## Budget and token use

- **Host:**
  - Docker builds, about 4 min per commit: the juw.12 remainder, plus 4 tip
    rebuilds with proof-term dumps (about 30 min).
  - Scoring runs under 15 min each.
- **Model tokens** go to building the harnesses for B and C, prereg
  discipline and the review of each result. Every bead is preregistered
  with a pinned sha256 before its outcome is inspected.
- **Cloud:** B and C need local Lean dumps, which can be staged as
  `mathgraph-data/elab`. Their scoring can go to the cloud convoy if the
  host is busy; the Lean builds stay on the host.

# Literature gate for mathgraph-9br0.1

Frozen before lookup on 2026-12-18 UTC. Base 95d31203b538fae822db81d3d22e65a0ebc43688.
Host only, start 01:52 UTC, stop by 03:32 UTC or on verified counterexample.
At most two cores, 3 GB RSS, 36 distinct search strings and 45 full works
(including the local source). Direct retrieval by identifier, reference
following, alternate formats and within-document finds are reads, not search
strings. Count each work inspected even partially from full text. No hardware,
cloud runs or benchmarks. Missing necessary evidence, numerical ambiguity or
resource exhaustion is inconclusive. Change rules or budget only in a linked bead.

## Locked inputs

SHA256 of UTF-8 print(description, notes or empty string, sep=newline) from
bd show --json, including terminal newline, in parent, gate, algebra, converse,
torus order. Last hash is the local file bytes.

    9br0    3b39bef87b77f01ec3319a62e43ca76878c20fb90a3df78e8a5221678148f000
    9br0.1  99dd0b1d35704f1f3a9696d4f3a309657b0a8ca3ca5f425e8617de56a79e43a1
    9br0.2  1c710b25a7302bf6f131b8307886c71344cb5e00971be6478e184145b952285f
    9br0.3  c92889f130aed6633b0d422ce3910367065ec77c7dece2e97cfc1728f89a132e
    9br0.5  66c17ab9aead7c139917162e3f1638dd4c8820a9560271ae0dcae9ee89fc115d
    paper/sections/theorem.tex c4cc9f1d756eea7e6802c103c8d5ff168bbc14a12a50a53fae0c33094e1a5dfa

Start with 10.1137/070691152 and arXiv
quant-ph/0512041 2410.07897 2210.08039 2511.22712 2412.17209 2611.24044
2605.29944 2604.01059 2610.17612 2609.40279 2603.18457 2202.12980
quant-ph/0608014 0909.0950 2610.03545 2611.13098 1906.06270 1105.0649 1004.5179.
Trace references and citing literature on minimal-span trellises,
convolutional encoders, stabilizer simulation, comb memory and holographic
QEC. Seek equivalence under basis changes, different outputs and primitives.
Read relevant sections in the closest full texts. Log dated searches and
versioned sources, including access gaps. Stop after these tracks and
composition attempts if no decisive hit.

## Decision rule

Assess each source against all three targets. Try composing the strongest
ingredients and exhibit the missing step or a direct reduction.

* A. Arbitrary ordered signed Hermitian Pauli rotations decoded by a Clifford,
  unknown k-qubit input with reference, complete classical syndrome and logical
  branch maps, k plus binary prefix/suffix flip-span intersection dimension
  between steps, one extra peak wire and at most one rotation per term,
  polynomial overhead.
* B. Same axes at a cut, arbitrary hidden input on intersection labels times
  logical space, late suffix angles, free classical record and no other quantum
  channel. Force k plus intersection dimension, checking also the two-setting
  TV target (1−sqrt(2^q/d))/2 for d equal to input dimension.
* C. Periodic square CSS code, ordered arbitrary coherent X and collinear XX
  on both directions, complete instrument, O(L) live and O(L²) gates.
  Compare explicit constants and trellis order lower bound separately.

No novelty credit for rank identity, grouping syndromes, uncertainty bounds
or measuring idle wires. KILL for an existing theorem or direct specialization
giving the package. HOLD for an anticipated pillar, material unresolved
text or mixed evidence, with a narrower linked statement. PASS to research
only if neither A nor B is subsumed and a precise operational claim survives.
This is manual bounded evidence, never priority or proof.

Freeze the source/claim matrix and synthesis under sandbox-handoffs/syndrome-memory/
in prior.md or adjacent data. Record stable evidence and hashes in
results/syndrome-memory-prior.json. Rebuild in scratch and check completeness,
budget, locators and stable fields offline with
`uv run python -m mathgraph.discovery.syndrome_memory.prior --verify` and
`uv run python -m pytest -q tests/test_syndrome_memory_prior.py`.

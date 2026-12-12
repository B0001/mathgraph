# SqDriftFormal exact-name lookup · mathgraph-lnkk

Freeze before extraction. This is one exhaustive finite check of the export
at mathgraph `34dd0958162611467b5e3eaf5f36bbf78ed72fa2`. It makes no claim
about other revisions, proof validity, temporal prediction or ranking.

## Inputs and procedure

1. Export only the tracked `sqdrift/` tree from that commit into fresh
   scratch. Require `leanprover/lean4:v4.37.0-rc2` and its manifest
   (SHA-256 `4bc7bf8f8d247fa81c03cb9b5df4d74804464a3edce74967f5e8735849f49d70`,
   mathlib `c023b122913af98d2d33f8f20ace221de3b6688b`). Copy the local
   `sqdrift/.lake/packages` dependency cache only. Check the copies against
   all manifest revisions and require clean sources. Never reuse project
   build products or write to the shared inputs.
2. Run `lake build SqDriftFormal`. Write `temporal_elab.dumper(["SqDriftFormal"])`
   from `lean/DumpDecls.lean` as `DumpLookup.lean` and run
   `lake env lean DumpLookup.lean`. Keep its noise filter unchanged.
3. Strictly parse every line of `decls_elab.jsonl` as UTF-8 JSON with exactly
   four distinct, nonblank string fields (name, module, kind, type) and a
   kind emitted by the dumper. Filter by first module component equal to
   `SqDriftFormal`, regardless of declaration namespace. Pass project rows to
   `leanast.to_index_rows`, then `index.build` with both holdouts and seed
   zero. Reload with `index.load`. Lookup uses case-sensitive full-name
   equality. Reject duplicate keys before constructing a name map.
4. Rescan the original dump independently of filtering and conversion.
   The oracle takes modules equal to `SqDriftFormal` or starting with
   `SqDriftFormal.` and excludes `ctor`, `rec`, `quot` (SKIP_KINDS).
   Require a bijection by full name, without duplicates on either side.
   Compare every lookup's defining module, kind, and complete scanner head
   against `<kind> <last dot-separated name component> : <type>` with
   whitespace in the raw type split and rejoined by single spaces.

## Decision and limits

PASS requires all checks, including a theorem hit for
`SqDriftFormal.Hybrid.sqdrift_reference_state_bound` defined in
`SqDriftFormal.Hybrid.ErrorBudget` and a miss for
`SqDriftFormal.Hybrid.sqdrift_concrete_error_bound`. FAIL on any malformed
row, duplicate eligible or indexed name, missing or extra name, mismatch or
failed probe. Save the first exact expected and observed witness. Missing
inputs, build or dump failure, or a budget stop before decision are
INCONCLUSIVE. Do not change the protocol or retry with new bounds without
a linked bead.

One local run, no sampling of declarations. Stop at verdict or the first
observed limit of 10,800 wall seconds, 16 GiB aggregate RSS or 20 GiB
scratch. Monitor elapsed monotonic time, summed process RSS (runner and
children via ps) and scratch allocation (du, including copied dependencies
and staged output). Report sampled peaks. Record revisions, SHA-256 hashes,
pins, commands, parameters, counts and verdict in `results/sqdrift-lookup.json`.
Keep the raw export and verified index locally under the specified output
directory. Use fresh destinations for independent reproduction.

## Reproduce from the repository root

With the pinned toolchain and the matching Lake dependency cache staged, run

```sh
uv run python -m pytest tests/test_sqdrift_lookup.py
uv run python -m mathgraph.discovery.sqdrift_lookup build-verify --revision 34dd0958162611467b5e3eaf5f36bbf78ed72fa2 --out mathgraph-data/sqdrift-lookup/34dd095 --report results/sqdrift-lookup.json
uv run python -m mathgraph.discovery.sqdrift_lookup lookup --index mathgraph-data/sqdrift-lookup/34dd095 SqDriftFormal.Hybrid.sqdrift_reference_state_bound
uv run python -m mathgraph.discovery.sqdrift_lookup lookup --index mathgraph-data/sqdrift-lookup/34dd095 SqDriftFormal.Hybrid.sqdrift_concrete_error_bound
```

Lookup prints a JSON row on hit (exit 0) and `null` on miss (exit 1).

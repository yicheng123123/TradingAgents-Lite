# Repository migration

| Before | Release location and compatibility |
|---|---|
| `tradingagents_lite/` | Stable runtime and existing CLI module paths retained. New profile API and Mock entry point are adjacent to the workflow. |
| `tradingagents_lite/final_pilot/*` | `experiments/final_pilot/*`, byte-identical. Source-checkout package compatibility remains at the old import path. |
| `scripts/final_agent_development.py` and report module | `experiments/` at the same root depth, preserving bytes, the original `ROOT` calculation and the frozen source test. |
| Other `scripts/final_agent_*.py` | `experiments/financial_decision/`, byte-identical. Original `scripts.*` imports and worker module discovery resolve through the source-checkout path adapter. |
| Large retrieval diagnostics, SEC projections, traces and intermediate result folders | Pinned original Git commits, linked from [the experiment index](experiment-index.md). Reviewed release-local copies of removed material are in ignored scratch. |
| `results/*` for active UI, B1 fixtures and frozen tests | A short allowlist remains at the same paths. The preserved Development freeze is a regression fixture and has its original digest. |
| Pilot, Development and Holdout full results | [Curated aggregates](../benchmarks/README.md) plus original complete reports at the three pinned commits. Release files do not copy the raw per-instance archives. |
| FinanceBench formal summary | [benchmarks/financebench/summary.json](../benchmarks/financebench/summary.json). The report retains a fixed link to every original dependency. Public retrieval query fixture is linked from the [original rehearsal entry](../experiments/financebench/README.md). |
| Historical documentation and screenshots | [docs/archive](archive/README.md) and pinned original blobs. Keep two current screenshots and regenerated light/dark architecture assets. |
| `tests/`, `tasks/` | Test structure and original tracked task specs retained. Original suites are unchanged. |

The [per-file mapping](archive/path-map.tsv) covers every tracked path in both pre-cleanup trees. The [inventory](repository-inventory.md) defines the counting rules and lists historical refs.

Historical Live Run reproduction uses the original SHA, not the v1.0 checkout. Keep the original local data layout, dependency versions, authorized budgets and source prerequisites. The relocation deliberately does not edit old freeze files or remove SHA checks. The compatibility modules support source imports; benchmark modules are outside the runtime wheel.

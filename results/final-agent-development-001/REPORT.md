# Phase 3.2 — V3 Development evaluation (partial stop report)

**Status: STOPPED — incomplete; not an 80-task evaluation.** The frozen runner encountered a provider timeout on a T1 Analyst request and checkpointed a system fault. The protocol requires an immediate stop on this class of system fault. No retry, T2 Development request, prediction seal, settlement, or score computation followed.

- Baseline: `0f618961c20a4e6bcff2975b846b117c3830e7a9`
- Branch: `experiment/final-agent-pilot`
- Frozen plan: T0/T1/T2 only; Pilot-selected T2 retained without reselection
- Freeze SHA-256: `c8bea95297f6f1cdf0b7b9f95f5cdcfa3ef8a5589853c4c9bc1ac5598a598ce0`
- Stop time: `2026-11-28T20:05:54.839889+00:00`

## Checkpoint and execution state

| Arm | Planned | Pilot rows reused | New rows | New successful | New failed | New not started |
|---|---:|---:|---:|---:|---:|---:|
| T0 | 80 | 20 | 60 | 60 | 0 | 0 |
| T1 | 80 | 20 | 24 | 23 | 1 system fault | 36 |
| T2 | 80 | 20 | 0 | 0 | 0 | 60 |

The checkpoint contains 144 rows: 60 audited Pilot reuse rows and 84 new rows. The single failed T1 task is not treated as a scored HOLD. T3/T4 and Holdout were not accessed. The frozen task order and original Pilot predictions were preserved.

## Existing Pilot subset A

These figures are copied from the already completed Phase 3.1 Pilot archive. They are not new Development results and do not estimate the remaining 60 tasks.

| Arm | Completed | Buy/Sell/Hold | Non-Hold coverage | Conditional direction hit rate (n) | Mean Alpha | Median Alpha | Tokens | Requests | Mean / P95 latency (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| T0 | 20/20 | 7/6/7 | 65.0% | 38.5% (13) | -0.0036 | 0.0000 | 0 | 0 | 0.01 / 0.01 |
| T1 | 20/20 | 4/5/11 | 45.0% | 55.6% (9) | 0.0025 | 0.0000 | 115,866 | 60 | 11.14 / 12.97 |
| T2 | 20/20 | 3/6/11 | 45.0% | 55.6% (9) | 0.0046 | 0.0000 | 143,915 | 60 | 13.26 / 18.34 |

The Pilot results above remain the prior archive; this partial run produced no additional Alpha, direction hit rate, paired Development comparison, or T2 downstream effect estimate. `paired-ablation.json` retains only a pointer to the archived Pilot comparisons and marks B/C as unavailable.

## Budget and actual model usage

- Global budget: 15,000,000; at stop used **1,371,482**, remaining **13,628,518**.
- B2 budget: 2,500,000; at stop used **753,143**, remaining **1,746,857**.
- B3 remains **4,000,000**; no transfer was made.
- Development child budget: 1,650,000; charged **137,134**, remaining **1,512,866**.
- Actual requests: 71 HTTP attempts, 70 succeeded and 1 timed out; no retries, pending reservations, or denials. Every attempt's request hash and charge reconciled to the SQLite ledger.
- Provider-reported usage totals **127,699 Tokens**. The timed-out request had no usage receipt, so its **9,435-token reservation** was conservatively charged. Total ledger charge is 137,134; the 9,435 portion must not be described as provider-confirmed consumption.
- The unchanged restart stress gate requires 2 × 779,343 + 13,664 = **1,572,350** Tokens. Current child remaining is **1,512,866**, short by **59,484**. The gate passed before execution and fails at the current balance. No threshold or allocation was changed.

The timeout and gate shortfall both preclude continuing under the present frozen plan. Do not retry, skip the failed task, relax the gate, or continue to T2 under this freeze. A new separately authorized plan is required to address the unknown-usage reservation and the frozen system fault.

## Preflight and data integrity

- 80 frozen Development tasks and PIT packets were prepared; retrieval preflight used eligible-at and ticker/partition filters. 67 tasks had delivered evidence and 13 correctly reported unavailable candidates; no eligible evidence was silently dropped.
- Offline T0/T1/T2 path validation passed with a mock endpoint; it made zero real GLM requests and tokens.
- The separate Development index was validated without modifying the Pilot collection/cache. A cache audit found noncanonical vectors in the partial Development cache and replaced those values with canonical Pilot-cache vectors in the isolated Development cache; source cache and Pilot index fingerprints remained unchanged.
- Fixed-query S3 uses local transport. This is not autonomous multi-round Agentic RAG or remote MCP end-to-end validation.

## Scoring, charts, and limits

Subset B (the additional 60 tasks) and subset C (all Development 80) have no valid settled results. Predictions were not sealed; the independent settlement entry point was not called. Alpha, paired bootstrap intervals, action-transition results, and the eight requested comparison charts were therefore **not generated**. This avoids presenting partial predictions or the Pilot subset as a completed Development comparison. Citation validity, where available in the Pilot archive, does not imply semantic factual correctness; Alpha is not portfolio return.

The Pilot-selected T2 remains the frozen Development validation arm, but this interrupted run cannot determine whether it generalizes to the additional 60 or qualifies for Holdout. No Holdout task file was accessed, and no Holdout run was started.

## Artifacts

- `summary.json`: partial checkpoint counts and prior Pilot metrics; B/C scores are null.
- `predictions.jsonl`: redacted partial rows; no raw ticker/task identifiers, citations, alpha, or settled outcomes.
- `execution-audit.json`, `failure-attribution.json`, `budget-summary.json`.
- `paired-ablation.json` and `action-transition-analysis.json`: explicitly not computed.
- `development-manifest.json`, `freeze.json`, and `pilot-reuse-audit.json`: preserved frozen artifacts.
- `TESTS.md` and `COMMANDS.md`: regression and reproduction details.

No placeholder charts were created because there is no complete settled Development result to plot.

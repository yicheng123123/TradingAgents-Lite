# Phase 3.2 - V3 Development 80-task evaluation

Status: complete | Baseline: 0f618961c20a4e6bcff2975b846b117c3830e7a9 | Freeze: c8bea95297f6f1cdf0b7b9f95f5cdcfa3ef8a5589853c4c9bc1ac5598a598ce0

## Scope and provenance

This compares frozen T0, T1 and T2 only. T2 was selected by the Phase 3.1 Pilot rule and was not reselected. T3/T4 and Holdout remain excluded. Twenty Pilot rows per arm are reused after receipt, packet, model and seal audits; 180 additional predictions are generated. Predictions are sealed before separate settlement.

- Rows: 240/240; Pilot reused: 60; newly executed: 180.
- New real LLM instances: 120; model: glm-5.3-flash; HTTP attempts: 357.
- SQLite receipts reconciled: True; system faults: 2; PIT violations: 0.
- S3 uses a fixed query and local transport; this is not autonomous multi-round Agentic RAG or remote MCP end-to-end validation.
- Citation validity is not semantic factual correctness. Alpha is five-session direction-adjusted stock return relative to SPY, not a portfolio return.

## A / B / C results

| Subset | Arm | Complete/planned | Buy/Sell/Hold | Non-Hold | Direction hit rate (n) | Mean/median Alpha | Tokens total/per task | Requests | Tools | Latency mean/P50/P95 sec | Citation valid/tasks | PIT tasks | Recovery |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A - Pilot 20 | T0 | 20/20 | 7/6/7 | 65.0% | 38.5% (13) | -0.0036/0.0000 | 0/0.0 | 0 | 20 | 0.01/0.01/0.01 | 20/20 | 0 | 0 (0 recovered) |
| A - Pilot 20 | T1 | 20/20 | 4/5/11 | 45.0% | 55.6% (9) | 0.0025/0.0000 | 115,866/5793.3 | 60 | 73 | 11.14/11.62/12.97 | 20/20 | 0 | 2 (1 recovered) |
| A - Pilot 20 | T2 | 20/20 | 3/6/11 | 45.0% | 55.6% (9) | 0.0046/0.0000 | 143,915/7195.8 | 60 | 81 | 13.26/12.72/18.34 | 20/20 | 0 | 8 (4 recovered) |
| B - Additional 60 | T0 | 60/60 | 35/19/6 | 90.0% | 44.4% (54) | -0.0079/-0.0084 | 0/0.0 | 0 | 60 | 0.01/0.01/0.01 | 60/60 | 0 | 0 (0 recovered) |
| B - Additional 60 | T1 | 58/60 | 11/7/40 | 30.0% | 38.9% (18) | -0.0028/-0.0000 | 347,967/5799.4 | 177 | 229 | 11.11/10.69/13.90 | 58/58 | 0 | 2 (1 recovered) |
| B - Additional 60 | T2 | 60/60 | 14/8/38 | 36.7% | 45.5% (22) | -0.0029/0.0000 | 443,524/7392.1 | 180 | 254 | 12.07/11.74/15.10 | 60/60 | 0 | 18 (9 recovered) |
| C - Development 80 | T0 | 80/80 | 42/25/13 | 83.8% | 43.3% (67) | -0.0069/0.0000 | 0/0.0 | 0 | 80 | 0.01/0.01/0.01 | 80/80 | 0 | 0 (0 recovered) |
| C - Development 80 | T1 | 78/80 | 15/12/51 | 33.8% | 44.4% (27) | -0.0014/-0.0000 | 463,833/5797.9 | 237 | 302 | 11.12/10.84/13.90 | 78/78 | 0 | 4 (2 recovered) |
| C - Development 80 | T2 | 80/80 | 17/14/49 | 38.8% | 48.4% (31) | -0.0010/-0.0000 | 587,439/7343.0 | 240 | 335 | 12.37/11.84/17.34 | 80/80 | 0 | 26 (13 recovered) |

Direction hit rate uses successful non-HOLD decisions; its denominator is shown. Alpha mean/median use successful settled rows. The full-plan sensitivity calculation assumes zero Alpha for failures. Primary paired estimates use only jointly successful, settled decisions.

## Paired comparisons

| Subset | Contrast | Common success/planned | Improved/declined/tied | Mean paired Alpha delta | 95% time-block CI | Top 3 absolute delta share |
|---|---|---:|---:|---:|---:|---:|
| A - Pilot 20 | T1-T0 | 20/20 | 4/2/14 | 0.0061 | [-0.0014, 0.0166] | 82.7% |
| A - Pilot 20 | T2-T1 | 20/20 | 2/2/16 | 0.0022 | [-0.0072, 0.0108] | 83.7% |
| A - Pilot 20 | T2-T0 | 20/20 | 6/4/10 | 0.0083 | [-0.0049, 0.0199] | 57.2% |
| B - Additional 60 | T1-T0 | 58/60 | 22/14/22 | 0.0059 | [-0.0050, 0.0167] | 28.7% |
| B - Additional 60 | T2-T1 | 58/60 | 8/6/44 | -0.0002 | [-0.0050, 0.0045] | 47.0% |
| B - Additional 60 | T2-T0 | 60/60 | 22/12/26 | 0.0051 | [-0.0047, 0.0147] | 29.6% |
| C - Development 80 | T1-T0 | 78/80 | 26/16/36 | 0.0060 | [-0.0035, 0.0149] | 25.1% |
| C - Development 80 | T2-T1 | 78/80 | 10/8/60 | 0.0004 | [-0.0033, 0.0042] | 33.8% |
| C - Development 80 | T2-T0 | 80/80 | 28/16/36 | 0.0059 | [-0.0028, 0.0140] | 23.1% |

Intervals resample contiguous 10-session calendar blocks (2,000 draws, seed 42031), keeping same-day tasks and overlapping five-session settlement windows together. Intervals are omitted when fewer than two populated blocks exist. Full-plan differences in paired-ablation.json keep the scheduled denominator.

## T2 action transitions and evidence delivery

Transition matrix rows are T1 actions; columns are T2 actions. Failed decisions are excluded from the matrix and counted separately in the status pairs.

| Subset | Unchanged | HOLD to BUY/SELL | BUY/SELL to HOLD | BUY/SELL reversal | T2 evidence tasks | Evidence items |
|---|---:|---:|---:|---:|---:|---:|
| A - Pilot 20 | 16 | 2 | 2 | 0 | 16/20 | 48 |
| B - Additional 60 | 44 | 9 | 5 | 0 | 51/60 | 150 |
| C - Development 80 | 60 | 11 | 7 | 0 | 67/80 | 198 |

Evidence-present and evidence-absent results are descriptive, not causal. T2 incremental tokens, retrieval calls, evidence, reranker time and paired latency are in action-transition-analysis.json.

## Budget and execution

- New charged usage: 791,491 Tokens across 357 HTTP attempts; provider-confirmed usage: 776,989; conservative charge for unknown usage: 14,502.
- Development child limit: 1,800,000; B2 and global balances: budget-summary.json.
- RAG token difference: T2 587,439 - T1 463,833 = 123,606.
- Prediction seal: e15585b5c36df1a68daf38f95a50a6c7cfd7eb9995f8dc06be001a1507d9e23e (240 rows); outcome fingerprint: dbfce806e6cc44e4e99ede1893e42038adb30d968eff686088ca254c831afc52.
- No Holdout task file access, Holdout execution, T2 reselection or prediction mutation during settlement.

## T2 Development judgment

R1 freeze SHA-256 is cfdc2e23080fb7f96289ddee8b0c746ba28865fe1c866c08f658c4938e50db84. The original timeout is a terminal T1 failure with unknown provider usage and a 9,435-Token reservation charged in full. The stop archive and recovery authorization record document its disposition.

- A - Pilot 20 T2-T1 paired Alpha: mean 0.0022, CI [-0.0072, 0.0108], n=20/20; top-three absolute delta share 83.7%.
- B - Additional 60 T2-T1 paired Alpha: mean -0.0002, CI [-0.0050, 0.0045], n=58/60; top-three absolute delta share 47.0%.
- C - Development 80 T2-T1 paired Alpha: mean 0.0004, CI [-0.0033, 0.0042], n=78/80; top-three absolute delta share 33.8%.
The additional 60 have a negative T2−T1 point estimate. The interval spans zero. Use this slice to judge whether the Pilot direction persists, alongside the concentration and cost diagnostics.

Additional 60 is not an independent final test. This result may inform whether Pilot-selected T2 remains a plausible Holdout candidate; it does not authorize or start Holdout. A separate config, entry criteria, budget freeze and unseal authorization are required.

## Charts

- alpha-subsets.svg - Alpha for Pilot 20, Additional 60 and Development 80.
- direction-accuracy.svg - conditional direction accuracy; denominator in summary.json.
- paired-alpha-ci.svg - paired Alpha deltas and time-block intervals.
- action-transitions.svg - T1-to-T2 action matrix.
- token-latency-cost.svg - actual charged Tokens and P95 latency.
- completion-rate.svg - scheduled-task completion.
- rag-evidence-delivery.svg - actual T2 evidence trace counts.
- quality-cost.svg - observed Alpha and token points only; no fitted curve.

## Reproduction

See COMMANDS.md for preparation, execution, sealing and post-seal settlement. TESTS.md records regression results and the historical test-count audit.


## R2 continuation protocol and reliability

R1 stopped the batch on a single provider timeout. Before settlement, R2 changed this to a bounded task failure after full checkpoint and ledger reconciliation. The threshold was three consecutive R2 timeouts or five total R2 timeouts. The provider timeout remained 25 seconds and automatic retries remained disabled. All experimental inputs and scoring rules came from the original freeze.

Both earlier timeouts remain failed predictions. R2 added 0 timeout failures. The full plan contains 238 successful and 2 failed predictions out of 240. The main paired comparisons exclude tasks without a successful settled prediction in both arms.

R2 used 240 HTTP attempts. Provider-confirmed usage was 562,539 Tokens, with 0 Tokens charged from reservations where usage was unknown. Across Development the ledger charged 791,491 Tokens, including 776,989 provider-confirmed Tokens and 14,502 conservative charges. Historical unknown-usage charges were 9,435 and 5,067 Tokens.

The R2 budget admissions used the remaining T1 and T2 cells and fixed Pilot means. The initial requirement was 1,108,886 Tokens. The original global, B2, B3 and Development child limits applied at every admission. The full calculation is in [the admission log](remaining-budget-audit.json).

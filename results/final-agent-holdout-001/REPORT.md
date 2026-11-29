# Phase 3.3 Final Holdout 100-task evaluation

Sealed 300 terminal predictions before independent settlement. The final recommendation is **H1**. H2 remains the full RAG research configuration.

H2 used 202,705 more Tokens than H1 (33.4%) and increased P95 Agent time by 1.65 seconds. The paired interval spans zero, so the added RAG cost has no established Alpha benefit in this evaluation. H0 had the highest observed mean Alpha. Both LLM-versus-H0 intervals span zero.

## Holdout outcomes

| Arm | Success / scheduled | Buy / Sell / Hold | Non-Hold | Direction accuracy (n) | Mean / median Alpha | Charged Tokens | HTTP | Mean / P50 / P95 seconds |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| H0 | 100/100 | 43/44/13 | 87.0% | 56.3% (87) | 0.00743 / 0.00096 | 0 | 0 | 0.01 / 0.01 / 0.01 |
| H1 | 100/100 | 16/17/67 | 33.0% | 63.6% (33) | 0.00296 / 0.00000 | 606,474 | 300 | 11.67 / 11.52 / 15.67 |
| H2 | 100/100 | 13/19/68 | 32.0% | 62.5% (32) | 0.00370 / 0.00000 | 809,179 | 300 | 13.74 / 13.46 / 17.32 |

## Paired Alpha

- **H1-H0** mean -0.00448, median 0.00000, 95% CI [-0.01177, 0.00262], 100/100 valid pairs and 0 excluded.
- **H2-H1** mean 0.00074, median 0.00000, 95% CI [-0.00203, 0.00320], 100/100 valid pairs and 0 excluded.
- **H2-H0** mean -0.00373, median 0.00000, 95% CI [-0.01088, 0.00338], 100/100 valid pairs and 0 excluded.

The time-block bootstrap uses 10 market sessions, 2,000 draws and seed 42031. Failed instances stay in completion denominators and have no action or Alpha. Direction accuracy uses successful non-Hold predictions.

## Comparison to Pilot and Development

H2−H1 Holdout mean 0.00074. The matching Pilot point estimate was 0.00215. The full Development point estimate was 0.00041 and the additional Development 60 point estimate was -0.00019.

The Holdout point estimate matches the Pilot direction and differs from the additional Development 60 direction. Preregistered conclusion category is **B**. The evidence does not justify making H2 the default.

## Execution, evidence and limits

- The B3 ledger records 600 HTTP attempts, 1,415,653 confirmed Tokens and 0 Tokens charged conservatively for unknown usage.
- Holdout recorded 0 reconciled transport timeouts and 0 recorded PIT violations.
- H2 changed 13 successful H1 Holds to Buy/Sell and 14 successful Buy/Sell actions to Hold.
- S3 uses a fixed query with local transport. Citation legality checks scope and availability and does not establish semantic factual accuracy.
- The provider may encode public-market knowledge in its model parameters. Release dates and input PIT controls do not identify its full training or update boundary.
- Alpha measures five-session price movement relative to SPY after applying the decision direction. Actual investments, portfolio sizing, slippage, execution and trading costs were outside this evaluation.

All 300 citation-bearing predictions passed the scope and availability check. All 893 tool events completed successfully. The published latency measures Agent execution from the start of prediction through the final decision. Process startup and local reranker weight initialization occur before that timer.

See the [delivery audit](delivery-audit.json) for ledger, chart, export and original-index verification. The [preparation amendment](preparation-audit-amendment.json) documents an audit-only source locator correction before the first real request.

## Charts

- [Action Transitions](action-transitions.svg)
- [Completion](completion.svg)
- [Development Holdout](development-holdout.svg)
- [Direction Accuracy](direction-accuracy.svg)
- [Latency](latency.svg)
- [Mean Alpha](mean-alpha.svg)
- [Paired Alpha](paired-alpha.svg)
- [Quality Cost](quality-cost.svg)
- [Token Cost](token-cost.svg)

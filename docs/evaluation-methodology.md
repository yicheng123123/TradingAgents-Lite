# Evaluation methodology

- **Retrieval:** FinanceBench public page-anchor Recall@5 uses 99 questions in the public re-evaluation. Variant selection uses the documented calibration split. V5/V5.1 measure delivered context and numeric retention with fixed S3 candidates. Public re-evaluations are not independent Holdout samples.
- **Question answering:** FinanceBench V2 uses 99 public questions per arm. The denominator includes execution failures. Citation legality tests whether a cited source was supplied. It does not adjudicate the factual correctness of the generated answer.
- **Memory and recovery:** The published context and role-call counts come from offline replay and scripted fault conditions. Cost and financial decision effects require separate real-model comparisons.
- **Financial decisions:** V3 Development contains the Pilot 20 plus 60 additional tasks. V3 Holdout contains 100 previously sealed tasks. Compare matching successful task pairs. Completion and Non-Hold coverage use the whole scheduled denominator. Conditional direction accuracy uses successful non-Hold cases and reports its own denominator.
- **Scoring:** Alpha is the direction-adjusted five-session excess price return versus SPY from next-session open to fifth-session close. Use 10-session time blocks, 2,000 bootstrap draws and the frozen seed. Scoring occurs only after all legal terminal predictions are sealed.
- **Reliability and cost:** Each real HTTP request enters one shared atomic ledger. Unknown timeout use remains charged at its reserved amount. Development R2 and Holdout retain failed terminal timeouts and stop at a bounded threshold. Per-task budgets are re-estimated from verified remaining instances. The reported Agent latency excludes separate process startup and weight loading.

Protocol and source-specific details are anchored in the [experiment index](experiment-index.md) and the [original benchmark protocol](final-benchmark-protocol.md).

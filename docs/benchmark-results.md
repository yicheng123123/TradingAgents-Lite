# Main benchmark results

For original scores, full denominators and commands, use the [benchmark navigator](../benchmarks/README.md) and [experiment index](experiment-index.md).

| Evaluation | Observed result | Scope |
|---|---|---|
| FinanceBench QA | FB1 46/99, FB2 68/99 | Real LLM, complete public QA denominator; dynamic RAG in FB2 |
| FinanceBench retrieval | R3 39.90%, S3 53.54%, V6 59.09% Recall@5 | Local public page proxy; V6 missed 70%, H2 uses S3 |
| Memory | 29,620 → 18,534 bytes, 48/48 references retained | Offline replay, no decision Alpha evidence |
| Conditional Debate | 40 → 18 calls | Offline; did not pass final Pilot latency gate |
| Bounded recovery | 5/60 → 45/60 successes | Matched offline fault injection |
| Pilot | 98/100 successful | T2 qualified for Development; exploratory estimate |
| Development | 238/240 successful, including 60 Pilot rows | Two timeouts. T2−T1 +4.1 bp overall and −1.9 bp on the additional 60, both intervals include zero |
| Final Holdout | 300/300 successful, 0 recorded PIT violations | H2−H1 +7.4 bp, CI [−20.3, +32.0] bp; H1 retained as default |

Across the three financial-decision stages, the distinct planned counts are 100 Pilot, 180 new Development and 300 Holdout. Successful counts are 98, 178 and 300. This gives **576/580**, with four failures. No Pilot reuse is counted twice.

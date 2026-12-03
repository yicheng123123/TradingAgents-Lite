# Main benchmark results

For original scores, full denominators and commands, use the [benchmark navigator](../benchmarks/README.md) and [experiment index](experiment-index.md).

| Evaluation | Observed result | Scope |
|---|---|---|
| FinanceBench QA | FB1 46/99, FB2 68/99 | Real LLM, complete public QA denominator; dynamic RAG in FB2 |
| FinanceBench retrieval | R3 39.90%, V2 41.92%, V3/S3 53.54%, V4 55.05%, V6 59.09%, V7 68.01%, V8 75.93% Page Recall@5 | 99 public questions; V8 adds financial LoRA to frozen V7 candidates |
| Memory | 29,620 → 18,534 bytes, 48/48 references retained | Offline replay, no decision Alpha evidence |
| Conditional Debate | 40 → 18 calls | Offline; did not pass final Pilot latency gate |
| Bounded recovery | 5/60 → 45/60 successes | Matched offline fault injection |
| Pilot | 98/100 successful | T2 qualified for Development; exploratory estimate |
| Development | 238/240 successful, including 60 Pilot rows | Two timeouts. T2−T1 +4.1 bp overall and −1.9 bp on the additional 60, both intervals include zero |
| Final Holdout | 300/300 successful, 0 recorded PIT violations | H2−H1 +7.4 bp, CI [−20.3, +32.0] bp; H1 retained as default |

Across the three financial-decision stages, the distinct planned counts are 100 Pilot, 180 new Development and 300 Holdout. Successful counts are 98, 178 and 300. This gives **576/580**, with four failures. No Pilot reuse is counted twice.

V7 Calibration and public re-evaluation are separate: Calibration (49 questions) reached 80.61% Recall@5 and 97.62% Candidate Oracle@5; the once-frozen public re-evaluation (99 questions) reached 68.01% Recall@5 and 93.43% Candidate Oracle@5. V6→V7 public Candidate Oracle@5 was 87.04%→93.43%. The public result is +8.92 percentage points over V6, with company-cluster paired 95% CI [−2.06, +19.33] points. The interval includes zero. The public FinanceBench QA accuracy results above are a separate earlier experiment, not a V7 result. See the [V7 retrieval archive](../benchmarks/retrieval/REPORT.md).

## Final retrieval result

V8 reached 75.93% Page Recall@5 on the reused 99-question public replay, with Candidate Oracle@5 at 93.43%. Based on the displayed scores, the gain is +7.92 points over V7 and +36.03 points over R3. The 50-question Pilot Development result (49.00% → 79.91%) informed model selection and is separate from the public replay. [V8 comparison and methodology](../benchmarks/retrieval/REPORT.md#v8-financial-lora).

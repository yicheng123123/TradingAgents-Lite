# Phase 3.3 Final Holdout preregistration

This protocol is registered before reading the V3 Holdout task bodies or any Holdout scoring returns. The baseline is b13fd5e24599a4df941d858031cf5b04568e8edf.

H0 is the frozen Development T0 Momentum baseline. H1 is T1 Basic and the cost-first default candidate. H2 is T2 S3 Hybrid RAG with C1-segments and remains the research candidate. The positive full Development point estimate and negative additional-60 point estimate both have intervals spanning zero. This run evaluates incremental value under the same configuration.

H0, H1 and H2 run in that order, with the original frozen file order within each arm. The original Development freeze supplies model, prompts, schema, token limits, fixed retrieval query, tools and Agent recovery. Memory, debate and adaptive routing are off. The R2 policy retains a 25-second provider timeout, zero SDK and backend retries, and terminal timeout failure after exact receipt reconciliation. The batch stops after three consecutive or five cumulative new timeouts. Other system, provenance, budget and PIT faults stop immediately.

The predictor runs under a Linux Landlock filesystem allowlist. It can read only the current task's projected packet and eligible Qdrant index shard, fixed local model weights and the runtime dependencies. The metering supervisor owns the shared SQLite ledger and exposes only per-task TokenBudget operations. Future price windows are loaded by a separate settlement invocation after verifying a seal for all 300 terminal instances. No other private scores or labels are opened.

The global limit is 15,000,000 and the B3 limit is 4,000,000. The Holdout child cap is 3,000,000. At each boundary, require twice the remaining Development per-instance estimate plus 13,664 Tokens at the child, B3 and global levels, with no pending reservations. H1 uses 463,833 / 80 and H2 uses 587,439 / 80. The initial estimate is 1,314,090 Tokens and required capacity is 2,641,844 Tokens.

Use the frozen five-session stock excess price return over SPY, adjusted by the predicted direction. Primary paired Alpha includes tasks with successful valid settlements in both arms. Report planned denominators and failure rates separately. Use 10-session blocks and 2,000 bootstrap draws with seed 42031, reusing the Development estimator.

The preregistered reliability and cost criteria are H2 completion at least 90/100, at least 90 successful H2–H1 pairs, citation legality at least 95% of tasks with citations, zero PIT violations, H2 Non-Hold coverage within 15 percentage points of H1, H2 mean charged Tokens per planned instance at most twice H1 and H2 P95 Agent latency at most twice H1. A reliable positive increment requires all criteria and a 95% paired interval lower bound above zero. A positive point estimate without this evidence remains inconclusive. A nonpositive estimate or failed cost limits provides no deployment case for the added module. Retain H1 as default when H2 does not qualify. No configuration search follows this run.

Report fixed-query local RAG, unknown model-training knowledge exposure, retrospective snapshot provenance and absence of actual portfolio execution. Keep source packets, labels, raw traces, weights and the ledger local.

# Phase 3.2-R1 Development continuation

The continuation starts from commit ac1b3b86978a7b1550508139e77b9dac988a1b27 and binds the original Phase 3.2 freeze, stopped checkpoint rows, ledger receipts and the ordered remaining cells. The original timeout remains a failed T1 terminal prediction. Its provider usage is unknown. The ledger retains the 9,435-Token reservation charge, and the original system stop is preserved.

The recovery event authorizes continuation beyond that single recorded system fault. Any subsequent timeout, identity, authentication, budget, reconciliation or PIT failure stops the run. The adapter uses the original prediction path and SDK retry setting, with the original data, index, cache and algorithm checked against frozen fingerprints.

The Development child limit increases from 1,650,000 to 1,800,000 Tokens. Global and phase allocations are identical. The 1,572,350-Token pressure requirement applies before opening the execution path. Requests use the shared atomic TokenBudget reservation and each terminal result is checkpointed independently.

Only the 36 remaining T1 cells followed by the 60 remaining T2 cells may execute. A separate seal verifies all 240 scheduled terminal rows before settlement reads later returns. Primary paired comparisons use successful settled decisions. The completion-rate denominator includes the original timeout. Holdout access requires separate authorization.

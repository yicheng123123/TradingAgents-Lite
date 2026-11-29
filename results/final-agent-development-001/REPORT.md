# Phase 3.2-R1 Development continuation

**Stopped with 160 of 240 terminal predictions.** A second BigModel timeout occurred on `T1:v3-development-tsla-03` at 2026-11-29 11:27:32 CST. The runner persisted the terminal failure and stopped. The case was the first HTTP attempt of that instance. No request followed it.

## Checkpoint status

- T0: 80 successful of 80 planned, including 20 reused Pilot predictions.
- T1: 58 successful, 2 failed by timeout and 20 unstarted of 80 planned. R1 added 15 successes and one timeout.
- T2: 20 reused Pilot predictions, with 60 unstarted.
- Total: 158 successful, 2 failed and 80 unstarted. Original terminal rows and request receipts passed fingerprint and receipt reconciliation.

The original timeout remains a failed terminal record under the R1 authorization. The second timeout has its own unresolved run stop. Both provider usage amounts are unknown. Neither failed prediction contributes an action, a successful paired observation or settled Alpha.

## Ledger

- R1 made 46 HTTP attempts, including 45 successes and one timeout. BigModel confirmed 86,751 Tokens. The timeout reservation added 5,067 Tokens for a total ledger charge of 91,818.
- Across both Development segments the ledger records 117 attempts, 214,450 confirmed Tokens and 14,502 Tokens conservatively charged across the two unknown-usage calls. The total ledger charge is 228,952 Tokens. The checkpoint and ledger receipts match and no pending reservation remains.
- Development child cap is 1,800,000 Tokens. At the stop, the child balance was 1,571,048 Tokens, 1,302 below the unchanged 1,572,350-Token pressure requirement. B2 remaining was 1,655,039.

## Results and artifacts

Pilot 20 remains the only settled comparison. It is available in [the previous report](phase-3.2-stop/REPORT.md). The R1 run has no valid additional 60-task or combined 80-task results. The incomplete prediction set was kept unsealed. There is no Development settlement, paired Alpha, action-transition analysis or comparison chart. Holdout was not accessed.

The original stop archive, freeze and manifest are preserved. The [R1 freeze](resume-freeze.json), [budget event](budget-reallocation.json), [first timeout resolution](timeout-resolution.json) and [second timeout audit](r1-stop-audit.json) document the two run segments. See [execution audit](execution-audit.json), [budget summary](budget-summary.json) and [regression results](TESTS.md) for details.

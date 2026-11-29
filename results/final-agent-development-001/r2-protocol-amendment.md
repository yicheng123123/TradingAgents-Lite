# Phase 3.2-R2 continuation amendment

The plan still contains 240 instances from the original Development manifest. The 160 terminal instances are frozen, including both earlier failures. The authorization binds the prior stop events and their exact SQLite receipts. The conservative charges of 9,435 and 5,067 Tokens remain in the ledger.

R2 may execute only the original ordered suffix of 20 T1 and 60 T2 tasks. It uses the original provider, 25-second timeout, zero SDK and backend retries, model, prompts, data, retrieval, Agent recovery and scoring rules. The dispatch guard prevents any further model calls for a task after a provider timeout.

A verified provider timeout becomes a task failure after the runtime confirms a matching request, an intact checkpoint and a settled reservation. R2 stops on three consecutive or five cumulative new timeouts. The two historical failures count toward overall reliability. They precede the R2 threshold counters. Any other serious fault, budget failure or ledger mismatch stops execution. A run-level stop prevents sealing and settlement.

At each instance boundary, the expected remaining Tokens use fixed Pilot means of 5,793.30 for T1 and 7,195.75 for T2. The admission requirement is twice this expectation plus 13,664 Tokens. Initially it is 1,108,886 Tokens. The shared atomic per-request budget and all existing caps are unchanged.

Sealing requires all 240 terminal rows and a resolved audit. Settlement reads outcomes only after the seal and scores only successful decisions. Holdout requires separate authorization.

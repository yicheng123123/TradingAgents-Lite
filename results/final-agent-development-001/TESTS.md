# Phase 3.2-R2 offline regression

- Full worktree suite: **274 passed, 3 skipped**, including 12 new R2 tests.
- Streamlit environment: **10 passed, 2 skipped** across the two UI modules.
- Real GLM requests from these tests: **0**.

The mock tests exercise single-timeout continuation, no post-timeout model call, conservative SQLite settlement, terminal checkpoint reuse, both timeout thresholds, authentication and reconciliation failures, remaining-work budget boundaries, and sealing and settlement eligibility. The original runner and R1 adapter are retained as frozen artifacts.

The original [Phase 3.2](phase-3.2-stop/TESTS.md) and [R1](phase-3.2-r1-stop/TESTS.md) counts are preserved.

## Post-seal verification

The independent export reproduced the archived Pilot arm means and charged Tokens. All eight SVG files parsed successfully. The sealed export contains 240 unique arm/task rows, two failed rows with null action and Alpha, and 81 passing budget boundaries. The original freezes, model code, R1 adapter and stop archives match their recorded digests.

The compatibility entry point was exercised on the actual sealed Development checkpoint. It supplies the report renderer with a Token field alias, the persisted seal metadata and the JSON reader. Its audit confirms that the prediction seal and scoring formulas are unchanged.

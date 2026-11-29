# Phase 3.2-R1 offline regression

- CUDA-compatible worktree environment: **262 passed, 3 skipped**. This includes ten new recovery tests and all 252 passing tests from Phase 3.2.
- Separate Streamlit environment: **10 passed, 2 skipped** across `test_streamlit_ui.py` and `test_terminal_v2.py`.
- Taken together: **272 passed, 3 skipped**. The two module skips in the CUDA environment are replaced by the Streamlit run. The remaining skips require frozen local snapshots or the optional A3 model/index.
- Real GLM requests during tests: **0**.

Recovery tests use a temporary or in-memory SQLite ledger and simulated predictions. They check the full charge for unknown usage, immutable terminal checkpoints, the next unstarted instance, append-only migration and idempotency, the mandatory recovery authorization, frozen runner fingerprints, mismatched receipts, a second timeout, failure denominators, and rejection of incomplete sealing or settlement.

The original 251-versus-241 regression count is explained by the Streamlit environment in the [Phase 3.2 test archive](phase-3.2-stop/TESTS.md).

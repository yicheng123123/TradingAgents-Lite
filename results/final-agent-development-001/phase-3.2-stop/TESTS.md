# Test and protocol audit

## Phase 3.2 offline tests

- Full CUDA-compatible environment: **252 passed, 3 skipped** (including the 11 new Phase 3.2 offline tests).
- Original baseline regression selection (excluding `tests/test_final_development.py`): **241 passed, 3 skipped**.
- Streamlit UI test modules in the main project environment: **10 passed, 2 skipped** because frozen local RAG/UI snapshots are unavailable there.
- Combined coverage across the two environments: **262 passed, 3 skipped**.

## Historical 251 vs 241 report count

The two Streamlit test modules account for the 10-pass difference. In the CUDA-compatible worktree environment Streamlit is absent, so `pytest.importorskip` skips both modules. In the main project environment Streamlit 1.67.0 is installed: those modules contribute 10 passes and 2 data-dependent skips. The A3 local model/index test is the third skip in the aggregate. Between Pilot source commit `5a7f34950fdc16d5a59fd1660ccad194f6d30505` and baseline `0f618961c20a4e6bcff2975b846b117c3830e7a9`, test directories, test configuration and fixtures had no diff. No tests were deleted or weakened.

## Stop-time integrity

The 60 Pilot rows passed reuse verification. All 71 new HTTP attempt receipts matched checkpoint request hashes and charges in the shared SQLite ledger. The timed-out request's usage is unknown and charged at its frozen reservation. Because the run contains a system fault and lacks the original restart stress headroom, prediction sealing and settlement were correctly withheld.

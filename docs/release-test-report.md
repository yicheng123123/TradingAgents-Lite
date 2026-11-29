# v1.0 validation

The portable Quick Start uses synthetic, self-contained tests for the market workflow, the named profile request contract and TokenBudget. Run the historical full suite with the original local fixtures listed below. A clean clone does not include licensed inputs or model blobs. No test assertion, freeze or selection criterion was weakened.

| Local fixture path | Purpose |
|---|---|
| `data/yahoo-2024-v1/` | Frozen legacy market snapshot for real-tool and Streamlit offline tests |
| `data/financial-evidence-dev-003/` | Historical eligible evidence, read by the output and tool fixtures |
| `data/counterfactual-development-v1-001/` | Synthetic Development source referenced by configuration-fingerprint tests |
| `data/local-models/models/` | Local pinned encoder assets for offline Counterfactual integration tests |

The legacy inputs were linked in the validation checkout. The original deterministic Counterfactual Development fixture was regenerated locally and its manifest compared byte for byte. The directories remain ignored. No private Gold directory, Holdout index, paid ledger, environment secrets, or raw provider traces are required for this regression.

## Results

| Validation path | Before | Candidate |
|---|---:|---:|
| Core full suite, original fixture environment | 280 passed, 3 skipped | 284 passed, 3 skipped |
| Exact collected core test IDs | 281 | 285 |
| Streamlit-specific regression | 10 passed, 2 skipped | 10 passed, 2 skipped |
| Locked suite with UI group | — | 294 passed, 3 skipped |
| Fresh tracked-only export, portable tests | — | 22 passed |

No baseline test IDs were lost. Four added cases check H1/H2 request parity, optional Memory and D2 controls, and missing or sealed input rejection. The unchanged skips require optional local index or snapshot assets. The clean export verified locked offline installation, the Mock CLI, and a local Streamlit HTTP health response. Historical FinanceBench and Holdout CLI help worked without executing their runners.

Model use for this organization task was **0 real GLM requests and 0 Tokens**. The shared official ledger remained at 3,441,492 cumulative charged Tokens, including 600 pre-existing B3 receipts totaling 1,415,653 Tokens. No pending reservation was found.

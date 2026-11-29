# Phase 3.3 reproduction

Use the worktree `/home/gaoyi/projects/tradingagents-final-pilot` and `experiment/final-agent-pilot`. The official configuration is supplied to the process environment without printing it. These are sequential stages. Completed stages and sealed predictions must not be overwritten.

```bash
.venv/bin/python -m pytest -q
/home/gaoyi/projects/tradingagents-lite/.venv/bin/python -m pytest -q tests/test_streamlit_ui.py tests/test_terminal_v2.py
.venv/bin/python -m scripts.final_agent_holdout offline
.venv/bin/python -m scripts.final_agent_holdout preregister
.venv/bin/python -m scripts.final_agent_holdout prepare
.venv/bin/python -m scripts.final_agent_holdout freeze
.venv/bin/python -m scripts.final_agent_holdout execute
.venv/bin/python -m scripts.final_agent_holdout seal
.venv/bin/python -m scripts.final_agent_holdout_report
```

Landlock ABI 3 or newer, the pinned Development local weights, the frozen V3 snapshot, and the actual shared ledger are required. The parent supervises the frozen order and handles atomic SQLite reservations. It passes a task-local packet and an IPC meter to the isolated child. The scoring command opens the market outcome snapshot after checking all 300 terminal rows against the seal and budget ledger.

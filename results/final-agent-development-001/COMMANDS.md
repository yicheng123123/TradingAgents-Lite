# Reproduction and current run state

Worktree: `/home/gaoyi/projects/tradingagents-final-pilot`
Branch: `experiment/final-agent-pilot`

The preflight that was used (already completed):

```bash
.venv/bin/python scripts/final_agent_development.py prepare --device cuda
.venv/bin/python scripts/final_agent_development.py freeze
```

The frozen execution command was `.venv/bin/python scripts/final_agent_development.py execute --device cuda`. It was interrupted by the runner itself after checkpointing the T1 timeout at `2026-11-28T20:05:54.839889+00:00`. Do **not** rerun `execute`, `seal`, or `settle` under this freeze: the stop-time system fault remains in the checkpoint, and the unchanged stress gate is short by 59,484 Tokens. A continuation requires a separately authorized resolution and a new reviewed freeze; this document does not authorize a retry or budget change.

Regression command:

```bash
.venv/bin/python -m pytest -q
```

# Phase 3.2-R2 run commands

Use the experiment worktree at `/home/gaoyi/projects/tradingagents-final-pilot` and the existing `experiment/final-agent-pilot` branch. Audit and authorization are one-time steps on the original R2 baseline before any R2 task runs.

```bash
.venv/bin/python -m scripts.final_agent_development_r2 audit
.venv/bin/python -m scripts.final_agent_development_r2 authorize
```

With the official BigModel configuration available to the process, the frozen execution entry point loads the checkpoint and calculates remaining budget before dispatching a request.

```bash
.venv/bin/python -m scripts.final_agent_development_r2 execute
```

After successful execution, seal and settle in separate invocations.

```bash
.venv/bin/python -m scripts.final_agent_development_r2 seal
.venv/bin/python -m scripts.final_agent_development_r2_export
```

The post-seal export entry point supplies a legacy Token field alias and the persisted seal metadata required by the frozen report renderer. It verifies the prediction seal through the R2 settlement entry point before reading outcomes. See [the export audit](post-seal-export-audit.json).

Offline regression and Streamlit checks ran before the official provider requests.

```bash
.venv/bin/python -m pytest -q
/home/gaoyi/projects/tradingagents-lite/.venv/bin/python -m pytest -q tests/test_streamlit_ui.py tests/test_terminal_v2.py
```

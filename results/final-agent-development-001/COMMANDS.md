# Phase 3.2-R1 commands

Run from `/home/gaoyi/projects/tradingagents-final-pilot` on `experiment/final-agent-pilot`. These commands document the run. The frozen authorization and existing checkpoint govern which commands can run again.

Validate the original checkpoint, ledger, corpus and immutable configuration, then record the child-cap migration and freeze.

```bash
.venv/bin/python -m scripts.final_agent_development_resume audit
.venv/bin/python -m scripts.final_agent_development_resume authorize
```

With the official BigModel configuration available in the process environment, execute the frozen continuation.

```bash
.venv/bin/python -m scripts.final_agent_development_resume execute
```

After all 240 instances reach verified terminal status, seal predictions in one process and run settlement in a separate process.

```bash
.venv/bin/python -m scripts.final_agent_development_resume seal
.venv/bin/python -m scripts.final_agent_development_resume settle
```

Run the offline regression suite and the Streamlit modules in their respective environments.

```bash
.venv/bin/python -m pytest -q
/home/gaoyi/projects/tradingagents-lite/.venv/bin/python -m pytest -q tests/test_streamlit_ui.py tests/test_terminal_v2.py
```

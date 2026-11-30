# Financial decision experiments

Source-compatible historical code is grouped here. Use the [experiment index](../../docs/experiment-index.md) to choose the original commit for a real reproduction.

- [Pilot](../final_pilot) retains the original configuration selection, projection, runner, metrics and reports.
- [Development runner](../final_agent_development.py) and [reporter](../final_agent_development_report.py) remain one directory below the root to preserve their exact original bytes and root lookup. [R1](final_agent_development_resume.py) and [R2](final_agent_development_r2.py) handle checkpoints, audited timeouts and a remaining-work budget. This policy belongs to batch evaluation.
- Holdout separates [control](final_agent_holdout.py), [data projection](final_agent_holdout_data.py), [cache warming](final_agent_holdout_cache.py), [prediction worker](final_agent_holdout_worker.py), [OS isolation](final_agent_holdout_isolation.py) and [scoring/reporting](final_agent_holdout_report.py).

`scripts.final_agent_*` and `tradingagents_lite.final_pilot.*` still resolve in a source checkout. Old SHA checks still refer to the original baselines, so use the pinned source for CLI reproduction. The release profile API is independent of these benchmark modules.

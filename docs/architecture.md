# Runtime architecture

## Application path

The shipped financial-decision application currently runs as a local Streamlit research interface or through the `talite a3` CLI. Both call `research_ui` / `execute_experiment`, bind a frozen task packet, and invoke the LangGraph A3 workflow. This release does not add a FastAPI service, Redis queue, remote worker, SSE endpoint or live backend to GitHub Pages.

```text
Streamlit Research UI / talite a3
  → frozen Task + market/evidence packet
  → execute_experiment / A3Runtime
  → LangGraph Analyst
  → tools + default Quality V8 retrieval
  → Trader Proposal
  → optional Memory / conditional Debate
  → Verifier + deterministic Risk Manager
  → Decision archive and trace
  → independent historical settlement
  → Reflection, when mature, may update Memory
```

Memory and Debate are opt-in. They do not have to run for Analyst output to reach Trader. Historical settlement is separate from prediction. Reflection is generated only when a result becomes available.

## Default retrieval: Quality V8

`quality_v8` is the local application default; `predict_profile("rag", ...)` is retained as an alias. `fast_s3` is the optional lighter retrieval path. Missing V8 assets, unsupported tickers or an ineligible evidence cutoff produce an explicit configuration error; the runtime does not silently fall back.

```text
Query
  → P1 Chunk + P2 Page + P3 Table views
  → BM25 + dense retrieval and P4 hybrid page fusion
  → top 100 candidate pages
  → Qwen3-Reranker-0.6B + frozen Pilot LoRA
  → page ranking and at most five source evidence rows
  → C1 citation checks and bounded excerpt selection
  → Analyst MarketReport
```

The frozen reranker uses FP16, the pinned base revision, the unmerged Pilot adapter, input length 2048 and batch size 1. The final selection references original chunks and retains source provenance. The FinanceBench retrieval score describes this ranking experiment, not the financial decision Agent's answer or trading accuracy.

The V8 corpus is a local `financebench_public` archive whose rows are historical proxies eligible from 2026-01-01. The current interactive Legacy and Development V2 task packs are earlier than this cutoff, and only manifest-pinned company aliases are supported. The Streamlit UI blocks incompatible tasks; the retrieval layer repeats the PIT check. No data is backdated to make V8 appear eligible. See [local asset setup and scope](quality-v8-runtime.md).

## Harness and adjacent modules

- `tradingagents_lite/quality_v8.py` connects the frozen page candidate pipeline, LoRA scorer and C1 evidence selection.
- `tradingagents_lite/retrieval_v7_index.py` and `retrieval_v6/` open frozen source indices read-only and propagate task cutoff/partition to candidate filters.
- `tradingagents_lite/quality_v8_assets.py` validates all local model, adapter and index fingerprints; the manifest itself remains local.
- `tradingagents_lite/decision_profiles.py` and `experiment.py` select Quality V8 or Fast S3.
- `tradingagents_lite/workflow.py` passes the fixed retrieval query to Analyst and records retrieval events.
- `TokenBudget` reserves and records provider calls; local reranker inference does not issue a GLM request.
- Runner checkpoints and task archives preserve the decision trace. Verifier checks schema, citation identity and timing; Risk Manager remains deterministic.
- `tradingagents_lite/memory.py` provides optional SQLite + Qdrant episodic recall. `agents.py` contains optional conditional Debate and bounded recovery.

The GitHub Pages site is Replay Mode: it displays archived runs and sourced experiment aggregates. It does not call the local GPU, the Agent LLM, or a Live Mode backend.

[Source guide](source-code-guide.md) · [Evaluation methodology](evaluation-methodology.md) · [Architecture diagram](figures/system-architecture.svg)
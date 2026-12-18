# Source code guide

| Responsibility | Source |
|---|---|
| Workflow, Analyst / Trader, risk policy | [workflow.py](../tradingagents_lite/workflow.py), [prompts.py](../tradingagents_lite/prompts.py), [schema.py](../tradingagents_lite/schema.py) |
| Named H1/H2 profiles | [decision_profiles.py](../tradingagents_lite/decision_profiles.py), [decision_retrieval.py](../tradingagents_lite/decision_retrieval.py) |
| Provider, tool registry, Pydantic output | [provider.py](../tradingagents_lite/provider.py), [tool_registry.py](../tradingagents_lite/tool_registry.py), [structured_output.py](../tradingagents_lite/structured_output.py) |
| Quality V8 runtime: P4 multi-granularity retrieval, page fusion, Qwen3 + Pilot LoRA, Top-5 and C1 | [quality_v8.py](../tradingagents_lite/quality_v8.py), [quality_v8_assets.py](../tradingagents_lite/quality_v8_assets.py), [retrieval_v7_index.py](../tradingagents_lite/retrieval_v7_index.py), [retrieval_v7_rank.py](../tradingagents_lite/retrieval_v7_rank.py), [local asset guide](quality-v8-runtime.md) |
| Fast S3 optional mode: BM25 / Dense / RRF, Qdrant, MiniLM reranking and C1 | [rag.py](../tradingagents_lite/rag.py), [vectors.py](../tradingagents_lite/vectors.py), [local_reranker.py](../tradingagents_lite/local_reranker.py), [context_selection.py](../tradingagents_lite/context_selection.py) |
| V7 and V8 research evidence | [V7 report](../benchmarks/retrieval/REPORT.md) · [V8 frozen report](https://github.com/yicheng123123/TradingAgents-Lite/blob/4b0fd6d86ccda02f2281b38483646764c030ba36/results/a1-v8-lora-reranker/REPORT.md) |
| Memory, Debate, Recovery, MCP | [memory.py](../tradingagents_lite/memory.py), [agents.py](../tradingagents_lite/agents.py), [mcp_finance.py](../tradingagents_lite/mcp_finance.py) |
| Verifier, TokenBudget and persistence | [verifier.py](../tradingagents_lite/verifier.py), [token_budget.py](../tradingagents_lite/token_budget.py), [runner.py](../tradingagents_lite/runner.py) |
| CLI and terminal | [cli.py](../tradingagents_lite/cli.py), [demo.py](../tradingagents_lite/demo.py), [streamlit_app.py](../streamlit_app.py), [terminal pages](../tradingagents_lite/terminal) |
| Historical runners and frozen tests | [experiments](../experiments/README.md), [tests](../tests) |

## Profile API

`predict_profile(name, packet, client=..., ledger=...)` is prediction-only. A packet contains a Task, cutoff-safe bars, eligible evidence, and scoped XBRL filings and facts. The default CLI demonstration constructs this shape offline. The API refuses the sealed V2/V3 benchmark IDs. Use the original pinned runner for frozen evaluation.

`basic` uses the frozen Flash request shape, 768 output Tokens, 12,000 request bytes, one tool round with at most four calls, local transport, and bounded recovery. `quality_v8` is the local app default; `rag` is its compatibility alias. It verifies a machine-local manifest, then uses the frozen P4-hybrid/100 Chunk/Page/Table retrieval, Qwen3-Reranker-0.6B with the Pilot LoRA adapter, Top-5 original evidence and C1 selection. The optional `fast_s3` profile keeps the lighter `ProductionS3` path. No implicit download or fallback occurs. V8's available corpus and cutoff limitations are documented in [Quality V8 local runtime](quality-v8-runtime.md). Historical H1/H2 tests remain separate and use Mock request payloads.

`full-demo` can take a task-bound Memory adapter exposing `before(task, query)` and/or `debate=True`. These options have their own offline tests. `talite a3` and the Streamlit research interface keep their generic A3 routes and transport options. Their settings do not imply exact H1/H2 request parity.

FinanceBench uses its distinct QA runner, tool schema and scoring entry. It needs its licensed public questions and PDFs, a local index and the opinionated original freeze. [FinanceBench reproduction](../experiments/financebench/README.md)

### Local Fast S3 wiring

Use the encoder cache and Qdrant collection that match your packet partition. Reranker inference needs local PyTorch, Transformers and the pinned model files. These optional resources are separate from the locked Mock/Streamlit installation. The example still uses the Mock provider.

```python
from pathlib import Path
from tempfile import TemporaryDirectory

from tradingagents_lite.decision_profiles import predict_profile
from tradingagents_lite.decision_retrieval import ProductionS3
from tradingagents_lite.demo import MockEndpoint
from tradingagents_lite.local_reranker import BGEReranker
from tradingagents_lite.token_budget import TokenBudget
from tradingagents_lite.vectors import LocalEmbedding, VectorStore

# Supply a local cutoff-safe packet and paths from your own prepared collection.
encoder = LocalEmbedding(Path("data/local-models"), allow_download=False)
with TemporaryDirectory() as scratch, VectorStore(
    Path("data/my-scoped-index"), encoder, "development_v3_chunks"
) as index:
    search = ProductionS3(index, BGEReranker(Path("data/bge-reranker-v2-m3"), "cpu"))
    result = predict_profile(
        "rag", packet, client=MockEndpoint(),
        ledger=TokenBudget(Path(scratch) / "mock.sqlite"), search=search,
    )
```

### Quality V8 runtime

`predict_profile("quality_v8", packet, ...)` loads the verified searcher from `TALITE_V8_ASSET_MANIFEST`; `predict_profile("rag", ...)` is an alias. For custom composition, pass a `QualityV8Search` instance. See [asset manifest generation and runtime validation](quality-v8-runtime.md).

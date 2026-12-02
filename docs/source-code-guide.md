# Source code guide

| Responsibility | Source |
|---|---|
| Workflow, Analyst / Trader, risk policy | [workflow.py](../tradingagents_lite/workflow.py), [prompts.py](../tradingagents_lite/prompts.py), [schema.py](../tradingagents_lite/schema.py) |
| Named H1/H2 profiles | [decision_profiles.py](../tradingagents_lite/decision_profiles.py), [decision_retrieval.py](../tradingagents_lite/decision_retrieval.py) |
| Provider, tool registry, Pydantic output | [provider.py](../tradingagents_lite/provider.py), [tool_registry.py](../tradingagents_lite/tool_registry.py), [structured_output.py](../tradingagents_lite/structured_output.py) |
| BM25 / Dense / RRF, Qdrant, reranking, C1 | [rag.py](../tradingagents_lite/rag.py), [vectors.py](../tradingagents_lite/vectors.py), [local_reranker.py](../tradingagents_lite/local_reranker.py), [context_selection.py](../tradingagents_lite/context_selection.py) |
| A1 V7 multi-granularity page ranking (research archive; not runtime default) | [retrieval_v7.py](https://github.com/yicheng123123/TradingAgents-Lite/blob/3c9b9f26db28a92e35a6e2ac7bcaf92e99caf64c/tradingagents_lite/retrieval_v7.py), [index builder](https://github.com/yicheng123123/TradingAgents-Lite/blob/3c9b9f26db28a92e35a6e2ac7bcaf92e99caf64c/tradingagents_lite/retrieval_v7_index.py), [reranker](https://github.com/yicheng123123/TradingAgents-Lite/blob/3c9b9f26db28a92e35a6e2ac7bcaf92e99caf64c/tradingagents_lite/retrieval_v7_rank.py) · [V7 report](../benchmarks/retrieval/REPORT.md) |
| Memory, Debate, Recovery, MCP | [memory.py](../tradingagents_lite/memory.py), [agents.py](../tradingagents_lite/agents.py), [mcp_finance.py](../tradingagents_lite/mcp_finance.py) |
| Verifier, TokenBudget and persistence | [verifier.py](../tradingagents_lite/verifier.py), [token_budget.py](../tradingagents_lite/token_budget.py), [runner.py](../tradingagents_lite/runner.py) |
| CLI and terminal | [cli.py](../tradingagents_lite/cli.py), [demo.py](../tradingagents_lite/demo.py), [streamlit_app.py](../streamlit_app.py), [terminal pages](../tradingagents_lite/terminal) |
| Historical runners and frozen tests | [experiments](../experiments/README.md), [tests](../tests) |

## Profile API

`predict_profile(name, packet, client=..., ledger=...)` is prediction-only. A packet contains a Task, cutoff-safe bars, eligible evidence, and scoped XBRL filings and facts. The default CLI demonstration constructs this shape offline. The API refuses the sealed V2/V3 benchmark IDs. Use the original pinned runner for frozen evaluation.

`basic` uses the frozen Flash request shape, 768 output Tokens, 12,000 request bytes, one tool round with at most four calls, local transport, and bounded recovery. `rag` adds a `ProductionS3` instance over a prepared [VectorStore](../tradingagents_lite/vectors.py) and the pinned [BGE model](../tradingagents_lite/local_reranker.py). Pass the same partition to the index, retriever and profile. No implicit model download or index setup occurs. See [retrieval archive](../benchmarks/retrieval/REPORT.md) and the original [Development commands](https://github.com/yicheng123123/TradingAgents-Lite/blob/b13fd5e24599a4df941d858031cf5b04568e8edf/results/final-agent-development-001/COMMANDS.md) for assets and provenance. The direct comparison tests send the same Mock request payloads through H1/H2 and the archived Pilot adapters.

`full-demo` can take a task-bound Memory adapter exposing `before(task, query)` and/or `debate=True`. These options have their own offline tests. `talite a3` and the Streamlit research interface keep their generic A3 routes and transport options. Their settings do not imply exact H1/H2 request parity.

FinanceBench uses its distinct QA runner, tool schema and scoring entry. It needs its licensed public questions and PDFs, a local index and the opinionated original freeze. [FinanceBench reproduction](../experiments/financebench/README.md)

### Local S3 wiring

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

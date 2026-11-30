# TradingAgents-Lite v1.0.0

A reproducible financial research agent with point-in-time inputs, a documented decision pipeline and a credential-free Mock Quick Start.

## Capabilities

- Hybrid S3 RAG combines BM25, BGE-small dense retrieval, cross-encoder reranking and C1 context selection. The H2 decision configuration uses a fixed retrieval query.
- The separate FinanceBench Agentic RAG evaluation used 99 public questions per arm. Accuracy was 46.5% for fixed RAG and 68.7% for Agentic RAG.
- Episodic Memory and Conditional Debate are optional research modules. Offline replay measured 37.4% fewer memory-context bytes and 55% fewer debate role calls.
- MCP tooling and the Agent Harness support scoped tools, trace, verification, atomic TokenBudget metering and bounded recovery.

## Financial-decision results

- Development used 80 tasks. Across 240 instances, 238 succeeded. The two reconciled timeouts remained failures. H2−H1 Alpha was +4.1 basis points with an interval spanning zero.
- Final Holdout used 100 tasks and 300/300 successful instances. The audit recorded zero PIT violations. H2−H1 was +7.4 basis points, 95% CI [−20.3, +32.0], with 33.4% more charged Tokens.
- H1 (`basic`) remains the cost-first default. H2 (`rag`) is available as a research profile. Holdout did not establish a reliable incremental Alpha gain.

These are historical research measurements. Citation legality is distinct from factual correctness. Vendor revisions and model knowledge exposure remain possible, and the study did not measure actual portfolio execution or live trading profitability.

[Quick Start](README.md) · [Benchmark navigator](benchmarks/README.md) · [Historical experiment index](docs/experiment-index.md) · [Annotated archive tags](docs/archive/experiment-branches.md) · [Limitations](docs/limitations.md)

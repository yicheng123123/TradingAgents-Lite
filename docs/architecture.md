# Architecture

The default financial-decision path binds a task to observable market and evidence inputs. Analyst calls registered financial tools, then produces a validated MarketReport. Trader produces a Proposal. Verifier checks source identity, availability and visibility, and the deterministic risk gate produces Buy, Sell or Hold. The LangGraph Harness records structured events and permits bounded recovery.

`rag` adds the fixed-query S3 path to the Analyst. S3 merges BM25 Top-50 and BGE-small Dense Top-50, deduplicates candidates, scores with BGE-reranker-v2-m3, and sends at most five C1-segment excerpts with a 3,200-byte budget. The separate FinanceBench workflow supports model-selected retrieval queries.

`full-demo` can include settled Episodic Memory or D2 Debate. Memory reads only mature, scope-valid episodes. Debate uses the existing trigger policy and is opt-in. The default and research financial-decision profiles run with both disabled.

Provider HTTP requests use atomic TokenBudget reservations and track confirmed or conservatively charged usage. Frozen batch recovery, checkpoint verification and separation of scoring permissions live with the experiment runners. Phase 3.3 used task-scoped Qdrant shards and an OS filesystem allowlist. The final scoring process validated all prediction and receipt fingerprints before opening later return windows.

[Source guide](source-code-guide.md) · [Evaluation methodology](evaluation-methodology.md) · [Light diagram](figures/system-architecture.svg) · [Dark diagram](figures/system-architecture-dark.svg)

# TradingAgents-Lite

## Backend Engineering · BE1–BE6

The self-hosted Live workspace runs **Quality Mode** by default when ready. It builds fresh V7 chunk/page/table candidates from a dedicated Live corpus, reranks them with the frozen Qwen3 Pilot LoRA adapter and delivers C1-compressed evidence. **Fast Mode** uses S3 + C1 as a CPU comparison. The public Pages demo remains Replay, with historical traces and evaluation results.

Historical FinanceBench **Page Recall@5 rose from 39.90% to 75.93%** across the frozen V1-to-V8 protocols. The V8 replay reranked stored V7 candidates; this is an archive result. The Live demonstration runs actual retrieval and GPU inference with a local Mock decision provider.

```mermaid
flowchart LR
    UI["React · Replay / Live"] --> API["FastAPI · Auth / SSE"]
    API --> SQL[("SQLite · Tasks / Events / Budget")]
    SQL --> Outbox["Outbox"]
    Outbox --> R[("Redis Streams")]
    R --> A["Agent Worker · LangGraph"]
    A --> Q[("Qdrant / Live corpus")]
    A --> G["GPU Worker · V8 LoRA"]
    A --> SQL
    SQL --> API
```

[WSL2 deployment and demo](docs/backend-wsl2.md) · [Architecture](docs/backend-architecture.md) · [API](docs/backend-api.md) · [Acceptance results](docs/backend-acceptance.md)

面向可复核金融研究的轻量 Agent 系统。LangGraph 串联 Analyst、Trader、Verifier 与风险门。每个任务绑定决策时点，工具、证据和 Token 预留均可审计；历史结算在预测封存后单独执行。

**v1.0 默认候选为 `basic`（H1）**。固定查询的 `rag`（H2）保留为研究配置。完整 Holdout 中 H2−H1 的配对 Alpha 为 **+7.4 bp**，95% CI **[−20.3, +32.0] bp**，额外记账 **33.4%**，增量收益尚未确立。[Holdout 报告](benchmarks/financial_decision/holdout/REPORT.md)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/system-architecture-dark.svg">
  <img src="docs/figures/system-architecture.svg" alt="默认 Analyst 到 Trader、Verifier 与风险门；RAG、Memory 和 Debate 均可选，结算独立运行" width="780">
</picture>

## 结果速览

- **FinanceBench 真实问答**：99 道公开题上，固定检索 **46.5%**，Agentic RAG **68.7%**；四组共 396 个计划实例。[准确率](docs/figures/financebench-accuracy.svg)
- **金融证据检索**：先融合 Chunk、Page、Table 多粒度候选，再用金融困难负样本微调 Qwen3-Reranker。在 FinanceBench 99 道公开题复评上，Page Recall@5 从 **39.90% 提升至 75.93%**（+36.03 个百分点），Candidate Oracle@5 为 **93.43%**。[历史曲线](docs/figures/retrieval-recall.svg) · [检索报告](benchmarks/retrieval/REPORT.md) · [V8 归档](https://github.com/yicheng123123/TradingAgents-Lite/blob/4b0fd6d86ccda02f2281b38483646764c030ba36/results/a1-v8-lora-reranker/REPORT.md)
- LoRA 与通用 Base 共用冻结候选池，Page Recall@5 为 68.01% → 75.93%。Pilot 开发集的 49.00% → 79.91% 单独统计。公开题已用于历史复评，独立泛化尚待验证。检索研究至此归档；此前的 FinanceBench 问答准确率 46.5% → 68.7% 来自另一项实验。
- **离线可选模块**：Memory 上下文 **29,620 → 18,534 字节（−37.4%）**；条件 Debate 角色调用 **40 → 18（−55%）**；有界恢复完成率 **5/60 → 45/60（8.3% → 75.0%）**。[故障注入](docs/figures/harness-completion.svg)
- **金融决策正式评测**：Pilot 100 + Development 新增 180 + Holdout 300 = **580 个去重计划实例**，**576 成功、4 失败**。Holdout **300/300** 成功、记录到的 PIT 违规为 **0**。[质量与成本](docs/figures/holdout-quality-cost.svg)

## 配置及入口

| 配置 | 用途 | 路径 |
|---|---|---|
| `basic` | H1 成本优先，金融工具、Verifier、风险门和 Harness | `predict_profile("basic", ...)`；`talite-demo` 离线演示 |
| `rag` | H2 研究，BM25/Dense 各 Top-50、去重、BGE rerank、Top-5、C1 | `predict_profile("rag", ...)`；需本地索引与模型权重 |
| `full-demo` | 可选 Memory 与 D2 Debate 的系统展示 | `talite-demo --profile full-demo --debate`；Memory 通过 Python API 显式接入 |
| `financebench` | 独立问答评测，可用动态 Agentic RAG | 原 FinanceBench 入口和固定版本见[复现指南](experiments/financebench/README.md) |

## 面试演示网站

[Live Demo](https://yicheng123123.github.io/TradingAgents-Lite/) · [使用与复现](demo-web/README.md)

在浏览器运行离线 Agent 回放、检查执行轨迹、调整检索和记忆参数，并查看公开 Benchmark。面试模式提供五分钟讲解路径。

## Streamlit

本地研究终端展示任务、轨迹、证据、Memory、预算和已归档 Benchmark。启动与浏览不需要 API Key。本地行情或向量资产缺失时，真实任务显示不可用。

[Research 界面](docs/screenshots/v2/research.png) · [Agent Trace 界面](docs/screenshots/v2/agent-trace.png)

## Quick Start

需要 Python 3.12 和 uv。完整回归中的 Holdout 隔离测试需要 Linux 或 WSL2。从仓库根目录执行：

```bash
git clone https://github.com/yicheng123123/TradingAgents-Lite.git
cd TradingAgents-Lite
uv sync --locked --group ui
uv run --locked pytest -q tests/test_stage1.py tests/test_decision_profiles.py tests/test_token_budget.py
uv run --locked talite-demo
uv run --locked --group ui streamlit run streamlit_app.py --server.address 127.0.0.1
```

上述测试适合干净克隆。完整历史回归的本地夹具见[测试报告](docs/release-test-report.md)。Mock 演示使用合成价格、内存中的供应商替身和临时 SQLite 账本，真实模型请求为零。[源码及 API](docs/source-code-guide.md)包含本地 S3 资产的接入方式。历史实验需要对应版本与授权数据，步骤见[实验索引](docs/experiment-index.md)。

## 阅读顺序

- [系统架构](docs/architecture.md)与[源码导航](docs/source-code-guide.md)
- [Benchmark 总览](benchmarks/README.md)、[主要结果](docs/benchmark-results.md)与[评测方法](docs/evaluation-methodology.md)
- [历史实验及复现](docs/experiment-index.md)、[归档标签](docs/archive/experiment-branches.md)与[目录迁移](docs/repository-migration.md)
- [局限性](docs/limitations.md)、[Apache-2.0](LICENSE) 与 [NOTICE](NOTICE)

引用合法性只验证来源与时点范围。五日历史 Alpha 衡量方向调节后的个股相对 SPY 价格收益，评测不包含实盘执行或投资组合收益。

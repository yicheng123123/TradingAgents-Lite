# TradingAgents-Lite

面向可复核金融研究的轻量 Agent 系统。LangGraph 串联 Analyst、Trader、Verifier 与风险门。每个任务绑定决策时点，工具、证据和 Token 预留均可审计；历史结算在预测封存后单独执行。

**本地研究应用默认检索配置为 `quality_v8`**，使用冻结的多粒度候选和 Qwen3 LoRA 页级重排；需要通过 SHA 校验的本地模型与索引清单。`fast_s3` 保留为轻量可选模式，资产缺失时不会静默回退。金融决策 Holdout 的默认策略候选仍是 `basic`（H1）：Quality V8 是证据检索配置，不会改写 H1/H2 的历史比较结论。完整 Holdout 中 H2−H1 的配对 Alpha 为 **+7.4 bp**，95% CI **[−20.3, +32.0] bp**，额外记账 **33.4%**，增量收益尚未确立。[Holdout 报告](benchmarks/financial_decision/holdout/REPORT.md)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/system-architecture-dark.svg">
  <img src="docs/figures/system-architecture.svg" alt="本地应用默认使用 Quality V8 多粒度检索和金融 LoRA 重排；Memory 与 Debate 可选，结算独立运行" width="780">
</picture>

## 结果速览

- **FinanceBench 真实问答**：99 道公开题上，固定检索 **46.5%**，Agentic RAG **68.7%**；四组共 396 个计划实例。[准确率](docs/figures/financebench-accuracy.svg)
- **金融证据检索**：先融合 Chunk、Page、Table 多粒度候选，再用金融困难负样本微调 Qwen3-Reranker。在 FinanceBench 99 道公开题复评上，Page Recall@5 从 **39.90% 提升至 75.93%**（+36.03 个百分点），Candidate Oracle@5 为 **93.43%**。[历史曲线](docs/figures/retrieval-recall.svg) · [检索报告](benchmarks/retrieval/REPORT.md) · [V8 归档](https://github.com/yicheng123123/TradingAgents-Lite/blob/4b0fd6d86ccda02f2281b38483646764c030ba36/results/a1-v8-lora-reranker/REPORT.md)
- LoRA 可训练 4.59M 参数（约占基座 0.764%），与通用 Base 共用冻结候选池，Page Recall@5 为 68.01% → 75.93%。Pilot 开发集的 49.00% → 79.91% 单独统计。公开题已用于历史复评，独立泛化尚待验证。检索研究至此归档；此前的 FinanceBench 问答准确率 46.5% → 68.7% 来自另一项实验。
- **离线可选模块**：Memory 上下文 **29,620 → 18,534 字节（−37.4%）**；条件 Debate 角色调用 **40 → 18（−55%）**；有界恢复完成率 **5/60 → 45/60（8.3% → 75.0%）**。[故障注入](docs/figures/harness-completion.svg)
- **金融决策正式评测**：Pilot 100 + Development 新增 180 + Holdout 300 = **580 个去重计划实例**，**576 成功、4 失败**。Holdout **300/300** 成功、记录到的 PIT 违规为 **0**。[质量与成本](docs/figures/holdout-quality-cost.svg)

## 配置及入口

| 配置 | 用途 | 路径 |
|---|---|---|
| `quality_v8` | 本地应用默认：Chunk/Page/Table 多粒度检索、P4-hybrid/100、Qwen3-Reranker-0.6B + 冻结 Pilot LoRA、Top-5、C1 | Streamlit Research preset、`talite a3` 默认；`predict_profile("quality_v8", ...)` |
| `fast_s3` | BM25 + BGE-small 的轻量 S3 检索，适用于现有较早任务快照 | Advanced Retrieval 或 `predict_profile("fast_s3", ...)` |
| `rag` | `quality_v8` 的兼容别名 | `predict_profile("rag", ...)`；需本地资产清单 |
| `basic` | H1 成本优先，金融工具、Verifier、风险门和 Harness | `predict_profile("basic", ...)`；`talite-demo` 仍为合成 Mock 演示 |
| `full-demo` | 可选 Memory 与 D2 Debate 的系统展示 | `talite-demo --profile full-demo --debate`；Memory 通过 Python API 显式接入 |
| `financebench` | 独立问答评测，可用动态 Agentic RAG | 原 FinanceBench 入口和固定版本见[复现指南](experiments/financebench/README.md) |

Quality V8 的模型和索引不随 Git 克隆发布。资产准备、Hash 校验和 PIT 数据适用范围见[Quality V8 本地运行指南](docs/quality-v8-runtime.md)。当前 Legacy 与 Development V2 任务早于 V8 证据语料的可用时间，界面会阻止用 V8 运行这些任务；选择 `fast_s3` 可继续使用匹配的旧快照。

## 面试演示网站

[GitHub Pages Replay](https://yicheng123123.github.io/TradingAgents-Lite/) · [使用与复现](demo-web/README.md)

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

上述测试适合干净克隆。完整历史回归的本地夹具见[测试报告](docs/release-test-report.md)。Mock 演示使用合成价格、内存中的供应商替身和临时 SQLite 账本，真实模型请求为零。[源码及 API](docs/source-code-guide.md)与[Quality V8 本地运行指南](docs/quality-v8-runtime.md)说明检索资产和来源校验。历史实验需要对应版本与授权数据，步骤见[实验索引](docs/experiment-index.md)。

## 阅读顺序

- [系统架构](docs/architecture.md)与[源码导航](docs/source-code-guide.md)
- [Benchmark 总览](benchmarks/README.md)、[主要结果](docs/benchmark-results.md)与[评测方法](docs/evaluation-methodology.md)
- [历史实验及复现](docs/experiment-index.md)、[归档标签](docs/archive/experiment-branches.md)与[目录迁移](docs/repository-migration.md)
- [局限性](docs/limitations.md)、[Apache-2.0](LICENSE) 与 [NOTICE](NOTICE)

引用合法性只验证来源与时点范围。五日历史 Alpha 衡量方向调节后的个股相对 SPY 价格收益，评测不包含实盘执行或投资组合收益。

# TradingAgents-Lite · 可审计金融研究演示

[当前公网版本](https://yicheng123123.github.io/TradingAgents-Lite/) · [V4 历史执行、复现和截图](WEB-V4.md) · [V3 归档](WEB-V3.md) · [V2 归档](WEB-V2.md) · [数据与口径](#数据与口径)

本站是浏览器内运行的研究终端。默认中文和深色主题。右上角可以切换语言与主题。V4.1 提供八阶段研究流程，保留 Agentic RAG、Memory 与 Debate 机制展示。系统以英伟达 2026-03-24 的真实金融决策运行和百事 FY2022 的实际多轮问答记录为入口。报告直接可读，支持切换历史配置、核对原财报、追踪检索送达和浏览 Python 故障记录。当前分支可以本地预览。

## 本地运行

需要 Node.js 24 或更新的受支持版本。从仓库根目录运行：

```bash
cd demo-web
npm ci
npm run dev -- --host 127.0.0.1
```

打开终端列出的 `http://127.0.0.1:5173/TradingAgents-Lite/`。路由使用 URL 哈希，可以直接分享，例如 `#/agent-playground/comparison` 查看历史配置对照，或 `#/agent-playground/developer-trace` 查看技术回放。发布目标是 GitHub Pages 的 `/TradingAgents-Lite/` 子路径。

```bash
npm run data:check
npm run typecheck
npm run lint
npm test
npm run build
npx playwright install --only-shell chromium
npm run test:e2e
DEMO_CAPTURE=1 npm run test:e2e -- --grep 'capture actual'
```

Linux 缺少 Chromium 系统库时，使用 `npx playwright install --with-deps --only-shell chromium`。用 `DEMO_BASE_URL=https://yicheng123123.github.io/TradingAgents-Lite/ npm run test:e2e` 可以对已经部署了相同版本的站点执行验收。

## 数据与口径

| 展示 | 数据类型与口径 |
|---|---|
| FinanceBench | v1.0.0 归档的真实运行与裁决汇总。四组各 99 题。页级证据召回是代理指标。 |
| Retrieval | 从初始 39.90% 到金融 LoRA 的 75.93%，展示全系公开页级复评、证据排序对照和困难负样本训练。V5 和 V5.1 是上下文送达实验。实验台中的候选文本及 BM25、Dense、交叉编码器分数仍为合成输入，浏览器实时计算 RRF。 |
| Context | 首先检查真实报表的必要字段，再按需打开合成字节预算实验。示例字节数使用 UTF-8。 |
| Agent 工作台 | 英伟达冻结任务的五组真实运行，按配置展示实际动作、工具、引用审查和记忆注入。财报趋势由人工复核。 |
| 历史检索对照 | 百事公开问题的真实轮次、排名与证据送达定位。模型答案正文、原始摘录和固定查询原文留在本地。 |
| Development 超时 | archived replay 仅展示两条经公开审计的失败终态及恢复授权摘要。实际供应商用量和逐节点耗时以未知或空值呈现。 |
| Memory、Debate 和 Harness | 参数交互在浏览器中模拟。公开归档用于离线消融结果、真实 Pilot 延迟限制、Development 与 Holdout 完成率。 |
| 金融决策 | Pilot、Development 和 Holdout 公开汇总。Development 80 包含 20 道 Pilot 任务，新增 60 单独查询。Alpha 来自历史结算，配对区间使用共同成功任务。 |

[数据来源清单](DATA-SOURCES.json) 展示源路径、固定提交 SHA、原始 Git blob 的 SHA-256、指标定义、数据分区和数据类型。V7 和 V8 指标由固定提交导出为聚合数据。LoRA 的公开复评、Pilot 开发集和训练资源各有独立来源。合成轨迹的生成来源及生成器哈希位于 [合成数据文件](src/data/mock.json)。浏览器只加载构建产物。

V8 公开复评（99 题）的 Base → LoRA 为 68.01% → 75.93%，候选 Oracle@5 为 93.43%。Pilot 开发集（50 题）的 49.00% → 79.91% 单列，并用于模型选择。公开 FinanceBench 已多次用于历史复评。金融问答准确率 46.5% → 68.7% 来自独立的问答对照实验。

在包含 v1.0.0 和历史归档的 Git checkout 重导出真实聚合和合成夹具。重新生成合成轨迹后，再生成带有新哈希的清单：

```bash
uv sync --locked
uv run --locked python -B demo-web/scripts/export-mock.py
(cd demo-web && npm run data)
```

V7 原始冻结实验可在 [固定提交 `3c9b9f26`](https://github.com/yicheng123123/TradingAgents-Lite/tree/3c9b9f26db28a92e35a6e2ac7bcaf92e99caf64c) 查看；本网站只导出脱敏聚合指标，不加载逐题轨迹、Gold 或模型权重。

真实聚合导出从 Git blob 白名单读取字段。合成夹具只用内置 MockEndpoint 和合成数据，并在临时目录创建独立测试账本。研究案例导出另附财报定位及逐题评分哈希。上述导出均无需 GLM。历史评测的完整复现入口见[实验索引](../docs/experiment-index.md)。

## GitHub Pages

仓库的 **Settings → Pages → Build and deployment → Source** 使用 **GitHub Actions**。工作流仅上传 `demo-web/dist`，由 `main` 自动发布。可在 **Actions → Interview demo Pages → Run workflow** 手动重新部署。现有 v1.0.0、实验归档、Python 核心和 Streamlit 的使用方式见[根目录 README](../README.md)。

[V8 冻结实验与复现材料](https://github.com/yicheng123123/TradingAgents-Lite/tree/archive/a1-v8-lora-reranker/results/a1-v8-lora-reranker)。

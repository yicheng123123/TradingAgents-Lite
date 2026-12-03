# TradingAgents-Lite · 可审计金融研究演示

[已发布演示](https://yicheng123123.github.io/TradingAgents-Lite/) · [V2 变更与本地截图](WEB-V2.md) · [数据与口径](#数据与口径)

本站是浏览器内运行的研究终端。默认中文和深色主题。右上角可以切换语言与主题。V2 在 Agent 工作台选择预设案例，回放后从报告进入证据、轨迹和用量。五步面试模式保留同一个案例和回放进度。当前分支的 V2 可通过下方命令本地预览。

## 本地运行

需要 Node.js 24 或更新的受支持版本。从仓库根目录运行：

```bash
cd demo-web
npm ci
npm run dev -- --host 127.0.0.1
```

打开终端列出的 `http://127.0.0.1:5173/TradingAgents-Lite/`。路由使用 URL 哈希，可以直接分享，例如 `#/agent-playground/trace`；旧的 `#/trace` 等链接会导向对应 V2 视图。发布目标是 GitHub Pages 的 `/TradingAgents-Lite/` 子路径。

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
| Retrieval | V1/V2/V3/V4/V6/V7 的真实公开页级复评。V7 使用多粒度索引和 Qwen3-Reranker，属于未微调研究配置；不替换 v1.0 H2。实验台中的候选文本及 BM25、Dense、交叉编码器分数仍为合成输入，浏览器实时计算 RRF。 |
| Context | 合成财务文本经现有 Python C1 选择器导出。页面以 UTF-8 计量摘录、Evidence ID 与分段索引的示例封装。 |
| Agent 工作台 | 默认案例来自现有 Python MockEndpoint、合成行情和临时账本。轨迹保留工具与 Agent 的审计顺序；本地耗时随导出机器变化。Memory/RAG 案例使用显式合成检索与历史经验夹具。 |
| Development 超时 | archived replay 仅展示两条经公开审计的失败终态及恢复授权摘要。实际供应商用量和逐节点耗时以未知或空值呈现。 |
| Memory、Debate 和 Harness | 参数交互在浏览器中模拟。公开归档用于离线消融结果、真实 Pilot 延迟限制、Development 与 Holdout 完成率。 |
| 金融决策 | Pilot、Development 和 Holdout 公开汇总。Development 80 包含 20 道 Pilot 任务，新增 60 单独查询。Alpha 来自历史结算，配对区间使用共同成功任务。 |

[数据来源清单](DATA-SOURCES.json) 展示源路径、固定提交 SHA、原始 Git blob 的 SHA-256、指标定义、数据分区和数据类型。V7 指标由固定 V7 提交导出，不读取逐题轨迹、Gold 或模型权重。合成轨迹的生成来源及生成器哈希位于 [合成数据文件](src/data/mock.json)。浏览器只加载构建产物。

V7 的公开复评（99 题）与 Calibration（49 题）在界面中分开展示。公开结果 68.01% 低于 80% 研究目标；公开 FinanceBench 已重复用于历史复评，独立泛化验证尚未完成。准确率 46.5%→68.7% 是独立问答实验，并非 V7 检索结果。

在包含 v1.0.0 和历史归档的 Git checkout 重导出真实聚合和合成夹具。重新生成合成轨迹后，再生成带有新哈希的清单：

```bash
uv sync --locked
uv run --locked python -B demo-web/scripts/export-mock.py
python3 demo-web/scripts/export-data.py
```

V7 原始冻结实验可在 [固定提交 `3c9b9f26`](https://github.com/yicheng123123/TradingAgents-Lite/tree/3c9b9f26db28a92e35a6e2ac7bcaf92e99caf64c) 查看；本网站只导出脱敏聚合指标，不加载逐题轨迹、Gold 或模型权重。

真实聚合导出从 Git blob 白名单读取字段。合成夹具只用内置 MockEndpoint 和合成数据，并在临时目录创建独立测试账本。两个脚本均以零 GLM 请求运行。历史评测的完整复现入口见[实验索引](../docs/experiment-index.md)。

## GitHub Pages

仓库的 **Settings → Pages → Build and deployment → Source** 使用 **GitHub Actions**。工作流仅上传 `demo-web/dist`，由 `main` 自动发布。可在 **Actions → Interview demo Pages → Run workflow** 手动重新部署。现有 v1.0.0、实验归档、Python 核心和 Streamlit 的使用方式见[根目录 README](../README.md)。

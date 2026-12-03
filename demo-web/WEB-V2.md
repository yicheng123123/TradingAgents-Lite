# TradingAgents-Lite Web V2

V2 把已有的离线功能组织成可审计的金融研究体验。网站从预设任务开始，沿一条回放游标展示结论、证据、轨迹和记账信息。现有 v1 生产站继续由 GitHub Pages 的 main 工作流发布。

## 导航迁移

| 原导航 | V2 入口 | 二级位置 |
| --- | --- | --- |
| Overview | Overview | 输入、流程、输出、四项实测与快速体验 |
| Research / Agent Trace | Agent Playground | 任务设置；Report、Evidence、Trace、Usage |
| Retrieval Lab / Context Engineering | RAG Explorer | 检索流程、上下文、Agentic RAG、优化历程 |
| Memory Lab / Debate / Harness | Agent Engineering | Workflow、Tools & MCP、PIT、Memory、Debate、Reliability |
| Benchmark | Evaluation | 金融问答、检索、金融决策、消融、可靠性 |

旧的 `#/research`、`#/trace`、`#/retrieval`、`#/context`、`#/memory`、`#/debate`、`#/harness`、`#/benchmark` 会映射到对应的新入口；原有 JSON、图表、用量和历史实验数据仍可查阅。Research 和 Trace 独立页面已合并。检索候选和历史实测拆到不同视图。顶栏全站案例选择器迁到任务表单，案例只在工作台变更。

## 代码分工

- `src/main.tsx`、`src/routes.ts`、`src/interview.ts`：五页外壳、哈希兼容、五步实操导览。
- `src/replay.ts`、`src/research.tsx`：回放状态及其计时、任务表单、报告、证据定位、原序轨迹、资源用量。
- `src/rag-explorer.tsx`、`src/labs.tsx`、`src/retrieval-chart.tsx`：围绕财务问题的检索流程、候选变化、C1 上下文、FinanceBench 真实协议和 V7 优化。
- `src/engineering.tsx`、`src/harness.tsx`：工程解释、现有可交互模块、可核对的故障终态与归档入口。
- `src/evaluation.tsx`、`src/benchmark.tsx`：实测问题、方法、条件和局限；复用归档与统计图表。
- `src/product.css`、`src/product-ui.tsx`：产品视觉、二级导航、响应式页面、工程与研究摘要。
- `tests/site.spec.ts`、`tests/data.test.ts`：旧链接、真实浏览器交互、来源契约及状态一致性。
- `DATA-SOURCES.json`：按现有导出机制更新了故障示例组件的 SHA-256；归档聚合与 Mock JSON 保留原字节。

## 浏览器实拍

- [Overview](screenshots/v2/overview.png)
- [Agent Playground · 报告](screenshots/v2/playground-report.png) · [证据](screenshots/v2/playground-evidence.png) · [执行轨迹](screenshots/v2/playground-trace.png) · [用量](screenshots/v2/playground-usage.png)
- [RAG Explorer](screenshots/v2/rag-explorer.png) · [Top-K 变化](screenshots/v2/rag-top-k.png) · [原文及上下文](screenshots/v2/rag-context.png) · [Agentic RAG](screenshots/v2/rag-agentic.png) · [V7 优化](screenshots/v2/rag-optimization.png)
- [Agent Engineering](screenshots/v2/agent-engineering.png) · [超时演示](screenshots/v2/engineering-fault.png)
- [Evaluation](screenshots/v2/evaluation.png)
- [面试导览](screenshots/v2/interview.png) · [1024px 平板](screenshots/v2/tablet.png) · [390px 手机](screenshots/v2/mobile.png) · [浅色主题](screenshots/v2/light-theme.png)

## 验收

通过 Node.js 26.13.1 / npm 11.20.0 运行锁定依赖安装、`data:check`、TypeScript、ESLint、13 项 Vitest 与生产构建。Chromium 执行 12 项 Playwright，用例包含实际截图、旧路由、共享回放、主题、语言、PIT、故障与排序验证。检查 390、1024、1280、1440、1920 像素宽度；长表在自身滚动容器内。浏览器监听路由遍历和完整回放，两者向模型或其他站点发出的请求均为 0。生产构建核验了 `/TradingAgents-Lite/` 下的 base 和静态资源地址。

## 本地运行

在仓库根目录进入 `demo-web`。需要 Node.js 24 或 26。

    cd demo-web
    npm ci
    npm run dev -- --host 127.0.0.1

打开 `http://localhost:5173/TradingAgents-Lite/`。生产构建为 `npm run build`。手动浏览同一构建可使用 `npm run preview`。

## 发布

保留现有 `.github/workflows/demo-pages.yml`。仓库 Pages Source 使用 GitHub Actions；现有 workflow 只会从 main 部署 `demo-web/dist`。审核后将 V2 合并进 main 即可走现有流程。Vite base 为 `/TradingAgents-Lite/`，所有页面通过 URL 哈希路由，静态站不需要 rewrite 规则。V2 分支独立预览。

## 已知限制与最小真实后端接入

- 现在只提供 Recorded Demo。Mock 案例固定标的与日期，数据、Token 和行情为显式离线夹具。两条真实超时仅包含已公开审计字段。缺失的独立风险、基本面报告、发表日期和供应商实际用量不补填。
- 回放跨页面与面试导览保留在当前浏览器会话的运行内存。刷新重建回放状态，语言和主题在 localStorage 中保留。历史实验不是实时投资结果；H2 的配对区间跨零，V7 仍需独立泛化。
- 未来可在独立 FastAPI 服务加入三个入口：`POST /runs` 提交合法任务与 profile 并返回 run ID；`GET /runs/{id}/events` 用 SSE 逐条传输有序审计事件；`GET /runs/{id}` 返回最终报告、证据、用量和终态。
- 将现有回放加载边界扩展为浏览器端运行源。SSE 事件带单调序号和 run ID；重连使用 Last-Event-ID，重复事件去重，最终结果使用同一 run ID 拉取。Playground 与现有报告/证据/轨迹/用量渲染可以复用，回放和 Live 的来源标记分别显示。
- FastAPI 只在服务器持有供应商凭据并调用既有 Python profile。由原有工具注册、时点投影、预算和验证机制处理真实执行；站点只访问自己的服务，服务端授权、跨域和任务取消在 Live 接入时实施。

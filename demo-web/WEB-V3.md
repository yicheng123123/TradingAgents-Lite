# Web V3 · 两道真实财报问题

首页以耐克 FY2023 的三类现金流为入口。工作台打开即显示财报参考答案，访客可以从五个阶段中的任意一个开始，或者开启自动讲解。百事公司 FY2022 案例说明为什么同一问题可能需要同时检查利润表和现金流量表。工作台与检索页在同一次访问中共享案例。开发者回放保留 V2 的事件控制、结构化输出、证据标识和超时审计。

## 来源与口径

- **真实财报**。耐克 FY2023 经营、投资和融资净现金流分别为 5,841、564 和 −7,447 百万美元。百事公司 FY2022 的参考计算使用经营利润 11,512、折旧与摊销 2,763 和净营收 86,392 百万美元，结果约 16.5%。导出文件仅包含人工核对的数值、报表定位与 SEC 申报信息。财年结束日和证据公开日分别记录。[耐克 10-K](https://www.sec.gov/Archives/edgar/data/320187/000032018723000039/nke-20230531.htm) · [百事公司 10-K](https://www.sec.gov/Archives/edgar/data/77476/000007747623000007/pep-20221231.htm)
- **真实历史评分**。GitHub 公开远端未找到名称包含 `recall5` 的引用。问答结论使用固定提交 `c52b494a0954e22b20f4d28ad2ef71160ecaf761` 的 FinanceBench V2 正式归档。基础问答、固定查询、按需检索在同一个 99 题公开分区分别答对 12、46 和 68 题。46.5% → 68.7% 是答对率；另一个实验中的 68.01% 是前五条检索结果的页级召回率。逐题成本为源报告的记账 Token；未完成的任务仍保留在总体分母。[正式报告](https://github.com/yicheng123123/TradingAgents-Lite/blob/c52b494a0954e22b20f4d28ad2ef71160ecaf761/docs/financebench-v2-formal-report.md) · [逐题评分](https://github.com/yicheng123123/TradingAgents-Lite/blob/c52b494a0954e22b20f4d28ad2ef71160ecaf761/docs/financebench-v2-formal-item-scores.json) · [公开题集版本](https://github.com/patronus-ai/financebench/tree/cc39aeb4afdf33909ee1412188bf89035950c2eb)
- **用于讲解的操作**。案例按财报可核对性与对照价值选取，两例不足以推断总体现象。归档公开了逐题裁定、累计支持页命中、工具调用、引用计数和记账。模型回答原文、实际查询、逐轮候选及证据送达正文未公开。查询改写、排序和上下文页演示如何在真实财报里补齐证据，参考答案来自财报计算。开发者页面分别标记合成事件与归档超时记录。
- **金融决策是另一条任务线**。留出集中的研究配置使用固定查询。相对基础配置的配对历史 Alpha 为 +7.4 bp，95% 区间为 [−20.3, +32.0] bp，记账 Token 增加 33.4%。历史价格代理指标和合法引用计数不足以判断实际交易收益或事实正确性。[Holdout 归档](../benchmarks/financial_decision/holdout/REPORT.md)

## 复现与浏览器验收

在包含归档提交的完整 Git checkout 中运行：

```bash
cd demo-web
npm ci
npm run data:check
npm run typecheck
npm run lint
npm test
npm run build
npx playwright install --only-shell chromium
DEMO_CAPTURE=1 npm run test:e2e
npm run dev
```

`npm run data` 从固定版本归档重新生成浏览器数据。V3 的导出器仅读取白名单内的两道题及其评分字段、人工审核的财报数字和公开来源，记录输入 SHA-256。运行测试、浏览案例和导出均无需模型凭据。

Chromium 检查了 390 px 手机宽度以及 1024、1280、1440、1920 px 桌面宽度，覆盖中英文、路由和刷新、主题、直接查看结论、手动阶段与暂停、同题对照、证据补齐、检查点和预算场景。截图由生产构建的页面直接生成。

- 桌面：[首页](screenshots/v3/overview.png) · [工作台](screenshots/v3/research-report.png) · [阶段讲解](screenshots/v3/research-stages.png) · [财报证据](screenshots/v3/filing-evidence.png) · [方法对照](screenshots/v3/research-comparison.png)
- 桌面：[重排](screenshots/v3/rag-reordering.png) · [证据到答案](screenshots/v3/rag-answer.png) · [上下文](screenshots/v3/context.png) · [工程](screenshots/v3/engineering.png) · [问答评测](screenshots/v3/evaluation.png) · [金融决策](screenshots/v3/holdout.png)
- 小屏：[移动首页](screenshots/v3/mobile-overview.png) · [1024 px](screenshots/v3/laptop-report.png) · [移动工作台](screenshots/v3/mobile-report.png) · [移动检索](screenshots/v3/mobile-rag.png) · [移动工程](screenshots/v3/mobile-engineering.png) · [移动评测](screenshots/v3/mobile-evaluation.png)

## 实际测试结果

- 数据导出一致性、TypeScript、ESLint、Vite 生产构建均通过。
- Vitest 14 项通过；Chromium Playwright 15 项通过，包括 17 张实际渲染截图。
- Python 回归 294 项通过、3 项跳过。前端主要路径浏览器测试未发出外部 API 请求，本次真实 GLM 请求和 Token 消耗均为 0。

## 真实运行接入评估

`tradingagents_lite/decision_profiles.py::predict_profile` 接受已校验的时点输入包、传输客户端和预算账本。研究配置还要求分区匹配的本地检索器。该入口同步调用工作流，返回决策和执行后的计量、工具轨迹与校验信息。金融问答应使用独立的 `tradingagents_lite/financebench.py::answer_case`。两条路径的检索行为各自保留。

可选 Live 部署需要独立 HTTPS 后端、授权的输入数据、可用的检索索引、服务端凭据、预算和调用授权。FastAPI 可通过 `POST /runs` 认证调用并以请求幂等键返回运行编号，通过 `GET /runs/{id}/events` 发送带序号的 SSE 事件，并通过 `GET /runs/{id}` 返回终态。真实增量事件需在工作流节点、工具和预算结算处集成；同步完成后得到的日志只能作为归档回放。客户端重连使用事件序号恢复，取消请求由工作进程在调用边界处理。服务端对用户与运行绑定授权，独立执行预算预留、时点校验和输出脱敏。CORS 限定已知前端，供应商密钥由服务端注入，静态网站和 URL 中无需凭据。

本分支交付可独立运行的 GitHub Pages 构建。缺少已授权的运行服务和数据环境，V3 页面保留离线案例与明确标注的开发者回放。

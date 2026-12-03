# Web V4 · 可复核的历史执行

浏览器展示历史记录与实际运行过的 Python 离线测试。五分钟导览依次查看英伟达报告、百事的两轮检索、故障试验和正式评测。首屏报告可独立阅读，自动讲解仅切换说明卡片。

## 案例、来源及公开边界

- **金融决策 · NVIDIA 2026-03-24。** 选择这个案例，因为同一冻结任务具有基础、固定检索、历史经验和条件辩论等真实对照。输入包包含 184 个交易日及三个截止前可用的 SEC 文件，公开导出只保留计算后的行情指标、文件位置及日期。数据截至 16:15 美东时间。预注册任务是五日方向判断；数据中心增长是本网站提出的财报复核问题。默认展示的固定检索运行最终动作是卖出，选择带记忆和条件辩论的运行时显示观望。后者记录证据充足，辩论未触发，因此这次动作变化无法归因给辩论。角色正文、风控前提议及历史证据正文未进入公开归档。[Pilot 冻结任务](https://github.com/yicheng123123/TradingAgents-Lite/blob/d87f0f88912858c904779e5f4ed1645ec2daba94/results/final-agent-pilot-001/pilot-manifest.json) · [公开运行记录](https://github.com/yicheng123123/TradingAgents-Lite/blob/d87f0f88912858c904779e5f4ed1645ec2daba94/results/final-agent-pilot-001/predictions.jsonl)
- **人工财报复核。** FY2026 数据中心营收 193,737 百万美元，上一年 115,186；经营现金流 102,718 百万美元，上一年 64,089；公司毛利率从 75.0% 降到 71.1%。两家直接客户贡献 22% 和 14% 营收。财报显示增长与回款改善，也显示毛利和集中度风险。SEC 于 2026-02-25 接收年报，历史输入包保守标为次日可用。[NVIDIA 10-K](https://www.sec.gov/Archives/edgar/data/1045810/000104581026000021/nvda-20260125.htm) · [SEC 接收时间](https://www.sec.gov/Archives/edgar/data/1045810/000104581026000021/0001045810-26-000021-index.htm)
- **金融问答 · PepsiCo FY2022。** 本地 FinanceBench V2 正式归档中，同题的基础与固定检索组均选择不答，按需检索组答对。第一轮在档案页 63 送达现金流量表的折旧与摊销，第二轮在页 61 补上利润表的净营收与经营利润。固定检索总计命中 1/2 支持页，动态检索命中 2/2。逐轮排名及分数保留原值，候选标识再哈希，排序器没有在浏览器中重跑。固定查询原文包含原题，展示指纹。动态组公开两条经白名单审核的检索关键词。模型答案正文、原始题面、送达正文、隐藏推理、Gold 与供应商标识仍保留在原有边界内。参考利润率约 16.5% 来自 SEC 数值独立计算。正式 99 题三个方法分别答对 12、46、68 题，固定到动态的提升为 22.2 个百分点，平均记账从 1,069.5 增至 2,642.0 Tokens（约 2.47 倍）；动态组 92/99 运行完成。[正式报告](https://github.com/yicheng123123/TradingAgents-Lite/blob/c52b494a0954e22b20f4d28ad2ef71160ecaf761/docs/financebench-v2-formal-report.md) · [百事 10-K](https://www.sec.gov/Archives/edgar/data/77476/000007747623000007/pep-20221231.htm)
- **记忆与工程。** 英伟达归档记录从零注入到一条注入，动作同为卖出；压缩面板展示独立 A2 离线样本中固定召回三条时，完整版送达两条而压缩版送达三条。故障面板的事件来自 Python 原有流程、替身传输及临时账本。真实 Development 超时另有归档，9,435 和 5,067 是未知用量的保守记账。独立工具回合上限案例调用现有控制函数，供应商超时案例在内存替身注入超时；二者无需运行服务器。[记忆送达归档](https://github.com/yicheng123123/TradingAgents-Lite/blob/554ee411455fe0b29d425419488da62fa27b5a0d/results/a2-memory-v2/delivery-cases.jsonl) · [真实超时审计](https://github.com/yicheng123123/TradingAgents-Lite/blob/d87f0f88912858c904779e5f4ed1645ec2daba94/results/final-agent-development-001/r2-timeout-resolution.json)

核查了公开远端、本地分支和对应归档，未找到名为 `recall5` 的引用。新模型请求 **0**，模型 Token **0**，新增模型费用 **0**。现有记录足以支撑上述离线演示。本轮继续保留原档案的发布边界。若未来需要发布完整角色输出和可授权的原始检索上下文，需先确认来源与发布授权；不能直接发布既有的私有运行产物。

## 启动、数据导出与检查

需要 Node.js 24 或后续受支持版本，以及可访问固定历史提交的完整 Git checkout。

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
npm run dev -- --host 127.0.0.1
```

- `npm run data` 通过固定 Git blob 和经过审核的本地投影重新生成浏览器数据。投影及其原始文件指纹见 [v4-local-projection.json](scripts/v4-local-projection.json)，`execution-v4.json` 记录了公开对象的提交、路径和 SHA-256。
- 持有原始本地归档时，可在项目 Python 环境执行 `python demo-web/scripts/export-v4.py --check --capture-local "$PILOT_DIR" "$FINANCEBENCH_DIR"`，对照原运行生成的白名单投影。两个目录分别应包含冻结的 `packets/` 与正式 `cells/`。只用公开克隆时运行常规 `npm run data:check`，验证公开输入、已审核投影与网页快照一致。
- 在项目 Python 环境执行 `python demo-web/scripts/export-v4-faults.py --check`，重执行控制逻辑并核对稳定事件字段。快照保存源码 SHA-256，省略随机 ID 等不稳定数据。回归使用 `python -m pytest -q`。

## 验收记录

数据一致性、历史来源核验、Python 故障记录复现、TypeScript、ESLint 和生产构建均通过。Vitest 17 项、Chromium Playwright 16 项通过；Python 回归 294 项通过、3 项跳过。Chromium 使用 390 px 移动视口及 1024、1280、1440、1920 px 桌面宽度，覆盖路由刷新、中英切换、主题、报告即开即读、历史配置、逐轮证据、故障详情和面试导览。共保存 19 张实际渲染截图。

## 浏览器截图

- 桌面：[首页](screenshots/v4/overview.png) · [英伟达报告](screenshots/v4/nvidia-report.png) · [工具事件](screenshots/v4/nvidia-tools.png) · [证据](screenshots/v4/nvidia-evidence.png) · [配置对照](screenshots/v4/nvidia-profiles.png)
- 桌面：[检索第一轮](screenshots/v4/pepsico-round-1.png) · [检索第二轮](screenshots/v4/pepsico-round-2.png) · [送达证据与排名](screenshots/v4/pepsico-delivery.png) · [工程](screenshots/v4/engineering.png) · [记忆](screenshots/v4/memory.png) · [故障](screenshots/v4/fault-trace.png) · [问答评测](screenshots/v4/evaluation-qa.png) · [金融决策评测](screenshots/v4/evaluation-decision.png)
- 小屏：[1024 px 报告](screenshots/v4/laptop-report.png) · [移动首页](screenshots/v4/mobile-overview.png) · [移动报告](screenshots/v4/mobile-report.png) · [移动检索](screenshots/v4/mobile-rag.png) · [移动工程](screenshots/v4/mobile-engineering.png) · [移动评测](screenshots/v4/mobile-evaluation.png)

## GitHub Pages

当前仓库的生产工作流只在 `main` 上部署，V4 分支可预览生产构建但未走生产部署。正式发布可在评审后合并，由原有工作流构建 `demo-web/dist`。

独立公网预览可用一个独立公开仓库，例如 `TradingAgents-Lite-preview`。在当前项目构建时传 `npm run build -- --base /TradingAgents-Lite-preview/`，把产物部署到该预览仓库的 Pages 工作流。已在本地核对独立子路径的入口与静态资产。预览仓库和部署工作流未创建，现有生产配置保持原样。[GitHub Pages 发布文档](https://docs.github.com/en/pages/getting-started-with-github-pages/creating-a-github-pages-site)

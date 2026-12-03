# 面试网站验收

## Web V4.1 研究工作台（2026-12-03）

- 归档数据校验、TypeScript、ESLint 和生产构建通过。Vitest 19 个用例全部通过。
- Chromium 验证从生产构建启动，使用 `DEMO_CAPTURE_V41=1 npm run test:e2e`。17 个用例通过，1 个旧版截图用例按配置跳过。覆盖八阶段直达、前后切换、自动讲解停止、PepsiCo 两轮归档入口及移动端浅色布局。
- V4.1 中文截图采用 1440 × 950 的 Chromium 视口，按阶段区域截图。[Agentic RAG](screenshots/v4.1/agentic-rag.png) · [Memory](screenshots/v4.1/memory.png) · [Debate](screenshots/v4.1/debate.png) · [完整研究报告](screenshots/v4.1/final-report.png)

v1.0.0 开发基线提交为 `3590531e36be1ed59195490f895267f11cc57782`。本次 A1-V7 展示更新由固定 V7 提交 `3c9b9f26db28a92e35a6e2ac7bcaf92e99caf64c` 导出聚合数据。浏览器测试使用 Vite 生产构建，与 Pages 使用相同的仓库子路径。

## A1-V7 展示验收（2026-12-02）

| 检查 | 命令 | 本次结果 |
|---|---|---|
| 归档与数据清单 | `python3 scripts/export-data.py --check` | 通过；与 `npm run data:check` 使用同一导出器 |
| TypeScript | `npm run typecheck` | 通过 |
| ESLint | `npm run lint` | 通过 |
| 前端单测 | `npm test` | 11/11 通过 |
| 生产构建 | `npm run build` | 通过 |
| Chromium 交互、双语、响应式与截图 | `DEMO_CAPTURE=1 npm run test:e2e` | 9/9 通过 |

本次 Node 检查在锁定依赖的临时副本中运行，以避开 WSL 1 的 Node 启动限制；数据导出复现和 `--check` 在 WSL 项目目录直接运行。A1-V7 展示更新没有真实 GLM 请求或 Token 消耗。

v1.0.0 发布时的 Python 回归基线为全量 294 通过、3 跳过，Streamlit 专项 7 通过、2 跳过；这些 Python 测试不是本次 README/网站更新的重跑结果。

旧版 Python 测试需要 [v1.0 记录的本地夹具](../docs/release-test-report.md)。本次使用该清单中的四项离线夹具和独立 worktree 的锁定虚拟环境。测试运行时取消模型凭据，网站浏览和 Mock 导出不使用模型 HTTP。

测试范围包括九个工作区、直接哈希路由和刷新、主题与语言、案例回放、轨迹与 Schema、RRF 重算、上下文预算、Memory 排序、D2 预算门、七个故障示例、归档用量未知状态、基准分组和面试模式。

## 浏览器与截图

Chromium 159.0.8154.6，Playwright 1.65.1。测试覆盖 1280×800、1440×900、1920×1080 和 390×844。桌面截图以 1440×900 记录，移动端截图以 390×844 记录。GitHub Actions 运行交互用例，截图生成由 `DEMO_CAPTURE=1` 显式启用。

- [项目概览](screenshots/overview.png) · [研究工作区](screenshots/research.png) · [执行轨迹](screenshots/trace.png)
- [检索实验室](screenshots/retrieval.png) · [V7 页级排序](screenshots/retrieval-v7.png) · [上下文工程](screenshots/context.png) · [记忆实验室](screenshots/memory.png)
- [条件辩论](screenshots/debate.png) · [Agent Harness](screenshots/harness.png) · [基准评测](screenshots/benchmark.png)
- [面试模式](screenshots/interview.png) · [移动端](screenshots/mobile.png)

截图使用本地系统中文字体。全量 Python 和 Streamlit 测试只在独立工作区使用既有夹具。生产构建内只包含归档聚合值、允许公开的审计摘要和合成数据。

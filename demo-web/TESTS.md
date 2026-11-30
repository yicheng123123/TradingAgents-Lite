# 面试网站验收

开发基线为 v1.0.0，提交 `3590531e36be1ed59195490f895267f11cc57782`。浏览器测试面向 Vite 生产构建，与 Pages 使用相同的仓库子路径。

| 检查 | 命令 | 本地结果 |
|---|---|---|
| 归档与数据清单 | `npm run data:check` | 通过 |
| TypeScript | `npm run typecheck` | 通过 |
| ESLint | `npm run lint` | 通过 |
| 前端单测 | `npm test` | 10 通过 |
| 生产构建 | `npm run build` | 通过 |
| Python 全量套件 | `uv run --locked --offline --group ui pytest -q --tb=short` | 294 通过，3 跳过 |
| Python Streamlit 专项 | `uv run --locked --offline --group ui pytest -q tests/test_streamlit_ui.py` | 7 通过，2 跳过 |
| Chromium 交互与截图 | `DEMO_CAPTURE=1 npm run test:e2e` | 8 通过，含实际截图 |

旧版 Python 测试需要 [v1.0 记录的本地夹具](../docs/release-test-report.md)。本次使用该清单中的四项离线夹具和独立 worktree 的锁定虚拟环境。测试运行时取消模型凭据，网站浏览和 Mock 导出不使用模型 HTTP。

测试范围包括九个工作区、直接哈希路由和刷新、主题与语言、案例回放、轨迹与 Schema、RRF 重算、上下文预算、Memory 排序、D2 预算门、七个故障示例、归档用量未知状态、基准分组和面试模式。

## 浏览器与截图

Chromium 159.0.8154.6，Playwright 1.65.1。测试覆盖 1280×800、1440×900、1920×1080 和 390×844。桌面截图以 1440×900 记录，移动端截图以 390×844 记录。GitHub Actions 运行交互用例，截图生成由 `DEMO_CAPTURE=1` 显式启用。

- [项目概览](screenshots/overview.png) · [研究工作区](screenshots/research.png) · [执行轨迹](screenshots/trace.png)
- [检索实验室](screenshots/retrieval.png) · [上下文工程](screenshots/context.png) · [记忆实验室](screenshots/memory.png)
- [条件辩论](screenshots/debate.png) · [Agent Harness](screenshots/harness.png) · [基准评测](screenshots/benchmark.png)
- [面试模式](screenshots/interview.png) · [移动端](screenshots/mobile.png)

截图使用本地系统中文字体。全量 Python 和 Streamlit 测试只在独立工作区使用既有夹具。生产构建内只包含归档聚合值、允许公开的审计摘要和合成数据。

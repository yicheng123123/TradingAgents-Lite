# BE1–BE6 验收记录

日期：2026-12-18  ·  分支：`feature/backend-service`  ·  BE0：`6c69018`

## 实施提交

| 阶段 | 提交 |
|---|---|
| BE1 FastAPI / SQLite | `1c72f75` |
| BE2 Redis / outbox / Worker | `a61c312` |
| BE3 V7 / V8 Live 检索 | `78afd71` |
| BE4 状态恢复与事件安全 | `d41437d` |
| BE5 工程验收 | `60dbd16` |
| BE6 部署与演示资料 | `9cac0d8` |

BE3 Live Fast S3 的 Compose 回归补丁分别为 `59a4939`（指向 seeded Live Qdrant 索引）和 `777f733`（允许仍符合 PIT 的年度 SEC 文件超出通用 180 日 lookback）。

## V8 排序与 GPU 验收

RTX 4060 Laptop GPU（8,188 MiB）、PyTorch 2.14.0+cu126、Transformers 5.24.0、PEFT 0.22.0。专属 GPU Worker 使用 Qwen3-Reranker-0.6B Base revision `e61197ed45024b0ed8a2d74b80b4d909f1255473` 和未合并的 `pilot-v1` Adapter（SHA256 `476a63b479de9ec5140417db1ae0f8cab06ab352cbdac5fe647cba549bc6ded0`）；Batch Size 1，输入上限 2,048 tokens，使用归档序列化及逐条 Yes/No logit 排序。

- 5 条冻结的公开 FinanceBench 输入全部通过：最大 logit 差为 `0.0`，Top-5 顺序 5/5 完全一致。没有重跑完整 FinanceBench，也没有访问 Private Gold 或 Holdout；没有重新训练 Adapter。
- 连续 10 次驻留复测均复用同一模型实例（`load_count=1`）。CUDA 峰值 allocated 为 1,299,963,904 bytes，reserved 为 1,361,051,648 bytes；复测 steady allocated 保持 1,221,484,544 bytes。复测耗时 20.7–22.5 秒。`nvidia-smi` 在任务完成后采样的整卡用量为 2,842–2,886 MiB。
- 固定样本序列化、模型/Adapter 哈希、logit/排序与脚本的资源门槛全部通过。验收文件报告 `provider_requests=0`。
- 资源限制：脚本记录 CUDA 峰值 allocated/reserved，并在每次工作后采样整卡用量；没有记录 CUDA 前向过程中整卡的瞬时峰值，因此这里不把工作后采样值说成整卡峰值。

此回归仅验证冻结输入的部署一致性；历史 `Page Recall@5 39.90% → 75.93%` 属于原冻结 FinanceBench 协议的历史结果，不代表本后端已完成同规模评测。

## 独立 Live 资料与实跑

Live 索引从已校验的 NVIDIA FY2025 Annual Report 和既有 NVDA Development 行情 packet 构建，使用独立 `service-live-v1` 分区：67 个 chunk、24 个 page、76 个 table unit、10 个 structured page。没有把 FinanceBench 候选缓存当作在线语料。证据经 issuer、PIT、版本及来源校验；Quality 检索发生错误或没有送达证据时任务失败，不静默退到 Fast。

本地 Chromium 完成了一次 Quality V8 Live 任务：候选事件记录 BM25 100、Dense 192、页级池 24；实际调用 Qwen3-Reranker-0.6B `pilot-v1` 并展示 Top-5；截图里的该次排序用时 3.82 秒、C1 上下文 3,110 bytes、送达 2 段。决策角色为本地 Mock，真实 Provider Tokens 为 0、真实 GLM 请求为 0。这个单案例用于确认链路，不作为召回评估。

- [Quality V8 Live 工作台截图](../demo-web/screenshots/backend/quality-live.png)
- [Replay 历史工作台截图](../demo-web/screenshots/backend/replay.png)

Playwright 首次 SSE 连接被测试主动断开，随后通过 `Last-Event-ID` 续传并验证连续事件、`task_completed`、Top-5、决策结果及完成后的历史状态。另通过 Compose API、Redis 与 Agent Worker 执行 Fast S3：BM25 50、Dense 50、融合候选 58，CPU S3 reranker 用时 59.4 秒，向 C1 交付 2 条证据（3,111 bytes），最终任务成功、1 条引用通过来源校验、Provider attempts 为 0。该耗时是此笔记本容器 CPU 配置的单次实测，不是并发性能指标。静态后端不可用场景不会伪装成 Replay 实时执行。

## Mock 并发压测

使用真实本地 FastAPI、Redis、SQLite、Graph 和 SSE，决策 provider 为 Mock；每个任务验证重复幂等提交、首次 SSE 断开及历史事件续传。共 108 个任务，所有并发档均 100% 成功，无事件序号错误、重复启动、幂等错误或真实 Provider 请求。此数据不是 GPU 或真实模型吞吐。

| 并发 / 任务数 | 吞吐（tasks/s） | 任务延迟 P50 / P95 / P99（ms） | 排队延迟 P50 / P95 / P99（ms） |
|---:|---:|---:|---:|
| 1 / 3 | 1.960 | 499 / 505 / 505 | 240 / 249 / 250 |
| 5 / 15 | 4.264 | 713 / 1,199 / 1,289 | 489 / 946 / 1,030 |
| 10 / 30 | 4.051 | 1,472 / 2,445 / 2,536 | 1,168 / 2,135 / 2,246 |
| 20 / 60 | 5.458 | 1,828 / 3,556 / 4,006 | 1,198 / 2,841 / 3,563 |

[完整 Mock 压测 JSON](backend-bench-mock.json)。

## 测试结果

- API、Worker、Live retrieval、可靠性与 decision profile：`15 passed, 1 skipped`。
- 原有离线 Agent、数据、证据、Memory、RAG、PIT、checkpoint、预算及 UI 回归：`123 passed, 2 skipped`。其中 `test_b1_merge_writes_full_archive_once_from_smoke_and_remaining_tasks` 单独因 checkout 缺少 `data/financial-evidence-dev-003/source_manifest.json` 而未运行；已在该测试 deselect 后重跑，其余通过。该测试不影响当前 BE 服务代码，但完整 checkout 需要补上公开 Development fixture 后再执行。
- 前端 TypeScript、ESLint、Vitest（20 项）及 Vite production build：全部通过。
- Chromium：`18 passed, 2 skipped`。两个跳过项是已有截图采集用例；Live 路径、V8 完成、SSE 重连、Replay 和历史状态检查已执行。
- 研究数据导出校验、`git diff --check`、`bash -n scripts/backend-local.sh`、`docker compose -f compose.backend.yml --profile quality config --quiet`：通过。

测试范围排除了完整 FinanceBench、Private Gold、V3 Holdout 和真实 Zhipu / GLM API 测试。

## 部署边界

Docker Engine 29.10.1 可用。API、Agent Worker、前端与 Redis 的 Compose 镜像已构建；另从 `2e30468` 的纯 Git 归档干净构建 CPU Agent 镜像，锁定依赖安装、Vite 生产构建及容器内 API / Worker 导入 smoke 均通过。`redis + api + worker` 容器完成 Mock smoke task（health 200、SSE 到 `task_completed`、结果可读、Provider attempts 为 0）及上述 Fast S3 Live 回归；Quality V8 由 Compose API / Agent Worker 连接独立原生 WSL2 RTX 4060 GPU Worker 完成端到端 Playwright 验收（`tests/live.spec.ts`：2 passed），能力接口同时报告 `quality_v8` 与 `fast_s3` ready。CUDA GPU Worker 容器镜像构建因 CUDA 依赖下载耗时过长而中止，因此容器内模型加载、GPU passthrough 和连续任务稳定性没有验收；V8 的模型哈希、冻结排序一致性及显存稳定性已在原生 GPU Worker 验证。模型资产挂载和启动步骤见 [WSL2 指南](backend-wsl2.md)。正式发布、GitHub Pages 更新和 main 合并不在本次验收范围内。

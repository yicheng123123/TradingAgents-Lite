# BE0–BE7 实施与验收计划

BE0 完成基线审计、设计文档和独立 worktree 准备。后续只在 `feature/backend-service` 进行。以一个人能讲清、能离线演示、能复现故障处理为验收目标，单机、单 Worker、有限公开案例。现有 Replay 的页面、归档、实验指标与路由构成回归约束。所有阶段的自动验收都可在无 GLM key 下完成，不运行 FinanceBench、Private Test 或 V3 Holdout，不训练模型。

| 阶段 | 交付 | 验收及完成边界 |
| --- | --- | --- |
| **BE1 · 任务 API 与存储** | FastAPI application factory，用 Pydantic v2 定义 API v1 契约，本地 SQLite schema/migrations，fixture manifest、owner/auth 策略、持久化任务、幂等键、outbox、查询/取消/health/capabilities。先使用测试 worker stub 控制状态，未就绪的 Live 配置返回能力状态。 | 建库与重复迁移安全。并发同键同体只创建一行和一个 outbox，冲突体返回 409。跨 owner 查询/取消/事件授权拒绝。无 key 启动，provider 不可用，浏览器请求无法传入任意 ticker/date/路径/URL。 |
| **BE2 · Redis 与 Graph Worker** | Redis Streams consumer group、outbox relay、单 Worker、`RunContext` 与同步执行线程、deterministic backend、事件观察器。采用现有图与 PIT 真实校验，用少量合规 packet 驱动真实工具与结构化状态转换。 | 从提交到成功查询结果走完整链路；事件来自本次执行（用 task_id/attempt 与节点检查核对）。API 可在长任务期间响应 health/status，确定性配置 provider_attempts=0，日志和事件无原始凭据/回答。 |
| **BE3 · 可靠性、Checkpoint 与 SSE** | CAS 租约和 fence、续租、sweeper、任务级 Checkpoint、取消和有限重排；SSE cursor、回放、连接恢复；引入 clock/fault hooks。 | 模拟 DB commit 后断点、Redis 再发、ACK 前崩溃、过期 lease 迟写、完成对取消、Provider 状态不明和重连。终态不重复，事件 seq 连续，失败有记录。中途丢连接再连，从最后一条接续到终态。SSE 无数据时有心跳，Redis Pub/Sub 丢信号仍能补齐。 |
| **BE4 · 检索与 Memory** | 单 Worker 持有 Qdrant Local；按冻结 manifest 装载主要使用 S3/C1+BGE 的 RAG 配置，PIT 检查后交付。CPU/GPU 使用实际 device 标识，固定配置 ID。可选启用只读成熟 Memory 和条件 Debate。 | 用公开小语料命中已知证据，拒绝未来片段与历史 ID 冒充当前引用。核对真实 reranking 事件、模型只加载一次、GPU 同时一个任务。BGE/索引缺失时 RAG 标为不可用、basic 保持连通。Memory 回放不泄漏未来结果。V8 仍显示归档指标。 |
| **BE5 · 受控 Provider 与预算** | 可插拔 OpenAI 兼容 transport、Live TokenBudget 作用域、原子预约 gate、未知账本对账、API 限流与 scope、配置 gate。 | 全部用本地受控 fake transport 走真实 HTTP 分支，验证预约先于发送、并发额度锁、过量实报停后续、超时保守扣账、崩溃不重发和密钥脱敏。公网匿名和未授权账户真实请求数为零。启用 GLM 需环境开关、权限和额度齐备，后续任何付费 smoke 单独安排。 |
| **BE6 · React Live Mode** | 工作台增加独立 Live 子路由，复用现有布局、主题、卡片与表格。呈现连接状态、提交、队列、实时事件、取消、结果与可分页任务历史。生成稳定 API 类型与双语状态文案。 | Replay 在纯静态 Pages 可打开和导航，完全独立于 API。Live 在服务断开时清楚显示不可用/重连，保留可见的已接收事件。刷新或重进同任务支持序号恢复，UI 不串任务、无重复条目，取消和终态按结果显示。 |
| **BE7 · Compose 与演示包** | 单机 Compose，`api`、`worker`、`redis`，默认 Worker 独占 Qdrant Local 卷。提供迁移、健康监测、重启、数据备份与清理文档，公开样例导入说明和演示脚本。发布代码依赖锁/资产校验，GPU 配置为显式 profile。 | 从干净主机状态装载公开小样例，离线运行成功/取消/重启恢复三条演示，检查 Playwright 的 Replay/Live 路径与 provider egress 为零。记录实际 p50/p95、队列延迟、请求数、Token 记账和 GPU 峰值及测量范围。仅将已验收配置放入演示。 |

建议进度为 BE1–BE2 先完成可展示的异步任务，再做 BE3，之后 BE4–BE5、最后 BE6–BE7。BE6 的界面协议可用 BE3 确定性链路联调，GPU 环境和 GLM 凭据不会阻塞前端。V8 可长期作为归档能力展示。只有装载产物、测过资源与正确性后，才能以独立配置名加入 Live。

## 修改范围

- 后续服务代码建议放在 `tradingagents_lite/service/`，按 `api`、`contracts`、`repository`、`queue`、`worker`、`graph_adapter`、`events` 组织。使用一套模型和错误枚举，避免重写研究领域对象。
- 原有调试入口和评测 CLI 保留其固定流程。服务的固定输入、模型目录与 SQLite 文件使用 Live 目录；公开提交不访问被封存的评测 task 和秘密索引。
- FastAPI / Redis client、迁移与服务运行依赖进入服务可选依赖组。Torch/Transformers 安装留在 Worker GPU 镜像或 profile，API 与默认 CPU 演示保持轻量。只有确实需要多个 Worker 时再引入远程 Qdrant 服务，仍处于同 Compose 项目内。

## 故障验收样例

1. **提交后 API 崩溃**：事务提交后杀 API，启动后 relay 追回 outbox。相同 key 一直对应同一任务。
2. **已提交终态但未 ACK**：重投已成功任务，模型与 Graph 不再次运行。GET result 返回原先已校验结果。
3. **运行中 Worker 丢失**：本地可重复任务允许重跑一次。旧 fence 心跳、事件和最终结果写入被拒绝。已预约且可能发送的 provider 请求进入未知分支，保守扣账，无自动重发。
4. **取消与成功交叉**：构造两个事务竞态，任何一种提交顺序都只能出现一个终态。取消后继续结算在途用量，UI 不输出成功结果。
5. **断线和 Redis 丢通知**：浏览器关闭 SSE 但 Worker 继续执行；重连拿到缺失区间。丢失 Redis 通知仍靠 SQL 分页得到同样事件顺序。
6. **不合法的证据与资源枯竭**：注入未来 bar、错误分区、缺失证据或预算耗尽，校验拒绝或失败终态，无未验证结果。第二个进程无法共享本地 Qdrant 目录；GPU 压测期间挂起操作仍不阻塞 API。
7. **有据可讲**：用 3–5 分钟实演提交 → 真实节点/工具事件 → 取消或恢复 → 可追溯结果；用归档入口另行展示历史实验结果，不将公开 benchmark 分数解释为本次在线测量。

# BE0 任务状态机与故障恢复

状态由 SQLite 决定。Redis 的 PEL、消息投递次数或连接状态只表示传输状态。工作进程崩溃、API 重启和 Redis 重复投递都可能发生。外部模型调用与本地事务之间无法获得原子提交，系统提供可审计的任务去重和保守记账。

## 任务状态机图

```mermaid
stateDiagram-v2
    [*] --> QUEUED: 接收任务并提交 outbox
    QUEUED --> RUNNING: CAS 取得当前 generation 租约
    QUEUED --> CANCELLED: 取消先提交
    QUEUED --> FAILED: 排队到期
    RUNNING --> CANCEL_REQUESTED: 接收取消请求
    CANCEL_REQUESTED --> CANCELLED: 停止或租约过期待清理
    RUNNING --> SUCCEEDED: 验证通过并提交结果
    RUNNING --> FAILED: 永久错误或截止到期
    RUNNING --> FAILED: 远端执行或结果无法确认
    RUNNING --> QUEUED: 安全恢复且余量允许
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
```

| 从 → 到 | 执行者 | 判定与原子写入 |
| --- | --- | --- |
| 创建 → QUEUED | API | 按 owner、请求哈希保证幂等，创建任务、`task_queued`、同 generation 的 outbox。 |
| QUEUED → RUNNING | Worker | 消息 generation 与数据库匹配，且排队未过期。原子设置 owner lease、fence、attempt、运行截止及 `task_started`。 |
| QUEUED → CANCELLED / FAILED | API / sweeper | 取消先获锁就立即终结；排队超时写 `queue_timeout`。旧消息不可 claim。 |
| RUNNING → CANCEL_REQUESTED | API | 取消意图和事件一起落库，可有 Redis 通知；Worker 同时周期查库。 |
| CANCEL_REQUESTED → CANCELLED | Worker / sweeper | Worker 在边界停止；若进程丢失或已过硬截止，由 sweeper 作废租约并终结。保留全部用量。 |
| RUNNING → SUCCEEDED | Worker / sweeper | 有效 Worker 提交，或 sweeper 根据已持久化且核验通过的 `RESULT_READY` 完成。原子写 result、状态和末条事件。 |
| RUNNING → QUEUED | sweeper / Worker | 确认可安全重跑，且未取消、未超时、预算预检通过、未达尝试上限。generation 增加、fence 失效，创建延时 outbox 与 retry 事件。 |
| RUNNING → FAILED | Worker / sweeper | 永久错误、达到截止、重试用尽，或外部请求/结果无法判断是否完成。写稳定错误、certainty、终态时间与事件，保留账本。 |

终态不可逆。取消与完成按 SQLite 的提交先后决定。若取消先落库，Worker 不发布成功，只结算在途调用。若成功先提交，则返回 409。排队取消不需要启动 Worker。取消仅控制本地任务和结果交付，第三方先前接收的请求仍可能计算或计费。未知调用状态随 CANCELLED 一起记录。

## 持久化结构与约束

- `tasks` 包含 id、owner_id、状态、版本、queue_generation、fence、lease_owner、lease_until、attempt、queue_deadline、run_deadline、next_seq，以及不可变的 input/config/workflow 版本标识。绑定 `retrieval_profile`、`index_id`、candidate/serializer revision、model/adapter manifest digest。`(owner_id,created_at,id)` 支持任务列表，`(status,lease_until)` 支持扫描。
- `idempotency_keys` 以 owner、route、key 为主键，关联 task_id 和请求哈希。`task_results.task_id` 唯一。`task_events` 以 `(task_id, seq)` 为主键，append only。同任务的 seq 在写事务递增，终态事件最后写；Token 账本补记可更新后台审计，不能追加客户端任务事件。
- `checkpoints` 保存 `(task_id, attempt, stage)`、fence、输入哈希、graph/retrieval/config 版本与模型资产身份、数据版本、状态摘要哈希与时间戳。支持 `INPUT_FROZEN` 和 `RESULT_READY` 两个 MVP 关口。`INPUT_FROZEN` 只指向冻结输入，`RESULT_READY` 保存已验证的白名单结果投影及 hash。写入要求当前任务可执行且租约仍有效。检查目录与包哈希，避免恢复时重新获取或改变输入。受控 DB 卷中没有 provider 原始请求或隐藏推理。
- `outbox` 按 `(task_id,generation)` 唯一，保留 next_publish_at、last_published_at、publish_attempts。消息只存 task_id + generation，运行输入从 SQLite 及冻结 fixture 还原。TokenBudget 的 `token_attempts` 与服务表共享 Live SQLite 文件。新增 task/fence/attempt 或等价关联字段用于故障恢复，实验库 schema 和数据保持原样。

## Outbox、重投与续租

1. API 在一个短写事务写 `tasks`、幂等键、首条事件和待发 outbox。事务提交就是 202 接收界限。Relay 按 not_before 批量读取行，检查仍为当前 QUEUED generation，事务外 `XADD`，成功后另一个事务记录发布时间。API 崩溃在 commit 与 XADD 之间会补发；崩溃在 XADD 与标记之间会重复发。Redis unavailable 时退避，下次 API 启动接管。
2. Redis Streams consumer group 用 `XREADGROUP` 取新消息，`XAUTOCLAIM` 扫描陈旧 pending（初值 60 秒，按游标扫完）。Worker 仅凭 SQLite CAS claim。消息属于旧 generation、已有有效 lease、任务已终结时，不执行图；可 ACK 该重复通知，若原执行丢失由 sweeper 负责收尾或重投。数据库写失败时保留消息。正常路径只在终态/重排事务落盘后 ACK。设计基于 [Redis Streams](https://redis.io/docs/latest/develop/data-types/streams/) 与 [XAUTOCLAIM](https://redis.io/docs/latest/commands/xautoclaim/)。
3. sweeper 启动及周期检查过期租约，并对仍为 QUEUED、过了重发间隔（起步 30 秒）的 generation 再开放 outbox 投递，覆盖 Redis 丢失 stream/group、消息被误删和发布登记已提交的情况。Redis AOF 是传输辅助。运行中不按长度盲裁 pending；单个消费者组下，ACK 后逐条清理或离峰清理已确认范围，保留完整历史在 SQLite。
4. Worker 领取后每 10 秒续 35 秒租约，持久化 `worker_id`、fence 和到期时间。通过 `UPDATE ... WHERE id/generation/fence/owner 匹配 AND lease_until > now AND 状态允许` 决定续租和写入。fence 在抢占、重排或终结时推进。Worker 心跳使用独立控制循环和短事务连接，SQLite 时钟用统一 UTC 系统时钟。租约过期或 CAS 失败即停止新节点/工具/模型调用。旧 Worker 即使后来返回也无法发布事件、Checkpoint 或覆盖终态。GPU 作业同样使用 task attempt 和 fence 关联；迟到的 GPU 回复直接丢弃。租约作废不会撤回已经进入远端的调用。

## GPU 作业与取消

S3 的 CPU 排序在 Agent Worker 的执行线程内。Quality 作业通过 Unix socket 送至专属 GPU Worker，在任务处于 RUNNING 且租约有效时才接收和使用。GPU 的 `queued / executing / done / discarded` 是进程内状态，任务 API 继续使用六态模型。作业标识为 `(task_id, attempt, fence, retrieval_id)`，携带输入 digest；同标识重复消息复用进行中的作业或拒绝异体，不新建第二个推理。队列有 1 个运行槽 + 2 个等待槽。作业进入等待队列后才记 `reranking_queued`。确认取出开始推理后记 `reranking_started`。

- 用户取消、GPU 等待 SLA 到期或 task fence 失效时，Agent Worker 发取消信号；GPU Worker 在执行前移除排队项并归还容量。任务终态在 SQLite 独立提交。不把未开始的作业记录为执行过。
- 正在计算时只设置中止标志，与 CUDA 同步边界一起检查，停止后续候选。已经运行的 kernel 继续占用执行槽，任何路径都不提前释放它。因取消而丢弃的分数不向 Analyst 交付。迟到回包不会重开任务，且无法写入终态之后的事件。
- 排队初始截止取 45 秒与任务剩余时限的较小值，GPU 运行截止取 60 秒与剩余时限的较小值。GPU 心跳、Socket disconnect 与 OOM 更新 capability。Worker 进程挂死须经监督器退出、清理 GPU 上下文后才能重启和重新验健康。Agent Worker 是独立进程，GPU 故障期间 Fast Mode 可继续接收。
- 队列满、设备进程退出等瞬时故障，只有未经过外部模型预约且保留相同的 retrieval_profile/config、尝试次数与时间余量时才能重排。确定性 LoRA 运行本身不是远端 GLM 调用。哈希、排序一致性、PID 所有权、资源门槛或索引 provenance 失败直接停止该配置，不重新提交到 S3。任务错误保留实际所选模式与可用资源信息。

## 超时、重试与未知状态

- 建议初值：排队 5 分钟，首次 claim 后总执行预算 180 秒（跨重试不延长），provider timeout 上限 25 秒且取剩余时间的较小值，最多两次 task attempt（一次重排，初始延时 5 秒）。A3 的 tool rounds、max steps、结构修复与总 provider logical calls 独立受限，预算会计在任务重试后仍累计。关闭 transport/SDK 的隐式重试。具体阈值由 BE3 用注入时钟验证，再据小样例调整。
- 取消、截止、配置/lease 在每个节点、工具与 provider 前后检查。同步线程中的 provider 请求无法由 asyncio 安全强杀。Agent Worker 停止续租并拒绝新任务，保留占用槽等待有界退出。监督器在 grace 后终止 Agent Worker 进程，由 Compose 重启再取索引；GPU Worker 有单独监督。过期写入由 fence 拒绝，监督器确认旧进程退出后才转移对应 GPU 或 Local Qdrant 所有权。
- **已成功**：终态与结果同事务提交。ACK 丢失只重投通知。若进程在 `RESULT_READY` 后、终态前丢失，sweeper 核验 hash、输入/版本、记账状态与未取消条件，当前 attempt 已在 deadline 内形成结果，可完成终态，无须再执行图。
- **可恢复**：确定性任务无外部副作用，或失败时尚未进入模型预约/发送边界，或有明确可重试的本地瞬时故障且尚未发出外部请求。版本和预算匹配时，允许从 `INPUT_FROZEN` 重跑一次；若连输入 checkpoint 都没有，依旧只从不可变的原始任务/fixture 重建。预算拒绝、违规、无效配置和超过截止直接失败。
- **未知或无法交付**：provider 预约前用同一 SQLite 事务核验当前租约和取消状态，并将 attempt 标为可能发出。若预约后进程崩溃，无法判定是否已到 provider；若 provider 调用有过记录但没有可恢复的结果 checkpoint，也不自动重新调用。超时、断连且不知服务端处理结果时持久化 `provider_outcome_unknown`；明确被拒绝/验证失败则记录相应错误。Worker 丢失时由 sweeper 终结 task，孤儿预约按同一事务 fence/状态检查做幂等收敛或由恢复器补记 `settle_unknown`，保留 reservation 费用。若最终结果已持久化而用量缺失，允许 SUCCEEDED，同时标注 unknown_usage；它和 task execution_certainty 是独立字段。
- 余额、quota 和 provider 授权均由服务端确定。若服务将尝试结果单独结算，必须先完成账本提交再写 `RESULT_READY`。本地异常和回收投递都不得将未确认调用当作 0 tokens。失败用户可主动创建新任务，使用新的幂等键；创建新任务的费用与旧任务独立。

MVP 的 Checkpoint 粒度为任务边界，类比现有归档的结果/输入哈希与完成项跳过。未来若需要 LangGraph 节点级恢复，必须先将 `A3Runtime.steps/repaired`、`StructuredOutput.repair_used`、`RagView.remaining`、Backend 调用计数等状态纳入可恢复状态，验证每个外部副作用的恢复规则，并评估序列化敏感信息；单加 checkpointer 无法提供可靠重试。

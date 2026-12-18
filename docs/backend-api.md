# BE0 API v1 与任务执行时序

该契约供 BE1–BE7 实现。任务由 [状态机](backend-state-machine.md) 管理，运行配置和数据来源见[架构](backend-architecture.md)。路径前缀 `/api/v1`。时间使用 RFC 3339 UTC，UUID 用小写规范形式，JSON Schema 禁止额外字段。FastAPI 输出固定错误 envelope，替换默认 validation 响应以免回显输入。

## 认证与提交范围

- `health` 和公共 `capabilities` 匿名可读。任务接口用 `Authorization: Bearer <operator-issued-token>`，服务只存 token digest，与 owner_id、scopes、有效期关联。TLS、禁日志认证头、定期轮换。访问他人任务返回 404，与查无此任务一致。SUBMIT/READ/CANCEL 可以用单个 `tasks:rw` 作为起步权限，GLM 单独需要 `provider:run`。Worker 在预约前重验授权状态与已启用配置。
- 基础限流建议每 owner 10 次提交/分钟、至多 2 个未终结任务，实例最多 32 个未终结任务，SSE 每 owner 2 条。Redis 处理速率和连接协调，SQLite 事务保证排队上限。超限返回 429 与 `Retry-After`。Redis 不可达时暂停新任务接收，已提交的 outbox 可继续投递/恢复。读取历史仍可用，SSE 以 DB 补读为降级路径；降级仍执行 API 端本地连接上限。
- `case_id` 指向服务端配置的公开或合成冻结输入。它绑定 symbol、decision_date、cutoff、horizon_sessions 和 packet hash。初期只开放少量明确的案例。浏览器无法指定未来时点、持有期、数据集分区、私有夹具、文件路径或模型凭据。拒绝不支持的 engine/profile 配对。
- `Idempotency-Key` 对 POST 创建必填〔ASCII 16–128，建议 UUID〕。按 `(owner_id, route, key)` 唯一，保存 canonical validated request 的哈希。创建与 key、事件、outbox 同事务。并发同键同体返回同一任务，重放返回 200 和 `Idempotent-Replay: true`。同键异体 409。匹配的重放在验证 owner 和请求结构后查询，可绕过**新任务**限流及 admission 配额。鉴权失败或发送错误不占用 key。取消按当前状态幂等，无需另设 key。键至少保留至任务清理，客户端不得自行复用。

## HTTP 路由

| 方法与路径 | 请求 | 成功响应 | 业务错误 |
| --- | --- | --- | --- |
| POST `/tasks` | TaskCreate，含必填幂等键 | 202 TaskView，`Location: /api/v1/tasks/{id}`；幂等重放 200 | 403 engine 禁用/无权限，409 key 冲突或所选 profile 暂不可用，422 case/字段无效，429 限流/队列满，503 无法接收 |
| GET `/tasks` | `limit` 1–100 默认 25，可选 `status`、opaque `cursor` | 200 TaskList，按 (created_at, id) 降序 keyset 分页，仅 owner | 422 cursor 无效或与过滤条件不匹配 |
| GET `/tasks/{id}` | task UUID | 200 TaskView | 404 |
| GET `/tasks/{id}/events` | `Accept: text/event-stream`，可选 `Last-Event-ID`，初次也可用 `?after=<seq>` | 200 SSE，会回放已持久化事件 | 404，409 cursor 超前，422 cursor 格式错误，429 SSE 连接过多 |
| GET `/tasks/{id}/result` | task UUID | 200 TaskResult，限 SUCCEEDED | 404，409 `result_not_ready`（未终结）或 `result_unavailable`（FAILED/CANCELLED） |
| POST `/tasks/{id}/cancel` | 空 body | 202 TaskView（RUNNING → CANCEL_REQUESTED 或仍在等待），200（已/立即取消） | 404，409 `task_terminal`（SUCCEEDED/FAILED） |
| GET `/health` | `?check=live\|ready`，默认 live | 200 HealthView，公共检查只含状态与布尔分项 | 503 readiness 失败，422 参数无效 |
| GET `/capabilities` | 无，带鉴权时增加该 owner 可用配置 | 200 CapabilityView，明确 Live/engine/profile 的 enabled/ready | 503 SQLite 无法读取必要能力状态 |

通用错误包括 401 `unauthenticated`（带 `WWW-Authenticate: Bearer`）、403 `forbidden`、413 `request_too_large`、415 `unsupported_media_type`、422 `validation_error`、503 `service_unavailable`、500 `internal_error`。拒绝查询过滤器与 cursor 的组合变更。错码稳定，UI 可据此本地化。限流以 owner 为主，未鉴权入口在代理层按 IP 限制；任务状态或 SSE 建连错误必须在发送响应头前校验。

## Pydantic 与前端模型

- **TaskCreate**: `case_id: str`（1–64、白名单）、`profile: basic | rag | full-demo`、`engine: deterministic | glm`（默认 deterministic）。`full-demo` 能力在登记的配置中固定 Memory/Debate 参数。只有 capability 声明的组合可以提交。
- **TaskView**: `id: UUID`、`case_id`、`symbol`、`cutoff`、`horizon_sessions`、`profile`、`engine`、`config_id`、`status: TaskStatus`、`attempt: int`（首次 claim 前为 0）、`created_at`、`updated_at`、`started_at | null`、`finished_at | null`、`last_event_id: int`、`execution_certainty: known | unknown`、`result_available: bool`、`error: {code, message, retryable} | null`。这里的 unknown 表示任务终止时远端调用或结果交付无法判定；只缺少用量细节通过 Usage 单独表达。
- **TaskList**: `items: list[TaskView]`、`next_cursor: str | null`。cursor 为服务端校验的 owner、筛选和排序键编码，前端视为不透明。
- **TaskResult**: `task_id`、`schema_version=1`、`config_id`、`cutoff`、`decision: {action: buy | hold | sell, rationale, evidence_ids, risk_veto: str | null}`、`citations: list[{id,source_type,source_url,page,eligible_at,pit_level}]`、`verification: {passed, citation_validity, citation_entailment, violations}`、`usage: Usage`、`completed_at`。响应只包含经过证据和内容校验的研究摘要，证据字段按 source_type 可空。Budget 耗尽、校验失败及图异常兜底 hold 只能作为错误/诊断持久化。带有效引用和波动率否决的 hold 是正常研究结论。
- **Usage**: `provider_attempts: int`、`charged_tokens: int`、`known_input_tokens: int`、`known_output_tokens: int`（仅累计已确认部分）、`unknown_usage_attempts: int`。纯规则/确定性 backend 为 0；预算拒绝不算发出的请求。因 Worker 崩溃只知预约或发送意图的次数单列为 `dispatch_uncertain_attempts`，避免把预约数当作已发请求。
- **HealthView**: `status: ok | degraded | unavailable`、`api`、`sqlite`、`queue`、`worker`。live 只表示进程能响应；ready 需 schema、Redis 和可工作的基础 Worker 就绪。RAG 资源问题只在 capability 层禁用对应 profile。
- **CapabilityView**: `api_version`、`replay_available`（服务端同源构建包含回放时为 true）、`live_available`、`engines: [{id,enabled,authorized}]`、`profiles: [{id,engine,config_id,ready,reason_code,retrieval,reranker,device,memory,debate}]`、`cases: [{id,symbol,cutoff,horizon_sessions}]`、`limits`（可公开的提交限制）。匿名响应省略案例与详细运行配置。UI 的 Pages Replay 可用性由静态构建决定。
- **ErrorResponse**: `{error:{code,message,request_id,retryable,details?}}`。details 只允许字段路径与受控错误代号，例如 `[{field:"case_id",code:"unknown_case"}]`。任务错误包括 `queue_timeout`、`run_timeout`、`invalid_output`、`pit_violation`、`budget_exhausted`、`provider_outcome_unknown`、`worker_lost`、`configuration_changed`。HTTP retryable 与任务自动重试资格分开定义。

## SSE 事件契约

格式为 `id: <seq>`、`event: <type>`、`data: <JSON>`，以空行结尾。每条事件统一信封 `{schema_version:1,task_id,seq,attempt,occurred_at,type,payload}`。SQLite 为每 task 事务内分配单调递增正整数，从 1 开始，`(task_id,seq)` 唯一。JSON 类型是 Pydantic discriminated union；UI 未识别的新事件仍推进 cursor。所有回放事件与实时事件使用同一投影。

| event | payload（允许字段） |
| --- | --- |
| `task_queued` / `task_started` | generation / config_id、engine、profile |
| `node_started` / `node_completed` | node、invocation、节点回访编号，completed 另带 status、duration_ms、error_code |
| `tool_called` | tool、invocation、call_index、dispatch，记录调用时刻，无原始参数 |
| `retrieval_completed` | retrieval_id、config_id、eligible_count、candidate_count、delivered_count、duration_ms |
| `reranking_completed` | 同一 retrieval_id、ranker_id、device、candidate_count、duration_ms |
| `token_usage` | attempt/call 标识、charged_tokens、usage_known、可空 input_tokens/output_tokens，预算拒绝不伪造用量 |
| `task_retry_scheduled` | next_attempt、not_before、reason_code |
| `cancel_requested` / `task_cancelled` | reason_code，终态带 execution_certainty |
| `task_failed` / `task_completed` | 受控 error_code + execution_certainty 或 result_available + 相对结果地址 |

Worker 在节点/工具真实进入时发 start/call，在对应阶段返回时发 complete；reranking 事件只在 reranker 实际执行时写入，先于该次 retrieval 完成事件。每个节点迭代的 invocation 唯一，日志清单禁止 prompts、reasoning、完整 provider/tool payload、模型凭据、可识别本地路径和异常栈。公开事件允许来源 ID、计数与耗时。API 读取带类型的安全投影，不读取进程内 trace 缓冲。

- 浏览器使用支持自定义 header 的 Fetch stream，解析分块的 SSE（跨 chunk、CRLF、多行 data）。刷新可从 0 回放。重连以最后成功应用的 seq 发送 `Last-Event-ID`，此 header 优先于 `after`，按 `seq > cursor` 查询。负数/不安全整数 422，超过该任务当前 seq 返回 409。归档初期全量保留，若未来清理则整任务连同事件原子清除，返回 404。
- SSE 路由订阅 Redis 后补读 SQLite，之后唤醒即读，同时每隔 2 秒查漏。每批短查询取最多 100 条，发送前释放数据库读连接，Redis 断开不影响事件完整性。15 秒无事件发 `: heartbeat`，心跳无事件 ID，独立于 Worker 续租。禁缓存与代理缓冲。
- 终态先持久化事件与结果，再完成 SSE；收到终态的客户端停止重连。若 cursor 已到终态末端，服务完成空流，客户端查任务确认。对非终态异常断连指数退避（1–10 s，加 jitter），401/404/409 转入明确错误或重新选择任务。断连不取消。连接建立后查库失败则关闭流并让客户端重连补读；不发送未持久化的任务事件。

## 任务执行时序图

```mermaid
sequenceDiagram
    participant U as React Live
    participant A as FastAPI
    participant D as SQLite
    participant R as Redis
    participant W as Worker
    participant G as LangGraph
    U->>A: POST tasks + Bearer + Idempotency-Key
    A->>D: TX 创建 QUEUED、事件、幂等键、outbox
    D-->>A: COMMIT
    A-->>U: 202 + Location
    U->>A: GET events + Last-Event-ID
    A->>R: 订阅唤醒信号
    A->>D: SELECT events WHERE seq > cursor
    A-->>U: 回放已提交事件
    A->>R: Relay XADD task_id + generation
    R-->>W: XREADGROUP 或 XAUTOCLAIM
    W->>D: CAS 领取与租约，提交 task_started
    W->>G: 绑定截止时点与运行配置，执行图
    loop 节点、工具、检索及用量观测
        G-->>W: 安全事件投影
        W->>D: 租约检查后追加 seq 事件
        W->>R: COMMIT 后发布唤醒
        A->>D: 按 seq 查询
        A-->>U: SSE 事件
    end
    opt 用户请求取消
        U->>A: POST cancel
        A->>D: CAS 状态更新与事件
        A-->>U: 200 或 202
    end
    W->>D: TX 持久化终态和最终事件，成功时同时写结果
    W->>R: 发布唤醒并 XACK
    A->>D: 补读终态
    A-->>U: 终态事件、关闭流
    U->>A: GET result，仅 SUCCEEDED
    A-->>U: 200 TaskResult
```

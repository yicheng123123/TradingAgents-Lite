# BE0 后端架构与源码审计

审计基线为远端 `main` 的 `dccab6e3802dcba856ab933f92ba10ae98f91d3f`。V8 对照读取实验分支 `4b0fd6d86ccda02f2281b38483646764c030ba36`。当前 [GitHub Pages](https://yicheng123123.github.io/TradingAgents-Lite/) 继续提供静态研究工作台。BE0 只交付设计，真实 GLM 请求为 0。

配套文档为 [API 与任务时序](backend-api.md)、[状态机与恢复](backend-state-machine.md) 和 [BE1–BE7 实施计划](backend-implementation-plan.md)。

## 系统架构图

```mermaid
flowchart LR
    Pages["GitHub Pages · Replay"] --> Archives["静态实验与研究档案"]
    Browser["React · Live"] -->|"HTTPS / 同源 API"| API["FastAPI · 鉴权与任务接口"]
    API -->|"提交、取消、查询"| DB[("SQLite WAL · 任务 / 事件 / Checkpoint / Live 账本")]
    DB -->|"到期 outbox 行"| Relay["API 进程内 relay / sweeper"]
    Relay -->|"XADD task_id + generation"| Redis[("Redis · Streams / 限流 / 通知")]
    Redis -->|"消费者组"| Worker["独立 Worker · Asyncio 协调"]
    Worker -->|"租约、Checkpoint、结果和事件"| DB
    Worker -->|"提交后发布唤醒信号"| Redis
    DB -->|"按 seq 回读"| API
    Redis -->|"唤醒 SSE 读取"| API
    API -->|"SSE · 结构化执行事件"| Browser
    Worker -->|"单执行线程"| Graph["现有 LangGraph 与服务适配层"]
    Graph -->|"PIT 检索、经验召回"| Qdrant[("Qdrant Local · Worker 独占")]
    Graph -->|"进程内单例 / GPU 并发 1"| Ranker["本地 Reranker"]
    Graph -.->|"显式授权及预算后"| Provider["可选 GLM 接口"]
```

沿用一个 Python 仓库与统一领域模型。API 和 Worker 是同一个应用的两个进程，发布版本一起固定。FastAPI 处理 HTTP、SSE、relay 与定时扫描，Worker 承担图执行和索引所有权。Compose 首选一个 API、一个 Worker、一个 Redis。开发可用 Vite proxy，演示部署由同源 Web 入口提供 React 构建和 `/api/v1`。GitHub Pages 继续从现有工作流构建 Replay。

## 现有模块复用清单

下表来自基线源码。入口链接用于核对逻辑，服务契约在后续阶段落地。

| 模块 | 当前真实入口与调用关系 | BE 决策 |
| --- | --- | --- |
| LangGraph | [workflow.py](../tradingagents_lite/workflow.py#L207) 的 `build_workflow` 绑定 task view 和 backend。常规图是 prepare → analyst ↔ tools → trader → risk。A3 路由增加 Bull/Bear、adjudicate、verifier 以及回到 Trader 的受控修复。两条分支均调用 `graph.compile()`。 | 复用图和领域类型。加每次执行的上下文、事件观察器、预算与取消边界。 |
| 决策入口与角色 | [decision_profiles.py](../tradingagents_lite/decision_profiles.py#L115) 的 `predict_profile` 校验/解包冻结 packet，创建 DecisionBackend/DecisionRuntime，执行同步 `.invoke()`，归并 Decision、工具、Memory、Debate、用量。Analyst、Trader、Risk 是 [workflow.py](../tradingagents_lite/workflow.py) 内的节点，Risk 用规则输出 Decision。 | 保留原入口用于历史对比。适配层拆出可注入 backend 的构建/调用路径，复用 `unpack_inputs`，为 Live 添加 API 结果投影。 |
| Tool Calling | [workflow.py](../tradingagents_lite/workflow.py#L192) 的 `analyst_tool_turn` 限定调用轮次、数量和消息形状。`tools` 调用 [ToolRegistry.execute](../tradingagents_lite/tool_registry.py#L63) 校验 Pydantic 参数并调用受限视图。A3 可经 [MCPTransport.call](../tradingagents_lite/mcp_finance.py#L109) 调用；当前决策入口配置是 local。 | 直接复用本地注册表和验证规则。API 不接受工具名/地址，MCP 保持可测试的后续传输选项。 |
| Hybrid Retrieval | [Retriever._candidates / retrieve](../tradingagents_lite/rag.py#L72) 做 ticker、partition、eligible_ts、PIT 等级、文档版本过滤。R3 使用 BM25 + dense + RRF，R4 才追加交叉编码器。决策 [ProductionS3.search](../tradingagents_lite/decision_retrieval.py#L15) 各取 50，合并候选再重排并取前 5，`DecisionRag.search` 固定查询，C1 在 3,200 B 内选段并核验。 | BE4 复用已有决策 S3/C1 路径作为首选，固定 profile。FinanceBench 的 [answer_case](../tradingagents_lite/financebench.py#L501) 是另一条两轮 Agentic RAG 实验路径，不接任务 API。 |
| Reranker | [BGEReranker](../tradingagents_lite/local_reranker.py#L33) 返回分数与资源数据，适合 S3，使用固定权重哈希和分批。另有 CPU ONNX [LocalReranker](../tradingagents_lite/vectors.py#L124)，其 `score` 只返回分数列表，不能直接传给 S3。 | BE4 使用 BGE S3/C1。GPU 未就绪时只开放已验收的同 BGE CPU 配置或无 RAG 的 basic。变更配置须显式选择与标识。 |
| V8 LoRA | 主线 [lora-retrieval.tsx](../demo-web/src/lora-retrieval.tsx) 展示 V8 聚合归档。实验分支 [retrieval_v8_lora.py](https://github.com/yicheng123123/TradingAgents-Lite/blob/4b0fd6d86ccda02f2281b38483646764c030ba36/tradingagents_lite/retrieval_v8_lora.py) 使用已校验 Qwen 基座与 PEFT，并用 yes/no logit 差打分。[retrieval_v8_public_replay.py](https://github.com/yicheng123123/TradingAgents-Lite/blob/4b0fd6d86ccda02f2281b38483646764c030ba36/tradingagents_lite/retrieval_v8_public_replay.py) 对冻结 V7 候选重排，候选召回未重算。 | 历史实验。当前无 Worker 推理适配器，也无主线可构建权重包。验收独立的加载/索引/性能门后才添加另一项 capability。 |
| PIT 与 Risk | [decision_profiles.unpack_inputs](../tradingagents_lite/decision_profiles.py#L88) 检查 bar、文档和 XBRL 时点，限制封存 holdout。`A3Runtime.verify` 调用 [verify_proposal / verify_citations](../tradingagents_lite/verifier.py#L23) 检查上下文、版本哈希、时点和历史引用边界。Risk 在无有效提议或波动超限时可输出 hold。引用有效性不等于语义支持。 | 直接复用，服务仅接入显式登记的小型公开/合成 packet。先区分图异常兜底 hold 与通过校验的研究结论，再决定 API 任务终态。 |
| Memory | [MemoryStore](../tradingagents_lite/memory.py#L102) 在 SQLite 写 episode 版本，以同一 point ID 更新 Qdrant。可见性先检查 symbol、partition、arm 与成熟时点。`MemoryReplay.before` 推进结算并召回，`DecisionRuntime.recover_node` 在 Trader 前注入。 | 保留筛选、评分、`consistency/rebuild` 与压缩。服务先使用只读、固定的已成熟样例，通过 `before` 兼容适配器交付；现有 `MemoryReplay.pending` 在内存且要求截止时间递增，不能作为任意并发 Live 任务的全局状态。 |
| Provider 与 Token Budget | [ModelBackend._call](../tradingagents_lite/provider.py#L126) 是同步 OpenAI 兼容调用，先预约再实际/未知结算。[TokenBudget.reserve](../tradingagents_lite/token_budget.py#L176) 用 `BEGIN IMMEDIATE` 原子检查全局、阶段、experiment 上限。`settle_unknown` 保留预约扣账。`client_from_env` 关闭 SDK 重试。 | 复用预约公式、扣账及 provider 验证，新增独立 Live 账本、租约下预约、孤儿清算与权限检查。保留决策实现的 B2 phase 语义或在显式适配后换成服务 phase，尤其要处理 `DecisionBackend.a3_research` 的 phase 校验。任务 ID 映射为账本 experiment_id，保留统一全局/阶段上限。 |
| 结构化输出与 Harness | [StructuredOutput.generate](../tradingagents_lite/structured_output.py#L78) 在 Analyst、Trader 间共享一次结构修复，输出脱敏校验诊断。[A3Runtime.wrap / recover_node](../tradingagents_lite/agents.py#L124) 维护内存事件、步数与修复状态。部分验证失败有另一路修复，服务层仍需统一总调用上限。 | 复用结构、错误分类与修复，加入同步观察器和持久化投影。现有 hook 主要在节点完成后记录，`node_started` 必须在调用前真实发出。历史 Fault 页面演示独立于运行时。 |
| Checkpoint | [b1_v3._checkpoint](../tradingagents_lite/b1_v3.py#L126) 写入任务/变体结果哈希和账本摘要，[FinanceBench runner](../tradingagents_lite/financebench.py#L671) 对协议及计划做续跑校验。决策图没有设置 LangGraph checkpointer。 | 复用不可变输入、结果哈希、已完成跳过、恢复前账本核对的语义。服务新增 SQLite 持久化恢复边界。 |
| 现有 Streamlit 执行 | [research_ui.start_run](../tradingagents_lite/research_ui.py#L71) 从允许的数据集中创建运行目录，通过 `execute_experiment` 调用实验执行层，[terminal/archive.py](../tradingagents_lite/terminal/archive.py) 从文件读取公开或本地运行。 | 参考输入版本校验与回看流程。其本地执行和文件历史不具备 HTTP 多用户鉴权、任务租约或 SSE 语义。 |
| React / TypeScript | [main.tsx](../demo-web/src/main.tsx)、[routes.ts](../demo-web/src/routes.ts) 管理工作台入口；[decision-case.tsx](../demo-web/src/decision-case.tsx) 读公开运行投影，[replay.ts](../demo-web/src/replay.ts) 从固定资料驱动呈现。[Vite](../demo-web/vite.config.ts) 使用 Pages 仓库子路径。 | Live 单独 lazy route、HTTP client 与事件 reducer，复用 UI 组件和主题。Replay 线路、JSON 与 benchmark 页面保持原样。 |

## 存储、并发与运行边界

- **SQLite** 使用单机 Linux volume 上的 `live.sqlite`，API 和 Worker 各自使用独立连接。迁移由单一初始化进程执行。启用 WAL、foreign keys、逐连接有限 `busy_timeout` 与 `synchronous=FULL`。WAL 允许读写并行，写事务仍串行。状态变更、outbox、同批事件以短事务提交。SSE 每批取页即释放读快照。事务内禁止 Redis、provider、GPU 或长 I/O。使用 checkpoint 指标观察 WAL 增长；备份使用 SQLite backup，或停写并安全 checkpoint 后复制。数据库与 WAL 禁止放 UNC/NFS 或与 Windows 共用挂载。[SQLite WAL](https://sqlite.org/wal.html)
- **Redis** 用 Streams consumer group 做可重复投递的工作通知。API 进程内 relay 读取 SQLite outbox。API 与 Worker 的 wake-up Pub/Sub 只提示有新事件，SSE 用 SQLite `seq` 补齐。限流与在线 Worker 可用性可以用 Redis 短 TTL。任务租约和完成判定以 SQLite 为准。详见[状态机](backend-state-machine.md)。
- **Qdrant** 主线 `VectorStore` 在 [vectors.py](../tradingagents_lite/vectors.py#L149) 使用 `QdrantClient(path=...)` 并校验 embedding identity 文件。本机 client 源码 `local/qdrant_local.py` 使用独占非阻塞文件锁，第二个实例访问同一目录会报错。Worker 独占索引卷，多进程健康检查只读服务状态。用独立目录保存 Live 索引和 Memory 索引。启动导入只允许 Worker 进行，离线重建先停 Worker，禁止共享旧实验的可写路径。需要多 Worker 时再启用 Compose 的可选 Qdrant server profile，通过 VectorStore 适配连接并做查询/过滤一致性验证。
- **执行资源** FastAPI 使用 asyncio 处理连接与 Redis，SQLite 批量短查询使用有界线程或 async 包装。Worker 有单独 asyncio 控制循环、一个执行线程和独立短事务连接用于心跳。图、OpenAI 同步 I/O、Qdrant Local、CPU 预处理和模型推理在执行线程内。索引、encoder 与 ranker 在 Worker 进程启动时创建一次，模型资产只读、无自动联网下载。GPU 并发为 1，并限制候选/序列长度，不在同一 GPU 同时常驻两份 reranker。数据库 Readiness、硬截止和外部调用 timeout 的顺序见[状态机](backend-state-machine.md)。
- **预算** Live 用独立数据库中的 `token_attempts` 表与统一配置。每任务用固定额度（如 30,000 tokens），单实例全局和阶段额度由操作员显式设定，额度缺失时拒绝真实 provider。任务、租约与预约 gate 在同一 SQLite 写事务完成，再在事务外发送。实报用量可能超过估算，记录实际扣账并禁止后续预约。超时、崩溃和缺失用量都保留保守扣账。历史账本不迁移、不重置。
- **回放与 Live** Live 仅在独立路由挂载任务/流式 client。明确显示 `Live · deterministic` 或 `Live · GLM` 及当前配置 ID，历史结果继续用现有 Replay 标记。API 不可用时展示不可用并允许重连，用户主动切换才进入 Replay。
- **暴露面** 默认 loopback 或 HTTPS 反向代理同源访问。服务端核验 owner 与 scope，worker 重新检查 profile 权限、fixture manifest、预算和出网开关。公网匿名仅可读取探活/能力摘要，真实调用具备身份、`provider:run` scope、服务端开关与可用额度。Bearer 令牌只在浏览器内存，GLM key 只进入 Worker 的 secret 目录。任务请求不接受用户指定模型、URL、任意文件或 shell。限制大小和 SSE 连接数；关闭代理缓冲，限长日志及参数。工具输出作为证据数据，浏览器按文本渲染，证据链接使用源目录允许的 HTTPS 域名。

## RTX 4060 Laptop 8 GB 与 V8 接入门

本机只读设备查询显示 `RTX 4060 Laptop GPU / 8188 MiB`。BE4 先接入 S3/C1、固定版本 BGE 与现有 BGE-small embedding。本机实验目录存在约 2.27 GB 的 BGE 权重文件，文件大小仅用于容量规划；仍需在 Worker 加载前核验哈希与依赖。用公开小样例检查模型身份、PIT、请求字节、整链延迟和内存峰值。CPU 可先开发；BGE 或索引缺失时标记 RAG capability 不可用，basic 仍运行。归档的与实时的指标分开呈现。

V8 基座为 Qwen3-Reranker-0.6B，revision `e61197ed45024b0ed8a2d74b80b4d909f1255473`。实验 worktree 中基座权重文件约 1.19 GB，PEFT adapter 约 18.38 MB，adapter manifest 明确未提交权重。归档使用 CUDA 12.6、Torch cu126、Transformers、PEFT、fp16、2,048 token、batch=1、unmerged。合并 adapter 与 batch=2 均未通过排序一致性门。归档合成探针峰值约 1.38 GB allocated，实际公开回放未测峰值，forward-only p50 约 13.1 s、p95 约 16.2 s，均不含检索、tokenize 和组装。来源为[资源归档](https://github.com/yicheng123123/TradingAgents-Lite/blob/4b0fd6d86ccda02f2281b38483646764c030ba36/results/a1-v8-lora-reranker/resource-profile.json)与[权重清单](https://github.com/yicheng123123/TradingAgents-Lite/blob/4b0fd6d86ccda02f2281b38483646764c030ba36/results/a1-v8-lora-reranker/adapter-manifest.json)。

未来启用前要固定 base/adapter/tokenizer/候选构建与协议版本，离线验哈希，确认机器冷启/热启动、含检索的尾延迟、整进程峰值、显存余量与超时退出。用合成/小型公开夹具验证同配置排序；候选发生变化必须作为另一配置披露。权重不进 Git 或网页。本轮没有加载模型或复跑实验。

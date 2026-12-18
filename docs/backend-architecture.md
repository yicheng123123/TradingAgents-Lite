# BE0 后端架构与源码审计

审计基线为远端 `main` 的 `dccab6e3802dcba856ab933f92ba10ae98f91d3f`。V8 对照读取实验分支 `4b0fd6d86ccda02f2281b38483646764c030ba36`。当前 [GitHub Pages](https://yicheng123123.github.io/TradingAgents-Lite/) 继续提供静态研究工作台。本修订基于 BE0 提交 `ab2b4df`。V8 LoRA 是正式集成范围，Quality Mode 是面试主推配置。BE0 交付设计，真实 GLM 请求为 0。

配套文档为 [API 与任务时序](backend-api.md)、[状态机与恢复](backend-state-machine.md) 和 [BE1–BE7 实施计划](backend-implementation-plan.md)。

## 系统架构图

```mermaid
flowchart LR
    Pages["GitHub Pages · Replay"] --> Archives["静态实验与研究档案"]
    Browser["React · Live"] -->|"HTTPS / 同源 API"| API["FastAPI · 鉴权与任务接口"]
    API -->|"提交、取消、查询"| DB[("SQLite WAL · 任务 / 事件 / Checkpoint / Live 账本")]
    DB -->|"到期 outbox 行"| Relay["API 进程内 relay / sweeper"]
    Relay -->|"XADD task_id + generation"| Redis[("Redis · Streams / 限流 / 通知")]
    Redis -->|"消费者组"| Worker["Agent Worker · Asyncio 协调"]
    Worker -->|"租约、Checkpoint、结果和事件"| DB
    Worker -->|"提交后发布唤醒信号"| Redis
    DB -->|"按 seq 回读"| API
    Redis -->|"唤醒 SSE 读取"| API
    API -->|"SSE · 结构化执行事件"| Browser
    Worker -->|"单执行线程"| Graph["现有 LangGraph 与服务适配层"]
    Graph -->|"PIT 检索、经验召回"| Qdrant[("Qdrant Local · Worker 独占")]
    Graph -->|"fast_s3"| Fast["S3 / BGE · CPU → C1"]
    Graph -->|"quality_v8"| Quality["V7 P4 / 100 · Live 候选"]
    Quality -->|"Unix Socket · 有界队列"| GPU["专属 GPU Worker · Qwen + Pilot LoRA"]
    GPU -->|"有序分数与资源用量"| Quality
    Quality --> C1["Top-5 溯源证据 → C1"]
    C1 --> Graph
    Graph -.->|"显式授权及预算后"| Provider["可选 GLM 接口"]
```

沿用一个 Python 仓库与统一领域模型。FastAPI 处理 HTTP、SSE、relay 与定时扫描，Agent Worker 承担图执行和索引所有权，一个专属 GPU Worker 负责 V8 排序。三个进程从同一个 Python 仓库构建和发布。最终演示 Compose 启动 API、Agent Worker、GPU Worker 和 Redis。开发可用 Vite proxy，演示部署由同源 Web 入口提供 React 构建和 `/api/v1`。GitHub Pages 继续从现有工作流构建 Replay。

## 现有模块复用清单

下表来自基线源码。入口链接用于核对逻辑，服务契约在后续阶段落地。

| 模块 | 当前真实入口与调用关系 | BE 决策 |
| --- | --- | --- |
| LangGraph | [workflow.py](../tradingagents_lite/workflow.py#L207) 的 `build_workflow` 绑定 task view 和 backend。常规图是 prepare → analyst ↔ tools → trader → risk。A3 路由增加 Bull/Bear、adjudicate、verifier 以及回到 Trader 的受控修复。两条分支均调用 `graph.compile()`。 | 复用图和领域类型。加每次执行的上下文、事件观察器、预算与取消边界。 |
| 决策入口与角色 | [decision_profiles.py](../tradingagents_lite/decision_profiles.py#L115) 的 `predict_profile` 校验/解包冻结 packet，创建 DecisionBackend/DecisionRuntime，执行同步 `.invoke()`，归并 Decision、工具、Memory、Debate、用量。Analyst、Trader、Risk 是 [workflow.py](../tradingagents_lite/workflow.py) 内的节点，Risk 用规则输出 Decision。 | 保留原入口用于历史对比。适配层拆出可注入 backend 的构建/调用路径，复用 `unpack_inputs`，为 Live 添加 API 结果投影。 |
| Tool Calling | [workflow.py](../tradingagents_lite/workflow.py#L192) 的 `analyst_tool_turn` 限定调用轮次、数量和消息形状。`tools` 调用 [ToolRegistry.execute](../tradingagents_lite/tool_registry.py#L63) 校验 Pydantic 参数并调用受限视图。A3 可经 [MCPTransport.call](../tradingagents_lite/mcp_finance.py#L109) 调用；当前决策入口配置是 local。 | 直接复用本地注册表和验证规则。API 不接受工具名/地址，MCP 保持可测试的后续传输选项。 |
| Hybrid Retrieval | [Retriever._candidates / retrieve](../tradingagents_lite/rag.py#L72) 做 ticker、partition、eligible_ts、PIT 等级、文档版本过滤。R3 使用 BM25 + dense + RRF，R4 才追加交叉编码器。决策 [ProductionS3.search](../tradingagents_lite/decision_retrieval.py#L15) 各取 50，合并候选再重排并取前 5，`DecisionRag.search` 固定查询，C1 在 3,200 B 内选段并核验。 | BE4 复用已有决策 S3/C1 路径作为 Fast Mode，并迁移 V7 P4 候选构建作为 Quality Mode。FinanceBench 的 [answer_case](../tradingagents_lite/financebench.py#L501) 是另一条两轮 Agentic RAG 实验路径，不接任务 API。 |
| Reranker | [BGEReranker](../tradingagents_lite/local_reranker.py#L33) 返回分数与资源数据，适合 S3，使用固定权重哈希和分批。另有 CPU ONNX [LocalReranker](../tradingagents_lite/vectors.py#L124)，其 `score` 只返回分数列表，不能直接传给 S3。 | Fast Mode 使用已验收的 BGE CPU 配置，GPU 专属 V8。Quality Mode 依赖 CUDA 与指定 LoRA，缺失时标记该模式不可用。 |
| V8 LoRA | 主线 [lora-retrieval.tsx](../demo-web/src/lora-retrieval.tsx) 展示 V8 聚合归档。实验分支 [retrieval_v8_lora.py](https://github.com/yicheng123123/TradingAgents-Lite/blob/4b0fd6d86ccda02f2281b38483646764c030ba36/tradingagents_lite/retrieval_v8_lora.py) 使用已校验 Qwen 基座与 PEFT，并用 yes/no logit 差打分。[retrieval_v8_public_replay.py](https://github.com/yicheng123123/TradingAgents-Lite/blob/4b0fd6d86ccda02f2281b38483646764c030ba36/tradingagents_lite/retrieval_v8_public_replay.py) 对冻结 V7 候选重排，候选召回未重算。 | BE4 必须迁移 V7 候选链与 V8 推理至 Quality Mode，BE7 两种模式均需交付。源码、权重及索引版本需独立登记。具体迁移与验收见下文。 |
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
- **执行资源** FastAPI 使用 asyncio 处理连接与 Redis，SQLite 批量短查询使用有界线程或 async 包装。Agent Worker 有独立 asyncio 控制循环和短事务连接负责心跳，同步图、OpenAI I/O、Qdrant Local、CPU embedding 与 Fast 排序走有界执行线程。Quality 排序交给独立 GPU Worker，协调循环继续处理取消和租约。数据库 Readiness、硬截止和外部调用 timeout 的顺序见[状态机](backend-state-machine.md)。
- **预算** Live 用独立数据库中的 `token_attempts` 表与统一配置。每任务用固定额度（如 30,000 tokens），单实例全局和阶段额度由操作员显式设定，额度缺失时拒绝真实 provider。任务、租约与预约 gate 在同一 SQLite 写事务完成，再在事务外发送。实报用量可能超过估算，记录实际扣账并禁止后续预约。超时、崩溃和缺失用量都保留保守扣账。历史账本不迁移、不重置。
- **回放与 Live** Live 仅在独立路由挂载任务/流式 client。明确显示 `Live · deterministic` 或 `Live · GLM`、Fast / Quality 及当前配置 ID，历史结果继续用现有 Replay 标记。API 不可用时展示不可用并允许重连，用户主动切换才进入 Replay。
- **暴露面** 默认 loopback 或 HTTPS 反向代理同源访问。服务端核验 owner 与 scope，worker 重新检查 profile 权限、fixture manifest、预算和出网开关。公网匿名仅可读取探活/能力摘要，真实调用具备身份、`provider:run` scope、服务端开关与可用额度。Bearer 令牌只在浏览器内存，GLM key 只进入 Worker 的 secret 目录。任务请求不接受用户指定模型、URL、任意文件或 shell。限制大小和 SSE 连接数；关闭代理缓冲，限长日志及参数。工具输出作为证据数据，浏览器按文本渲染，证据链接使用源目录允许的 HTTPS 域名。

## 双模式检索与 V7/V8 迁移

两种模式都从当次已登记的研究案例读取 ticker、PIT 截止、partition 与 corpus version。首版共用决策固定查询，以便比较检索路径；测试历史排序等价时从冻结输入读取当时的原始查询。Live 检索在 Analyst 开始前通过现有 `ToolRegistry` 预取。C1 产物进入实际图上下文，随后由 Trader、Verifier 和 Risk Manager 处理。

- **Fast Mode / `fast_s3`**：Live Chunk 索引 → 主线 S3 BM25 Top-50 与 BGE-small dense Top-50 → chunk ID 并集 → 固定版 BGE reranker（CPU）→ 取前五 → 主线 C1 证据选择、来源验证和预算装入。
- **Quality Mode / `quality_v8`**：独立 Live Chunk、Page、Table 索引按时点和版本筛选 → V7 P4-hybrid/100 → 页级 packet / R3-joint → V8 LoRA 打分 → 稳定取前五页、各返回首个真实引用片段 → C1 选择与验证。该配置是面试默认推荐项。模型不健康时选择保持可见并附原因，用户可明确改选 Fast。

```mermaid
flowchart LR
    Input["Live case · 查询 / ticker / PIT"] --> Gate["来源清单与时点筛选"]
    Gate -->|"fast_s3"| S3["Chunk · BM25 + Dense · 并集"]
    S3 --> BGE["BGE CPU · Top-5 Chunk"]
    Gate -->|"quality_v8"| P4["P1 Chunk + P2 Page + P3 Table · P4 RRF / 100"]
    P4 --> Packet["按页组织 · R3-joint"]
    Packet --> Lora["V8 GPU Worker · yes − no · batch 1"]
    Lora --> Top["Top-5 页 · 每页首个真实片段"]
    BGE --> C1["C1 · 核验证据并装入 3,200 B"]
    Top --> C1
    C1 --> Analyst["Analyst → Trader → Verifier / Risk"]
```

| 固定来源与符号 | 迁移内容及边界 |
| --- | --- |
| V7 `retrieval_v7_index.py` 的 `_read_document`、`build_structured`、`Catalog.candidates` | P1 是原始 chunk 与词法/向量视图。P2 用 PDFium 提取整页；P3 将 V6 结构提取的表头、行及列绑定原文（最多 8 个按原规则排序的单位）和页正文组成页级视图。复用原文 span 与 hash，重做 manifest 驱动的 Live 构建，不引用 V3/V4/V6 实验目录常量。 |
| V6 `retrieval_v6/structure.py` 的 `positioned_lines/source_units/extract_doc`；`retrieval_v6/engine.py` 的 `scope/Search.lexical/Search.dense` | 提取 table/row source span 与绑定，使用验证过的 source locators。复用 BM25 与 float32 精确点积、确定性排序，显式传入 cutoff 和 partition。禁止使用实验全局截止、只按公司缓存过滤结果，禁止解析历史 Qdrant SQLite 中的 pickle 作为线上导入。 |
| V7 `retrieval_v7_rank.py` 的 `POOL_CHANNELS/select_pages/packet/paired_text` | P4 的 8 路为 P1 BM25/M3/legacy Small、P2 BM25/M3/Qwen、P3 BM25/M3。各路候选先按页去重，以等权 RRF `1/(60+rank)` 融合，按分数降序和 page key 次序选至多 100 页。每页收集至多两个合法 P1 chunk，缺失时用可溯源的页文本片段（至多 220 词）。选一个结构单元用于 Table Excerpt。按 `FILING / CHUNK / [TABLE EXCERPT] / PAGE` 原来的顺序和换行生成 joint 文本。部署输入完整保留 `page / chunks / text` 和 row 顺序，序列化参考 V8 `capture_v7_inputs/encoded`。 |
| V7 `retrieval_v7_models.Qwen`；V8 `retrieval_v8_lora.input_ids/yes_no_scores/last_effective_hidden` | 用 V7 的 generic instruction、PREFIX / SUFFIX，保留 tokenizer 左 padding 和 2,048 token 截断预算，严格复用原 token 拼接和 yes/no token ID。使用未合并的已训练 adapter、fp16、SDPA、batch 1、eval 和 inference_mode。以最后有效 token 的 hidden state 计算 yes/no 两行 logits，转 float32 后计算 `yes - no`，排序键为 `(-score, input_row_index)`，每页返第一个原文 chunk。 |
| V8 `retrieval_v8_public_replay.py`、V7/V8 freeze 与 public predictions | 作为输入、资产、logit、稳定排序的预期来源。提取纯函数、配置校验和结果规则用于部署。同一 scorer 独立于历史 CLI。历史实验 runner 还验证私有训练文件，服务与部署回归不调用该 runner，不需要训练、私有 Gold 或封存结果。 |
| 主线 `decision_retrieval.select_evidence`、`context_selection` 与 `verifier` | 前五名记录为 rerank Top-5，对 P1 或可追溯页片段构造合法 evidence。C1 按相关段和预算压缩，输出可少于五条，同时保留候选 rank 和交付状态。页级拼接文本及表格合成视图只作排序输入。C1 交付前和 Trader 出提议后均检查引文时点、分区、文档版本和哈希。 |

源码锚点：[V7 Index](https://github.com/yicheng123123/TradingAgents-Lite/blob/3c9b9f26db28a92e35a6e2ac7bcaf92e99caf64c/tradingagents_lite/retrieval_v7_index.py)、[V7 Rank](https://github.com/yicheng123123/TradingAgents-Lite/blob/3c9b9f26db28a92e35a6e2ac7bcaf92e99caf64c/tradingagents_lite/retrieval_v7_rank.py)、[V6 Layout](https://github.com/yicheng123123/TradingAgents-Lite/blob/4b0fd6d86ccda02f2281b38483646764c030ba36/tradingagents_lite/retrieval_v6/structure.py)、[V8 序列化入口](https://github.com/yicheng123123/TradingAgents-Lite/blob/4b0fd6d86ccda02f2281b38483646764c030ba36/tradingagents_lite/retrieval_v8.py)。

### Live 索引与 PIT

- Agent Worker 独占 Live 的 Qdrant collections/只读索引快照；GPU Worker 只接收当前检索按融合次序组织的候选输入，不打开 Qdrant 或评测缓存。按 granularity + encoder + corpus version 固定 collection 或向量视图，使用真实原始 SEC 材料及 manifest 重新构建 Live 索引。表格和 Page 至少准备一组可定位的普通金融 PDF，Fast 仍可使用其它符合方案的公开材料。一个 doc version 必须在 Chunk、Page、Table 间一致。Freeze fixture 只挂载到验收命令，运行服务镜像不挂载 FinanceBench 候选文件。
- 把 V7 scope 的公司/时点限制显式化。Live 缓存键含 corpus/index revision、ticker、partition、cutoff、PIT policy。先确定文档版本和合法 locators，再计算每路分数。V7 原实验的 page key 为 `(document_id,page)`；Live 通过先选唯一 version 确保无碰撞。回查 accession/URL、raw hash、version_id、source offsets/span hash，确认同一页的 table/chunk 归属准确。缺少证据来源时拒绝该候选；配置、资产或索引损坏阻止该模式进入 ready。
- P4 整条链保持真实且可审计。Live 建索引和查询都使用对应通道的实际 encoder，不能用同一个 embedding 冒充不同通道。保留 V7 对 P1 legacy ONNX Small 和 P2 official Small 的区分，尽管 P4 最终只使用 Small P1。用 Qdrant 的合规 payload 及冻结向量，按 V7 float32 精确打分确保稳定排序，少量资料无需引入 ANN；服务引入 Qdrant server 时另验排序与过滤。C1 的 `select_evidence` 仅处理最终选中的原文，而非用于生成排序成绩。
- 历史 **75.93% Page Recall@5** 来自 FinanceBench 公开 99 题：复用冻结 V7 P4-hybrid/100 **候选和输入顺序**，用冻结 V8 LoRA 路径重排并按原协议计分。该回放没有重跑候选检索，未测 Live 动态索引和 C1 最终送达，禁止作为新服务指标。[历史冻结协议](https://github.com/yicheng123123/TradingAgents-Lite/blob/4b0fd6d86ccda02f2281b38483646764c030ba36/results/a1-v8-lora-reranker/public-replay-freeze.json)

## 专属 GPU Worker 与资产清单

- **进程与队列**：Agent Worker 用仅容器内共享的 Unix socket 将 task_id、attempt、fence、retrieval_id、输入 digest 和受限候选交给 GPU Worker。无公开 GPU HTTP 端口。单 CUDA 槽、最多 2 个待执行作业，按 FIFO，超出返回 `gpu_queue_full`。一个作业从开始到结束只使用一个 LoRA 实例，按候选逐条（batch 1）执行。约束候选 ≤100、每条输入 ≤2,048 tokens，并限制 IPC 总字节/字段长度。XADD 任务队列与在 GPU 等待的短期作业队列各自独立。API 和 Agent Worker 都不加载 Qwen reranker。
- **取消、监控和发布**：IPC 控制循环可以丢弃尚未出队的作业，或阻止运行中作业发下一条候选。不抢占已发出的 CUDA kernel。占用槽直到同步完成；卡死后用监督器终止 GPU Worker，确认进程退出再重启和重新做 readiness。GPU Worker 只返回候选分数、身份和指标。Agent Worker 校验 lease/fence 再持久化事件。分别采集 task 排队、GPU 作业排队、tokenize、CUDA 同步 forward、整段检索时间、`max_memory_allocated` 与 `max_memory_reserved`。Agent Worker 上报最新健康状态，GPU readiness 过期拒绝 Quality。
- **资产与兼容性**：Qwen3-Reranker-0.6B Base revision `e61197ed45024b0ed8a2d74b80b4d909f1255473`；base SHA256 `27cd75a405b9c1b46b59abfd88aaa209e6fed2a1972cde9b70e7659537c5e65b`。Pilot `adapter_model.safetensors` SHA256 `476a63b479de9ec5140417db1ae0f8cab06ab352cbdac5fe647cba549bc6ded0`，`adapter_config.json` SHA256 `b3f15d28cf95d56c0460ba02e6406a12767ed52fcde138e4159659ec54c58ca9`。其余基座、tokenizer、配置文件使用冻结协议的 `v7_model_file_hashes` 全量校验。本轮核对了清单列出的 12 个本地 Base 文件，以及 adapter 权重和配置，均与冻结哈希一致。冻结推理环境记录为 PyTorch 2.14.0+cu126、Transformers 5.24.0、PEFT 0.22.0、Accelerate 1.14.0、CUDA 12.6。CUDA 依赖未进原项目 lock，需要独立锁、驱动兼容预检和显式只读挂载。禁止每任务重载、自动下载、merge、batch >1 或 KV Cache / prefix reuse。
- **检索构建依赖**：Python 3.12、pypdfium2（Page）、pypdf 的 layout 模式（V6 表格行）、NumPy、Qdrant client、P1 的 legacy BGE-small ONNX 权重/tokenizer、BGE-M3（revision `5617a9f61b028005a4858fdac845db406aefb181`）及 Qwen3-Embedding-0.6B。版本与哈希以 [V7 freeze](https://github.com/yicheng123123/TradingAgents-Lite/blob/3c9b9f26db28a92e35a6e2ac7bcaf92e99caf64c/results/a1-v7-page-ranking/freeze.json) 的 `legacy_small / frozen_m3 / weights` 为基线。Fast 另需 `BAAI/bge-reranker-v2-m3` 与主线 BGE-small，使用各自固定 manifest。Live 计划使用 CPU encoder，将 GPU 留给常驻 reranker。原 V7 Qwen embedding 固定 CUDA fp16，M3 CPU 则用 fp32，CPU 迁移必须用公开小样例比对通道/候选排序并记录精度与 device。若失败，优先修复算子/模板差异；备选是在同一 GPU Worker 串行调度经过资源验收的 embedding 任务，保留 V8 常驻并验证显存门槛。任何实质通道或精度变化都要重新通过部署协议，禁止静默省略通道。
- **容量证据**：RTX 4060 Laptop 当前报告 8,188 MiB，base 文件约 1.19 GB、adapter 18.38 MB。历史合成探针约 1.38 GB allocated；公开回放未测显存峰值，forward-only p50 约 13.1 s、p95 约 16.2 s。部署必须实测整进程、系统、连续任务与取消用量；计划门槛见 [验收协议](backend-implementation-plan.md#quality-mode-部署验收协议)。显存或排序失败时 Quality 保持不可用，保留定位与修复记录。正式交付以通过 Quality 模式验收为准。[V8 资源记录](https://github.com/yicheng123123/TradingAgents-Lite/blob/4b0fd6d86ccda02f2281b38483646764c030ba36/results/a1-v8-lora-reranker/resource-profile.json)

# BE0–BE7 实施与验收计划

BE0 完成基线审计、设计文档和独立 worktree 准备。后续只在 `feature/backend-service` 进行。以一个人能讲清、能离线演示、能复现故障处理为验收目标。单机、一个 Agent Worker、一个专属 GPU Worker、有限公开案例。Fast Mode 和 Quality Mode 均为正式交付，Quality 是面试主推配置。现有 Replay 的页面、归档、实验指标与路由构成回归约束。所有阶段的自动验收都可在无 GLM key 下完成，不运行 FinanceBench、Private Test 或 V3 Holdout，不训练模型。

| 阶段 | 交付 | 验收及完成边界 |
| --- | --- | --- |
| **BE1 · 任务 API 与存储** | FastAPI application factory，用 Pydantic v2 定义 API v1 契约，本地 SQLite schema/migrations，fixture manifest、owner/auth 策略、持久化任务、幂等键、outbox、查询/取消/health/capabilities，以及不可变的 retrieval_profile 与 manifest 绑定。先使用测试 worker stub 控制状态，未就绪的 Live 配置返回能力状态。 | 建库与重复迁移安全。并发同键同体只创建一行和一个 outbox，冲突体返回 409。跨 owner 查询/取消/事件授权拒绝。无 key 启动，provider 不可用，浏览器请求无法传入任意 ticker/date/路径/URL。 |
| **BE2 · Redis 与 Graph Worker** | Redis Streams consumer group、outbox relay、单 Worker、`RunContext` 与同步执行线程、deterministic backend、事件观察器。采用现有图与 PIT 真实校验，用少量合规 packet 驱动真实工具与结构化状态转换。 | 从提交到成功查询结果走完整链路；事件来自本次执行（用 task_id/attempt 与节点检查核对）。API 可在长任务期间响应 health/status，确定性配置 provider_attempts=0，日志和事件无原始凭据/回答。 |
| **BE3 · 可靠性、Checkpoint 与 SSE** | CAS 租约和 fence、续租、sweeper、任务级 Checkpoint、取消和有限重排；SSE cursor、回放、连接恢复；引入 clock/fault hooks。 | 模拟 DB commit 后断点、Redis 再发、ACK 前崩溃、过期 lease 迟写、完成对取消、Provider 状态不明和重连。终态不重复，事件 seq 连续，失败有记录。中途丢连接再连，从最后一条接续到终态。SSE 无数据时有心跳，Redis Pub/Sub 丢信号仍能补齐。 |
| **BE4 · 双模式检索与 GPU** | 先接 Fast S3/C1；迁移 V6/V7 Chunk、Page、Table、八路 BM25/Dense、P4/100 与 R3-joint 序列化；实现真实 Live 索引、专属 GPU Worker、已训练 V8 adapter、Top-5 与 C1。可附加只读成熟 Memory 与条件 Debate。 | 两种检索模式都真实执行。Quality 完成下方冻结样本、索引/PIT、显存稳定性、单实例加载和 Mock Graph 验收。V8 故障明确返回不可用，Fast 仍可显式选择。Memory 接入按旧有 PIT/预算语义验收。 |
| **BE5 · 受控 Provider 与预算** | 可插拔 OpenAI 兼容 transport、Live TokenBudget 作用域、原子预约 gate、未知账本对账、API 限流与 scope、配置 gate。 | 全部用本地受控 fake transport 走真实 HTTP 分支，验证预约先于发送、并发额度锁、过量实报停后续、超时保守扣账、崩溃不重发和密钥脱敏。公网匿名和未授权账户真实请求数为零。启用 GLM 需环境开关、权限和额度齐备，后续任何付费 smoke 单独安排。 |
| **BE6 · React Live Mode** | 工作台增加独立 Live 子路由，复用现有布局、主题、卡片与表格。呈现连接状态、提交、队列、实时事件、取消、结果与任务历史。提供 Fast / Quality 开关，Quality 优先推荐。展示各通道候选、页级池、模型和 Adapter、Top-5、耗时、C1 体积与 Tokens。生成稳定 API 类型与双语状态文案。 | Replay 在纯静态 Pages 可打开和导航，完全独立于 API。Live 在服务断开时清楚显示不可用/重连，保留可见的已接收事件。刷新或重进同任务支持序号恢复，UI 不串任务、无重复条目，取消和终态按结果显示。Quality 不可用时说明原因，无自动降级。 |
| **BE7 · Compose 与演示包** | 单机 Compose，`api`、`worker`、`gpu-reranker`、`redis`。Agent Worker 独占 Qdrant Local 卷，GPU Worker 独占 CUDA 和模型挂载。提供迁移、健康监测、重启、数据备份与清理文档，公开样例导入说明和演示脚本。发布代码依赖锁/资产校验，GPU 配置用显式 Compose profile 与模型挂载启动，面试验收启用该 profile。 | 从干净主机状态装载公开小样例，离线运行成功/取消/重启恢复三条演示，检查 Playwright 的 Replay/Live 路径与 provider egress 为零。记录实际 p50/p95、队列延迟、请求数、Token 记账和 GPU 峰值及测量范围。两种模式的已验收配置都须进入演示，Quality 未通过则 BE7 未完成。 |

建议进度为 BE1–BE2 先完成可展示的异步任务，再做 BE3，之后 BE4–BE5、最后 BE6–BE7。BE6 的界面协议可用 BE3 确定性链路联调，GPU 环境和 GLM 凭据不会阻塞前端。BE4 把 Quality 列为必经关键路径。设计期间可并行开发 UI，交付版本必须有可运行的 Quality。若部署能力受阻，保留失败证据并修复后重走原验收门槛。

## 修改范围

- 后续服务代码建议放在 `tradingagents_lite/service/`，按 `api`、`contracts`、`repository`、`queue`、`worker`、`graph_adapter`、`events` 组织。使用一套模型和错误枚举，避免重写研究领域对象。
- 原有调试入口和评测 CLI 保留其固定流程。服务的固定输入、模型目录与 SQLite 文件使用 Live 目录；公开提交不访问被封存的评测 task 和秘密索引。
- FastAPI / Redis client、迁移与服务运行依赖进入服务可选依赖组。CUDA Torch、Transformers、PEFT、Accelerate 固定在 GPU Worker 环境中；Agent Worker 按 Live 候选管线需要安装 CPU 版 encoder 依赖。API 不包含模型运行时。只有确实需要多个 Worker 时再引入远程 Qdrant 服务，仍处于同 Compose 项目内。

## 故障验收样例

1. **提交后 API 崩溃**：事务提交后杀 API，启动后 relay 追回 outbox。相同 key 一直对应同一任务。
2. **已提交终态但未 ACK**：重投已成功任务，模型与 Graph 不再次运行。GET result 返回原先已校验结果。
3. **运行中 Worker 丢失**：本地可重复任务允许重跑一次。旧 fence 心跳、事件和最终结果写入被拒绝。已预约且可能发送的 provider 请求进入未知分支，保守扣账，无自动重发。
4. **取消与成功交叉**：构造两个事务竞态，任何一种提交顺序都只能出现一个终态。取消后继续结算在途用量，UI 不输出成功结果。
5. **断线和 Redis 丢通知**：浏览器关闭 SSE 但 Worker 继续执行；重连拿到缺失区间。丢失 Redis 通知仍靠 SQL 分页得到同样事件顺序。
6. **不合法的证据与资源枯竭**：注入未来 bar、错误分区、缺失证据或预算耗尽，校验拒绝或失败终态，无未验证结果。第二个进程无法共享本地 Qdrant 目录；GPU 压测期间挂起操作仍不阻塞 API。
7. **有据可讲**：用 3–5 分钟实演提交 → 真实节点/工具事件 → 取消或恢复 → 可追溯结果；用归档入口另行展示历史实验结果，不将公开 benchmark 分数解释为本次在线测量。

## Quality Mode 部署验收协议

在 BE4 冻结一份 `quality-acceptance-manifest`，提前记录样本 ID、输入与预期输出 SHA、模型/adapter/工具链/设备版本、数值阈值、计时边界和两类语料目录。回归只访问公共冻结输入、已公开的 predictions、合成数据及普通合规金融资料。验收用独立目录和临时账本。禁止调用原实验训练/打分命令、读取私有训练输入/Gold、Holdout 或发起真实 GLM 请求。

| 验收项目 | 通过标准 |
| --- | --- |
| **资产与依赖** | GPU Worker 启动前逐文件校验 base/tokenizer、revision 文件、adapter 权重/配置及依赖 lock。确认 PEFT 处于 eval、冻结、未合并，dtype=fp16、SDPA、batch=1、`use_cache=False`、长度上限 2,048。对故意破坏的资产拒绝 readiness。 |
| **V7 候选与输入文本** | 小型公开/合成目录覆盖 P1/P2/P3 八路，记录每路候选 ID 与数量、合并页 key、Table Excerpt、排序与 tie-break。CPU embedding 适配以少量样本对照原实现的 encoder 输出和候选集及顺序。若发生差异，检查 tokenizer、指令前缀、归一化、精度、向量列对齐与 PIT 过滤。另对冻结公开样本核验 `id/query/rows` 的 canonical JSON SHA、页顺序、原始 chunks、joint 文本文字/换行及 token ID 序列。JSON 采用原 V8 `encoded` 行为，计算单题 digest 时不含行末 LF。 |
| **Logit 与 Top-5** | 使用下方固定的 5 个公开查询，覆盖 Table Excerpt、2,048 token 长输入、满候选池、较短候选池和 Top-5 边界接近的样本。每题按完整候选顺序比对 predictions 的 `candidate_scores`，均需有限，逐项最大绝对差 ≤0.10。所有样本的 Top-5 有序页 key 与首个源 chunk ID 必须完全一致。同一配置重复执行排序一致。用合成等分用例检查稳定的输入位置 tie-break。初值 0.10 取自归档 V8 v2 preflight 的最大 logit margin 差阈值，Top-5 独立硬门，不使用相近分数掩盖位次变化。 |
| **显存、延迟与加载** | 在 RTX 4060 Laptop 8 GB 上记录冷启与热运行。面试 Compose 整栈运行下，峰值 GPU Worker reserved ≤6 GiB、整卡峰值 ≤7 GiB，保留约 1 GiB 余量。热身后连续 10 个满负载请求，记录已同步的 allocated/reserved，最后 5 次的稳定 allocated 相对前 5 次不增长超过 128 MiB（请求结束、统一同步点）。全过程无 OOM，Qwen base 与 adapter 各加载一次，执行槽从不超过 1，就绪观测与观测 jitter/排队时间入报告。用 100 页、最长 2,048 tokens 的合成/公开输入记录 forward、tokenize、进队至开始、整链时间和实测 p50/p95；过程中始终满足 60 秒 GPU 运行硬截止与任务时限。上述是待测门槛。 |
| **队列与取消** | 用超过槽位数量的作业验证容量、FIFO 与 `gpu_queue_full`。取消等待项立即释放排队容量，正在执行的作业在下一安全点终止并保持占用槽直到同步结束。测试超时/设备 Worker 重启与失效 fence，确认结果没有串任务或被迟到回包覆盖。损坏 adapter 后 Quality 拒绝发起且返回真实 readiness，Fast 独立可用。 |
| **Live 新索引、PIT 与 Mock LLM** | 只用一个小型普通 SEC 样例目录建索引（例如决策日前已公开的年报，包含可定位表头/表格），另加明确标记的合成未来披露和同页旧版。断开所有冻结候选挂载仍能从原始资料执行两种召回。Quality 真实执行 V7 检索、GPU V8、Top-5、C1、Analyst → Trader → Verifier → Risk，用 Mock LLM 验证真实送达、可追溯引用、Token 用量为 0、候选及资源事件一致。未来版本和其它分区都不能进入候选或上下文。 |

部署评分样本已通过公开归档的 ID、单题输入 SHA 及存档分数排序交叉核对。样本选择依次去重，在分值相同时按 ID 排序，采用最短候选池、满池中首个、最多 Table Excerpt、已达到 token 上限的最长原文，以及最小第 5/6 位分差。数据如下。

| 公开样本 ID | 主要覆盖点 |
| --- | --- |
| `financebench_id_04209` | 76 页候选池 |
| `financebench_id_00005` | 100 页候选池 |
| `financebench_id_00394` | 40 页含 Table Excerpt |
| `financebench_id_00299` | 原回放输入长度达到 2,048 tokens，最长候选 joint 文本为 92,118 个字符 |
| `financebench_id_00711` | 第 5/6 位归档 logit margin 分差约 0.00488 |

归档目标只使用[公开预测文件](https://github.com/yicheng123123/TradingAgents-Lite/blob/4b0fd6d86ccda02f2281b38483646764c030ba36/results/a1-v8-lora-reranker/public-replay-predictions.jsonl)与本机冻结的 P4 输入。整文件 SHA256 参考 [prediction freeze](https://github.com/yicheng123123/TradingAgents-Lite/blob/4b0fd6d86ccda02f2281b38483646764c030ba36/results/a1-v8-lora-reranker/public-prediction-freeze.json)。本轮只检查文件身份与设计契约，未运行上述验收。后续保留每项观察值、失败样本及修复原因，记录可复现命令和最终运行身份。若数值或排序失败，先查 revision、实际 adapter 是否生效、文字模板与 tokenization、dtype/SDPA/left-padding 与 logits 计算，再按相同阈值复测。若资源失败，先排查重复装载、在途请求释放、其他 GPU 占用、embedding 设备、allocator 与驱动；禁止通过合并、扩大 batch、KV 优化或放宽门槛直接宣布通过。

历史 75.93% Page Recall@5 继续只用于原 99 题冻结协议实验。部署验收是“排序复现 + Live 集成”两条证据，差异归因于各自 corpus、候选和运行配置，报告不外推召回率。

## Luna Max 实施交接

从当前 `feature/backend-service` 的本地文档提交开始。先读 [V7/V8 迁移表](backend-architecture.md#双模式检索与-v7v8-迁移) 与 [GPU 资产清单](backend-architecture.md#专属-gpu-worker-与资产清单)，再按 BE1 → BE2 → BE3 开始实现。BE1 就写入 `retrieval_profile` 的持久化和能力契约；BE2–BE3 可用 deterministic / Mock 贯通且保持 Quality 未就绪；BE4 完成真实 V8 后解除该模式 readiness gate。任何未通过的 A/B、GPU 或 PIT 验收事项，保留具体失败、样本/配置、诊断及修复步骤。整个实施以现有 worktree 和分支为准。

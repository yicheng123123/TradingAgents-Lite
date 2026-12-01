# A1‑V7 · Page-aware Retrieval & Strong Reranking

**冻结公开复评 Page Recall@5 为 68.01%，目标为 80%。** 历史 V6 为 59.09%。冻结配置为 qwen-2048-generic，候选池 P4-hybrid/100。公开 99 题用于历史可比复评，独立泛化验证仍待执行。

## 基线、候选与配置冻结

V6 Calibration 从旧候选和分数重放 49/49 全排序。历史 V6 正确页为 Top‑5 73、池内未入 Top‑5 34、池外 15。结构化索引 Calibration Oracle 为 95.58%，排序后为 56.12%。

P1 使用原 Chunk，P2 读取经哈希核验的整页，P3 组合标题、带位置的表格片段与页正文，P4 按页融合通道。每个通道先取最多 K 个单元、去重后融合，再截为 K 页。K 取 50、100、150、300。最终最多五个原文 Chunk，重复页只计首个命中。Qwen Embedding 对 P2 测量，P3 使用 BGE-M3。Oracle 只在评分与 Calibration 配置选择时使用。

胜出候选的 Calibration Oracle 为 **97.62%**，最终 Recall@5 为 **80.61%**。公司留出选择在相同候选池和输入视图下得到 **79.59%**。候选和视图在全 Calibration 选择，该数值只衡量排序选择的稳定性。公开复评先冻结配置、生成全部预测，再独立评分。

BGE 的整页输入 R2 得到 53.06% 页召回和 300/674 严格行覆盖。联合输入 R3 得到 58.16% 页召回和 243/674 严格行覆盖。页被排到前五与所返回的原文片段包含全部财务值是不同环节。

对冻结 V6 的逐题配对差为 **+8.92 个百分点**，公司聚类 95% 区间 [-2.06, +19.33]。18 题改善，10 题下降，71 题持平。候选池自身的公司留出 Oracle 为 92.86%。

| 分区 | Recall@1 | Recall@3 | Recall@5 | Recall@10 | Oracle@5 | Document Recall@5 | Mean / P95 (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Calibration | 37.76% | 65.31% | 80.61% | 86.73% | 97.62% | 100.00% | 18715 / 22309 |
| 公开复评 | 32.83% | 62.12% | 68.01% | 77.61% | 93.43% | 95.96% | 22272 / 31633 |

## 归因与训练决策

Calibration 中，有 0 个正确页的文档未入池，3 个正确页未随入池文档召回，13 个正确页在池内未入前五。13 道多页题的召回为 57.69%。严格源文本行代理覆盖 454/674。财务指标、期间、表头与单位诊断均为可复核的代理，不能当作模型出错的因果标签。

**下一阶段建议做金融 Hard Negative 的小规模 Reranker 训练。** 公开复评未达到 80%，Calibration 的候选上限已超过 95%。应先冻结独立测试，再验证训练能否减少池内排序损失。
采用公司和原始财报隔离的 Hard Negative 方案。详见 [训练与独立测试计划](training-plan.md)。

## 资源与预览

真实 GLM 请求 **0**、Token **0**。Qwen 0.6B 在本地以 FP16 推理；4B 的 FP16 权重体积超过实测可用显存，资源记录提供单卡建议。共享前缀的数值复核和真实题的排名差异见 [Qwen 推理复核](qwen-prefill-validation.json)。质量优先候选为 qwen-2048-generic。若按 Calibration 质量差 2 个百分点作工程比较，延迟最短的是 qwen-2048-generic，其 Recall@5 为 80.61%，热查询估算均值 18715 ms。两者均需独立验证与并发延迟实测。Qwen 512-token 金融指令为更低成本的候选，Calibration Recall@5 为 77.55%，估算平均耗时 7783 ms。2048 通用指令在质量优先比较胜出，金融指令的效果随输入长度变化。共享批次消融的时延由真实批次时间分摊，因此不能将不同阶段的耗时视为线上对照。[资源记录](resource-profile.json)

![historical-recall](historical-recall.svg)

![candidate-oracle](candidate-oracle.svg)

![page-vs-chunk](page-vs-chunk.svg)

![reranker-comparison](reranker-comparison.svg)

![input-length](input-length.svg)

![rank-migration](rank-migration.svg)

![failure-attribution](failure-attribution.svg)

![quality-latency](quality-latency.svg)

[测试](TESTS.md) · [复现命令](COMMANDS.md) · [冻结清单](freeze.json) · [候选覆盖](candidate-coverage.json) · [排序比较](reranker-comparison.json)

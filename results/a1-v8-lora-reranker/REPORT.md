# A1-V8 Pilot LoRA FinanceBench 公开复评

**最终状态：数据扩展已停止；Pilot LoRA 的99道 FinanceBench 历史公开题已完成一次复评并评分。** 本轮没有继续下载财报、修复 PDF 来源、扩大数据集、开展新训练或调用 GLM。

## 范围调整

启动及结束检查都没有发现 V8 财报下载、PDF 解析或训练进程，因此没有杀死 Python 进程。已有缓存、来源审计、PDF、数据和中间产物全部保留。Union Pacific、Gilead、Medtronic 等来源问题未修复；Train/Dev 未扩大；原计划180题独立测试未生成；没有开展第二轮训练。

## Pilot 模型冻结

- Base：Qwen3-Reranker-0.6B，revision e61197ed45024b0ed8a2d74b80b4d909f1255473。
- Base 权重 SHA-256：27cd75a405b9c1b46b59abfd88aaa209e6fed2a1972cde9b70e7659537c5e65b。
- Adapter SHA-256：476a63b479de9ec5140417db1ae0f8cab06ab352cbdac5fe647cba549bc6ded0；Adapter config SHA-256：b3f15d28cf95d56c0460ba02e6406a12767ed52fcde138e4159659ec54c58ca9。
- 数据清单 SHA-256：3298e4f520478ab881cc1087b75ca15c5a0532a4ad4e5a497e82791a0ac855a9。训练冻结、结果与日志 SHA 均在 freeze.json 逐项记录。
- 实际训练：200 Train queries、600 pairs、1 epoch、50 optimizer steps；日志 step 时间合计763.73秒，不包含初始化和评估。
- RTX 4060 Laptop 训练峰值：2.64 GB allocated / 2.89 GB reserved。
- Checkpoint：唯一的一轮训练最终 Adapter，依据预冻结 Dev 门槛选择；无竞争 checkpoint。权重仅保留本机，未提交。
- Dev：Base Recall@5 49.00%，LoRA 79.91%，+30.90 pp；首个支持页排名改善32、下降5、持平13；5家发行人均无Recall@5下降。Dev已用于选择，不能证明独立泛化。

## Hard Negative 与 LoRA

从真实年报证据页构造问题并复算标签，以 V7 在同报告里召回和排序的高分非支持页作为候选负例。筛掉替代支持页、部分支持页和编码不可靠的候选，保留 200 道 Train 查询各 3 个负例，共 600 个正负排序对。此流程包含有限人工抽查，仍有残余假负例风险。

训练只更新 LoRA 的 q/k/v/o 投影，共 4,587,520 个参数，占 600,364,032 个总参数的 0.7641%。先在每道查询内平均 softplus(s_neg − s_pos)，再按查询平均。正式 Pilot 固定 r=16、alpha=32、dropout=0.05、1 epoch。GPU optimizer step 日志累计 763.73 秒，峰值为 2,638,123,008 bytes allocated / 2,885,681,152 bytes reserved（约 2.46 / 2.69 GiB）。

## FinanceBench 公开复评

复用V7固定P4-hybrid/100候选池、99题候选及顺序、Joint Page/Chunk输入、Qwen3-Reranker、提示和Tokenizer、最大长度2048、Top-5及V7页级评分。复用全部99个V7 Base排名与9876候选对，不重跑检索或Embedding。唯一推理变化为加载已冻结Adapter。99/99预测及哈希冻结后才由独立评分器读取公开 Gold/证据标签；Gold不进入模型输入。

| 配置 | 题数 | Recall@1 | Recall@3 | Recall@5 | Recall@10 | MRR@10 | Candidate Oracle@5 |
|---|---:|---:|---:|---:|---:|---:|---:|
| V7 Base | 99 | 32.83% | 62.12% | 68.01% | 77.61% | 0.5246 | 93.43% |
| V8 Pilot LoRA | 99 | 43.94% | 68.35% | **75.93%** | 86.53% | 0.6329 | 93.43% |

历史Page Recall@5：V1/R3 39.90%、V6 59.09%、V7 68.01%、V8 75.93%。按展示值，V8 较 V7 提升 7.92 个百分点，较 V1 累计提升 36.03 个百分点。未四舍五入的配对均值差为 +7.91 个百分点。75.93% 已达到本轮验收标准，RAG 研究就此结束。

逐题配对：改善15、下降7、持平77。21个公司簇的20,000次配对bootstrap估计平均 +7.91 pp，95% CI [+1.08,+16.19] pp。此区间只描述这组重复使用的公开题，不构成独立泛化证据。

单证据77题 Recall@5：70.13%→77.92%；多证据22题：60.61%→68.94%。完整财务行使用V7 v51数值源行代理口径：V7 650/1218（53.37%），V8 820/1218（67.32%）；它不是答案准确率。Candidate Oracle仍为93.43%，候选外仍有7题支持页。

V8模型forward mean/P50/P95为13.52/13.09/16.20秒，计时从tokenizer输出后开始并包含CUDA同步，不含tokenizer、检索、索引与上下文装配。V7的22.27/31.63秒是端到端值，口径不同，不直接比较。Batch 2和LoRA merge合成预检改变Top-10顺序/分数，因此正式推理固定batch 1、未merge；共享前缀路径也未通过等价预检。正式推理峰值显存和GPU利用率未采集。

## 解释边界

FinanceBench公开题已在V1–V7中多次复用，本轮是历史公开集复评，不是独立测试；Development参与模型选择。本项目上下文在此前还显示过两条公开查询（financebench_id_03029、financebench_id_01226），没有显示Gold/标签，也没有据此调整Prompt、模型或策略，因此盲测解释进一步受限。本结果是页级检索排序，不是金融问答准确率，

真实GLM请求与Token均为0。原始QA审计、旧Pilot轨迹、错误记录、PDF和缓存保持不变。V8在本次结果后停止，不自动扩展、不开展第二轮训练或V9。

## 测试与归档

V8 Retrieval/Scorer 定向回归44 passed、2 skipped。加入评分器测试后，临时复用V7本地只读Development夹具的全量回归为299 passed、5 skipped、12 failed、0 errors；V7基线自身为275 passed、3 skipped、0 failed、0 errors。失败及缺失夹具见 TESTS.md，本轮全量回归未通过。

完整产物： [最终结果](public-replay-results.json) · [冻结清单](freeze.json) · [推理冻结](public-replay-freeze.json) · [预测冻结](public-prediction-freeze.json) · [逐题预测](public-replay-predictions.jsonl) · [逐题评分](public-replay-per-query.jsonl) · [资源记录](resource-profile.json) · [测试记录](TESTS.md) · [复现命令](COMMANDS.md)。

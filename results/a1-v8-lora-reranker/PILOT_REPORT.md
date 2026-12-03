# A1-V8 Evidence-first Pilot Report

**状态：Pilot 训练、Development 评测及FinanceBench 99题历史公开复评均已完成。** 训练仅使用10家Train/5家Dev发行人；Dev已用于门槛选择，不是独立泛化测试。独立Test（30家）未下载、未生成问题或标签；其他Holdout未访问。

## 数据与标签

- Pilot Train：200 条，Pilot Dev：50 条，发行人完全隔离；来源为 15 家公司官方年报 PDF，共 3,121 个非空页。
- 六类任务分别为单指标、跨年比较、增长率、比率、期间辨析、多页证据；Train/Dev 数量见[数据卡](pilot-dataset-card.md)。
- FinanceBench 排除清单覆盖 150 个源数据行、32 家发行人；冻结检查未发现 Pilot 与该清单之间的精确 ticker/CIK 重叠，并单独筛查历史 Block/Square 与 Activision/Microsoft 关联。正式扩展组冻结为另外 20 家 Train、5 家 Dev；另有 30 家 Independent Test，但本轮未收集其数据。
- 独立确定性校验：公式 250/250、源文本偏移 618/618。完整人工标签审核仍待完成：Train 200、Dev 50 均保留待人工审核状态；先前 12 题的分层源文抽查和 9 处页面视觉核对不等于逐题金标审核。
- 初始 V1 负例抽查发现 9 个样本中 1 个实际支持页被乱码文本误判为高分负例。保留 V1 摘要及原始轨迹，未重跑 Qwen；用同一 250 条缓存候选完成 V2 重新分类。54/3,121 页触发通用文本编码质量阈值，511 次候选出现被标为 uncertain_text_encoding，未进入负例。
- V2 自动筛选为 200/200 条 Train 查询各选 3 个负例，共 600 对。抽查其余 8 个样本仅基于文字筛查为非支持页，没有逐页视觉确认，因此仍存在残余假负例风险。候选排序、上下文、分数、Dev 指标与 V1 完全相同。

## 真实本地训练

- 基座：Qwen3-Reranker-0.6B，revision e61197ed45024b0ed8a2d74b80b4d909f1255473，权重 SHA-256 27cd75a405b9c1b46b59abfd88aaa209e6fed2a1972cde9b70e7659537c5e65b。
- LoRA：r=16、alpha=32、dropout=0.05、q/k/v/o 投影；FP16；pairwise softplus；学习率 1e-4；单 epoch。
- 20-step 资源预检：20/20 optimizer steps 成功，80 个 query microbatch；Base 权重冻结；LoRA 参数更新；checkpoint 在新 Base+Adapter 实例中恢复，最大参数差 0；峰值 allocated / reserved 约 2.64 / 2.89 GiB；平均 step 15.13 秒。
- 正式 Pilot：200 查询、600 对、50 optimizer updates。后半段 loss 接近零，提示小样本快速拟合风险；这不是泛化证明。
- Adapter 仅保存在本地忽略目录，未提交权重。训练与评测均在本地 GPU 完成，GLM 请求和 Token 均为 0。项目 uv.lock 未改；训练使用本机已有的离线缓存包（PyTorch 2.14.0+cu126、Transformers 5.24.0、PEFT 0.22.0、Accelerate 1.14.0）。

## 同候选池 Dev 排序结果

50 条 Dev 共 5 个发行人；Base 与 LoRA 使用同一 P4-hybrid/100 候选页及相同 Page+Chunk 输入。指标是页级排序/覆盖，不是财务问答准确率。

| 指标 | Base | Pilot LoRA | 差值 |
|---|---:|---:|---:|
| Support-page Recall@1 | 8.75% | 37.65% | +28.90 pp |
| Support-page Recall@5 | 49.00% | 79.91% | +30.90 pp |
| Support-page Recall@10 | 78.96% | 88.45% | +9.49 pp |
| MRR@10 | 0.411 | 0.716 | +0.306 |
| 至少一个支持页命中@5 | 76.00% | 96.00% | +20.00 pp |
| 所有必要输入均覆盖@5 | 60.00% | 94.00% | +34.00 pp |
| Candidate Oracle Recall@5 | — | 99.43% | 理论上限，不可部署 |

按任务类型的 Support-page Recall@5：

| 类型 | Base | Pilot LoRA |
|---|---:|---:|
| 单指标 | 40.00% | 73.33% |
| 跨年比较 | 53.33% | 80.00% |
| 增长率 | 66.67% | 73.33% |
| 比率 | 45.33% | 90.17% |
| 期间辨析 | 35.00% | 78.00% |
| 多页证据 | 44.38% | 87.43% |

五个 Dev 发行人的 Support-page Recall@5 均未下降。首个支持页排名的逐题迁移为改善 32、下降 5、持平 13；这不是对全支持页 Recall 的逐题胜负计数。配对均值与分组细项见[pilot-results.json](pilot-results.json)。

Dev Recall@5 超过预设 +3 pp 工程门槛。无类别或公司级 Recall@5 退化；但 50 题、5 家公司、模板生成数据与有限人工核验不足以声称统计显著、真实财报泛化或超过 V7 公开 FinanceBench 成绩。

## FinanceBench final public replay

按冻结的V7 P4-hybrid/100候选、原始候选顺序、Joint Page/Chunk输入、提示和Tokenizer、2048最大长度、Top-5及评分规则评估99题。复用V7全部Base排名；候选检索和Embedding不重算。预测99/99冻结后才读取Gold/证据标签。

| 指标 | V7 Base | Pilot LoRA |
|---|---:|---:|
| Page Recall@1 | 32.83% | 43.94% |
| Page Recall@3 | 62.12% | 68.35% |
| Page Recall@5 | 68.01% | **75.93%** |
| Page Recall@10 | 77.61% | 86.53% |
| MRR@10 | 0.5246 | 0.6329 |
| Candidate Oracle@5 | 93.43% | 93.43% |

按展示值，较 V7 增加 7.92 pp，较 V1 累计增加 36.03 pp。未四舍五入的配对均值差为 +7.91 pp。21个公司簇配对bootstrap 95% CI为[+1.08,+16.19] pp。逐题变化15改善、7下降、77持平。单证据题77道：70.13%→77.92%；多证据题22道：60.61%→68.94%。完整财务行的V7 v51代理覆盖：650/1218（53.37%）→820/1218（67.32%）。

V8 reranker forward mean/P50/P95为13.52/13.09/16.20秒，不含Tokenizer/检索/索引/装配；V7历史延迟为端到端，不能直接比较。公开基准已反复使用；这不是独立泛化或FinanceBench问答准确率。

## 决策与限制

**数据扩展门：停止。** 按本次资源与范围调整，不再下载财报、修复来源、扩大Train/Dev、生成180题独立Test或进行新训练。已有缓存、审计、PDF及中间产物均保留；检查时没有下载、解析或训练进程。唯一Pilot Adapter依据预冻结Development门槛选择，FinanceBench结果没有用于更换checkpoint。

训练核验：Qwen3-Reranker-0.6B revision e61197ed45024b0ed8a2d74b80b4d909f1255473；Adapter SHA-256 476a63b479de9ec5140417db1ae0f8cab06ab352cbdac5fe647cba549bc6ded0；200查询、600 pairs、1 epoch、50 optimizer steps；step日志合计763.73秒；训练峰值显存约2.64/2.89 GB allocated/reserved。Adapter权重仅在本机。预测SHA-256 80312080df7b880f7d03121a049532b2d0b7f90a3983bbf564db6dbf5600632c，Gold在预测冻结后才读取。GLM请求/Token为0。

此前上下文曾显示两条公开测试查询，但未出现Gold或标签，也没有据此调整策略；历史V7和更早归档均保留。完整结果见总报告、结果JSON、freeze、资源和测试记录。早期缓存隔离审计仍保留于pilot-cache-isolation-audit.json。

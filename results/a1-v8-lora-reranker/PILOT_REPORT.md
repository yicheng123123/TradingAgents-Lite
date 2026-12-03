# A1-V8 Evidence-first Pilot Report

**状态：Pilot 训练及 Development 评测完成。** 这是基于 10 家 Train / 5 家 Dev 发行人的小样本实验；Dev 已用于阶段门禁，不是独立泛化测试。独立 Test（30 家）未下载、未生成问题或标签，FinanceBench 历史 99 题和其他 Holdout 均未运行。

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

## 决策与限制

**数据扩展门：GO。** 按冻结发行人划分扩展至 1,000–2,000 条训练查询，并增加 5 家 Dev 发行人；只在 Train 上训练、以 Dev 选型。扩展前应增加负例假阳性抽查，重点检查 PDF 文本编码质量；不得生成或查看 30 家独立 Test 的 PDF、问题或标签。扩展完成后再决定是否进行正式训练。此次结果不授权使用独立 Test 选型。

FinanceBench 公开复评与 V7 冻结输入未改。V7 本地忽略的 embedding 小缓存曾被一次中断构建误写入 2,014 条；缓存予以保留，V7 tracked worktree 和 freeze 输入保持不变，后续 V8 索引使用独立目录。详见[缓存隔离审计](pilot-cache-isolation-audit.json)。

全量测试：277 passed、4 skipped、15 failed、13 errors；失败/错误均在 A3、B1、Counterfactual、Data V2 旧夹具与缺失本地归档路径中，未涉及 V7/V8 检索测试。全部 V7/V8 相关回归为 37 passed、2 skipped。详细内容见[测试记录](TESTS.md)。

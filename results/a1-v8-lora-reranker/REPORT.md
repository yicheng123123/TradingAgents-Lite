# A1-V8 金融 Hard Negative LoRA

**当前状态：Pilot 数据、20-step GPU 资源预检、单 epoch LoRA 训练及 50 条 Dev 配对评测已完成。** Dev Recall@5 为 Base 49.00%、Pilot LoRA 79.91%。真实 GLM 请求/Token 为 0。评测使用小样本模板生成 Dev，不代表独立泛化；独立 Test 未访问。

详见 [Pilot 报告](PILOT_REPORT.md)、[Pilot 数据卡](pilot-dataset-card.md)、[训练日志](pilot-training-log.csv)、[资源记录](pilot-resource-profile.json) 和 [结果 JSON](pilot-results.json)。

## 历史发现阶段记录（保留）

以下内容保留了证据优先路线实施前的外部 QA 数据源审计。其“训练和评测尚未开始”状态是历史记录，已由上述 Pilot 阶段完成情况更新。

## V7 冻结基线

V1/R3 Page Recall@5 为 39.90%，V6 为 59.09%。V7 Calibration 49 题为 80.61%。V7 的 99 题公开复评 Page Recall@5 为 68.01%，Candidate Oracle@5 为 93.43%，Recall@1/10 为 32.83% / 77.61%，平均及 P95 延迟为 22.27 / 31.63 秒。80% 是 V8 公开复评研究目标。V8 尚无测量值。[基线核验](baseline-audit.json) · [V7 原始报告](../a1-v7-page-ranking/REPORT.md)

对 49 道 Calibration 和 99 道公开题，从只读 V7 索引与缓存重建 P4-hybrid/100 的 Joint Page/Chunk 输入，检查代表 Chunk 顺序与完整 Chunk 池，148/148 道与历史归档一致。捕获 14,646 对 Query–Page 输入，归档两个输入文件的 SHA-256。源 PDF 正文与逐题查询只留在忽略跟踪的本地目录。[输入清单](v7-input-manifest.json) · [历史候选对照](v7-input-parity.json)

## 数据审计

- **FinQA**：6,251 道训练题。按 FinanceBench 公开发行人已知 ticker 初筛排除 824 题。其余 5,427 题仍需确认历史公司及关联发行人、原报告版本与完整支持页。
- **TAT-QA**：13,215 道训练题。固定上游文件缺少发行人、财报和页定位键。页标签和跨公司排除条件无法从该文件单独落实。
- **ADI 2009 年报验证**：PDF 下载镜像可读。9 题中 3 题的证据锚点唯一匹配，5 题未命中精确锚点，1 题锚点不足。精确匹配没有验证所有替代支持页，也未审核负例。
- **数据门**：Train 0、Dev 0、独立测试 0。发行人/财报重叠检查、问题和证据近重复复核及假负例抽查尚未通过完整审计。Hard Negative 挖掘尚未运行。[数据卡](DATASET_CARD.md) · [泄漏审计](leakage-audit.json) · [难例状态](hard-negative-audit.json)

## 排序实现与 GPU 检查

新增 V7 通用提示、2048 token 截断、最后有效位置 yes/no logit 差、可微前向及查询内 pairwise softplus 核心。RTX 4060 在 2048-token 合成输入上通过零步推理。冻结 revision 与权重哈希通过核验，LoRA 可训练参数为 4,587,520 / 600,364,032（0.7641%），初始化 logit 差为 0。该推理峰值为约 1.28 GiB allocated / 1.34 GiB reserved。20–50 步资源预检、训练循环与断点恢复验收、训练峰值和最终 Adapter 尚未完成。[资源记录](resource-profile.json) · [测试记录](TESTS.md)

本轮真实 GLM 请求和 Token 均为 0。训练、消融、独立评分以及公开复评尚无结果，损失与召回图表待实际训练和预测产出。历史图表继续引用 [V7 原始历史曲线](../a1-v7-page-ranking/historical-recall.svg)。恢复工作的前提是取得可核验的合规页级语料，补全发行人和标签审计并冻结数据。[复现命令](COMMANDS.md) · [预注册协议](PROTOCOL.md)

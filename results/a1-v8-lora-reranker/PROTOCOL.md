# A1-V8 数据与训练协议

冻结基线为 V7 提交 `3c9b9f26db28a92e35a6e2ac7bcaf92e99caf64c`。本轮仅改变排序模型的 LoRA 参数。FinanceBench 公开 99 题的研究目标为 Page Recall@5 ≥80%。预先登记的公共对照是原 49 题 Calibration 和 99 题复评，两个分区均不参与训练、检查点选择或难例规则设计。独立测试按公司隔离，优先 30 家、每家 6 题。若无法取得足够且可信的独立测试标签，报告实际规模及审核等级。自动支持页不得称为人工 Gold。

## 阶段 0–3：纳入条件

1. 优先调查固定上游 revision 的 FinQA 与 TAT-QA 训练文件。纳入前验证许可与再分发范围、解析发行人及曾用名、源财报及页码、真实页的证据行。保留页内所有合法替代证据。若不能可靠定位，改用许可可核验的独立发行人源 PDF；SEC EDGAR accession 或 XBRL 可辅助识别发行人、期间与数值，不能独自证明 PDF 页支持。仅在本地保留源正文、外部题目和训练张量。
2. 训练目标 1,000–3,000 题，开发目标 100–200 题。缺口只能根据通过审计的样本规模在正式训练之前登记。登记按最终母公司和报告分组的题数、原文/多页/表格/跨期间构成以及筛除率。对候选公司的 CIK、历史 ticker、母子公司、合并及更名关系做核对。以 FinanceBench 全部公开题的来源发行人及关联发行人为排除集，覆盖历史 Calibration/Test 之外的公开记录。训练、开发和独立测试也彼此排除。缺身份、历史关系无法判断或报告版本无法解析的样本暂不使用。
3. 在新公司语料上用冻结的 P1/P2/P3 结构、相同 Embedding、P4-hybrid/100 和原始 Qwen 排序生成难例。每题留 1 个或多个已验证的支持页和 2–4 个已验证的负页。标记 N1 错年度、N2 相近错误指标、N3 季度/年度/YTD 口径、N4 合并/分部等口径、N5 仅提及、N6 其他公司。V7 的公司过滤不会召回 N6。保留这个过滤并如实统计 N6 是否可用。跨公司负页仅作为另行标记的训练控制时才允许，任何评估的候选池保持冻结。候选位置、页码和真实输入均持久化并哈希。多列、多证据、其他支持页和无法判断的页进入 uncertain，不计入负损失。
4. 分区间及与公开复评的交叉核对包括发行人、accession/原始报告 ID、PDF SHA-256、归一化问题、近重复问题、支持页、连续财务证据行。问题先按 Unicode NFKC、casefold、空白及标点归一，精确匹配后再做 3-token shingles Jaccard（≥0.8 进入复核）；支持证据用连续 5-token shingles（≥0.8 进入复核）。数字和期间必须保留。预审通过后按负例类型与发行人分层抽样人工核验，记录裁决和理由；冲突与未定样本排除。冻结训练/开发/独立测试清单、数据哈希和审计结果。**审计未通过时停止正式训练。** 独立测试尽可能按 V7 计划双人标注并复核分歧。
5. 样本字段：query_id、query、company_id、fiscal_period、financial_metric、document_id、source_url、source_sha256、page_id、positive_pages、negative_pages、negative_types、provenance、verification_status。每个页保存原始 0 基页、证据跨度、报告与父发行人标识。训练清单只引用训练标签；新 Dev 标签交给独立 checkpoint 评分器。独立测试标签待预测冻结后由评分进程读取。

## 阶段 4–8：训练、资源与评估

- 基座为 V7 的 Qwen3-Reranker-0.6B revision `e61197ed45024b0ed8a2d74b80b4d909f1255473`。训练 V7 通用指令、Joint Page/Chunk 文本和 2048-token 截断后的完整序列。保持 left padding 与 mask；仅在最后有效 token 位置计算冻结 LM head 的 yes/no logit 差。训练使用可微前向和 `use_cache=False`。公开评估保留原 V7 FP16 推理条件与稳定排序。
- PEFT LoRA r=16、alpha=32、dropout=0.05，作用于 q/k/v/o_proj，bias=none。AdamW，LR 1e-4，weight decay 0.01，grad norm 1.0，warmup 5%，至多 3 epochs；pairwise softplus（负分减正分），先按查询平均再按 batch 平均。固定首次配置；只有资源或训练稳定性证据才允许第二组。使用新 Dev 的 Page Recall@5、Recall@1、MRR 和完整证据行覆盖依次选 checkpoint。记录 optimizer 步数、本地 tokenizer Token 和训练成本。
- 20–50 个真实训练步预检需使用审计通过的数据。检查初始化评分、冻结基座、LoRA 梯度、finite loss、保存/恢复等价。优先 micro batch 缩减和 gradient checkpointing。若转 4-bit，则追加同精度未训练基座对照。先做未训练基座与 LoRA Hard Negative；可配平查询、步数、样本量和 Token 后，再加普通负例 LoRA。
- 正式评估各 arm 共享完全相同的候选页、代表 Chunk、Joint 输入、输入 Token 与评分口径。冻结模型、推理精度和数据后先完成所有预测，然后独立评分。保留失败分母，验证 Candidate Oracle 恒定。报告宏平均 Page Recall@1/3/5/10、MRR、Document Recall@5、证据行、排名迁移、单/多页、公司聚类配对 95% 区间和延迟/显存。公开集已有历史复用。独立测试和公开复评结果不得回流训练。
- V7 数据和历史实验只读。训练全程本地，GLM 请求与 Token 为 0。

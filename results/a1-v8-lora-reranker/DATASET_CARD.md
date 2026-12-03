# A1-V8 数据卡

## 当前 Evidence-first Pilot

当前独立 Pilot 使用 15 家官方年报 PDF 生成 Train 200 / Dev 50 查询，公式校验 250/250，源偏移校验 618/618。发行人按已冻结 issuer-split.json 隔离。完整数据、PDF、问题、答案和种子仅存本地；未生成或访问 Independent Test。详细的标签审核边界、V1 假负例发现、V2 负例筛选和 LoRA/Dev 结果见 [Pilot 数据卡](pilot-dataset-card.md) 与 [Pilot 报告](PILOT_REPORT.md)。

本页后续的 FinQA/TAT-QA 内容记录的是此前的外部 QA 反向页码映射路线，保留为历史数据源审计，不代表当前 Pilot 仍为零数据。

## 历史外部 QA 数据源审计

## 来源与审查结果

- **FinQA**：使用固定的上游 Train 文件，共 6,251 道题。项目数据页声明 CC BY 4.0，固定仓库的 LICENSE 是 MIT，论文记录底层 FinTabNet 的 CDLA 来源。发行人 PDF、FinTabNet 切页和题目注释由不同来源发布。对应关系和使用范围需记录到报告级。[项目数据页](https://finqasite.github.io/about.html) · [固定 Train 文件](https://github.com/czyssrs/FinQA/blob/0f16e2867befa6840783e58be38c9efb9229d742/dataset/train.json) · [论文](https://aclanthology.org/2021.emnlp-main.300/)
- **TAT-QA**：固定 Train 文件含 2,201 个文本表格上下文及 13,215 道题。发布方将数据标注为 CC BY 4.0。表格、段落与问题字段缺少可验证的发行人、财报版本及原始页标识，当前无法直接纳入页级任务。[上游仓库](https://github.com/NExTplusplus/TAT-QA/tree/870accc41953dcde885aabeb963d94aabdc0fbc3)
- **原始财报**：SEC 官方索引确认 ADI 的 2009 财年 10-K accession。WSL 请求 SEC ticker 文件和发行人 PDF 分别返回 HTTP 403。通过另行公开的 110 页年报镜像完成 9 道 FinQA 的页定位试验。FinTabNet 的 IBM 入口跳转至已退役的 DAX 索引，Kaggle 镜像元数据请求返回 HTTP 404。本轮尚未取得可批量核验的整份报告与逐页映射。[EDGAR 索引](https://www.sec.gov/Archives/edgar/data/6281/000095012309065635/0000950123-09-065635-index.htm) · [发行人报告目录](https://investor.analog.com/financial-info/annual-reports/) · [年报镜像](https://www.annualreports.com/HostedData/AnnualReportArchive/a/NYSE_ADI_2009.pdf) · [IBM DAX](https://developer.ibm.com/exchanges/data/)

## 补充来源

- DocFinQA 发布解析后的整份 10-K Markdown，训练发布字段未提供原 PDF 页的可复核映射。可辅助恢复报告文本，目前无法替代原页验证。[数据卡](https://huggingface.co/datasets/kensho/DocFinQA) · [论文](https://aclanthology.org/2024.acl-short.42/)
- FinRank 维护人工支持段落和难负例，数据为 CC BY-NC 4.0。仓库说明其候选为整理过的段落池，纳入本协议还需要原报告分页、发行人隔离及 V7 同质候选。未使用其标签训练。[发布说明](https://github.com/datanxt/FinRank#license)
- LEDGER 声明数据为 CC BY 4.0，但检查的上游 Git 树 `6098eba4fc37cbbfb4c03912461cdf7f4d1d63fc` 与发布资产未包含 PDF、OCR 原文或对应的数据包。项目文档中的页级 qrels 包含自动合成与模型判定成分，仍需独立验证它们的证据质量。[项目说明](https://github.com/artefactory/LEDGER)

## 隔离与样本状态

FinanceBench 源文件有 150 行、32 个公司标签。V7 固定评测是其中 148 题。公司排除初筛覆盖源文件的全部公司标签。按已知 ticker 别名直接排除了 824 条 FinQA，余下 5,427 条覆盖 125 个 ticker、672 个报告线索、1,842 个页线索。现有结果属于发现阶段。历史发行人及关联关系、accession、PDF 身份、跨分区近重复证据、完整支持页与假负例仍待核验。

ADI 的 9 题中，3 题的全部可检查锚点唯一匹配原文页，物理 0 基页号均为 FinQA 提示页号减 1。5 题未命中精确锚点，1 题锚点不足。这项结果只说明文本定位的可行性，未核验所有同义、比较年或合并口径证据，亦未完成负例审查。

在外部 QA 映射路线中，实际通过完整审计的 Train、Dev 和 Independent Test 均为 0；当前独立 Evidence-first Pilot 的 Train/Dev 状态见本页开头。单/多证据、期间、财务指标、表格和文本的训练分布暂无可用估计。文件和对应状态见 [data-manifest.json](data-manifest.json)、[leakage-audit.json](leakage-audit.json) 和 [pdf-locator-probe.json](pdf-locator-probe.json)。


## 2026-12-04 范围调整与公开复评

按最新计划停止财报下载、PDF解析/来源修复和扩展数据构建。没有修复Union Pacific、Gilead、Medtronic等来源，没有增加Train/Dev，不生成180题独立Test，不进行第二轮LoRA。检查时没有V8下载、解析或训练进程；既有缓存、审计、PDF、数据和中间产物保持原状。

唯一新增评测为冻结V7输入上的99题历史公开复评：P4-hybrid/100，9876 Query–Page pairs，输入SHA-256 eb61049592b326ed5c91ae114b986325af6f3e617abfbb4b8214bcffe715a1f6。V7候选与Base排名复用，仅加载本地Pilot Adapter。Gold在全部预测冻结后才供独立评分器使用。结果：LoRA Page Recall@5 75.93%，V7 Base 68.01%，Candidate Oracle@5 93.43%。公开测试历史上已反复复评，不能视为独立测试。

原始QA来源审计、Pilot Train/Dev、标签核验和假负例风险记录继续保留。真实GLM请求和Token为0。

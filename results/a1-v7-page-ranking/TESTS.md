# A1‑V7 验证

- 检索定向回归为 **35 通过**，覆盖 V3、V4、V6 及 V7。新增的 V7 合成测试覆盖页去重和文档身份范围、五个返回槽的 Oracle 上界、PIT 合法范围、原文 Chunk 选择、固定候选选择门槛与返回契约、正式冻结拒绝路径及公司留出选择。
- 完整 pytest 为 **275 通过、3 跳过**。运行环境为既有 A1‑V3 CUDA 环境，补齐了允许复用的行情数据、A0.5 证据数据、合成 Counterfactual Development 和冻结嵌入模型。跳过涉及缺少 Streamlit 的两个 UI 模块、依赖本地 A1 索引的一个原有集成用例。
- 原 V6 的 49 个 Calibration 全排序使用归档候选、特征及分数复算，全部一致。公开历史 R3、S3、E3、V6 的 Recall@5 与候选 Oracle 由冻结归档核验。
- 用本地合成文本与完整 LM Head 核对 Qwen 的 next-token yes/no 计算，并记录各长度真实设备显存与运行时间。详见资源报告。
- 真实 GLM 请求及 Token 消耗均为 0。测试未打开真实 Private Test、V3 Holdout 或独立新测试集。

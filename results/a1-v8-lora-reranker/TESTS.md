# A1-V8 检查记录

- 2026-12-02，V7/V8 相关离线 pytest **14 passed**，包括 V7 原测试 8 项和 V8 新测试 6 项。
- 148/148 道历史题的候选与原 V7 归档对照通过。代表 Chunk 顺序和完整候选 Chunk 池均相同。候选集没有重排。
- RTX 4060 Laptop GPU、CUDA 12.6、PyTorch 2.14.0+cu126、Transformers 5.24.0、PEFT 0.22.0、Accelerate 1.14.0 实际加载成功。合成输入含 81 与 2048 tokens，V7 直接推理实现的概率最大误差 1.49e−8，新增 LoRA 初始化分数最大误差 0。
- 运行了 CPU 成对损失反向传播测试。真实 Qwen 优化器步骤为 0，实际训练吞吐、训练显存、基座更新验证和 checkpoint 恢复仍待测。
- 所有本轮检查使用本地模型和数据。GLM 请求及 Token 均为 0。


## Evidence-first Pilot follow-up (2026-12-03)

- V7/V8检索、数据审计、负例挖掘及缓存重审回归：**37 passed, 2 skipped**。
- 全量 uv run --locked pytest -q：**277 passed, 4 skipped, 15 failed, 13 errors**。失败/错误集中在既有 A3、B1、Counterfactual 与 Data V2 测试；本地 data/yahoo-2024-v1/manifest.json、Counterfactual Development manifest 及部分冻结模型 tokenizer 夹具缺失，未修改这些夹具或测试断言。
- 20 个真实 GPU optimizer steps、Base 冻结、LoRA 参数更新及 checkpoint 恢复：**通过**。
- 单 epoch Pilot：200 Train 查询、600 训练对、50 optimizer updates；Base 与 LoRA 使用同一 50-query Dev 与候选池完成评估。
- 250/250 标签公式与 618/618 源偏移校验通过；隔离检查未读取 Independent Test；GLM 请求/Token 为 0。

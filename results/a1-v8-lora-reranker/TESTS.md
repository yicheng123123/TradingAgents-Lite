# A1-V8 检查记录

- 2026-12-02，V7/V8 相关离线 pytest **14 passed**，包括 V7 原测试 8 项和 V8 新测试 6 项。
- 148/148 道历史题的候选与原 V7 归档对照通过。代表 Chunk 顺序和完整候选 Chunk 池均相同。候选集没有重排。
- RTX 4060 Laptop GPU、CUDA 12.6、PyTorch 2.14.0+cu126、Transformers 5.24.0、PEFT 0.22.0、Accelerate 1.14.0 实际加载成功。合成输入含 81 与 2048 tokens，V7 直接推理实现的概率最大误差 1.49e−8，新增 LoRA 初始化分数最大误差 0。
- 运行了 CPU 成对损失反向传播测试。真实 Qwen 优化器步骤为 0，实际训练吞吐、训练显存、基座更新验证和 checkpoint 恢复仍待测。
- 所有本轮检查使用本地模型和数据。GLM 请求及 Token 均为 0。

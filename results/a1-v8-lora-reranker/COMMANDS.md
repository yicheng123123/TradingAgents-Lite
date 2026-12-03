# A1-V8 最终复评复现

以下命令对应已冻结的Pilot LoRA公开复评。Adapter、V7模型、PDF和索引缓存仅在本机，未提交Git；跨机器复现须准备与清单SHA相符的本地输入/权重，禁止静默联网下载或切换模型。

    cd /home/gaoyi/projects/tradingagents-a1-v8
    export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2
    unset TALITE_API_KEY OPENAI_API_KEY

    # 核验冻结输入、V7排名、Adapter与预测
    uv run --locked python -m tradingagents_lite.retrieval_v8_public_replay verify

    # 仅对已经冻结的99条预测做独立评分
    uv run --locked python -m tradingagents_lite.retrieval_v8_public_score

    # 离线回归
    uv run --locked pytest -q tests/test_retrieval_v8_public_replay.py tests/test_retrieval_v8_public_score.py
    uv run --locked pytest -q tests/test_retrieval_v7.py tests/test_retrieval_v8*.py

运行环境：RTX 4060 Laptop、CUDA 12.6、PyTorch 2.14.0+cu126、Transformers 5.24.0、PEFT 0.22.0、Accelerate 1.14.0。CUDA训练运行时不在项目uv.lock中；本次从本机既有离线uv包缓存加载，未改锁文件。预测前冻结清单、99题输入及V7候选/排名SHA见public-replay-freeze.json和public-prediction-freeze.json。已完成的正式推理不应重跑；如哈希校验不符则停止并调查，不启动新一轮。

冻结Pilot模型：Qwen3-Reranker-0.6B revision e61197ed45024b0ed8a2d74b80b4d909f1255473；Adapter SHA-256 476a63b479de9ec5140417db1ae0f8cab06ab352cbdac5fe647cba549bc6ded0。Adapter未公开，单靠仓库无法重现推理。训练数据和PDF正文仍在本地。

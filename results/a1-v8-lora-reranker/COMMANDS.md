# 复现 A1-V8 已完成的检查

执行目录是 V8 独立工作树。V7、V6、V4、V3 和原始项目的历史本地数据使用已有只读路径。公开缓存只用于保存历史预测的候选页和输入，复评没有启动。

```bash
cd /home/gaoyi/projects/tradingagents-a1-v8
uv pip install --target data/a1-v8/peft-runtime --no-deps peft==0.22.0 accelerate==1.14.0
export PYTHONPATH="$PWD:$PWD/data/a1-v8/peft-runtime:$PWD/../tradingagents-a1-v7/data/a1-v7/pdf-runtime"
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2
unset TALITE_API_KEY OPENAI_API_KEY
PY=../tradingagents-a1-retrieval-v3/data/a1-retrieval-v3/benchmark-env/bin/python
python3 -m tradingagents_lite.retrieval_v8 audit
"$PY" -m tradingagents_lite.retrieval_v8 capture
"$PY" -m tradingagents_lite.retrieval_v8 verify-pools
"$PY" -m tradingagents_lite.retrieval_v8_pdf_probe
"$PY" -m pytest -q tests/test_retrieval_v7.py tests/test_retrieval_v8.py
```

审计使用 [数据卡](DATASET_CARD.md) 中的固定 FinQA 和 TAT-QA 原文件，分别保存在 `data/a1-v8/discovery/FinQA-train.json` 和 `data/a1-v8/discovery/TAT-QA-train.json`。PDF 抽查使用同目录的 `ADI-2009-annualreports.pdf`；正文不进入 Git。模型零步检查通过 `"$PY" -m tradingagents_lite.retrieval_v8_lora inspect` 执行，资源记录首次生成后保留原测量值。复测时追加 `--out data/a1-v8/resource-profile-repeat.json` 记录统计，以保存首轮记录。

正式训练需要先完成发行人/财报匹配、重复检测、标签与难例审查，并冻结通过的 Train、Dev 和独立测试清单。当前停在该审计条件。


## Evidence-first Pilot 复现记录

~~~bash
cd /home/gaoyi/projects/tradingagents-a1-v8
uv run --locked python -m tradingagents_lite.retrieval_v8_review remine-cached-v2
uv run --locked pytest -q tests/test_retrieval_v7.py tests/test_retrieval_v8*.py
uv run --locked pytest -q
~~~

本次缓存重审只允许执行一次；V2 输出已存在时程序会拒绝覆盖。GPU 训练环境不是 pyproject.toml / uv.lock 的项目依赖组。本次从本机已有的 uv archive 离线缓存加载 Torch 2.14.0+cu126、Transformers 5.24.0、PEFT 0.22.0 和 Accelerate 1.14.0，设置 Hugging Face/Transformers Offline 后运行 retrieval_v8_train 的 preflight、train、evaluate。uv.lock 未修改，权重和 Adapter 未纳入仓库。跨机器复现需先准备相同 CUDA/训练运行时和冻结的本地模型/PDF 数据；缺失时不得静默下载或切换模型。

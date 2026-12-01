# 复现 A1‑V7

依赖 WSL 内原 A1‑V3 CUDA 环境、冻结 V3/V4 SQLite 向量、V6 结构索引，以及原冻结的 83 份 PDF。新文件均写入当前实验工作树。所有排序推理使用本地 GPU。

固定官方下载模型版本：

- BGE-small 页面编码 `BAAI/bge-small-en-v1.5@5c38ec7c405ec4b44b94cc5a9bb96e735b38267a`。P1 的历史 BGE-small 使用原 ONNX 权重与查询实现。
- `Qwen/Qwen3-Embedding-0.6B@97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3`。
- `Qwen/Qwen3-Reranker-0.6B@e61197ed45024b0ed8a2d74b80b4d909f1255473`。
- BGE-M3 与 BGE-Reranker-v2-m3 使用 V4/V3 的原固定本地模型。

将安全张量、配置和 tokenizer 文件放入 `data/a1-v7/models/` 的对应目录。每个模型目录写入一行 `REVISION`。Qwen 只使用官方的分类提示和最后 token 的 yes/no 两类概率；无需访问模型 API。

```sh
cd /home/gaoyi/projects/tradingagents-a1-v7
uv pip install --target data/a1-v7/pdf-runtime pypdfium2==4.30.0
export PYTHONPATH="$PWD:$PWD/data/a1-v7/pdf-runtime"
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2
unset TALITE_API_KEY OPENAI_API_KEY
PY=../tradingagents-a1-retrieval-v3/data/a1-retrieval-v3/benchmark-env/bin/python
"$PY" -m tradingagents_lite.retrieval_v7 build
"$PY" -m tradingagents_lite.retrieval_v7 profile
"$PY" -m tradingagents_lite.retrieval_v7 calibrate
"$PY" -m tradingagents_lite.retrieval_v7 freeze
"$PY" -m tradingagents_lite.retrieval_v7 public
"$PY" results/a1-v7-page-ranking/render.py
```

`public` 首先校验全部冻结哈希。首次进入后创建固定的启动标记。若中途退出，可以继续同一冻结运行且不会重算完整落盘的实例。公开评分成功后不允许再次运行。评分仅在 99 个预测完成并记录哈希后才读取对应公开标签。源正文、索引、模型权重和真实逐题预测保留在本地缓存。

模型官方接口说明：[Qwen Embedding](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B) · [Qwen Reranker](https://huggingface.co/Qwen/Qwen3-Reranker-0.6B) · [BGE Reranker](https://huggingface.co/BAAI/bge-reranker-v2-m3)。

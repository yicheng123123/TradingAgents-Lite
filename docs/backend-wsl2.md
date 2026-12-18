# TradingAgents-Lite Live · WSL2

API、Agent Worker、GPU Worker 与 Redis 构成单机应用。Live 的决策角色使用本地 Mock，向量检索和重排按所选配置真实运行。GitHub Pages 仍然提供独立的 Replay。测试或运行本站不需要 GLM 密钥。

## Mock Basic 本地启动

在仓库根目录执行以下命令。先启动本机 Redis，并确认 6379 不被不相关服务占用。

```bash
uv sync --locked --extra service --extra pdfium --group dev
cd demo-web
npm ci
npm run build
cd ..
export TALITE_REDIS_URL=redis://127.0.0.1:6379/0
read -r -s -p 'Local bearer token (24+ chars): ' TALITE_SERVICE_TOKEN
export TALITE_SERVICE_TOKEN
scripts/backend-local.sh
```

浏览器打开 [Live 工作台](http://127.0.0.1:8765/TradingAgents-Lite/#/agent-playground/live)，使用本地访问令牌，选择 Mock · Basic。Swagger 位于 [API 文档](http://127.0.0.1:8765/docs)。不要在浏览器分享、截图或日志中记录令牌。需要多个 owner 时，配置 `TALITE_AUTH_FILE`，其内容为 token SHA256 到 owner ID 的 JSON 映射。只读 health 检查不需要身份。

## 启用 Quality 与 Fast

- 准备 WSL2 中可用的 RTX 4060 与 CUDA 12.6 兼容 Runtime。GPU 验收使用 PyTorch 2.14.0+cu126、Transformers 5.24.0、PEFT 0.22.0、Accelerate 1.14.0。用独立推理环境安装这些依赖，不从 API 导入 Torch。Fast 的 BGE reranker、Quality 的 CPU encoders 与来源哈希详见[模型资产](backend-architecture.md#专属-gpu-worker-与资产清单)。
- Live 输入使用公开 [NVIDIA FY2025 Annual Report](https://s201.q4cdn.com/141608511/files/doc_financials/2025/annual/NVIDIA-2025-Annual-Report.pdf)。`scripts/backend-seed.py` 只接受 V4 展示已核验的 NVDA Development 行情 packet 和固定 PDF 文件。它移除历史证据及 XBRL 载荷。Live 截止为 2026-03-24 16:15 ET，报告可用时点保守登记为 2025-06-01 UTC。报告正文保存在本地目录。
- 将 `BAAI/bge-reranker-v2-m3`、`baai-bge-m3`、`Qwen3-Embedding-0.6B` 放到 `TALITE_ASSET_ROOT` 的同名子目录。将历史已核验的 legacy Small ONNX tokenizer/权重目录放到 `<manifest parent>/index/models/ea104dacec62c0de699686887e3f920caeb4f3e3`。禁止把公开评测输入、候选和预测放进 Live corpus。
- 使用 `backend-v8-parity.py` 生成独立的验收 JSON，参数 `--inputs` 指向冻结公开 V7 输入，`--predictions` 指向公开归档预测，`--base/--adapter` 指向本地只读模型路径，`--out` 指向运行目录。默认仅运行预定 5 个查询加 10 次驻留复测。达到门槛后才能将文件用于 `TALITE_V8_PARITY`，不能用手写状态启用 GPU。

```bash
export PYTHONPATH="$PWD"
python scripts/backend-seed.py --pdf /path/to/NVIDIA-2025-Annual-Report.pdf \
  --development-packet /path/to/v3-development-nvda-02.json --out .be-runtime/corpus
export TALITE_CORPUS_MANIFEST="$PWD/.be-runtime/corpus/manifest.json"
export TALITE_ASSET_ROOT=/path/to/local/encoder-assets
python -m tradingagents_lite.service.corpus --manifest "$TALITE_CORPUS_MANIFEST" \
  --assets "$TALITE_ASSET_ROOT" --work .be-runtime/corpus/index
export TALITE_ENABLE_GPU=1
export TALITE_V8_BASE=/path/to/Qwen3-Reranker-0.6B
export TALITE_V8_ADAPTER=/path/to/pilot-adapter-v1
export TALITE_V8_PARITY="$PWD/.be-runtime/v8-parity.json"
scripts/backend-local.sh
```

若使用单独的 GPU Python，设置 `TALITE_GPU_PYTHON`。Agent Worker 需要 CPU encoder 依赖，首次启动和首次 Fast 查询会加载所需本地资产。Quality 不可用时先核对 GPU heartbeat、运行验收文件与配置摘要。在工作台显式选择 Fast 才会使用 Fast。

## Docker Compose 部署

启用 Docker Desktop 的 WSL2 integration 与 GPU 支持，在 Linux worktree 中运行。把 [环境变量模板](../backend-deploy/backend.env.example) 复制成忽略的 `.env.backend`，并将 `TALITE_UID` / `TALITE_GID` 改为 WSL 内 `id -u` / `id -g` 输出的数字，确保容器 Worker 和本机 GPU Worker 可共同写 SQLite 与 UDS。绑定目录需为 Docker 容器可解析的真实路径；Compose 分别挂载 BGE-M3、Qwen Embedding、Fast reranker、V8 Base 与 Adapter，不能依赖模型目录的符号链接。将 corpus、SQLite runtime 与验收 JSON 放入运行目录，由 Agent Worker 独占 Local Qdrant 索引。建议先在 WSL 中构建索引，容器内使用同一份数据和只读权重。停止 Worker 后再更新文件。

```bash
docker compose --env-file .env.backend -f compose.backend.yml --profile quality config --quiet
docker compose --env-file .env.backend -f compose.backend.yml --profile quality up --build
```

生产环境将 API 置于 HTTPS 同源反向代理后，关闭 SSE 缓冲，保留每个 owner 的限流和连接限制。Compose 默认端口只绑定 127.0.0.1，Redis 和 GPU socket 不暴露到公网。备份 SQLite 使用 backup API，恢复时包含匹配的 corpus manifest、模型资源与版本。SSE 已提交事件可按序号回放。真实 Provider 仍禁用。

## 面试演示顺序

1. 在 Replay 说明 39.90% → 75.93% 是 FinanceBench 历史 Page Recall@5，指出范围是冻结 V7 候选上的 V8 重排。
2. 在 Live 选择 Quality · V8 LoRA，提交 NVDA 任务。查看 BM25/Dense、页级候选池、模型与 adapter、Top-5、C1 字节、Mock 角色和风险状态。
3. 再显式切换 Fast · S3/C1，比较当前相同资料和截止时点的检索延迟。单个 Live 案例不用于重新估计召回率。
4. 展示任务历史、取消与 SSE 续传。通过 Swagger 说明 idempotency key、队列消费确认和 SQLite 审计事件。工程量化数据见验收报告。

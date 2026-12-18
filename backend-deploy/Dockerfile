FROM node:24-bookworm-slim AS web
WORKDIR /web
COPY demo-web/package*.json ./
RUN npm ci
COPY demo-web/ ./
RUN npm run build

FROM python:3.12-slim-bookworm AS service
COPY --from=ghcr.io/astral-sh/uv:0.11.6 /uv /bin/uv
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_LINK_MODE=copy
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --extra service --extra pdfium --no-install-project --no-dev
COPY tradingagents_lite/ tradingagents_lite/
COPY docs/model-assets/ docs/model-assets/
COPY --from=web /web/dist/ /app/static/
ENV PATH="/app/.venv/bin:${PATH}" TALITE_FRONTEND_ROOT=/app/static

FROM service AS agent
ARG CPU_TORCH_VERSION=2.15.0+cpu
RUN uv pip install --index https://download.pytorch.org/whl/cpu "torch==${CPU_TORCH_VERSION}" \
    && uv pip install 'transformers==5.24.0' 'safetensors==0.8.0' 'sentencepiece==0.2.3'
CMD ["python","-m","tradingagents_lite.service.worker"]

FROM service AS gpu
ARG GPU_TORCH_VERSION=2.14.0+cu126
RUN uv pip install --index https://download.pytorch.org/whl/cu126 "torch==${GPU_TORCH_VERSION}" \
    && uv pip install 'transformers==5.24.0' 'peft==0.22.0' 'accelerate==1.14.0' 'safetensors==0.8.0' 'sentencepiece==0.2.3'
CMD ["python","-m","tradingagents_lite.service.gpu"]

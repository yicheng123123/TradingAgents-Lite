#!/usr/bin/env bash
# Run the three local processes without Docker. Redis is provided by the operator.
set -euo pipefail
cd "$(dirname "$0")/.."
export TALITE_LIVE_DB="${TALITE_LIVE_DB:-$PWD/.be-runtime/live.sqlite}"
export TALITE_GPU_SOCKET="${TALITE_GPU_SOCKET:-$PWD/.be-runtime/v8.sock}"
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
unset TALITE_API_KEY OPENAI_API_KEY
python="${TALITE_PYTHON:-$PWD/.venv/bin/python}"
if [[ -z "${TALITE_AUTH_FILE:-}" && -z "${TALITE_SERVICE_TOKEN:-}" ]]; then
    printf '%s\n' 'Set TALITE_AUTH_FILE or a local TALITE_SERVICE_TOKEN.' >&2
    exit 2
fi
if [[ -d "$PWD/demo-web/dist" ]]; then
    export TALITE_FRONTEND_ROOT="${TALITE_FRONTEND_ROOT:-$PWD/demo-web/dist}"
fi
pids=()
stop() {
    for pid in "${pids[@]}"; do kill -TERM "$pid" 2>/dev/null || true; done
    wait || true
}
trap stop EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
if [[ "${TALITE_ENABLE_GPU:-0}" == 1 ]]; then
    "${TALITE_GPU_PYTHON:-$python}" -m tradingagents_lite.service.gpu & pids+=("$!")
fi
"$python" -m tradingagents_lite.service.worker & pids+=("$!")
"$python" -m uvicorn tradingagents_lite.service.api:create_app --factory --host 127.0.0.1 \
    --port "${TALITE_HOST_PORT:-8765}" --no-access-log & pids+=("$!")
wait -n "${pids[@]}"

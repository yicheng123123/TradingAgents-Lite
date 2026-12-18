"""Validate the local Quality V8 path against five frozen public ranking samples."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from tradingagents_lite.quality_v8 import QualityV8Search
from tradingagents_lite.schema import Task

INPUT_SHA = "eb61049592b326ed5c91ae114b986325af6f3e617abfbb4b8214bcffe715a1f6"
EXPECTED_BASE_REVISION = "e61197ed45024b0ed8a2d74b80b4d909f1255473"
EXPECTED_ADAPTER_SHA = "476a63b479de9ec5140417db1ae0f8cab06ab352cbdac5fe647cba549bc6ded0"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_jsonl(path: Path):
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            if line.strip():
                yield json.loads(line)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frozen-inputs", type=Path, required=True)
    parser.add_argument("--frozen-checkpoints", type=Path, required=True)
    parser.add_argument("--samples", type=int, default=5)
    parser.add_argument("--symbol", default="MSFT")
    parser.add_argument("--decision-date", default="2026-12-18")
    parser.add_argument("--query", default="Microsoft annual report revenue and operating income")
    args = parser.parse_args()
    if args.samples != 5:
        raise ValueError("The release gate is fixed to exactly five frozen public samples")
    if sha256(args.frozen_inputs) != INPUT_SHA:
        raise ValueError("Frozen public input hash mismatch")

    searcher = QualityV8Search.from_environment()
    assets = searcher.assets
    import torch
    if not torch.cuda.is_available():
        raise RuntimeError("Quality V8 requires the verified CUDA environment; CPU fallback is disabled")
    if (assets.model_home / "Qwen3-Reranker-0.6B" / "REVISION").read_text().strip() != EXPECTED_BASE_REVISION:
        raise ValueError("Base revision differs from the frozen release")
    adapter_sha = sha256(assets.adapter_dir / "adapter_model.safetensors")
    if adapter_sha != EXPECTED_ADAPTER_SHA:
        raise ValueError("Adapter SHA differs from the frozen release")

    # Run one ordinary retrieval first: the frozen implementation releases embedding
    # models before loading the reranker, which keeps the 8 GB device within its known path.
    task = Task(task_id="quality-v8-runtime-smoke", symbol=args.symbol,
                decision_date=args.decision_date, horizon_sessions=5)
    rows, trace = searcher.search(args.query, task)
    model = searcher._model()
    # The integrated scorer reads frozen query + candidate text only; it never reads Gold.
    parity = []
    for index, item in enumerate(read_jsonl(args.frozen_inputs)):
        if index >= args.samples:
            break
        ids = searcher._input_ids(model, item["query"], [row["text"] for row in item["rows"]])
        scores = searcher._scores(model, ids)
        order = sorted(range(len(scores)), key=lambda ix: (-scores[ix], ix))
        ranked = [item["rows"][ix]["chunks"][0] for ix in order]
        reference_path = args.frozen_checkpoints / f"{item['id']}.json"
        reference = json.loads(reference_path.read_text(encoding="utf-8"))["ranked_chunk_ids"]
        if ranked[:5] != reference[:5]:
            parity.append({"task_id": item["id"], "top5_match": False})
        else:
            parity.append({"task_id": item["id"], "top5_match": True})
    if len(parity) != args.samples:
        raise ValueError("Frozen public input archive did not contain five samples")

    result = {

        "status": "passed" if all(row["top5_match"] for row in parity) and rows else "failed",
        "asset_manifest_sha256": sha256(assets.manifest_path),
        "base_model_revision": EXPECTED_BASE_REVISION,
        "base_model_sha256": sha256(assets.model_home / "Qwen3-Reranker-0.6B" / "model.safetensors"),
        "adapter_sha256": adapter_sha,
        "gpu": torch.cuda.get_device_name(),
        "parity": {"sample_count": len(parity), "top5_matches": sum(row["top5_match"] for row in parity),
                   "samples": parity},
        "ordinary_query": {"status": "available" if rows else "unavailable",
            "result_count": len(rows), "candidate_pages": trace["candidate_pages"],
            "returned_pages": trace["returned_pages"], "reranker": trace["reranker_model"],
            "retrieval_ms": trace["retrieval_ms"], "reranker_ms": trace["reranker_ms"],
            "cutoff": str(searcher._catalog_instance.cutoff)},
        "glm_requests": 0,
        "glm_tokens": 0,
    }
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    if result["status"] != "passed":
        raise SystemExit(2)


if __name__ == "__main__":
    main()
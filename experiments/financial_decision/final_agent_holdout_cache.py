"""Warm only the independent Holdout embedding cache using frozen encoder workers."""
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path

from . import final_agent_holdout_data as d

base = d.base


def warm():
    from .final_agent_holdout import check_preregistration

    check_preregistration()
    packets = sorted((d.WORK / "prediction").glob("*/packet.json"))
    if len(packets) != 100:
        raise ValueError("The 100 projected prediction packets are required")
    unique = {}
    for path in packets:
        packet = base.load(path)
        base.validate_packet(packet)
        for raw in packet["evidence"]:
            item = base.pd.Evidence.model_validate(raw)
            unique[item.evidence_id] = item
    chunks = {}
    for item in unique.values():
        for row in d.source_chunks(item):
            key = row["chunk_id"]
            if key in chunks and chunks[key] != row:
                raise ValueError("Conflicting local source chunk")
            chunks[key] = row
    rows = [chunks[key] for key in sorted(chunks)]
    batches = [rows[i:i+96] for i in range(0, len(rows), 96)]
    # Warm from the tail while the main prepare verifier traverses the prefix.
    with ProcessPoolExecutor(max_workers=4, mp_context=get_context("spawn"),
                             initializer=base.pd._init_worker, initargs=(d.WORK,)) as pool:
        for index, values in enumerate(pool.map(base.pd._encode_job, reversed(batches), chunksize=1), 1):
            if not values:
                raise ValueError("Frozen local encoder returned no vectors")
            if index % 10 == 0 or index == len(batches):
                print(f"Cache warming {index}/{len(batches)} validated batches", flush=True)
    base.atomic(d.OUT / "cache-warm-audit.json", {
        "helper_sha256": base.sha256(Path(__file__)), "chunks_checked": len(rows),
        "immutable_model": "original Development BGE-small ONNX cache identity",
        "local_only": True, "holdout_returns_read": False,
    })


if __name__ == "__main__":
    warm()

"""Post-freeze independent scorer for A1-V8 public replay predictions."""
from __future__ import annotations
import json
from pathlib import Path
from . import retrieval_v8_public_replay as frozen

def validate_task_metadata(questions, inputs):
    expected = {row["id"] for row in inputs}
    if not isinstance(questions, dict) or set(questions) != expected:
        raise ValueError("Task metadata mismatch")
    return questions

def score():
    if not frozen.PREDICTION_FREEZE.is_file():
        raise FileNotFoundError("Predictions must be frozen before scoring")
    pf = frozen.read(frozen.PREDICTION_FREEZE)
    if pf.get("status") != "predictions_frozen_before_scoring":
        raise ValueError("Predictions not frozen")
    if (pf.get("protocol_sha256") != frozen.digest(frozen.FREEZE)
            or pf.get("prediction_sha256") != frozen.digest(frozen.PREDICTIONS)):
        raise ValueError("Prediction/config hash mismatch")
    pred = frozen.jsonl(frozen.PREDICTIONS)
    inputs = frozen.jsonl(frozen.INPUT)
    if len(pred) != 99 or [x["id"] for x in pred] != [x["id"] for x in inputs]:
        raise ValueError("Prediction denominator/order mismatch")

    # Gold/evidence labels are imported only after checking the prediction freeze.
    from .retrieval_v7 import query_rows
    from .retrieval_v7_index import Catalog, SOURCE
    from .retrieval_v7_score import profiles, score_records
    from .retrieval_v4 import query_hash
    from .retrieval_v6.experiment import project

    questions = validate_task_metadata(query_rows("test"), inputs)
    by_input = {r["id"]: r for r in inputs}
    by_pred = {r["id"]: r for r in pred}
    cases = {}
    for qid, item in by_input.items():
        pool = [k for row in item["rows"] for k in row["chunks"]]
        before = [row["chunks"][0] for row in item["rows"]]
        base = frozen.read(frozen.RANK_DIR / f"{qid}.json")["cases"]["qwen-2048-generic"]
        new = by_pred[qid]["ranked_chunk_ids"]
        if len(base["ranked"]) != len(item["rows"]) or len(new) != len(item["rows"]):
            raise ValueError(f"Rank length mismatch: {qid}")
        elapsed = by_pred[qid]["rerank_wall_ms"]
        cases[qid] = {
            "V7-Base": {
                "pool": pool, "ranked": base["ranked"], "return": base["ranked"][:5],
                "pre_cap": pool, "before": base.get("before", before),
                "features": base.get("features", {}), "latency": base.get("latency", {}),
            },
            "V8-Pilot-LoRA": {
                "pool": pool, "ranked": new, "return": new[:5], "pre_cap": pool,
                "before": before, "features": {},
                "latency": {
                    "total_ms": elapsed, "reranker_ms": elapsed,
                    "retrieval_ms": 0.0, "assemble_ms": 0.0,
                            "peak_allocated_bytes": 0, "peak_reserved_bytes": 0,
                },
            },
        }
    catalog = Catalog(frozen.V7_WORK, ["bm25"])
    grouped = score_records("test", questions, cases, catalog)
    summaries = profiles(grouped)
    if any(len(grouped[a]) != 99 for a in ("V7-Base", "V8-Pilot-LoRA")):
        raise ValueError("Scoring denominator mismatch")
    base, adapt = summaries["V7-Base"], summaries["V8-Pilot-LoRA"]
    if (round(base["page"]["recall@5"] * 100, 2) != 68.01
            or round(base["candidate_oracle_at_5"] * 100, 2) != 93.43):
        raise ValueError("Cached V7 rank/Oracle did not reproduce historical results")

    from .retrieval_v6.scoring import truth_for
    labels = project("test", questions, labels=True)
    truth = truth_for(labels, catalog.rows, SOURCE)
    base_id = {query_hash(qid): r for qid, r in zip(questions, grouped["V7-Base"], strict=True)}
    lora_id = {query_hash(qid): r for qid, r in zip(questions, grouped["V8-Pilot-LoRA"], strict=True)}
    per = []
    for qid, q in questions.items():
        b = base_id[query_hash(qid)]
        a = lora_id[query_hash(qid)]
        per.append({
            "id": qid, "company": q["company"],
            "page_recall_at_1": a["page"]["recall@1"],
            "page_recall_at_3": a["recall_at_3"],
            "page_recall_at_5": a["page"]["recall@5"],
            "page_recall_at_10": a["page"]["recall@10"],
            "mrr_at_10": a["page"]["mrr@10"],
            "multi_evidence": len(truth[qid][0]) > 1,
            "base_recall_at_5": b["page"]["recall@5"],
            "delta_recall_at_5": a["page"]["recall@5"] - b["page"]["recall@5"],
            "rerank_wall_ms": by_pred[qid]["rerank_wall_ms"],
        })
    up = sum(r["delta_recall_at_5"] > 0 for r in per)
    down = sum(r["delta_recall_at_5"] < 0 for r in per)
    same = 99 - up - down
    boot = frozen.cluster_bootstrap([
        {"company": r["company"], "delta": r["delta_recall_at_5"]} for r in per
    ])
    singles = [r for r in per if not r["multi_evidence"]]
    multis = [r for r in per if r["multi_evidence"]]
    def group(rows, key):
        return {"n": len(rows), "mean_page_recall_at_5":
                sum(r[key] for r in rows) / len(rows) if rows else None}

    hist7 = frozen.read(frozen.V7_ARCHIVE / "public-test.json")
    hist6 = frozen.read(frozen.ROOT / "results/a1-v6-financial-retrieval/summary.json")
    hist = {
        "V1_R3": hist6["public_baselines"]["R3"]["page"]["recall@5"],
        "V6": hist6["public_v6"]["page"]["recall@5"],
        "V7": hist7["V7"]["page"]["recall@5"],
        "V7_Candidate_Oracle@5": hist7["V7"]["candidate_oracle_at_5"],
    }
    if tuple(round(hist[k] * 100, 2) for k in (
            "V1_R3", "V6", "V7", "V7_Candidate_Oracle@5")) != (39.90, 59.09, 68.01, 93.43):
        raise ValueError("Historical V1/V6/V7 references mismatch")

    row_base = base["line_proxies"]["v51_style"]
    row_adapt = adapt["line_proxies"]["v51_style"]
    import statistics
    elapsed_ms = sorted(r["rerank_wall_ms"] for r in per)
    latency = {
        "scope": "model forward only, after tokenization; excludes tokenization, retrieval, indexing and input assembly",
        "count": len(elapsed_ms),
        "mean_ms": statistics.mean(elapsed_ms),
        "p50_ms": elapsed_ms[int(0.50 * (len(elapsed_ms) - 1))],
        "p95_ms": elapsed_ms[int(0.95 * (len(elapsed_ms) - 1))],
        "summed_forward_seconds": sum(elapsed_ms) / 1000,
        "gpu_peak_memory_captured": False,
    }
    result = {
        "status": "predictions_frozen_and_independently_scored",
        "scope": "One 99-question repeatedly used public FinanceBench replay; not an independent test set",
        "prediction_sha256": frozen.digest(frozen.PREDICTIONS),
        "prediction_freeze_sha256": frozen.digest(frozen.PREDICTION_FREEZE),
        "protocol_freeze_sha256": frozen.digest(frozen.FREEZE),
        "scorer_code_sha256": frozen.digest(Path(__file__)),
        "scoring_audit": {
            "labels_read_after_prediction_freeze": True,
            "metadata_shape_validated": "query_rows(test) returns a dict keyed by task id",
            "scoring_algorithm": "unchanged V7 page-level scorer",
            "post_freeze_change": "Scorer-only metadata normalization/validation; no prediction, model, candidate, prompt, rank or metric rule changed.",
        },
        "candidate_retrieval_recomputed": False,
        "v7_base_ranking_reused": True,
        "denominator": 99,
        "historical_page_recall_at_5": hist,
        "V7_Candidate_Oracle_at_5": base["candidate_oracle_at_5"],
        "base_v7": base,
        "pilot_lora": adapt,
        "paired_recall_at_5": {
            "improved": up, "declined": down, "unchanged": same,
            "mean_delta": boot["mean_delta"],
            "company_cluster_bootstrap_95_ci": boot,
        },
        "single_evidence": {
            "V7_Base": group(singles, "base_recall_at_5"),
            "V8_Pilot_LoRA": group(singles, "page_recall_at_5"),
        },
        "multi_evidence": {
            "V7_Base": group(multis, "base_recall_at_5"),
            "V8_Pilot_LoRA": group(multis, "page_recall_at_5"),
        },
        "complete_financial_row_coverage": {
            "metric": "V7 v51_style numeric source-row proxy; top5_complete / identified",
            "V7_Base": row_base, "V8_Pilot_LoRA": row_adapt,
            "V7_Base_rate": row_base["top5_complete"] / row_base["identified"],
            "V8_Pilot_LoRA_rate": row_adapt["top5_complete"] / row_adapt["identified"],
        },
        "latency_scope": latency["scope"],
        "latency": latency,
        "pilot_training": frozen.verify_training(),
        "glm_requests": 0, "glm_tokens": 0, "per_query": per,
        "scoring_protocol": "Unchanged V7 page-level scorer",
    }
    if frozen.RESULTS.exists():
        previous = frozen.read(frozen.RESULTS)
        if (previous.get("status") != "blocked_before_training"
                and previous.get("prediction_sha256") != result["prediction_sha256"]):
            raise FileExistsError("Refusing to replace results for different predictions")
    frozen.atomic_json(frozen.RESULTS, result)
    per_file = frozen.OUT / "public-replay-per-query.jsonl"
    body = b"".join(frozen.encoded(r) + b"\n" for r in per)
    if per_file.exists() and per_file.read_bytes() != body:
        raise FileExistsError("Refusing to replace per-query score archive for different predictions")
    if not per_file.exists():
        with per_file.open("xb") as f:
            f.write(body)
            f.flush()
            import os
            os.fsync(f.fileno())
    print(json.dumps({
        "status": result["status"], "v8_recall_at_5": adapt["page"]["recall@5"],
        "v7_recall_at_5": base["page"]["recall@5"],
        "candidate_oracle_at_5": base["candidate_oracle_at_5"],
        "improved": up, "declined": down, "unchanged": same, "glm_tokens": 0,
    }, sort_keys=True), flush=True)

if __name__ == "__main__":
    score()

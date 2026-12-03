"""Export allowlisted public aggregates from pinned Git blobs. No network or ledger access."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "demo-web/src/data/archives.json"
MANIFEST = ROOT / "demo-web/DATA-SOURCES.json"
RELEASE = "3590531e36be1ed59195490f895267f11cc57782"
FINAL = "d87f0f88912858c904779e5f4ed1645ec2daba94"
V7 = "3c9b9f26db28a92e35a6e2ac7bcaf92e99caf64c"
V8 = "4b0fd6d86ccda02f2281b38483646764c030ba36"
V6 = "1b2eab0486e8faa114779f4e06febf04e832e8f0"
URL = "https://github.com/yicheng123123/TradingAgents-Lite/blob"
sources = {}


def source(key, path, definition, commit=RELEASE, evidence_type="archived", dataset_split="not_applicable"):
    raw = subprocess.check_output(["git", "show", f"{commit}:{path}"], cwd=ROOT)
    sources[key] = {
        "type": evidence_type, "data_type": evidence_type, "dataset_split": dataset_split,
        "commit": commit, "path": path, "sha256": sha256(raw).hexdigest(),
        "definition": definition, "url": f"{URL}/{commit}/{path}",
    }
    return raw


def benchmark(key, path, definition, dataset_split="not_applicable"):
    return json.loads(source(key, f"benchmarks/{path}/summary.json", definition,
                             dataset_split=dataset_split))


def v7_retrieval(r3_recall_at_5):
    public_path = "results/a1-v7-page-ranking/public-test.json"
    reranker_path = "results/a1-v7-page-ranking/reranker-comparison.json"
    selection_path = "results/a1-v7-page-ranking/selection.json"
    candidates_path = "results/a1-v7-page-ranking/candidate-coverage.json"
    freeze_path = "results/a1-v7-page-ranking/freeze.json"
    v6_path = "results/a1-v6-financial-retrieval/summary.json"
    v6_summary = json.loads(source("retrieval_v6_public", v6_path,
        "99-question V6 public FinanceBench retrieval summary. Public Page Recall@5 and Candidate Oracle@5 are the archived V6 comparison baseline.",
        commit=V6, evidence_type="real_aggregate_json", dataset_split="public_test"))
    public = json.loads(source("retrieval_v7_public", public_path,
        "99-question public FinanceBench retrieval re-evaluation. Page Recall@k uses the original fixed page-level scoring rule; no QA accuracy is included.",
        commit=V7, evidence_type="real_aggregate_json", dataset_split="public_test"))
    reranker = json.loads(source("retrieval_v7_calibration", reranker_path,
        "49-question Calibration reranker comparisons. Used for configuration selection, not as the public result.",
        commit=V7, evidence_type="local_aggregate_json", dataset_split="calibration"))
    selection = json.loads(source("retrieval_v7_company_holdout", selection_path,
        "Company-grouped held-out selection diagnostic conditional on the globally selected candidate pool and input view.",
        commit=V7, evidence_type="local_aggregate_json", dataset_split="company_grouped_calibration"))
    source("retrieval_v7_candidate_coverage", candidates_path,
        "Multi-granularity candidate coverage and Candidate Oracle diagnostics; label-dependent metrics are upper bounds, not deployable retrieval.",
        commit=V7, evidence_type="local_aggregate_json", dataset_split="calibration")
    freeze = json.loads(source("retrieval_v7_freeze", freeze_path,
        "Frozen V7 selection protocol, model, candidate pool, view and return limit.",
        commit=V7, evidence_type="experiment_configuration", dataset_split="both_splits"))

    v7 = public["V7"]
    v6_public = v6_summary["public_v6"]
    page = v7["page"]
    latency = v7["latency"]["total_ms"]
    paired = public["paired_vs_v6"]
    status_counts = {status: sum(row["status"] == status for row in paired["paired"])
                     for status in ("improved", "regressed", "tied")}
    cal = reranker["groups"][freeze["arm"]]
    held_out = selection["held_out"]
    return {
        "sourceCommit": V7,
        "v6Public": {
            "datasetSplit": "public_test", "n": v6_public["n"],
            "recallAt5": v6_public["page"]["recall@5"],
            "candidateOracleAt5": v6_public["candidate_oracle_at_5"],
        },
        "public": {
            "datasetSplit": "public_test", "n": public["n"],
            "recallAt1": page["recall@1"], "recallAt3": page["recall@3"],
            "recallAt5": page["recall@5"], "recallAt10": page["recall@10"],
            "candidateOracleAt5": v7["candidate_oracle_at_5"],
            "documentRecallAt5": v7["document_recall_at_5_returned_chunks"],
            "meanLatencyMs": latency["mean"], "p50LatencyMs": latency["p50"],
            "p95LatencyMs": latency["p95"],
            "deltaVsR3": page["recall@5"] - r3_recall_at_5,
            "deltaVsV6": paired["mean_delta_recall_at_5"],
            "pairedVsV6Ci": paired["bootstrap_95_ci"],
            "pairedVsV6QuestionCounts": status_counts,
        },
        "calibration": {
            "datasetSplit": "calibration", "n": cal["n"],
            "recallAt5": cal["page"]["recall@5"],
            "candidateOracleAt5": cal["candidate_oracle_at_5"],
            "companyHeldOutRecallAt5": held_out["page"]["recall@5"],
            "companyHeldOutN": held_out["n"],
        },
        "configuration": {
            "pool": freeze["pool"], "arm": freeze["arm"], "view": freeze["view"],
            "model": "Qwen3-Reranker-0.6B", "precision": "FP16",
            "maxInputTokens": 2048, "returnTopK": freeze["return_k"],
            "runtimeDefault": False, "fineTuned": False,
        },
        "limits": {
            "targetPublicRecallAt5": 0.80, "independentGeneralizationValidated": False,
            "publicDatasetPreviouslyReused": True, "realGlmRequests": public["glm_requests"],
            "realGlmTokens": public["glm_tokens"],
        },
    }


def v8_retrieval():
    def archive(key, filename, definition, split):
        return json.loads(source(key, f"results/a1-v8-lora-reranker/{filename}", definition,
                                 commit=V8, evidence_type="real_aggregate_json", dataset_split=split))

    replay = archive("retrieval_v8_public", "public-replay-results.json",
                     "99-question public replay on frozen V7 candidates. Page Recall@k, paired company bootstrap and reranker-only latency.",
                     "public_test")
    dev = archive("retrieval_v8_pilot_dev", "pilot-results.json",
                  "50 Pilot Development queries used for checkpoint acceptance. Support-page Recall@5; reported separately from FinanceBench.",
                  "pilot_development")
    profile = archive("retrieval_v8_resources", "resource-profile.json",
                      "Trainable and total parameter counts and logged Pilot optimizer time.",
                      "pilot_train")
    negatives = archive("retrieval_v8_negatives", "pilot-hard-negatives.json",
                        "Screened Pilot hard-negative categories and training pair counts.", "pilot_train")
    training = replay["pilot_training"]
    paired = replay["paired_recall_at_5"]
    counts = {key: paired[key] for key in ("improved", "declined", "unchanged")}
    baseline, tuned = (replay[arm]["page"] for arm in ("base_v7", "pilot_lora"))
    assert replay["denominator"] == sum(counts.values()) == 99
    assert replay["base_v7"]["candidate_oracle_at_5"] == replay["pilot_lora"]["candidate_oracle_at_5"]
    assert sum(negatives["negative_counts"].values()) == training["training_pairs"]
    return {
        "sourceCommit": V8,
        "public": {
            "n": replay["denominator"], "base": baseline, "lora": tuned,
            "candidateOracleAt5": replay["pilot_lora"]["candidate_oracle_at_5"],
            "deltaUnrounded": paired["mean_delta"],
            "pairedCi": paired["company_cluster_bootstrap_95_ci"]["ci_95"],
            "pairedCounts": counts,
            "matchedSupportPages": replay["pilot_lora"]["rank_migration"]["matched"],
            "baseMedianSupportRank": replay["base_v7"]["rank_migration"]["median_after"],
            "loraMedianSupportRank": replay["pilot_lora"]["rank_migration"]["median_after"],
            "forwardLatencyMs": replay["pilot_lora"]["latency"]["reranker_ms"],
        },
        "pilotDev": {
            "n": dev["dev_count"],
            "baseRecallAt5": dev["base"]["support_page_recall_at_5"],
            "loraRecallAt5": dev["pilot_lora"]["support_page_recall_at_5"],
        },
        "training": {
            "parameters": profile["trainable_parameters"], "totalParameters": profile["total_parameters"],
            "queries": training["train_queries"], "pairs": training["training_pairs"],
            "steps": training["optimizer_steps"], "epochs": training["epochs"],
            "optimizerStepSeconds": profile["one_epoch_training_step_seconds_sum"],
            "peakAllocatedBytes": training["peak_training_allocated_bytes"],
            "peakReservedBytes": training["peak_training_reserved_bytes"],
        },
    }


def financial_groups(groups, layout):
    if layout == "pilot":
        fields = ("n", "ok", "future_evidence_violations", "total_tokens", "mean_tokens", "latency_p95_seconds")
    else:
        fields = ("planned_n", "completed_n", "pit_violation_tasks", "total_tokens_charged",
                  "mean_tokens_per_planned_task", "p95_latency_seconds")
    return [
        dict(zip(("planned", "completed", "pit", "tokens", "meanTokens", "p95"), (row[key] for key in fields), strict=True))
        | {"arm": arm, "meanAlpha": row["mean_alpha"], "medianAlpha": row["median_alpha"],
           "direction": row["conditional_direction_accuracy"], "directionN": row["direction_denominator"],
           "nonhold": row["nonhold_coverage"], "completion": row["completion_rate"]}
        for arm, row in groups.items()
    ]


def pairwise(pairs):
    return [{"pair": pair, "delta": row["mean_alpha_difference"], "ci": row["bootstrap_95_ci"],
             "n": row.get("paired", row.get("common_successful_tasks"))} for pair, row in pairs.items()]


def timeout_data():
    path = "results/final-agent-development-001/r2-timeout-resolution.json"
    data = json.loads(source("timeouts", path, "Two terminal Development provider timeouts. "
                             "Only conservative charges and checkpoint outcome are exported.", FINAL))
    failures = data["historical_terminal_failures"].values()
    return [{"label": f"Timeout {i}", "charged": row["ledger_receipt"]["charged_tokens"],
             "terminal": row["ledger_receipt"]["status"], "usage": data["provider_usage"],
             "retried": data["retry_authorized"]} for i, row in enumerate(failures, 1)]


def exports():
    finance = benchmark("financebench", "financebench", "99 public questions per arm. Final answer "
                        "correctness after adjudication. Evidence recall is a page-level proxy.",
                        dataset_split="public_qa_test")
    retrieval = benchmark("retrieval", "retrieval", "Mean page-anchor Recall@5 across 99 public Test "
                          "questions. Historical V1–V6 re-evaluations.", dataset_split="public_test_v1_v6")
    memory = benchmark("memory", "memory", "M3 context serialization bytes summed across offline "
                       "replay. Retained evidence references as a separate count.")
    harness = benchmark("harness", "harness", "Matched offline fault injection completion and "
                        "offline role calls in fixed D1 versus conditional D2.")
    pilot = benchmark("pilot", "financial_decision/pilot", "20 Development pilot tasks per arm. "
                      "T0–T4. Decision outcomes are benchmark Alpha, not portfolio returns.")
    development = benchmark("development", "financial_decision/development", "80 tasks per arm "
                            "with 20 Pilot predictions reused. T0–T2. Two terminal timeouts.")
    holdout = benchmark("holdout", "financial_decision/holdout", "100 tasks per arm. H0–H2. "
                        "Common successful pairs, date-block bootstrap for 95% CI.",
                        dataset_split="financial_decision_holdout")
    retrieval_v7 = v7_retrieval(retrieval["recall_at_5_percent"]["V1/R3"] / 100)
    timeouts = timeout_data()
    source("resume", "results/final-agent-development-001/r2-protocol-amendment.md",
           "Approved Development R2 resume sequence and terminal failure policy.", FINAL)
    source("mock", "tradingagents_lite/demo.py", "Synthetic prices and local MockEndpoint. No provider HTTP.",
           evidence_type="synthetic")
    source("context", "tradingagents_lite/context_selection.py",
           "C1 query-aware Python selector run against authored synthetic paragraphs.", evidence_type="synthetic")
    source("debate", "tradingagents_lite/agents.py", "D2 rules ported to a browser simulation.", evidence_type="synthetic")
    source("memoryRules", "tradingagents_lite/memory.py", "M3 score and exponential 30-day time decay.",
           evidence_type="synthetic")
    source("s3", "tradingagents_lite/decision_retrieval.py", "Released H2 fixed-query S3 and 3,200-byte C1 envelope.")
    source("rrf", "tradingagents_lite/rag.py", "RRF rank fusion. Teaching ranks and scores are authored synthetic inputs.",
           evidence_type="synthetic")
    source("budgetRules", "tradingagents_lite/token_budget.py", "Conservative reservation formula and atomic local ledger.",
           evidence_type="synthetic")
    finance_keys = ("answer_correct", "answer_total", "completion", "page_proxy_evidence_recall",
                    "total_tokens", "mean_tokens", "latency_mean_seconds", "latency_p95_seconds")
    additional = development["groups"]["additional_60"]
    return {
        "sources": sources,
        "financebench": [{"arm": arm} | {k: finance["results"][arm][k] for k in finance_keys}
                         for arm in finance["arms"]],
        "retrieval": retrieval, "retrieval_v7": retrieval_v7, "retrieval_v8": v8_retrieval(),
        "memory": memory, "harness": harness, "timeouts": timeouts,
        "decision": {
            "pilot": {"groups": financial_groups(pilot["groups"], "pilot"), "pairs": pairwise(pilot["pairs"]),
                      "selected": pilot["selected"]},
            "development": {"groups": financial_groups(development["groups"]["development_80"], "development"),
                            "pairs": pairwise(development["paired"]["development_80"]),
                            "additional": financial_groups(additional, "development"),
                            "additionalPairs": pairwise(development["paired"]["additional_60"])},
            "holdout": {"groups": financial_groups(holdout["groups"], "holdout"), "pairs": pairwise(holdout["pairs"]),
                        "pit": holdout["execution"]["PIT_violations"], "default": holdout["selection"]["default"],
                        "research": holdout["selection"]["research"]},
        },
    }



def manifest(content):
    def artifact(path, kind, keys, raw=None):
        if raw is None:
            raw = (ROOT / path).read_bytes()
        return {"path": path, "type": kind, "sha256": sha256(raw).hexdigest(),
                "sources": [sources[key] for key in keys]}

    items = [
        artifact("demo-web/src/data/archives.json", "archived_aggregates",
                 ("financebench", "retrieval", "retrieval_v6_public", "retrieval_v7_public", "retrieval_v7_calibration",
                  "retrieval_v7_company_holdout", "retrieval_v7_candidate_coverage", "retrieval_v7_freeze",
                  "retrieval_v8_public", "retrieval_v8_pilot_dev", "retrieval_v8_resources", "retrieval_v8_negatives",
                  "memory", "harness", "pilot", "development", "holdout", "timeouts", "resume"),
                 content.encode("utf-8")),
        artifact("demo-web/src/data/mock.json", "synthetic_mock_outputs", ("mock", "context", "debate")),
        artifact("demo-web/src/models.ts", "synthetic_example_inputs", ("rrf", "memoryRules", "debate")),
        artifact("demo-web/src/harness.tsx", "synthetic_fault_examples", ("budgetRules", "resume")),
    ]
    return json.dumps({"schema": 2, "releaseCommit": RELEASE, "artifacts": items},
                      indent=2, ensure_ascii=False) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Check committed export without rewriting.")
    args = parser.parse_args()
    content = json.dumps(exports(), indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    manifest_content = manifest(content)
    if args.check:
        if MANIFEST.read_text(encoding="utf-8") != manifest_content:
            parser.exit(1, "DATA-SOURCES.json differs from current artifacts\n")
        if OUT.read_text(encoding="utf-8") != content:
            parser.exit(1, "archives.json differs from pinned inputs\n")
    else:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(content, encoding="utf-8")
        MANIFEST.write_text(manifest_content, encoding="utf-8")

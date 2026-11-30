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
URL = "https://github.com/yicheng123123/TradingAgents-Lite/blob"
sources = {}


def source(key, path, definition, commit=RELEASE, evidence_type="archived"):
    raw = subprocess.check_output(["git", "show", f"{commit}:{path}"], cwd=ROOT)
    sources[key] = {
        "type": evidence_type, "commit": commit, "path": path, "sha256": sha256(raw).hexdigest(),
        "definition": definition, "url": f"{URL}/{commit}/{path}",
    }
    return raw


def benchmark(key, path, definition):
    return json.loads(source(key, f"benchmarks/{path}/summary.json", definition))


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
                        "correctness after adjudication. Evidence recall is a page-level proxy.")
    retrieval = benchmark("retrieval", "retrieval", "Mean page-anchor Recall@5 across 99 public Test "
                          "questions. Local retrieval re-evaluations.")
    memory = benchmark("memory", "memory", "M3 context serialization bytes summed across offline "
                       "replay. Retained evidence references as a separate count.")
    harness = benchmark("harness", "harness", "Matched offline fault injection completion and "
                        "offline role calls in fixed D1 versus conditional D2.")
    pilot = benchmark("pilot", "financial_decision/pilot", "20 Development pilot tasks per arm. "
                      "T0–T4. Decision outcomes are benchmark Alpha, not portfolio returns.")
    development = benchmark("development", "financial_decision/development", "80 tasks per arm "
                            "with 20 Pilot predictions reused. T0–T2. Two terminal timeouts.")
    holdout = benchmark("holdout", "financial_decision/holdout", "100 tasks per arm. H0–H2. "
                        "Common successful pairs, date-block bootstrap for 95% CI.")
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
        "retrieval": retrieval, "memory": memory, "harness": harness, "timeouts": timeouts,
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
                 ("financebench", "retrieval", "memory", "harness", "pilot", "development",
                  "holdout", "timeouts", "resume"), content.encode("utf-8")),
        artifact("demo-web/src/data/mock.json", "synthetic_mock_outputs", ("mock", "context", "debate")),
        artifact("demo-web/src/models.ts", "synthetic_example_inputs", ("rrf", "memoryRules", "debate")),
        artifact("demo-web/src/harness.tsx", "synthetic_fault_examples", ("budgetRules", "resume")),
    ]
    return json.dumps({"schema": 1, "releaseCommit": RELEASE, "artifacts": items},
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

"""Allowlisted published adjudications; no API, private predictions or benchmark data downloads."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess

DEMO = Path(__file__).resolve().parents[1]
COMMIT = "c52b494a0954e22b20f4d28ad2ef71160ecaf761"
SCORE_PATH = "docs/financebench-v2-formal-item-scores.json"
REPORT_PATH = "docs/financebench-v2-formal-report.md"
DATASET = "https://github.com/patronus-ai/financebench/tree/cc39aeb4afdf33909ee1412188bf89035950c2eb"
TARGET = DEMO / "src/data/research-cases.json"
FIELDS = ("arm", "status", "final_verdict", "evidence_page_hits", "evidence_page_total",
          "citations", "valid_citations", "tokens_charged", "tool_calls", "latency_seconds")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    raw = subprocess.check_output(["git", "show", f"{COMMIT}:{SCORE_PATH}"], cwd=DEMO)
    scores = json.loads(raw)["items"]
    facts_raw = (DEMO / "scripts/research-filing-facts.json").read_bytes()
    cases = json.loads(facts_raw)
    assert len(scores) == 396
    for case in cases.values():
        rows = [row for row in scores if row["id"] == case["taskId"]]
        assert [row["arm"] for row in rows] == ["FB0", "FB1", "FB2", "FB3"]
        case["results"] = [{key: row[key] for key in FIELDS} for row in rows if row["arm"] != "FB3"]
    source = dict(commit=COMMIT, scorePath=SCORE_PATH, reportPath=REPORT_PATH,
                  scoreSha256=sha256(raw).hexdigest(), factsSha256=sha256(facts_raw).hexdigest(),
                  dataset=DATASET,
                  scope="Public test only. Score metadata and independently transcribed SEC numerical facts; no model answers, queries, or trace text.")
    result = json.dumps(dict(source=source, cases=cases), indent=2, ensure_ascii=False) + "\n"
    if args.check:
        if not TARGET.exists() or TARGET.read_text(encoding="utf-8") != result:
            parser.exit(1, "research-cases.json differs from the pinned public scores or reviewed SEC facts\n")
    else:
        TARGET.write_text(result, encoding="utf-8")


if __name__ == "__main__":
    main()

"""Compare five public archived rankings and run a ten-job residency probe."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from time import monotonic

from tradingagents_lite.quality_v8 import QualityRanker, order_scores, sha256_file

FIXTURES = ("financebench_id_04209", "financebench_id_00005", "financebench_id_00394",
            "financebench_id_00299", "financebench_id_00711")
INPUT_SHA = "eb61049592b326ed5c91ae114b986325af6f3e617abfbb4b8214bcffe715a1f6"
PRED_SHA = "80312080df7b880f7d03121a049532b2d0b7f90a3983bbf564db6dbf5600632c"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("inputs", "predictions", "base", "adapter", "out"):
        parser.add_argument("--"+name, required=True, type=Path)
    parser.add_argument("--repeats", default=10, type=int)
    args = parser.parse_args()
    if sha256_file(args.inputs) != INPUT_SHA or sha256_file(args.predictions) != PRED_SHA:
        raise ValueError("published fixture identity mismatch")

    def selected(path):
        with path.open() as data:
            return {row["id"]: row for line in data if (row := json.loads(line))["id"] in FIXTURES}

    inputs, expected = selected(args.inputs), selected(args.predictions)
    ranker = QualityRanker(args.base, args.adapter)
    report = {"identity": ranker.identity, "load_count": 1, "provider_requests": 0, "fixtures": [], "residency": []}
    for id in FIXTURES:
        item, reference = inputs[id], expected[id]
        sha = hashlib.sha256(json.dumps(item, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()).hexdigest()
        if sha != reference["query_input_sha256"]:
            raise ValueError("candidate rows changed")
        scores, metrics = ranker.score(item["query"], [r["text"] for r in item["rows"]])
        delta = max(abs(x-y) for x,y in zip(scores, reference["candidate_scores"], strict=True))
        top = [item["rows"][i]["chunks"][0] for i in order_scores(scores)[:5]]
        row = {"id": id, "max_logit_delta": delta, "ordered_top5": top == reference["ranked_chunk_ids"][:5], **metrics}
        report["fixtures"].append(row)
        print(json.dumps(row), flush=True)
    case = inputs[FIXTURES[2]]
    for i in range(args.repeats):
        start = monotonic()
        _, metrics = ranker.score(case["query"], [r["text"] for r in case["rows"]])
        whole_device = subprocess.check_output(["nvidia-smi", "--query-gpu=memory.used",
                                               "--format=csv,noheader,nounits"], text=True)
        row = {"job": i+1, "elapsed_ms": (monotonic()-start)*1000,
               "device_used_mib_after_job": int(whole_device.splitlines()[0]), **metrics}
        report["residency"].append(row)
        print(json.dumps(row), flush=True)
    fixtures = all(row["ordered_top5"] and row["max_logit_delta"] <= .10 for row in report["fixtures"])
    rows = report["fixtures"] + report["residency"]
    resources = all(row["peak_reserved_bytes"] <= 6*1024**3 and row["rerank_ms"] <= 60_000 for row in rows)
    if args.repeats >= 10:
        stable = report["residency"]
        resources = resources and (
            max(row["steady_allocated_bytes"] for row in stable[-5:]) -
            max(row["steady_allocated_bytes"] for row in stable[:5]) <= 128*1024**2)
        resources = resources and all(row["device_used_mib_after_job"] <= 7*1024 for row in stable)
    report.update(parity_passed=fixtures, measured_resources_passed=resources, repeats=args.repeats)
    args.out.write_text(json.dumps(report, indent=2)+"\n")
    raise SystemExit(0 if fixtures and resources else 1)


if __name__ == "__main__":
    main()

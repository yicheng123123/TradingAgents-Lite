"""Audit data discovery and capture V7 scoring inputs without running a replay."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
from tempfile import NamedTemporaryFile

ROOT = Path(__file__).resolve().parents[1]
V7 = "3c9b9f26db28a92e35a6e2ac7bcaf92e99caf64c"
V7_DIR = ROOT.parent / "tradingagents-a1-v7"
RUN = ROOT / "data/a1-v8"
V7_ARCHIVE = ROOT / "results/a1-v7-page-ranking"
OUT = ROOT / "results/a1-v8-lora-reranker"
FINQA = "0f16e2867befa6840783e58be38c9efb9229d742"
TATQA = "870accc41953dcde885aabeb963d94aabdc0fbc3"
LOCATOR = re.compile(r"([A-Za-z0-9.-]+)/([0-9]{4})/page_([0-9]+)\.pdf")
# Direct ticker exclusions only. These are a discovery screen, not a verified
# historical issuer graph. Every proposed issuer still needs an affiliation audit.
KNOWN_PUBLIC_TICKERS = frozenset("""
MMM AES AMD ATVI ADBE AMZN AMCR AXP AWK BBY SQ XYZ BA CVS KO GLW COST FL GIS
JPM JNJ KHC LMT MGM MSFT NFLX NKE PYPL PEP PFE ULTA VZ WMT
""".split())


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def encoded(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False).encode("utf-8")


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if read(path) != value:
            raise FileExistsError(f"Refusing to replace different evidence: {path}")
        return
    with path.open("xb") as stream:
        stream.write(encoded(value) + b"\n")


def baseline():
    v6 = read(ROOT / "results/a1-v6-financial-retrieval/summary.json")
    public = read(V7_ARCHIVE / "public-test.json")
    freeze = read(V7_ARCHIVE / "freeze.json")
    calibration = read(V7_ARCHIVE / "reranker-comparison.json")["groups"][freeze["arm"]]
    public_arm = public["V7"]
    score = {
        "R3_recall_at_5": v6["public_baselines"]["R3"]["page"]["recall@5"],
        "V6_recall_at_5": v6["public_v6"]["page"]["recall@5"],
        "V7_calibration_recall_at_5": calibration["page"]["recall@5"],
        "V7_public_recall_at_5": public_arm["page"]["recall@5"],
        "V7_public_candidate_oracle_at_5": public_arm["candidate_oracle_at_5"],
        "V7_public_recall_at_1": public_arm["page"]["recall@1"],
        "V7_public_recall_at_10": public_arm["page"]["recall@10"],
        "V7_mean_latency_seconds": public_arm["latency"]["total_ms"]["mean"] / 1000,
        "V7_p95_latency_seconds": public_arm["latency"]["total_ms"]["p95"] / 1000,
    }
    expected = [39.90, 59.09, 80.61, 68.01, 93.43, 32.83, 77.61, 22.27, 31.63]
    if [round(v * (1 if "latency" in k else 100), 2) for k, v in score.items()] != expected:
        raise ValueError("V7 baseline deviated from published results")
    return {"base_commit": V7, "calibration_count": calibration["n"],
            "public_count": public["n"], "measurements": score,
            "freeze_sha256": digest(V7_ARCHIVE / "freeze.json")}


def discovery():
    base = RUN / "discovery"
    finqa = base / "FinQA-train.json"
    tatqa = base / "TAT-QA-train.json"
    public = ROOT.parent / "tradingagents-lite/data/financebench/data/financebench_open_source.jsonl"
    freeze = read(V7_ARCHIVE / "freeze.json")
    if digest(public) != freeze["hashes"]["data"][public.name]:
        raise ValueError("FinanceBench discovery source differs from V7")
    companies = Counter()
    with public.open(encoding="utf-8") as stream:
        for line in stream:
            companies[json.loads(line)["company"]] += 1

    reasons = Counter()
    potential = Counter()
    rows = read(finqa)
    reports = set()
    pages = set()
    for row in rows:
        locator = LOCATOR.fullmatch(row["filename"])
        if not locator:
            reasons["missing_page_locator"] += 1
            continue
        ticker, year, page = locator.groups()
        ticker = ticker.upper()
        if ticker in KNOWN_PUBLIC_TICKERS:
            reasons["direct_public_ticker_match"] += 1
            continue
        reasons["requires_issuer_report_and_support_page_verification"] += 1
        potential[ticker] += 1
        reports.add((ticker, year))
        pages.add((ticker, year, int(page)))

    tat = read(tatqa)
    tat_items = sum(len(row["questions"]) for row in tat)
    return {
        "status": "not_cleared_for_training",
        "public_reference": {"sha256": digest(public), "source_rows": sum(companies.values()),
                             "distinct_company_labels": len(companies), "v7_evaluation_rows": 148},
        "FinQA": {"commit": FINQA, "sha256": digest(finqa), "questions": len(rows),
                  "discovery_disposition": reasons, "potential_tickers": len(potential),
                  "potential_reports": len(reports), "potential_page_locators": len(pages)},
        "TAT-QA": {"commit": TATQA, "sha256": digest(tatqa), "contexts": len(tat),
                   "questions": tat_items,
                   "context_fields": sorted({key for row in tat for key in row}),
                   "question_fields": sorted({key for row in tat for q in row["questions"] for key in q}),
                   "disposition": "no auditable filing or page locator in the upstream training schema"},
        "checks": {"direct_ticker_exclusion": "discovery_only",
                   "historical_issuer_and_affiliation": "pending",
                   "accession_and_pdf_hash_overlap": "pending",
                   "query_and_evidence_reuse": "pending",
                   "false_negative_review": "pending"},
        "eligible": {"train": 0, "dev": 0, "independent_test": 0},
    }


def capture_v7_inputs():
    from .retrieval_v7 import query_rows, retrieval_input
    from .retrieval_v7_index import Catalog
    from .retrieval_v7_rank import paired_text

    frozen = read(V7_ARCHIVE / "freeze.json")
    work = V7_DIR / "data/a1-v7/001"
    if (frozen["pool"], frozen["view"], frozen["arm"], frozen["return_k"]) != (
            "P4-hybrid/100", "joint", "qwen-2048-generic", 5):
        raise ValueError("Unexpected V7 configuration")
    for filename, expected in frozen["hashes"]["index"].items():
        if digest(work / filename) != expected:
            raise ValueError(f"V7 index differs: {filename}")
    from .retrieval_v7_index import V3_INDEX, V4_INDEX, LAYOUT
    for key, path in (("V3_index", V3_INDEX), ("V4_index", V4_INDEX), ("V6_layout", LAYOUT)):
        if digest(path) != frozen["hashes"]["data"][key]:
            raise ValueError(f"V7 index differs: {key}")
    from .retrieval_v6.engine import DATASET
    if digest(DATASET) != frozen["hashes"]["data"][DATASET.name]:
        raise ValueError("V7 query source differs")
    catalog = Catalog(work, ["bm25", *frozen["models"]])
    output = RUN / "v7-inputs"
    output.mkdir(parents=True, exist_ok=True)
    manifest = {"base_commit": V7, "pool": frozen["pool"], "view": frozen["view"], "splits": {}}
    for split, prefix in (("calibration", "calibration"), ("test", "public")):
        cache_file = work / f"{prefix}-retrieval.json"
        cache = read(cache_file)
        questions = query_rows(split)
        if set(cache["ranks"]) != set(questions) or cache["active"] != frozen["models"]:
            raise ValueError(f"V7 candidate cache differs: {split}")
        path = output / f"{split}.jsonl"
        pairs = 0
        with NamedTemporaryFile(mode="wb", dir=output, delete=False) as stream:
            for query_id, q in questions.items():
                rows, _, _ = retrieval_input(q, catalog, cache, frozen["pool"])
                payload = {"id": query_id, "query": q["query"], "rows": [
                    {"page": list(row["page"]), "chunks": row["chunks"],
                     "text": paired_text(row, catalog, frozen["view"])} for row in rows]}
                pairs += len(rows)
                stream.write(encoded(payload) + b"\n")
            temp = Path(stream.name)
        candidate_hash = digest(temp)
        if path.exists():
            if digest(path) != candidate_hash:
                raise FileExistsError(f"V7 inputs differ: {path}")
            temp.unlink()
        else:
            temp.rename(path)
        manifest["splits"][split] = {"queries": len(questions), "query_page_pairs": pairs,
                                     "source_cache_sha256": digest(cache_file),
                                     "input_jsonl_sha256": candidate_hash}
    return manifest


def verify_v7_candidate_order():
    result = {}
    work = V7_DIR / "data/a1-v7/001"
    manifest = read(OUT / "v7-input-manifest.json")["splits"]
    for split, archive in (("calibration", "cal-compare-qwen"), ("test", "public-rank")):
        path = RUN / "v7-inputs" / (split + ".jsonl")
        sha = digest(path)
        if sha != manifest[split]["input_jsonl_sha256"]:
            raise ValueError(f"Frozen V7 input differs: {split}")
        query_ids = set()
        with path.open(encoding="utf-8") as stream:
            for line in stream:
                frozen = json.loads(line)
                query_id = frozen["id"]
                if query_id in query_ids or not re.fullmatch(r"financebench_id_[0-9]+", query_id):
                    raise ValueError("Invalid or duplicate FinanceBench query ID")
                query_ids.add(query_id)
                old = read(work / archive / (query_id + ".json"))
                group = old["cases"]["qwen-2048-generic"]
                rows = frozen["rows"]
                representatives = [row["chunks"][0] for row in rows]
                chunk_pool = list(dict.fromkeys(key for row in rows for key in row["chunks"]))
                if representatives != group["before"] or chunk_pool != group["pool"]:
                    raise ValueError(f"Historical pool differs: {query_id}")
        if len(query_ids) != manifest[split]["queries"]:
            raise ValueError(f"Frozen denominator differs: {split}")
        result[split] = {"queries": len(query_ids), "candidate_order_and_chunk_pool_match": True,
                         "input_sha256": sha}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("audit", "capture", "verify-pools"))
    args = parser.parse_args()
    if args.phase == "audit":
        write(OUT / "baseline-audit.json", baseline())
        write(OUT / "leakage-audit.json", discovery())
    elif args.phase == "capture":
        write(OUT / "v7-input-manifest.json", capture_v7_inputs())
    else:
        write(OUT / "v7-input-parity.json", verify_v7_candidate_order())


if __name__ == "__main__":
    main()

"""Versioned offline re-screen of cached A1-V8 retrieval candidates."""
from __future__ import annotations

from collections import Counter, defaultdict
from hashlib import sha256
import json
import os
import shutil
from pathlib import Path

from tradingagents_lite.retrieval_v8_mining import (
    classify_candidate,
    digest,
    read_jsonl,
    sha256_text,
)

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "data/a1-v8"
OUT = ROOT / "results/a1-v8-lora-reranker"
INDEX = RUN / "pilot-p4-v1"
TRAIN = RUN / "pilot-private/train-queries-v4.jsonl"
DEV = RUN / "pilot-private/dev-queries-v4.jsonl"
PAGES = RUN / "pilot-pages-v2.jsonl"
V1_RESULTS = INDEX / "retrieval-results.jsonl"
V1_PAIRS = INDEX / "negative-pairs.jsonl"
V2_RESULTS = INDEX / "retrieval-results-v2.jsonl"
V2_PAIRS = INDEX / "negative-pairs-v2.jsonl"
SUMMARY = OUT / "pilot-hard-negatives.json"
V1_SUMMARY = OUT / "pilot-hard-negatives-initial-v1.json"
REVIEW = OUT / "pilot-hard-negative-review.json"


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()


def input_pages_for(record):
    by_input = defaultdict(set)
    for evidence in record["evidence"]:
        by_input[(evidence["metric"], int(evidence["year"]))].add(
            (evidence["document_id"], int(evidence["page"]))
        )
    return by_input


def screen_cached_candidates(record, result, page_text_by_key):
    ranked = result["ranked_candidates"]
    contexts = result["candidate_texts"]
    if len(ranked) != len(contexts):
        raise ValueError("candidate context/rank count mismatch")
    input_pages = input_pages_for(record)
    labels = []
    for rank, (candidate, context) in enumerate(zip(ranked, contexts), 1):
        if candidate.get("reranker_rank") != rank:
            raise ValueError("candidate order is inconsistent with reranker rank")
        if candidate.get("text_sha256") != sha256_text(context):
            raise ValueError("cached candidate context hash mismatch")
        page_key = tuple(candidate["page"])
        if page_key not in page_text_by_key:
            raise ValueError("candidate page is absent from frozen page cache")
        labels.append(
            classify_candidate(record, page_text_by_key[page_key], page_key, input_pages)
        )
    return labels


def atomic_json(path, payload, *, replace=False):
    path = Path(path)
    tmp = path.with_name(path.name + ".tmp")
    if tmp.exists():
        raise FileExistsError(f"temporary output exists: {tmp.name}")
    if path.exists() and not replace:
        raise FileExistsError(f"output exists: {path.name}")
    tmp.write_bytes(json_bytes(payload))
    if replace:
        os.replace(tmp, path)
    else:
        os.rename(tmp, path)


def write_jsonl_exclusive(path, rows):
    path = Path(path)
    tmp = path.with_name(path.name + ".tmp")
    if path.exists() or tmp.exists():
        raise FileExistsError(f"versioned output exists: {path.name}")
    with tmp.open("x", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    os.rename(tmp, path)


def remine_cached():
    if V2_RESULTS.exists() or V2_PAIRS.exists() or REVIEW.exists():
        raise FileExistsError("V2 remine output already exists; preserve it and use a new version")
    old_summary = json.loads(SUMMARY.read_text(encoding="utf-8"))
    if old_summary.get("negative_pairs_sha256") != digest(V1_PAIRS):
        raise ValueError("V1 pair archive does not match its summary")
    if old_summary.get("retrieval_results_sha256") != digest(V1_RESULTS):
        raise ValueError("V1 retrieval archive does not match its summary")
    if V1_SUMMARY.exists():
        if V1_SUMMARY.read_bytes() != SUMMARY.read_bytes():
            raise FileExistsError("V1 summary backup exists with different content")
    else:
        with V1_SUMMARY.open("xb") as handle:
            handle.write(SUMMARY.read_bytes())

    train = read_jsonl(TRAIN)
    dev = read_jsonl(DEV)
    records = train + dev
    if len(train) != 200 or len(dev) != 50:
        raise ValueError("frozen Pilot query counts changed")
    record_by_id = {row["query_id"]: row for row in records}
    train_ids = {row["query_id"] for row in train}
    if len(record_by_id) != len(records):
        raise ValueError("duplicate query ID in frozen Pilot data")

    v1_results = read_jsonl(V1_RESULTS)
    if len(v1_results) != 250:
        raise ValueError("cached V1 retrieval archive does not contain 250 rows")
    result_by_id = {row["query_id"]: row for row in v1_results}
    if len(result_by_id) != len(v1_results) or set(result_by_id) != set(record_by_id):
        raise ValueError("cached retrieval rows differ from frozen Pilot query IDs")

    old_pairs = read_jsonl(V1_PAIRS)
    positive_by_id = {}
    old_group_counts = Counter()
    for row in old_pairs:
        qid = row["query_id"]
        if qid not in train_ids:
            raise ValueError("V1 pair archive contains a non-Train query")
        old_group_counts[qid] += 1
        previous = positive_by_id.setdefault(qid, row["positive"])
        if previous != row["positive"]:
            raise ValueError("V1 positive context differs within a query")
    if set(positive_by_id) != train_ids or any(old_group_counts[q] not in (2, 3) for q in train_ids):
        raise ValueError("V1 pair archive cannot supply one frozen positive per Train query")

    pages = read_jsonl(INDEX / "p2.jsonl")
    page_text_by_key = {
        (row["document_id"], int(row["page"])): row["text"] for row in pages
    }
    if len(page_text_by_key) != len(pages):
        raise ValueError("duplicate page key in frozen P2 index")

    pair_rows = []
    rewritten_rows = []
    per_query_counts = Counter()
    negative_counts = Counter()
    uncertain_counts = Counter()
    candidate_pages = 0
    support_inputs = 0
    candidate_support_inputs = 0
    base_dev_hits = 0
    base_dev_required_coverage = 0

    for record in records:
        qid = record["query_id"]
        original = result_by_id[qid]
        labels = screen_cached_candidates(record, original, page_text_by_key)
        output = dict(original)
        output["negative_mining_version"] = 2
        output["text_quality_screen"] = "mixed_script_letter_ratio_v1"
        output["candidate_count"] = len(output["ranked_candidates"])
        candidate_pages += output["candidate_count"]
        input_pages = input_pages_for(record)
        support_pages = set().union(*input_pages.values()) if input_pages else set()
        candidate_page_keys = [tuple(x["page"]) for x in output["ranked_candidates"]]
        top5_pages = {tuple(x["page"]) for x in output["ranked_candidates"][:5]}
        if record in dev:
            if support_pages & top5_pages:
                base_dev_hits += 1
            required = [(x["metric"], int(x["year"])) for x in record["inputs"]]
            if all(input_pages[key] & top5_pages for key in required):
                base_dev_required_coverage += 1
        for item in record["inputs"]:
            support_inputs += 1
            key = (item["metric"], int(item["year"]))
            if any(page in input_pages.get(key, set()) for page in candidate_page_keys):
                candidate_support_inputs += 1

        if qid in train_ids:
            chosen = []
            inspected_uncertain = Counter()
            for candidate, context, label in zip(
                output["ranked_candidates"], output["candidate_texts"], labels
            ):
                if label == "positive" or label == "uncertain_partial_support":
                    if label.startswith("uncertain"):
                        inspected_uncertain[label] += 1
                    continue
                if label.startswith("uncertain"):
                    inspected_uncertain[label] += 1
                    continue
                chosen.append((candidate, context, label))
                if len(chosen) == 3:
                    break
            uncertain_counts.update(inspected_uncertain)
            output.pop("hard_negatives", None)
            if len(chosen) < 2:
                output["hard_negative_status"] = "fewer_than_two_confident_negatives"
            else:
                output["hard_negative_status"] = "mined_v2"
                output["hard_negatives"] = []
                for candidate, context, label in chosen:
                    output["hard_negatives"].append({
                        "page": candidate["page"],
                        "rank": candidate["reranker_rank"],
                        "score": candidate["reranker_score"],
                        "reason": label,
                    })
                    negative_counts[label] += 1
                    per_query_counts[qid] += 1
                    pair_rows.append({
                        "query_id": qid,
                        "ticker": record["ticker"],
                        "query_type": record["query_type"],
                        "query": record["question"],
                        "positive": positive_by_id[qid],
                        "negative": context,
                        "negative_page": candidate["page"],
                        "negative_reason": label,
                        "source_sha256": record["evidence"][0]["source_sha256"],
                        "negative_mining_version": 2,
                    })
        rewritten_rows.append(output)

    queries_with_two = sum(value >= 2 for value in per_query_counts.values())
    queries_out_of_range = sum(not 2 <= per_query_counts[q] <= 3 for q in train_ids)
    status = (
        "passed"
        if queries_with_two == 200 and queries_out_of_range == 0 and 400 <= len(pair_rows) <= 600
        else "insufficient_safe_negatives"
    )
    page_flags = 0
    for row in pages:
        letters = [ch for ch in row["text"] if ch.isalpha()]
        if len(letters) >= 200 and sum(ord(ch) > 127 for ch in letters) / len(letters) > 0.05:
            page_flags += 1

    write_jsonl_exclusive(V2_RESULTS, rewritten_rows)
    write_jsonl_exclusive(V2_PAIRS, pair_rows)
    summary = {
        "status": status,
        "mining_version": 2,
        "train_queries_with_2plus_safe_negatives": queries_with_two,
        "train_queries_outside_2_to_3_negative_range": queries_out_of_range,
        "queries": len(records),
        "candidate_pages": candidate_pages,
        "base_dev_hits_at_5": base_dev_hits,
        "base_dev_required_input_coverage_at_5": base_dev_required_coverage,
        "support_inputs": support_inputs,
        "candidate_support_inputs": candidate_support_inputs,
        "train_pairs": len(pair_rows),
        "negative_counts": dict(negative_counts),
        "uncertain_counts": dict(uncertain_counts),
        "candidate_recall_by_input": candidate_support_inputs / max(1, support_inputs),
        "base_dev_page_hit_at_5": base_dev_hits / len(dev),
        "base_dev_required_input_coverage_at_5": base_dev_required_coverage / len(dev),
        "retrieval_results_sha256": digest(V2_RESULTS),
        "negative_pairs_sha256": digest(V2_PAIRS),
        "v1_summary_sha256": digest(V1_SUMMARY),
        "v1_retrieval_results_sha256": digest(V1_RESULTS),
        "v1_negative_pairs_sha256": digest(V1_PAIRS),
        "index_manifest_sha256": digest(INDEX / "manifest.json"),
        "source_page_count": len(pages),
        "ambiguous_text_page_count": page_flags,
        "text_quality_filter": {
            "rule": "at least 200 alphabetic characters and more than 5 percent non-ASCII alphabetic characters",
            "effect": "candidate classified uncertain_text_encoding; never selected as a negative",
        },
        "glm_requests": 0,
        "glm_tokens": 0,
    }
    review = {
        "status": "offline_review_and_versioned_rescreen_complete",
        "v1_artifacts_preserved": True,
        "v1_summary_backup": V1_SUMMARY.name,
        "manual_sample_size": 9,
        "manual_sample_confirmed_false_negative_count": 1,
        "manual_sample_other_text_screened_non_supporting_count": 8,
        "visual_confirmation_count": 1,
        "confirmed_issue_category": "PDF text-layer encoding corruption made a supporting financial page appear unrelated",
        "corrective_action": "generic text-encoding quality screen; V1 positives, retrieval ranks, candidate ordering, model scores, and Dev metrics preserved",
        "ambiguous_text_page_count": page_flags,
        "source_page_count": len(pages),
        "training_status": status,
        "training_pairs": len(pair_rows),
        "train_queries_with_2plus_negatives": queries_with_two,
        "independent_test_accessed": False,
        "gold_sent_to_ranker": False,
        "qwen_rerun": False,
        "glm_requests": 0,
        "glm_tokens": 0,
    }
    atomic_json(SUMMARY, summary, replace=True)
    atomic_json(REVIEW, review)
    print(json.dumps({
        "status": status,
        "train_pairs": len(pair_rows),
        "train_queries_with_2plus_safe_negatives": queries_with_two,
        "out_of_range_queries": queries_out_of_range,
        "negative_counts": dict(negative_counts),
        "uncertain_counts": dict(uncertain_counts),
        "ambiguous_text_pages": page_flags,
        "glm_tokens": 0,
    }, sort_keys=True))


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("operation", choices=("remine-cached-v2",))
    parser.parse_args()
    remine_cached()


if __name__ == "__main__":
    main()

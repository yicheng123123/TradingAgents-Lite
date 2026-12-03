"""Independent local-only verification of A1-V8 Pilot labels."""
from __future__ import annotations
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
import hashlib, json, re
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
RUN=ROOT/"data/a1-v8"
OUT=ROOT/"results/a1-v8-lora-reranker"
NUMBER=re.compile(r"[-+]?\d+(?:\.\d+)?")
CENT=Decimal("0.01")

def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def jsonl(path):
    with Path(path).open(encoding="utf-8") as stream:
        for line in stream:
            if line.strip():
                yield json.loads(line)

def rounded(value):
    return value.quantize(CENT,rounding=ROUND_HALF_UP)

def number(text):
    match=NUMBER.search(text.replace(",",""))
    if not match:
        raise ValueError("answer has no parseable number")
    return Decimal(match.group())

def same_number(actual,expected):
    return abs(number(actual)-expected)<=Decimal("0.000001")

def verify_calculation(record):
    """Independently recompute each supported answer type from bound inputs."""
    args=[Decimal(item["value"]) for item in record["inputs"]]
    op,answer=record["formula"]["op"],record["gold_answer"]
    if op=="identity":
        item=record["inputs"][0]
        return same_number(answer,Decimal(item["display_value"])) and item["unit"].casefold() in answer.casefold()
    if op=="subtract":
        return same_number(answer,args[0]-args[1])
    if op=="percent_change":
        return args[1]!=0 and same_number(answer,rounded((args[0]-args[1])/abs(args[1])*100)) and "%" in answer
    if op=="divide_percent":
        return args[1]!=0 and same_number(answer,rounded(args[0]/args[1]*100)) and "%" in answer
    if op=="fcf_margin":
        return args[2]!=0 and same_number(answer,rounded((args[0]-args[1])/args[2]*100)) and "%" in answer
    if op=="multi_page_roa":
        return args[1]!=0 and same_number(answer,rounded(args[0]/args[1]*100)) and "%" in answer
    if op=="duration_vs_instant":
        actual=json.loads(answer)
        expected={}
        keys={"revenue":"annual_revenue","net_income":"annual_net_income","operating_cash_flow":"annual_operating_cash_flow","assets":"as_of_assets","liabilities":"as_of_liabilities"}
        for item in record["inputs"]:
            key=keys.get(item["metric"])
            if key is None:
                return False
            expected[key]=f'{item["display_value"]} {item["unit"]}'
        return actual==expected
    return False

def issuer_map():
    split=json.loads((OUT/"issuer-split.json").read_text(encoding="utf-8"))
    return {"train":{x["ticker"]:x["cik"] for x in split["groups"]["pilot_train"]},
            "dev":{x["ticker"]:x["cik"] for x in split["groups"]["pilot_dev"]}}

def audit_span(ticker,record,page_map,source_hash):
    offsets=visual=0
    for evidence in record["evidence"]:
        if evidence["source_sha256"]!=source_hash:
            raise ValueError("evidence PDF hash differs from accepted source")
        if evidence["accession"] not in {x["accession"] for x in record["inputs"]}:
            raise ValueError("evidence accession is not bound to an input fact")
        locator=evidence["span"]
        if locator["kind"]=="text_offsets":
            page=page_map.get((ticker,evidence["document_id"],evidence["page"]))
            if page is None:
                raise ValueError("evidence page absent from accepted-page cache")
            if page["source_sha256"]!=source_hash:
                raise ValueError("page cache source hash differs")
            source_text=page["text"][locator["start"]:locator["end"]].strip()
            if source_text!=evidence["span_text"]:
                raise ValueError("evidence offsets do not reproduce source row")
            offsets+=1
        elif locator["kind"]=="rendered_pdf_bbox_px":
            if not evidence["verification"].startswith("manual_visual"):
                raise ValueError("visual transcription lacks verification marker")
            visual+=1
        else:
            raise ValueError("unknown evidence locator")
    return offsets,visual

def audit_partition(query_path,page_map,source_hashes,issuer_ciks):
    counts,types,issuers,seen=Counter(),Counter(),Counter(),set()
    for record in jsonl(query_path):
        ticker=record["ticker"]
        if ticker not in issuer_ciks or issuer_ciks[ticker]!=record["issuer_id"]:
            raise ValueError("record outside frozen issuer partition")
        if record["query_id"] in seen:
            raise ValueError("duplicate query ID")
        seen.add(record["query_id"])
        if record.get("generator_version")!="evidence-first-v4":
            raise ValueError("unexpected generator version")
        if record.get("manual_review_status")!="not_reviewed":
            raise ValueError("human review state was changed")
        if not verify_calculation(record):
            raise ValueError("independent answer recomputation failed")
        required={(x["metric"],x["year"],x["accession"]) for x in record["inputs"]}
        bound={(x["metric"],x["year"],x["accession"]) for x in record["evidence"]}
        if not required or not required.issubset(bound):
            raise ValueError("answer input lacks bound PDF evidence")
        offset,visual=audit_span(ticker,record,page_map,source_hashes[ticker])
        counts["offset_spans"]+=offset
        counts["visual_spans"]+=visual
        counts["formula_verified"]+=1
        counts["human_review_pending"]+=int(record["manual_review_status"]=="not_reviewed")
        types[record["query_type"]]+=1
        issuers[ticker]+=1
    return {"records":counts["formula_verified"],"formula_verified":counts["formula_verified"],
            "evidence_source_offsets_verified":counts["offset_spans"],
            "visually_transcribed_evidence_referenced":counts["visual_spans"],
            "human_review_pending":counts["human_review_pending"],
            "by_type":dict(sorted(types.items())),"by_issuer":dict(sorted(issuers.items())),
            "sha256":sha256(query_path)}

def run():
    groups=issuer_map()
    source=json.loads((RUN/"pilot-source-accepted-manifest.json").read_text(encoding="utf-8"))
    source_hashes={x["ticker"]:x["sha256"] for x in source["records"]}
    page_path=RUN/"pilot-pages-v2.jsonl"
    page_map={(x["ticker"],x["document_id"],x["physical_page"]):x for x in jsonl(page_path)}
    if not set(groups["train"]).isdisjoint(groups["dev"]):
        raise ValueError("Train/Dev issuer overlap")
    result={"status":"passed","scope":"pilot_train_and_pilot_dev_only","independent_test_accessed":False,
        "train":audit_partition(RUN/"pilot-private/train-queries-v4.jsonl",page_map,source_hashes,groups["train"]),
        "dev":audit_partition(RUN/"pilot-private/dev-queries-v4.jsonl",page_map,source_hashes,groups["dev"]),
        "page_cache_sha256":sha256(page_path),"source_manifest_sha256":sha256(RUN/"pilot-source-accepted-manifest.json"),
        "generator_source_sha256":sha256(ROOT/"tradingagents_lite/retrieval_v8_synthetic_data.py"),
        "verifier_source_sha256":sha256(Path(__file__)),"glm_requests":0,
        "manual_review_note":"No human query-label review is recorded; visual source checks remain separately flagged."}
    if result["train"]["records"]!=200 or result["dev"]["records"]!=50:
        raise ValueError("Pilot split count differs from frozen target")
    return result

def main():
    result=run()
    target=OUT/"pilot-label-audit-independent.json"
    if target.exists():
        raise FileExistsError(f"Refusing to overwrite {target}")
    target.write_text(json.dumps(result,ensure_ascii=False,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(json.dumps({"status":result["status"],"train_records":result["train"]["records"],
        "dev_records":result["dev"]["records"],
        "formula_verified":result["train"]["formula_verified"]+result["dev"]["formula_verified"],
        "source_offsets_verified":result["train"]["evidence_source_offsets_verified"]+result["dev"]["evidence_source_offsets_verified"],
        "manual_review_pending":result["train"]["human_review_pending"]+result["dev"]["human_review_pending"],
        "glm_tokens":0},sort_keys=True))

if __name__=="__main__":
    main()

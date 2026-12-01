"""Independent offline scoring for V7. Label objects stay outside selection."""
from collections import Counter, defaultdict
import re
from statistics import fmean

from .rag_benchmark import relevance
from .retrieval_v4 import company_hash, query_hash
from .retrieval_v6.features import document_features, parse
from .retrieval_v6.experiment import read, project, split_ids
from .retrieval_v6.features import rank
from .retrieval_v6.scoring import metrics, summarize, truth_for
from .retrieval_v7_index import OLD, SOURCE, V6_ARCHIVE, page_key


def gold_pages(evidence):
    return {(row["doc_name"],row["evidence_page_num"]) for row in evidence}


def coverage(pool,gold):
    pairs=[tuple(p) for p in pool["pages"]]
    pages=set(pairs)
    docs={d for d,_ in pages}
    gd={d for d,_ in gold}
    return {"oracle_at_5":min(5,len(pages&gold))/len(gold),
        "candidate_page_recall":len(gold&pages)/len(gold),
        "candidate_document_recall":len(docs&gd)/len(gd),
        "candidate_pages":len(pages),"pre_cap_pages":pool["pre_cap_pages"],
        "duplicates_in_channels":pool["duplicate_rate"],
        "ranked_page_recall_at_5":relevance(pairs,gold)["recall@5"]}


def candidate_evaluation(questions, records, pools, scorer, sizes):
    """Called after the frozen query-only candidate records are written."""
    labels=project("calibration",questions,labels=True)
    grouped=defaultdict(list)
    for qid,q in questions.items():
        for p in pools:
            for k in sizes:
                record=records[qid][p].get(str(k))
                if not record:
                    continue
                g=coverage(record,gold_pages(labels[qid]))
                g["company_group"]=company_hash(q["company"])
                g["case"]=query_hash(qid)
                channels={m for m,_ in record["channels"]}
                g["retrieval_ms"]=sum(scorer[qid][channel]["ms"] for channel in channels)
                g["peak_retrieval_vram_bytes"]=max(scorer[qid][channel]["peak_allocated_bytes"] for channel in channels)
                grouped[f"{p}/{k}"].append(g)
    def avg(rs):
        return {k:fmean(r[k] for r in rs) for k in rs[0] if k not in {"company_group","case"}}
    return {name:{"n":len(rows),**avg(rows),"peak_retrieval_vram_bytes":max(
        r["peak_retrieval_vram_bytes"] for r in rows)} for name,rows in grouped.items()},grouped


def choose_pool(stats, expected=49):
    # Candidate quality uses Oracle only in this scoring step. Restrict to hybrid
    # families; select the smallest at 95%, otherwise the highest achievable bound.
    opts=[name for name,row in stats.items() if row["n"]==expected and "-hybrid/" in name]
    reach=[p for p in opts if stats[p]["oracle_at_5"]>=.95]
    if reach:
        return min(reach,key=lambda k:(int(k.split("/")[-1]),-stats[k]["oracle_at_5"],
                                      stats[k]["retrieval_ms"],k))
    return max(opts,key=lambda k:(stats[k]["oracle_at_5"],stats[k]["candidate_page_recall"],
                                  -int(k.split("/")[-1]),k))


def pool_oof(groups):
    companies=sorted({r["company_group"] for rows in groups.values() for r in rows})
    folds={}
    held=[]
    for company in companies:
        stats={}
        for pool,rows in groups.items():
            train=[r for r in rows if r["company_group"]!=company]
            if train:
                stats[pool]={k:fmean(r[k] for r in train) for k in (
                    "oracle_at_5","candidate_page_recall","retrieval_ms")}
                stats[pool]["n"]=len(train)
        winner=choose_pool(stats,max(item["n"] for item in stats.values()))
        keep=[r for r in groups[winner] if r["company_group"]==company]
        held.extend(keep)
        folds[company]={"pool":winner,"n":len(keep)}
    return {"folds":folds,"n":len(held),"oracle_at_5":fmean(r["oracle_at_5"] for r in held),
            "page_candidate_recall":fmean(r["candidate_page_recall"] for r in held)}


def baseline(catalog, questions):
    old=read(OLD/"data/a1-v6/001/phase2-unscored.json")
    archived=read(V6_ARCHIVE/"summary.json")
    label=project("calibration",questions,labels=True)
    recall,oracle,parity=[],[],0
    for qid,q in questions.items():
        from .retrieval_v6.features import parse
        item=old[qid]["Q4-150/F5-weighted-distinct"]
        keys=rank(item["features"],catalog.chunk_m3.rows,parse(q["query"]),5,"weighted","distinct")
        if keys!=item["ranked"]:
            raise ValueError("Archived V6 score replay changed a rank")
        parity+=1
        labels=gold_pages(label[qid])
        original=[page_key(catalog.rows[k]) for k in keys]
        pool={page_key(catalog.rows[k]) for k in item["pool"]}
        recall.append(relevance(original,labels)["recall@5"])
        oracle.append(min(5,len(pool&labels))/len(labels))
    public={k:{**row["page"], "oracle_at_5":row["candidate_oracle_at_5"]}
            for k,row in archived["public_baselines"].items()}
    public["V6"]={**archived["public_v6"]["page"],
                  "oracle_at_5":archived["public_v6"]["candidate_oracle_at_5"],
                  "loss_attribution":archived["public_v6"]["loss_attribution"]}
    structure=archived["ranked_recipes"]["T4/F5-weighted-distinct"]
    assert all(round(public[key]["recall@5"]*100,2)==val for key,val in
               {"R3":39.90,"S3":53.54,"E3":55.05,"V6":59.09}.items())
    assert round(public["V6"]["oracle_at_5"]*100,2)==87.04
    assert list(public["V6"]["loss_attribution"].values())==[73,34,15]
    return {"calibration_v6":{"n":len(questions),"identical_full_rankings":parity,
        "page_recall_at_5":fmean(recall),"oracle_at_5":fmean(oracle)},
        "public_historical":public,
        "structured_calibration":{"oracle_at_5":structure["candidate_oracle_at_5"],
                                  "page_recall_at_5":structure["page"]["recall@5"]}}


def score_records(split,questions,cases,catalog):
    labels=project(split,questions,labels=True)
    truths=truth_for(labels,catalog.rows,SOURCE)
    groups=defaultdict(list)
    feature_cache={}
    def describe(key):
        if key not in feature_cache:
            feature_cache[key]=document_features(catalog.rows[key])
        return feature_cache[key]
    for qid,q in questions.items():
        intent=parse(q["query"])
        for arm,output in cases[qid].items():
            m=metrics(q,arm,output,catalog.rows,truths[qid])
            pages=[page_key(catalog.rows[key]) for key in output["ranked"]]
            gold=truths[qid][0]
            room={page_key(catalog.rows[key]) for key in output["pool"]}
            dset={d for d,_ in room}
            m["recall_at_3"]=len(gold&set(pages[:3]))/len(gold)
            m["multievidence"]=len(gold)>1
            gold_docs={doc for doc,_ in gold}
            m["document_recall_at_5_returned_chunks"]=len(
                gold_docs&{doc for doc,_ in pages[:5]})/len(gold_docs)
            m["candidate_docs_missing"]=sum(d not in dset for d,_ in gold-room)
            m["candidate_pages_missing_in_found_doc"]=sum(d in dset for d,_ in gold-room)
            if split=="calibration":
                flags=Counter()
                # Candidate and returned text only; these are independent mismatch
                # proxies, never an explanation fed back into the ranker.
                best=[describe(k) for k in output["ranked"][:5]]
                good_by_page=defaultdict(list)
                for key in output["pool"]:
                    p=page_key(catalog.rows[key])
                    if p in gold and p not in set(pages[:5]):
                        good_by_page[p].append(key)
                for keys in good_by_page.values():
                    good=[describe(k) for k in keys]
                    for field,wanted,label in (("metrics",intent.metrics,"metric_mismatch_proxy"),
                            ("years",intent.years,"period_mismatch_proxy"),
                            ("statements",intent.statements,"statement_mismatch_proxy")):
                        if wanted and any(set(wanted)&f[field] for f in good) and sum(
                            not (set(wanted)&f[field]) for f in best)>=3:
                            flags[label]+=1
                for version,values in m["line_proxies"].items():
                    flags[version+"_source_rows_missing_in_pool"]=values["identified"]-values["pool_complete"]
                    flags[version+"_row_loss_after_pool"]=values["pool_complete"]-values["top5_complete"]
                returned=defaultdict(list)
                for key in output["ranked"][:5]:
                    page=page_key(catalog.rows[key])
                    if page in gold:
                        returned[page].append(catalog.rows[key]["text"])
                flags["returned_gold_page_without_unit_cue"]=sum(
                    not any(re.search(r"\b(?:thousands?|millions?|billions?|USD|EUR|GBP|per share)\b|[$€£%]",t,re.I)
                            for t in texts) for texts in returned.values())
                flags["returned_gold_page_without_period_heading"]=sum(
                    not any(re.search(r"\b(?:years? ended|fiscal years?|as of)\b",t,re.I)
                            for t in texts) for texts in returned.values())
                flags["nonunique_top5_slots"]=len(pages[:5])-len(set(pages[:5]))
                m["failure_proxies"].update(flags)
            groups[arm].append(m)
    return dict(groups)


def profiles(groups):
    result={}
    for arm,rows in groups.items():
        s=summarize(rows)
        s["page"]["recall@3"]=fmean(r["recall_at_3"] for r in rows)
        multi=[r["page"]["recall@5"] for r in rows if r["multievidence"]]
        s["multi_evidence"]={"n":len(multi),"recall_at_5":fmean(multi) if multi else None}
        s["document_recall_at_5_returned_chunks"]=fmean(
            r["document_recall_at_5_returned_chunks"] for r in rows)
        s["candidate_docs_missing"]=sum(r["candidate_docs_missing"] for r in rows)
        s["candidate_pages_missing_in_found_doc"]=sum(r["candidate_pages_missing_in_found_doc"] for r in rows)
        result[arm]=s
    return result

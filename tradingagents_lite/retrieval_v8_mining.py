"""Offline Pilot P4-hybrid/100 index build and conservative hard-negative mining."""
from __future__ import annotations

from collections import Counter, defaultdict
from hashlib import sha256
import json
import re
from pathlib import Path
from time import perf_counter

import numpy as np

ROOT=Path(__file__).resolve().parents[1]
RUN=ROOT/"data/a1-v8"
OUT=ROOT/"results/a1-v8-lora-reranker"
INDEX=RUN/"pilot-p4-v1"
MODEL_HOME=ROOT.parent/"tradingagents-a1-v7/data/a1-v7/models"
M3_HOME=ROOT.parent/"tradingagents-a1-retrieval-v4/data/a1-retrieval-v4/001/models/baai-bge-m3"
PAGES=RUN/"pilot-pages-v2.jsonl"
TRAIN=RUN/"pilot-private/train-queries-v4.jsonl"
DEV=RUN/"pilot-private/dev-queries-v4.jsonl"
NUM=re.compile(r"(?<![A-Za-z])[-+]?\(?\s*\$?\s*\d[\d,]*(?:\.\d+)?\s*\)?")
METRIC_TERMS={
 "revenue":("revenue","revenues","sales","net sales"),
 "net_income":("net income","net earnings","net loss","profit loss"),
 "operating_income":("operating income","income from operations"),
 "assets":("total assets","assets"),
 "liabilities":("total liabilities","liabilities"),
 "operating_cash_flow":("operating cash flow","operating activities"),
 "capital_expenditures":("capital expenditures","property and equipment","capital spending"),
 "diluted_eps":("diluted eps","diluted earnings per share","earnings per share"),
}

def digest(path): return sha256(Path(path).read_bytes()).hexdigest()
def sha256_text(text): return sha256(text.encode("utf-8")).hexdigest()

def read_jsonl(path):
    with Path(path).open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]

def write_jsonl(path,rows,mode="x"):
    with Path(path).open(mode,encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row,ensure_ascii=False,sort_keys=True)+"\n")

def load_valid_matrix(path,row_count):
    """Load a complete normalized matrix for safe interrupted-build resume."""
    path=Path(path)
    if not path.exists(): return None
    matrix=np.load(path,allow_pickle=False)
    if matrix.ndim!=2 or matrix.shape[0]!=row_count or matrix.shape[1]<1:
        raise ValueError(f"incomplete or mismatched embedding matrix: {path.name}")
    if not np.isfinite(matrix).all() or not np.allclose(np.linalg.norm(matrix,axis=1),1,atol=.003):
        raise ValueError(f"invalid embedding matrix: {path.name}")
    return matrix

def safe_id(ticker,level,page,ordinal):
    return f"{ticker}|{level}|{page}|{ordinal}"

def make_units():
    pages=read_jsonl(PAGES)
    p1,p2,p3=[],[],[]
    for page in pages:
        ticker,doc,pg=page["ticker"],page["document_id"],int(page["physical_page"])
        text=page["text"]
        p2.append({"id":safe_id(ticker,"P2",pg,0),"ticker":ticker,"document_id":doc,"page":pg,
                   "text":text,"source_sha256":page["source_sha256"],"source_span":[0,len(text)]})
        words=list(re.finditer(r"\S+",text))
        ordinal=0
        for start in range(0,len(words),220-32):
            subset=words[start:start+220]
            if not subset: break
            lo,hi=subset[0].start(),subset[-1].end()
            p1.append({"id":safe_id(ticker,"P1",pg,ordinal),"ticker":ticker,"document_id":doc,"page":pg,
                       "text":text[lo:hi],"source_sha256":page["source_sha256"],"source_span":[lo,hi]})
            ordinal+=1
            if start+220>=len(words): break
        lines=[];offset=0
        for line in text.splitlines(keepends=True):
            end=offset+len(line);clean=line.strip()
            if clean: lines.append((offset,end,clean))
            offset=end
        rownum=0
        for i,(lo,hi,line) in enumerate(lines):
            if len(NUM.findall(line))<2 or len(line)>400: continue
            headers=[x for x in lines[max(0,i-2):i] if len(NUM.findall(x[2]))==0]
            start=min([lo]+[x[0] for x in headers])
            snippet="\n".join([x[2] for x in headers]+[line])
            p3.append({"id":safe_id(ticker,"P3",pg,rownum),"ticker":ticker,"document_id":doc,"page":pg,
                       "text":snippet,"source_sha256":page["source_sha256"],"source_span":[start,hi]})
            rownum+=1
            if rownum>=8: break
    return pages,p1,p2,p3

def encode_array(module,name,texts,query=False):
    model=module.encoder(name);vectors=[]
    batch_size=24 if name=="m3" else 48
    if name=="small-legacy": batch_size=32
    for offset in range(0,len(texts),batch_size):
        result,_=module.embed(model,texts[offset:offset+batch_size],query=query)
        vectors.extend(result)
    del model
    try:
        import torch
        if torch.cuda.is_available(): torch.cuda.empty_cache()
    except Exception: pass
    matrix=np.asarray(vectors,dtype=np.float32)
    if len(matrix)!=len(texts) or not np.isfinite(matrix).all():
        raise ValueError("invalid embedding matrix")
    if not np.allclose(np.linalg.norm(matrix,axis=1),1,atol=.003):
        raise ValueError("embedding vectors are not normalized")
    return matrix

def build_index():
    if (INDEX/"manifest.json").exists():
        raise FileExistsError("pilot-p4-v1 is complete; preserve it and use a new version")
    INDEX.mkdir(parents=True,exist_ok=True)
    pages,p1,p2,p3=make_units()
    for label,rows in (("pages",pages),("p1",p1),("p2",p2),("p3",p3)):
        target=INDEX/f"{label}.jsonl"
        if target.exists():
            if read_jsonl(target)!=rows: raise ValueError(f"partial index source mismatch: {label}")
        else: write_jsonl(target,rows)
    import tradingagents_lite.retrieval_v7_index as module
    module.WORK=INDEX;module.MODEL_HOME=MODEL_HOME;module.M3=M3_HOME
    started=perf_counter()
    models={"p1":["m3","small-legacy"],"p2":["m3","small","qwen"],"p3":["m3"]}
    matrices={}
    for level,rows in (("p1",p1),("p2",p2),("p3",p3)):
        for name in models[level]:
            target=INDEX/f"{level}-{name}.npy"
            matrix=load_valid_matrix(target,len(rows))
            if matrix is None:
                matrix=encode_array(module,name,[x["text"] for x in rows],query=False)
                np.save(target,matrix)
            matrices[f"{level}-{name}"]=digest(target)
            print(f"embedded {level}-{name}: {len(rows)}",flush=True)
    manifest={"status":"pilot_p4_index_built","index":"P4-hybrid/100",
      "document_input":"official_pilot_train_dev_reports_only","page_cache_sha256":digest(PAGES),
      "page_count":len(pages),"p1_chunk_count":len(p1),"p3_row_count":len(p3),"models":matrices,
      "model_root":str(MODEL_HOME),"m3_root":str(M3_HOME),"v7_freeze_sha256":digest(OUT/"freeze.json"),
      "max_retrieval_k":300,"rrf_k":60,"final_candidate_pages":100,"chunk_words":220,"chunk_overlap":32,
      "p3_method":"first-eight source PDF text lines per page with at least two numeric tokens and up to two preceding nonnumeric lines; no Gold features",
      "build_seconds":perf_counter()-started,"index_code_sha256":digest(Path(__file__)),
      "glm_requests":0,"glm_tokens":0}
    (INDEX/"manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(json.dumps({"pages":len(pages),"p1_chunks":len(p1),"p3_rows":len(p3),"glm_tokens":0},sort_keys=True))

def lexical(query,rows,k):
    from tradingagents_lite.rag import terms
    qterms=sorted(set(terms(query)))
    counts=[Counter(terms(row["text"])) for row in rows]
    lengths=[sum(c.values()) for c in counts];avg=sum(lengths)/max(1,len(lengths))
    scales=[1.2*(.25+.75*n/max(avg,1e-12)) for n in lengths]
    df=Counter(term for c in counts for term in c);scored=[]
    for i,row in enumerate(rows):
        score=0.
        for term in qterms:
            tf=counts[i].get(term,0)
            if not tf: continue
            hit=df[term];idf=np.log(1+(len(rows)-hit+.5)/(hit+.5))
            score+=idf*2.2*tf/(tf+scales[i])
        if score>0: scored.append((row["id"],float(score)))
    return sorted(scored,key=lambda x:(-x[1],x[0]))[:k]

def dense(query_vector,rows,matrix,k):
    scores=matrix@query_vector
    order=sorted(range(len(rows)),key=lambda i:(-float(scores[i]),rows[i]["id"]))[:k]
    return [(rows[i]["id"],float(scores[i])) for i in order]

def query_vectors(module,name,questions):
    return encode_array(module,name,questions,query=True)

def candidate_channel_pages(channel,rows_by_id,limit=100):
    seen=set();out=[]
    for rank,(key,score) in enumerate(channel,1):
        row=rows_by_id[key];page=(row["document_id"],int(row["page"]))
        if page in seen: continue
        seen.add(page);out.append((page,rank,float(score)))
        if len(out)>=limit: break
    return out

def build_page_packet(page,raw,rows_by_id,pages_by_key,chunks_by_page,parts_by_page):
    chunk_scores=defaultdict(float)
    for group in raw.values():
        for level in ("P1","P3"):
            for rank,(key,_) in enumerate(group.get(level,()),1):
                chunk_scores[key]+=1/(60+rank)
    chunk_ids=sorted(chunks_by_page.get(page,()),key=lambda k:(-chunk_scores[k],k))[:2]
    part_ids=sorted(parts_by_page.get(page,()),key=lambda k:(-chunk_scores[k],k))
    page_text=pages_by_key[page]["text"]
    chunk=rows_by_id[chunk_ids[0]]["text"] if chunk_ids else " ".join(page_text.split()[:220])
    table=("\nTABLE EXCERPT\n"+rows_by_id[part_ids[0]]["text"]) if part_ids else ""
    return f"FILING {page[0]}\nCHUNK\n{chunk}{table}\nPAGE\n{page_text}",chunk_ids,part_ids[:1]

def metric_pattern(metric):
    return re.compile("|".join(re.escape(x) for x in METRIC_TERMS[metric]),re.I)

def number_key(text):
    return re.sub(r"[^0-9.-]","",text)

def text_encoding_ambiguous(text):
    letters=[ch for ch in text if ch.isalpha()]
    return len(letters)>=200 and sum(ord(ch)>127 for ch in letters)/len(letters) > .05

def classify_candidate(record,page_text,page_key,input_pages):
    if text_encoding_ambiguous(page_text): return "uncertain_text_encoding"
    facts=[(x["metric"],int(x["year"])) for x in record["inputs"]]
    available=[page_key in input_pages.get(f,set()) for f in facts]
    if available and all(available): return "positive"
    if any(available): return "uncertain_partial_support"
    for metric,_ in facts:
        if metric_pattern(metric).search(page_text):
            return "uncertain_metric_mention_or_alternative"
    for item in record["inputs"]:
        value=number_key(item["display_value"])
        if value and value in number_key(page_text):
            return "uncertain_value_match"
    period_lines=[row for row in page_text.splitlines() if re.search(r"years ended|year ended|fiscal year|as of",row,re.I)]
    period_years={int(y) for row in period_lines for y in re.findall(r"20\d{2}",row)}
    target_years={y for _,y in facts}
    if period_years and not period_years.intersection(target_years):
        return "negative_wrong_fiscal_period"
    compact=re.sub(r"\s+"," ",page_text).casefold()
    if re.search(r"balance sheet|total assets|total liabilities",compact):
        if all(m in ("revenue","net_income","operating_income","diluted_eps") for m,_ in facts):
            return "negative_statement_type"
    if re.search(r"cash flows|operating activities|capital expenditures",compact):
        if all(m not in ("operating_cash_flow","capital_expenditures") for m,_ in facts):
            return "negative_statement_type"
    return "negative_other_high_rank"

def score_usage_for_length(score_outputs,length):
    try:
        return score_outputs[length][1]
    except (KeyError,IndexError,TypeError) as exc:
        raise ValueError(f"missing Qwen score usage for {length} tokens") from exc

def hard_negative_status(mined_queries,pair_count):
    return "passed" if mined_queries==200 and 400<=pair_count<=600 else "insufficient_safe_negatives"

def load_vectors(level,name):
    return np.load(INDEX/f"{level}-{name}.npy",mmap_mode="r",allow_pickle=False)

def mine():
    from types import SimpleNamespace
    from tradingagents_lite.retrieval_v7_rank import select_pages
    from tradingagents_lite.retrieval_v7_models import Qwen,GENERIC
    from tradingagents_lite.retrieval_v8_lora import MAX_LENGTH
    import tradingagents_lite.retrieval_v7_index as module
    module.WORK=INDEX;module.MODEL_HOME=MODEL_HOME;module.M3=M3_HOME
    train=read_jsonl(TRAIN);dev=read_jsonl(DEV);records=train+dev
    index_manifest_path=INDEX/"manifest.json"
    index_manifest=json.loads(index_manifest_path.read_text(encoding="utf-8"))
    if index_manifest["page_cache_sha256"]!=digest(PAGES):
        raise ValueError("page cache changed after index freeze")
    for name in ("pilot-hard-negatives.json",):
        if (OUT/name).exists(): raise FileExistsError(f"{name} exists; use a new protocol version")
    p1,p2,p3=[read_jsonl(INDEX/f"{x}.jsonl") for x in ("p1","p2","p3")]
    rows_by_id={r["id"]:r for group in (p1,p2,p3) for r in group}
    pages_by_key={(r["document_id"],int(r["page"])):r for r in p2}
    chunks_by_page=defaultdict(list);parts_by_page=defaultdict(list)
    for r in p1: chunks_by_page[(r["document_id"],int(r["page"]))].append(r["id"])
    for r in p3: parts_by_page[(r["document_id"],int(r["page"]))].append(r["id"])
    vectors={("p1","m3"):load_vectors("p1","m3"),("p1","small-legacy"):load_vectors("p1","small-legacy"),
             ("p2","m3"):load_vectors("p2","m3"),("p2","small"):load_vectors("p2","small"),
             ("p2","qwen"):load_vectors("p2","qwen"),("p3","m3"):load_vectors("p3","m3")}
    rows_levels={"P1":p1,"P2":p2,"P3":p3}
    global_pos={lev:{row["id"]:i for i,row in enumerate(rows)} for lev,rows in rows_levels.items()}
    questions=[r["question"] for r in records];qvec={}
    for name in ("m3","small","small-legacy","qwen"):
        qvec[name]=query_vectors(module,name,questions)
        print(f"encoded queries {name}: {len(qvec[name])}",flush=True)
    ranker=Qwen(MODEL_HOME/"Qwen3-Reranker-0.6B",rerank=True)
    result_path=INDEX/"retrieval-results.jsonl"
    if result_path.exists():
        raise FileExistsError("retrieval-results.jsonl exists; use a versioned runner")
    negative_lines=[]
    aggregate={"queries":len(records),"candidate_pages":0,"base_dev_hits_at_5":0,
      "base_dev_required_input_coverage_at_5":0,"support_inputs":0,"candidate_support_inputs":0,
      "negative_counts":Counter(),"uncertain_counts":Counter(),"train_pairs":0}
    for qix,record in enumerate(records):
        ticker,question=record["ticker"],record["question"]
        by_ticker={level:[r for r in rows if r["ticker"]==ticker] for level,rows in rows_levels.items()}
        raw={"bm25":{level:lexical(question,by_ticker[level],300) for level in ("P1","P2","P3")},
          "m3":{"P1":dense(qvec["m3"][qix],by_ticker["P1"],vectors["p1","m3"][[global_pos["P1"][r["id"]] for r in by_ticker["P1"]]],300),
                "P2":dense(qvec["m3"][qix],by_ticker["P2"],vectors["p2","m3"][[global_pos["P2"][r["id"]] for r in by_ticker["P2"]]],300),
                "P3":dense(qvec["m3"][qix],by_ticker["P3"],vectors["p3","m3"][[global_pos["P3"][r["id"]] for r in by_ticker["P3"]]],300)},
          "small":{"P1":dense(qvec["small-legacy"][qix],by_ticker["P1"],vectors["p1","small-legacy"][[global_pos["P1"][r["id"]] for r in by_ticker["P1"]]],300),
                   "P2":dense(qvec["small"][qix],by_ticker["P2"],vectors["p2","small"][[global_pos["P2"][r["id"]] for r in by_ticker["P2"]]],300)},
          "qwen":{"P2":dense(qvec["qwen"][qix],by_ticker["P2"],vectors["p2","qwen"][[global_pos["P2"][r["id"]] for r in by_ticker["P2"]]],300)}}
        selection=select_pages(raw,SimpleNamespace(rows=rows_by_id),"P4-hybrid",100)
        if selection is None: raise ValueError("P4 pool selection failed")
        candidates=[tuple(x) for x in selection["pages"]]
        page_ranks={f"{name}:{level}":candidate_channel_pages(items,rows_by_id)
                    for name,channels in raw.items() for level,items in channels.items()}
        contexts=[];metadata=[]
        for page in candidates:
            text,chunks,parts=build_page_packet(page,raw,rows_by_id,pages_by_key,chunks_by_page,parts_by_page)
            contexts.append(text);metadata.append({"page":list(page),"chunk_ids":chunks,"part_ids":parts})
        started=perf_counter()
        scores,usage=ranker.score_lengths(question,contexts,(MAX_LENGTH,),GENERIC)
        values=scores[MAX_LENGTH][0]
        score_meta=score_usage_for_length(scores,MAX_LENGTH)
        ordered=sorted(range(len(candidates)),key=lambda i:(-values[i],candidates[i]))
        channel_maps={name:{tuple(page):{"rank":rank,"score":score} for page,rank,score in pages}
                      for name,pages in page_ranks.items()}
        ranked=[]
        for rank,i in enumerate(ordered,1):
            page=candidates[i]
            channel={name:channel_maps[name].get(page) for name in channel_maps}
            ranked.append({**metadata[i],"reranker_score":float(values[i]),"reranker_rank":rank,
                           "channel_ranks":channel,"text_sha256":sha256_text(contexts[i])})
        input_pages=defaultdict(set)
        for ev in record["evidence"]:
            input_pages[(ev["metric"],int(ev["year"]))].add((ev["document_id"],int(ev["page"])))
        support_pages=set().union(*input_pages.values()) if input_pages else set()
        for item in record["inputs"]:
            aggregate["support_inputs"]+=1
            key=(item["metric"],int(item["year"]))
            if any(page in input_pages.get(key,set()) for page in candidates):
                aggregate["candidate_support_inputs"]+=1
        if record in dev:
            if any(tuple(x["page"]) in support_pages for x in ranked[:5]):
                aggregate["base_dev_hits_at_5"]+=1
            required=[(x["metric"],int(x["year"])) for x in record["inputs"]]
            if all(any(tuple(x["page"]) in input_pages[key] for x in ranked[:5]) for key in required):
                aggregate["base_dev_required_input_coverage_at_5"]+=1
        support_by_input=[{"metric":x["metric"],"year":int(x["year"]),
            "pages":[list(page) for page in sorted(input_pages.get((x["metric"],int(x["year"])),set()))]}
            for x in record["inputs"]]
        output={"query_id":record["query_id"],"ticker":ticker,"query_type":record["query_type"],
          "candidate_count":len(candidates),"support_pages":[list(x) for x in sorted(support_pages)],
          "ranked_candidates":ranked,"candidate_texts":[contexts[i] for i in ordered],
          "support_by_input":support_by_input,"rerank_seconds":score_meta["ms"]/1000,
          "reranker_pairs":score_meta["pairs"],"reranker_tokens":score_meta["tokens"],
          "config":"P4-hybrid/100+qwen-2048-generic","gold_sent_to_model":False}
        aggregate["candidate_pages"]+=len(candidates)
        if record in train:
            positives=sorted(support_pages)
            if positives:
                seed=int.from_bytes(sha256(record["query_id"].encode()).digest()[:4],"big")
                positive=positives[seed%len(positives)]
                positive_text=build_page_packet(positive,raw,rows_by_id,pages_by_key,chunks_by_page,parts_by_page)[0]
                chosen=[]
                for cand in ranked:
                    key=tuple(cand["page"])
                    label=classify_candidate(record,pages_by_key[key]["text"],key,input_pages)
                    if label=="positive": continue
                    if label.startswith("uncertain"):
                        aggregate["uncertain_counts"][label]+=1;continue
                    aggregate["negative_counts"][label]+=1;chosen.append(cand)
                    if len(chosen)>=3: break
                if len(chosen)<2:
                    output["hard_negative_status"]="fewer_than_two_confident_negatives"
                else:
                    output["hard_negative_status"]="mined"
                    output["hard_negatives"]=[{"page":x["page"],"rank":x["reranker_rank"],
                      "score":x["reranker_score"],"reason":classify_candidate(
                       record,pages_by_key[tuple(x["page"])]["text"],tuple(x["page"]),input_pages)} for x in chosen]
                    aggregate["train_pairs"]+=len(chosen)
                    for cand in chosen:
                        key=tuple(cand["page"])
                        negative=build_page_packet(key,raw,rows_by_id,pages_by_key,chunks_by_page,parts_by_page)[0]
                        negative_lines.append({"query_id":record["query_id"],"ticker":ticker,
                          "query_type":record["query_type"],"query":question,"positive":positive_text,
                          "negative":negative,"negative_page":cand["page"],
                          "negative_reason":classify_candidate(record,pages_by_key[key]["text"],key,input_pages),
                          "source_sha256":record["evidence"][0]["source_sha256"]})
            else: output["hard_negative_status"]="no_support_page"
        write_jsonl(result_path,[output],mode="a")
        if (qix+1)%5==0: print(f"ranked {qix+1}/{len(records)}",flush=True)
    pair_path=INDEX/"negative-pairs.jsonl"
    pair_path.write_text("".join(json.dumps(x,ensure_ascii=False,sort_keys=True)+"\n" for x in negative_lines),encoding="utf-8")
    mined_queries=len({x["query_id"] for x in negative_lines})
    summary={"status":hard_negative_status(mined_queries,len(negative_lines)),
      "train_queries_with_2plus_safe_negatives":mined_queries,**aggregate,
      "negative_counts":dict(aggregate["negative_counts"]),"uncertain_counts":dict(aggregate["uncertain_counts"]),
      "candidate_recall_by_input":aggregate["candidate_support_inputs"]/max(1,aggregate["support_inputs"]),
      "base_dev_page_hit_at_5":aggregate["base_dev_hits_at_5"]/max(1,len(dev)),
      "base_dev_required_input_coverage_at_5":aggregate["base_dev_required_input_coverage_at_5"]/max(1,len(dev)),
      "retrieval_results_sha256":digest(result_path),"negative_pairs_sha256":digest(pair_path),
      "index_manifest_sha256":digest(index_manifest_path),"glm_requests":0,"glm_tokens":0}
    target=OUT/"pilot-hard-negatives.json"
    if target.exists(): raise FileExistsError("pilot-hard-negatives.json already exists")
    target.write_text(json.dumps(summary,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(json.dumps({"queries":len(records),"train_pairs":len(negative_lines),"dev_queries":len(dev),
      "base_dev_hit_at_5":summary["base_dev_page_hit_at_5"],"glm_tokens":0},sort_keys=True))

def main():
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("operation",choices=("build-index","mine"))
    args=parser.parse_args()
    build_index() if args.operation=="build-index" else mine()

if __name__=="__main__": main()

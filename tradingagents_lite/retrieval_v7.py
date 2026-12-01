"""A1-V7 Calibration-first protocol, with one gated public retrieval replay."""
from __future__ import annotations

import argparse
from collections import defaultdict
from hashlib import sha256 as h
import json
from pathlib import Path
import subprocess
from importlib.metadata import version
from time import perf_counter
from statistics import fmean

from .data import sha256
from .retrieval_v6.engine import DATASET, M3, RERANKER, SOURCE, V3_INDEX, V4_INDEX
from .retrieval_v6.experiment import project, read, split_ids, write, write_rows
from .retrieval_v6.scoring import quality, select, summarize
from .retrieval_v4 import jsonl_read, paired_comparison
from .retrieval_v7_index import (CAPS, LAYOUT, MODEL_HOME, OUT, ROOT, V6_ARCHIVE,
                                 WORK, Catalog, build_embeddings, build_structured)
from .retrieval_v7_models import BGE, FINANCE, GENERIC, PREFIX, SUFFIX, Qwen
from .retrieval_v7_rank import (POOL_CHANNELS, chunk_arm, cover_rank, packet,
                               page_rank, paired_text, select_pages)
from .retrieval_v7_score import baseline, candidate_evaluation, choose_pool, pool_oof, profiles, score_records
from .vectors import LocalEmbedding

LENGTHS=(512,1024,2048,4096)
BASE="1b2eab0486e8faa114779f4e06febf04e832e8f0"


def fingerprints(work):
    return {
        "release_tag":subprocess.check_output(["git","rev-parse","v1.0.0^{commit}"],cwd=ROOT,text=True).strip(),
        "v6_tag":subprocess.check_output(["git","rev-parse","archive/a1-v6-financial-retrieval^{commit}"],cwd=ROOT,text=True).strip(),
        "source":{p.name:sha256(p) for p in sorted(
            (ROOT/"tradingagents_lite").glob("retrieval_v7*.py"))},
        "data":{p.name:sha256(p) for p in (DATASET,V3_INDEX,V4_INDEX,LAYOUT)
                if p.name!="storage.sqlite"}
            | {name:sha256(p) for name,p in (("V3_index",V3_INDEX),("V4_index",V4_INDEX),("V6_layout",LAYOUT))},
        "v6_freeze_sha256":sha256(V6_ARCHIVE/"freeze.json"),
        "pinned_splits":{name:sha256(ROOT/"results/a1-retrieval-v3"/name)
                          for name in ("freeze.json","test-S3.jsonl")},
        "inherited_code":{p.relative_to(ROOT).as_posix():sha256(p)
                          for p in sorted((ROOT/"tradingagents_lite/retrieval_v6").glob("*.py"))},
        "runtime":{name:version(name) for name in ("torch","transformers","numpy","onnxruntime","pypdf")},
        "frozen_m3":{name:sha256(M3/name) for name in
            read(V6_ARCHIVE/"freeze.json")["fingerprints"]["inputs"]["m3"]},
        "legacy_small":{name:sha256(SOURCE/"data/local-models/models"/LocalEmbedding.REVISION/name)
                        for name in ("tokenizer.json","onnx/model_quantized.onnx")},
        "index":{p.name:sha256(p) for p in sorted(work.glob("pages*")) if p.is_file()},
        "weights":{name:{p.name:sha256(p) for p in folder.iterdir() if p.is_file()}
                   for name,folder in (("BGE",RERANKER),("Small",MODEL_HOME/"BAAI-bge-small-en-v1.5"),*(("Qwen-"+m,MODEL_HOME/f"Qwen3-{m}-0.6B")
                   for m in ("Embedding","Reranker") if (MODEL_HOME/f"Qwen3-{m}-0.6B"/"REVISION").exists()))},
        "instruction_sha256":{"generic":h(GENERIC.encode()).hexdigest(),"financial":h(FINANCE.encode()).hexdigest()},
    }


def query_rows(split):
    if split not in {"calibration","test"}:
        raise ValueError("Unsupported partition")
    return project(split,set(split_ids(split)),labels=False)


def active_models(work):
    return [m for m in ("small","m3","qwen") if (work/f"pages-{m}.npy").exists()]


def prepare_retrieval(questions,catalog,active,work,split):
    file=work/f"{split}-retrieval.json"
    if file.exists():
        cached=read(file)
        if cached["active"]!=active or set(cached["ranks"])!=set(questions):
            raise ValueError("Candidate cache has a different model set or denominator")
        return cached
    ranks,times,pools={},{},{}
    for number,(qid,q) in enumerate(questions.items(),1):
        raw,timing=catalog.candidates(q,active)
        ranks[qid]=raw
        times[qid]=timing
        pools[qid]={name:{str(k):select_pages(raw,catalog,name,k) for k in CAPS}
                    for name in POOL_CHANNELS}
        if number%10==0 or number==len(questions):
            print(split,"candidate queries",number,len(questions),flush=True)
    data={"active":active,"ranks":ranks,"timings":times,"pools":pools}
    write(file,data)
    for model in [*active,"small-legacy"]:
        catalog.close_model(model)
    return data


def response(rows,ranked,measurement,retrieval_ms,assemble_ms,features=None):
    pool=list(dict.fromkeys(key for row in rows for key in row["chunks"]))
    if len(set(ranked))!=len(ranked) or not set(ranked)<=set(pool):
        raise ValueError("Returned ranking includes duplicate or out-of-pool Chunk")
    return {"pool":pool,"ranked":ranked,"return":ranked[:5],"pre_cap":pool,
            "before":[row["chunks"][0] for row in rows],"features":features or {},
            "latency":{"total_ms":retrieval_ms+assemble_ms+measurement["ms"],
                       "retrieval_ms":retrieval_ms,"assemble_ms":assemble_ms,
                       "reranker_ms":measurement["ms"],
                       "latency_scope":measurement.get("latency_scope","standalone or shared batch"),
                       "peak_allocated_bytes":measurement.get("peak_allocated_bytes",0),
                       "peak_reserved_bytes":measurement.get("peak_reserved_bytes",0)}}


def retrieval_input(q,catalog,cache,pool_spec):
    pool_name,n=pool_spec.split("/")
    raw=cache["ranks"][q["id"]]
    pool=cache["pools"][q["id"]][pool_name][n]
    rows, build_ms=packet(q,catalog,raw,pool)
    rt=sum(cache["timings"][q["id"]][ch]["ms"] for ch in {m for m,_ in pool["channels"]})
    return rows,build_ms,rt


def make_r0_to_r5(q,catalog,rows,model,rt,assembly):
    query=q["query"]
    keys=[key for row in rows for key in row["chunks"]]
    raw,chunk_time=model.score_cap(query,[catalog.rows[k]["text"] for k in keys],512)
    scores=dict(zip(keys,raw,strict=True))
    r0, feats=chunk_arm(q,rows,scores,catalog)
    maxes=[max(scores[key] for key in row["chunks"]) for row in rows]
    means=[fmean(scores[key] for key in row["chunks"]) for row in rows]
    page,pt=model.score_cap(query,[paired_text(row,catalog,"page") for row in rows],512)
    joint,jt=model.score_cap(query,[paired_text(row,catalog,"joint") for row in rows],512)
    def combined(a,b):
        return {**a,"ms":a["ms"]+b["ms"],
            "peak_allocated_bytes":max(a["peak_allocated_bytes"],b["peak_allocated_bytes"]),
            "peak_reserved_bytes":max(a["peak_reserved_bytes"],b["peak_reserved_bytes"])}
    return {
        "R0-v6-policy":response(rows,r0,chunk_time,rt,assembly,feats),
        "R1-max":response(rows,page_rank(rows,maxes,chunks=scores,pick_best=True),chunk_time,rt,assembly),
        "R1-top2mean":response(rows,page_rank(rows,means,chunks=scores,pick_best=True),chunk_time,rt,assembly),
        "R2-page":response(rows,page_rank(rows,page),pt,rt,assembly),
        "R3-joint":response(rows,page_rank(rows,joint),jt,rt,assembly),
        "R4-page-best-chunk":response(rows,page_rank(rows,page,chunks=scores,pick_best=True),
                                      combined(pt,chunk_time),rt,assembly),
        "R5-coverage":response(rows,cover_rank(q,rows,joint,catalog),jt,rt,assembly),
    }


def case_files(questions,catalog,cache,pool,work,label,fn):
    folder=work/label
    folder.mkdir(exist_ok=True)
    result={}
    for i,(qid,q) in enumerate(questions.items(),1):
        rows,assembly,rt=retrieval_input(q,catalog,cache,pool)
        file=folder/f"{qid}.json"
        if file.exists():
            record=read(file)
            if record["pool"]!=pool:
                raise ValueError("Resume has a different fixed pool")
            cases=record["cases"]
        else:
            cases=fn(q,rows,rt,assembly)
            temp=file.with_suffix(".tmp")
            write(temp,{"pool":pool,"cases":cases},replace=True)
            temp.replace(file)
        result[qid]=cases
        if i%5==0 or i==len(questions):
            print(label,i,len(questions),flush=True)
    return result


def score_variants(reranker, lengths, query, texts, rows, rt, assembly, name, instruction):
    if name=="qwen":
        responses,wall=reranker.score_reused(query,texts,lengths,instruction,prefill_at=max(LENGTHS))
        if len(lengths)==1:
            _,meta=responses[lengths[0]]
            meta["ms"]=wall["ms"]
            meta["latency_scope"]="standalone full prefill matching Calibration"
    elif len(lengths)>1:
        responses=reranker.score_caps(query,texts,lengths)
    else:
        responses={length:reranker.score_cap(query,texts,length) for length in lengths}
    return {f"{name}-{length}-{('financial' if instruction==FINANCE else 'generic')}":
            response(rows,page_rank(rows,r),ms,rt,assembly) for length,(r,ms) in responses.items()}


def choose_view(groups):
    arms={"R2-page":"page","R3-joint":"joint"}
    winner=max(arms,key=lambda a:quality(groups[a]))
    return arms[winner]


def calibrate(work,out,*,no_qwen=False):
    import torch
    active=active_models(work)
    if {"small","m3"}-set(active):
        raise ValueError("Build the page index before Calibration")
    if "qwen" not in active and not no_qwen:
        raise ValueError("Qwen page index not ready; use an explicit --no-qwen only after a documented blocker")
    questions=query_rows("calibration")
    index=Catalog(work,["bm25",*active])
    path=out/"baseline-audit.json"
    if not path.exists():
        write(path,baseline(index,questions))
    cache=prepare_retrieval(questions,index,active,work,"calibration")
    stats,per=candidate_evaluation(questions,cache["pools"],POOL_CHANNELS,cache["timings"],CAPS)
    pool=choose_pool(stats)
    write(out/"candidate-coverage.json",{"groups":stats,"selected_pool":pool,
          "metric_scope":"each retrieval channel takes up to K units, dedups pages, then caps the union at K pages",
          "case_scores":per,"leave_one_company_out_pool":pool_oof(per)},replace=True)
    print("Selected Calibration candidate pool:",pool,stats[pool]["oracle_at_5"],flush=True)

    model=BGE(RERANKER,"cuda")
    cases=case_files(questions,index,cache,pool,work,"cal-page-bge",
        lambda q,rows,rt,a:make_r0_to_r5(q,index,rows,model,rt,a))
    page_groups=score_records("calibration",questions,cases,index)
    view=choose_view(page_groups)
    write(out/"page-ranking-ablation.json",{"groups":profiles(page_groups),"common_view_for_model_comparison":view},
          replace=True)
    print("Selected model-comparison view:",view,flush=True)
    def bge(q,rows,rt,assembly):
        texts=[paired_text(row,index,view) for row in rows]
        return score_variants(model,LENGTHS,q["query"],texts,rows,rt,assembly,"bge",GENERIC)
    comparisons=case_files(questions,index,cache,pool,work,"cal-compare-bge",bge)
    del bge, model
    torch.cuda.empty_cache()
    if no_qwen:
        statuses={"qwen_0.6b":"explicitly skipped due to documented local resource or model loading blocker"}
    else:
        qwen=Qwen(MODEL_HOME/"Qwen3-Reranker-0.6B",rerank=True)
        def qwen_scores(q,rows,rt,assembly):
            texts=[paired_text(row,index,view) for row in rows]
            return {**score_variants(qwen,LENGTHS,q["query"],texts,rows,rt,assembly,"qwen",GENERIC),
                    **score_variants(qwen,LENGTHS,q["query"],texts,rows,rt,assembly,"qwen",FINANCE)}
        results=case_files(questions,index,cache,pool,work,"cal-compare-qwen",qwen_scores)
        for qid,arms in results.items():
            comparisons[qid].update(arms)
        statuses={"qwen_0.6b":"measured"}
    statuses["qwen_4b"]="skipped in FP16: >7.45 GiB weights alone; observed available GPU memory ~6.5 GiB"
    compared=score_records("calibration",questions,comparisons,index)
    all_arms={**page_groups,**compared}
    choice,held,folds=select(all_arms)
    write(out/"reranker-comparison.json",{"groups":profiles(compared),"view":view,"statuses":statuses},
          replace=True)
    write_rows(out/"calibration-rows.jsonl",[item for rows in all_arms.values() for item in rows])
    write(out/"selection.json",{"selected":choice,"selected_pool":pool,"view":view,
             "company_folds":folds,"held_out":summarize(held),"profiles":profiles(all_arms)},
          replace=True)
    print("Calibration complete, selected",choice, flush=True)


def profile_qwen(work,out):
    import torch
    stage=out/"resource-profile.json"
    if stage.exists():
        return
    gpu=torch.cuda.get_device_properties(0)
    free,total=torch.cuda.mem_get_info()
    device={"name":gpu.name,"memory_bytes":total,"free_before_model_bytes":free,
            "torch":torch.__version__,"cuda":torch.version.cuda,"dtype":"FP16"}
    runs=[]
    reranker=Qwen(MODEL_HOME/"Qwen3-Reranker-0.6B",rerank=True)
    query="What was research and development expense in fiscal 2024?"
    text=("Fictional filing. Fiscal 2024 2023. Research and development USD millions 82 74. "*680)
    # Synthetic observations contain no benchmark questions or answers.
    for length in LENGTHS:
        for bs in (1,4,8):
            try:
                _, meta=reranker.score_lengths(query,[str(i)+" "+text for i in range(bs)],
                    (length,),GENERIC,batch_tokens=length*bs,batch_limit=bs)
                runs.append({"length":length,"requested_batch":bs,"status":"complete",**meta})
            except torch.cuda.OutOfMemoryError:
                runs.append({"length":length,"requested_batch":bs,"status":"OOM"})
                torch.cuda.empty_cache()
                break
    small=["The synthetic report lists R&D.", "A fictional document about weather."]
    pred,_=reranker.score_lengths(query,small,(512,),GENERIC)
    inputs=reranker.tokenizer(
        [PREFIX+f"<Instruct>: {GENERIC}\n<Query>: {query}\n<Document>: "+d+SUFFIX
         for d in small],add_special_tokens=False,padding=True,return_tensors="pt").to("cuda")
    with torch.inference_mode():
        logits=reranker.model(**inputs,use_cache=False,logits_to_keep=1).logits[:, -1]
        ref=logits[:,[reranker.no,reranker.yes]].float().softmax(-1)[:,1].tolist()
    max_delta=max(abs(a-b) for a,b in zip(ref,pred[512][0],strict=True))
    if max_delta>.01:
        raise ValueError(f"Two-logit implementation diverges from official LM head: {max_delta}")
    report={"devices":device,"qwen_0.6b_stress":runs,"qwen_yes_no_parity_max_delta":max_delta,
            "measurement":"Synthetic full-length smoke; CUDA allocations include model. Batches use unique text after the document header.",
            "qwen_4b":{"ran":False,
              "reason":"FP16 weights approximately 8 GB before activations and allocator overhead; free memory below that",
              "next":"Run the official model unquantized on a 16 to 24 GB GPU; make any quantized model a separately labelled arm."}}
    write(stage,report)


def freeze(work,out):
    if (work/"public-test-started.json").exists() or (out/"freeze.json").exists():
        raise FileExistsError("A V7 freeze or public prediction run already exists")
    selection=read(out/"selection.json")
    loaded=active_models(work)
    details={"base":BASE,"pool":selection["selected_pool"],"arm":selection["selected"],
        "view":selection["view"],"models":loaded,"calibration_count":49,"public_count":99,
        "query_order":"original frozen dataset order, restricted to the historical 99 IDs",
        "return_k":5,"cap_grid":CAPS,"model_length_grid":LENGTHS,"qwen_prefill_at":max(LENGTHS),"selection":{"rule":"Recall@5 then Recall@1, MRR, row coverage and pool size",
                    "oof_conditional_on_common_pool_and_view":selection["held_out"]["page"]["recall@5"]},
        "public_preflight":{"started":False,"predictions_frozen_before_label_projection":True},
        "hashes":fingerprints(work),"protocol_sha256":sha256(out/"PROTOCOL.md"),
        "calibration_sha256":sha256(out/"calibration-rows.jsonl"),
        "candidate_diagnostics_sha256":sha256(out/"candidate-coverage.json"),
        "selection_sha256":sha256(out/"selection.json"),
        "glm_requests":0,"glm_tokens":0}
    write(out/"freeze.json",details)
    print("Frozen",details["pool"],details["arm"],sha256(out/"freeze.json"),flush=True)


def models_for_arm(arm):
    if arm.startswith("qwen-"):
        return Qwen(MODEL_HOME/"Qwen3-Reranker-0.6B",rerank=True)
    return BGE(RERANKER,"cuda")


def predict_selected(q,rows,rt,assembly,model,frozen,index):
    arm=frozen["arm"]
    if arm.startswith(("bge-","qwen-")):
        name,length,instruction=arm.split("-")
        result=score_variants(model,(int(length),),q["query"],[paired_text(row,index,frozen["view"]) for row in rows],
            rows,rt,assembly,name,FINANCE if instruction=="financial" else GENERIC)
        return {arm:result[arm]}
    query=q["query"]
    chunk_scores=None
    if arm in {"R0-v6-policy","R1-max","R1-top2mean","R4-page-best-chunk"}:
        keys=[key for row in rows for key in row["chunks"]]
        chunk_values,ct=model.score_cap(query,[index.rows[k]["text"] for k in keys],512)
        chunk_scores=dict(zip(keys,chunk_values,strict=True))
        if arm=="R0-v6-policy":
            ranked,feats=chunk_arm(q,rows,chunk_scores,index)
            return {arm:response(rows,ranked,ct,rt,assembly,feats)}
        if arm in {"R1-max","R1-top2mean"}:
            fn=max if arm=="R1-max" else fmean
            score=[fn(chunk_scores[k] for k in row["chunks"]) for row in rows]
            return {arm:response(rows,page_rank(rows,score,chunks=chunk_scores,pick_best=True),ct,rt,assembly)}
    view="page" if arm in {"R2-page","R4-page-best-chunk"} else "joint"
    values,usage=model.score_cap(query,[paired_text(row,index,view) for row in rows],512)
    if arm=="R4-page-best-chunk":
        usage["ms"]+=ct["ms"]
        for key in ("peak_allocated_bytes","peak_reserved_bytes"):
            usage[key]=max(usage[key],ct[key])
    ranked=cover_rank(q,rows,values,index) if arm=="R5-coverage" else page_rank(
        rows,values,chunks=chunk_scores,pick_best=arm=="R4-page-best-chunk")
    return {arm:response(rows,ranked,usage,rt,assembly)}


def public(work,out):
    frozen=read(out/"freeze.json")
    freeze_hash=sha256(out/"freeze.json")
    # Validate before reading any public test projection.
    if (fingerprints(work)!=frozen["hashes"] or sha256(out/"calibration-rows.jsonl")!=frozen["calibration_sha256"]
        or sha256(out/"selection.json")!=frozen["selection_sha256"]
        or sha256(out/"candidate-coverage.json")!=frozen["candidate_diagnostics_sha256"]
        or sha256(out/"PROTOCOL.md")!=frozen["protocol_sha256"]):
        raise ValueError("Frozen engine or Calibration artifact changed")
    marker=work/"public-test-started.json"
    prediction=work/"public-test-predictions.json"
    if (out/"public-test.json").exists():
        raise FileExistsError("Public scoring is complete")
    if marker.exists():
        if read(marker)["freeze_sha256"]!=freeze_hash:
            raise ValueError("Do not resume a different public freeze")
    else:
        write(marker,{"freeze_sha256":freeze_hash})
    questions=query_rows("test")
    active=frozen["models"]
    index=Catalog(work,["bm25",*active])
    cache=prepare_retrieval(questions,index,active,work,"public")
    if not prediction.exists():
        ranker=None
        def rank_case(q,rows,rt,assembly):
            nonlocal ranker
            if ranker is None:
                ranker=models_for_arm(frozen["arm"])
            return predict_selected(q,rows,rt,assembly,ranker,frozen,index)
        cases=case_files(questions,index,cache,frozen["pool"],work,"public-rank",rank_case)
        write(prediction,cases)
    else:
        cases=read(prediction)
        for qid,q in questions.items():
            retrieval_input(q,index,cache,frozen["pool"])
    digest=sha256(prediction)
    source_path=work/"public-sources.json"
    if not source_path.exists():
        locators={}
        for arms in cases.values():
            for record in arms.values():
                for key in record["return"]:
                    row=index.rows[key]
                    locators[key]={name:row.get(name) for name in
                        ("document_id","page","raw_hash","parser","start","end","source_spans","source_span_hashes")}
        write(source_path,locators)
    # Only now open the 99 scoring labels. No subsequent config changes or inference.
    scores=score_records("test",questions,cases,index)
    write_rows(out/"public-rows.jsonl",scores[frozen["arm"]])
    baseline_head=read(V6_ARCHIVE/"summary.json")["public_v6"]
    paired=paired_comparison(scores[frozen["arm"]],jsonl_read(V6_ARCHIVE/"public-test-rows.jsonl"))
    write(out/"public-test.json",{"n":99,"paired_vs_v6":paired,"frozen_arm":frozen["arm"],"pool":frozen["pool"],
        "freeze_sha256":freeze_hash,"predictions_sha256":digest,"locators_sha256":sha256(source_path),"V7":profiles(scores)[frozen["arm"]],
        "V6_archive_recall_at_5":baseline_head["page"]["recall@5"],"glm_requests":0,"glm_tokens":0})
    print("Public scoring complete",flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage",choices=("build","profile","calibrate","freeze","public"))
    parser.add_argument("--work",type=Path,default=WORK)
    parser.add_argument("--out",type=Path,default=OUT)
    parser.add_argument("--encoders",nargs="+",choices=("small","m3","qwen"),default=("small","m3","qwen"))
    parser.add_argument("--no-qwen",action="store_true")
    args=parser.parse_args()
    args.work.mkdir(parents=True,exist_ok=True)
    args.out.mkdir(parents=True,exist_ok=True)
    if args.stage=="build":
        build_embeddings(args.work,args.encoders)
        build_structured(args.work)
    elif args.stage=="profile":
        profile_qwen(args.work,args.out)
    elif args.stage=="calibrate":
        if (args.out/"freeze.json").exists():
            raise FileExistsError("Calibration has been frozen")
        calibrate(args.work,args.out,no_qwen=args.no_qwen)
    elif args.stage=="freeze":
        freeze(args.work,args.out)
    else:
        public(args.work,args.out)


if __name__=="__main__":
    main()

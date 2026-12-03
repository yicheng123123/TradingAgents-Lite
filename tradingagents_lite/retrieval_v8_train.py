"""Local LoRA resource preflight and one-epoch Pilot training."""
from __future__ import annotations
from collections import defaultdict
from hashlib import sha256
import csv, json, math, random, statistics, time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
RUN=ROOT/"data/a1-v8"
OUT=ROOT/"results/a1-v8-lora-reranker"
INDEX=RUN/"pilot-p4-v1"
PAIR_FILE=INDEX/"negative-pairs-v2.jsonl"
RANK_FILE=INDEX/"retrieval-results-v2.jsonl"
TRAIN_FILE=RUN/"pilot-private/train-queries-v4.jsonl"
DEV_FILE=RUN/"pilot-private/dev-queries-v4.jsonl"
MODEL_HOME=ROOT.parent/"tradingagents-a1-v7/data/a1-v7/models/Qwen3-Reranker-0.6B"
CONFIG={"model":"Qwen3-Reranker-0.6B","revision":"e61197ed45024b0ed8a2d74b80b4d909f1255473",
 "lora":{"r":16,"alpha":32,"dropout":0.05,"target_modules":["q_proj","k_proj","v_proj","o_proj"]},
 "optimizer":"AdamW","learning_rate":1e-4,"weight_decay":0.01,"max_grad_norm":1.0,
 "max_length":2048,"loss":"per_query_mean_softplus_pairwise","epochs":1,
 "preflight_steps":20,"preflight_gradient_accumulation":4,"training_gradient_accumulation":4,
 "shuffle_seed":20261203,"microbatch_queries":1,"precision":"fp16","gradient_checkpointing":True}

def digest(path): return sha256(Path(path).read_bytes()).hexdigest()
def read_json(path): return json.loads(Path(path).read_text(encoding="utf-8"))
def read_jsonl(path):
    with Path(path).open(encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]

def grouped_pairs():
    grouped=defaultdict(list)
    for row in read_jsonl(PAIR_FILE):
        grouped[row["query_id"]].append(row)
    examples=[]
    for qid,rows in sorted(grouped.items()):
        keys={(x["ticker"],x["query_type"],x["query"],x["positive"]) for x in rows}
        if len(keys)!=1: raise ValueError("one query has inconsistent positive/query text")
        first=rows[0]
        negatives=[x["negative"] for x in rows]
        if len(negatives) not in (2,3) or len(set(x["negative_page"].__str__() for x in rows))!=len(rows):
            raise ValueError("each Train query must have 2-3 unique negatives")
        examples.append({"query_id":qid,"ticker":first["ticker"],"query_type":first["query_type"],
                         "query":first["query"],"positive":first["positive"],"negatives":negatives})
    return examples

def training_freeze():
    audit=read_json(OUT/"pilot-label-audit-independent.json")
    neg=read_json(OUT/"pilot-hard-negatives.json")
    if audit["status"]!="passed" or audit["train"]["records"]!=200 or audit["dev"]["records"]!=50:
        raise ValueError("independent labels/data audit not passed")
    if neg.get("status")!="passed" or neg.get("train_queries_with_2plus_safe_negatives")!=200:
        raise ValueError("not every Pilot Train query has 2-3 verified safe negatives")
    train=grouped_pairs()
    if len(train)!=200 or not 400<=sum(len(x["negatives"]) for x in train)<=600:
        raise ValueError("Pilot must have 200 Train queries and 400-600 audited pairs")
    record={"status":"frozen_before_optimizer_steps","config":CONFIG,
      "input_hashes":{"train_queries":digest(TRAIN_FILE),"dev_queries":digest(DEV_FILE),
        "retrieval_index_manifest":digest(INDEX/"manifest.json"),
        "hard_negative_summary":digest(OUT/"pilot-hard-negatives.json"),
        "retrieval_candidate_archive":digest(RANK_FILE),"training_pairs":digest(PAIR_FILE),
        "lora_code":digest(ROOT/"tradingagents_lite/retrieval_v8_lora.py"),
        "mining_code":digest(ROOT/"tradingagents_lite/retrieval_v8_mining.py"),
        "audit_code":digest(ROOT/"tradingagents_lite/retrieval_v8_data_audit.py")},
      "pair_count":sum(len(x["negatives"]) for x in train),"train_queries":len(train),"dev_queries":50,
      "dev_labels_accessed_for_training":False,"independent_test_accessed":False,"glm_requests":0,"glm_tokens":0}
    path=OUT/"pilot-training-freeze.json"
    if path.exists():
        if read_json(path)!=record: raise FileExistsError("training freeze mismatch; create a new protocol version")
    else:
        path.write_text(json.dumps(record,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    return record,train

def batch_loss(ranker,example,torch):
    from tradingagents_lite.retrieval_v8_lora import input_ids,yes_no_scores,query_pairwise_loss
    passages=[example["positive"],*example["negatives"]]
    scores=yes_no_scores(ranker,input_ids(ranker,example["query"],passages))
    loss=query_pairwise_loss(scores[:1],scores[1:])
    return loss, float((scores[0]-scores[1:].mean()).detach().float().item())

def trainable_params(adapter):
    return [(n,p) for n,p in adapter.named_parameters() if p.requires_grad]

def optimizer_state_bytes(optimizer):
    total=0
    for state in optimizer.state.values():
        for value in state.values():
            if hasattr(value,"numel"): total+=value.numel()*value.element_size()
    return total

def freeze_before_training(record):
    if record["status"]!="frozen_before_optimizer_steps": raise ValueError("training protocol is not frozen")
    return digest(OUT/"pilot-training-freeze.json")

def preflight():
    freeze,examples=training_freeze()
    if len(examples)<80: raise ValueError("20-step preflight requires 80 unique query microbatches")
    from tradingagents_lite.retrieval_v8_lora import add_adapter,load_verified_base
    import torch
    torch.manual_seed(CONFIG["shuffle_seed"])
    ranker=load_verified_base(MODEL_HOME)
    free_before,total=torch.cuda.mem_get_info()
    adapter=add_adapter(ranker,gradient_checkpointing=True)
    adapter.train()
    parameters=trainable_params(adapter)
    if not parameters:
        raise ValueError("no trainable LoRA parameters")
    if any(".lora_" not in name for name,_ in parameters):
        raise ValueError("non-LoRA parameter is trainable")
    if sum(1 for p in adapter.parameters() if p.requires_grad)!=len(parameters):
        raise ValueError("trainable parameter accounting mismatch")
    names=[name for name,_ in parameters]
    before={name:p.detach().float().cpu().clone() for name,p in parameters}
    optimizer=torch.optim.AdamW([p for _,p in parameters],lr=CONFIG["learning_rate"],weight_decay=CONFIG["weight_decay"])
    torch.cuda.reset_peak_memory_stats()
    step_times=[];losses=[];margins=[];grad_norms=[]
    order=examples[:80]
    optimizer.zero_grad(set_to_none=True)
    accumulation=CONFIG["preflight_gradient_accumulation"]
    for step in range(CONFIG["preflight_steps"]):
        started=time.perf_counter()
        for offset in range(accumulation):
            example=order[step*accumulation+offset]
            loss,margin=batch_loss(ranker,example,torch)
            (loss/accumulation).backward()
            losses.append(float(loss.detach().float().item()));margins.append(margin)
        norm=torch.nn.utils.clip_grad_norm_([p for _,p in parameters],CONFIG["max_grad_norm"])
        grad_norms.append(float(norm.detach().float().item()))
        if not math.isfinite(grad_norms[-1]): raise ValueError("non-finite gradient")
        optimizer.step();optimizer.zero_grad(set_to_none=True)
        torch.cuda.synchronize()
        step_times.append(time.perf_counter()-started)
        print(f"optimizer step {step+1}/{CONFIG['preflight_steps']}",flush=True)
    delta_sq=0.0;changed=0
    for name,param in parameters:
        delta=(param.detach().float().cpu()-before[name])
        delta_sq+=float((delta*delta).sum().item())
        changed+=int(bool(torch.count_nonzero(delta).item()))
    if changed==0 or delta_sq==0: raise ValueError("adapter weights did not update")
    checkpoint=RUN/"pilot-private/preflight-checkpoint-v1.pt"
    if checkpoint.exists(): raise FileExistsError("preflight checkpoint already exists")
    torch.save({"adapter":{name:p.detach().cpu() for name,p in parameters},
                "optimizer":optimizer.state_dict(),"step":CONFIG["preflight_steps"],
                "freeze_sha256":freeze_before_training(freeze)},checkpoint)
    checkpoint_hash=digest(checkpoint)
    # Load into a fresh Base+Adapter and optimizer to verify real recovery.
    del optimizer,adapter,ranker,parameters
    torch.cuda.empty_cache()
    restored=load_verified_base(MODEL_HOME)
    restored_adapter=add_adapter(restored,gradient_checkpointing=True)
    restored_params=dict(trainable_params(restored_adapter))
    saved=torch.load(checkpoint,map_location="cpu",weights_only=True)
    if set(saved["adapter"])!=set(restored_params): raise ValueError("checkpoint adapter keys differ")
    for name,param in restored_params.items(): param.data.copy_(saved["adapter"][name].to(param.device,dtype=param.dtype))
    restored_opt=torch.optim.AdamW(list(restored_params.values()),lr=CONFIG["learning_rate"],weight_decay=CONFIG["weight_decay"])
    restored_opt.load_state_dict(saved["optimizer"])
    checkpoint_delta=max(float((restored_params[name].detach().float().cpu()-saved["adapter"][name].float()).abs().max().item()) for name in restored_params)
    restored_adapter.eval()
    probe=examples[0]
    from tradingagents_lite.retrieval_v8_lora import input_ids,yes_no_scores
    with torch.inference_mode():
        recovered_score=yes_no_scores(restored,input_ids(restored,probe["query"],[probe["positive"],probe["negatives"][0]])).float().cpu()
    restored_adapter.train()
    del restored_opt,restored_adapter,restored
    torch.cuda.empty_cache()
    if checkpoint_delta!=0 or not torch.isfinite(recovered_score).all():
        raise ValueError("fresh-process checkpoint recovery failed")
    total_params=sum(p.numel() for p in before.values())
    result={"status":"20_optimizer_steps_and_checkpoint_recovery_passed","training_steps":CONFIG["preflight_steps"],
      "query_microbatches":80,"unique_train_queries_in_preflight":len(set(x["query_id"] for x in order)),
      "gradient_accumulation":accumulation,"trainable_parameter_count":total_params,"base_parameters_frozen":True,
      "adapter_parameters_changed":changed,"adapter_update_l2":math.sqrt(delta_sq),
      "loss_mean":statistics.fmean(losses),"loss_last":statistics.fmean(losses[-accumulation:]),
      "positive_minus_negative_logit_margin_mean":statistics.fmean(margins),
      "gradient_norm_mean":statistics.fmean(grad_norms),"gradient_norm_max":max(grad_norms),
      "step_seconds_mean":statistics.fmean(step_times),"step_seconds_p50":statistics.median(step_times),
      "step_seconds_p95":float(np_quantile(step_times,.95)),
      "optimizer_state_bytes":optimizer_state_bytes_from_checkpoint(checkpoint),
      "training_peak_allocated_bytes":torch.cuda.max_memory_allocated() if torch.cuda.is_available() else None,
      "training_peak_reserved_bytes":torch.cuda.max_memory_reserved() if torch.cuda.is_available() else None,
      "total_gpu_bytes":total,"free_gpu_before_base_load_bytes":free_before,
      "checkpoint_sha256":checkpoint_hash,"checkpoint_reload_max_abs_parameter_difference":checkpoint_delta,
      "checkpoint_recovery_logits_finite":True,"freeze_sha256":freeze_before_training(freeze),
      "glm_requests":0,"glm_tokens":0}
    path=OUT/"pilot-resource-profile.json"
    if path.exists(): raise FileExistsError("pilot-resource-profile.json already exists")
    path.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(json.dumps({k:result[k] for k in ("status","training_steps","trainable_parameter_count","training_peak_allocated_bytes","step_seconds_mean","glm_tokens")},sort_keys=True))

def np_quantile(values,q):
    ordered=sorted(values)
    return ordered[min(len(ordered)-1,max(0,int(math.ceil(q*len(ordered))-1)))]

def optimizer_state_bytes_from_checkpoint(path):
    import torch
    obj=torch.load(path,map_location="cpu",weights_only=True)
    total=0
    for state in obj["optimizer"]["state"].values():
        for value in state.values():
            if hasattr(value,"numel"):total+=value.numel()*value.element_size()
    return total

def train_one_epoch():
    resource=read_json(OUT/"pilot-resource-profile.json")
    if resource.get("status")!="20_optimizer_steps_and_checkpoint_recovery_passed":
        raise ValueError("actual resource preflight must pass first")
    freeze,examples=training_freeze()
    if digest(OUT/"pilot-training-freeze.json")!=resource["freeze_sha256"]:
        raise ValueError("training freeze changed after preflight")
    if len(examples)!=200: raise ValueError("Pilot Train query count differs")
    random.Random(CONFIG["shuffle_seed"]).shuffle(examples)
    from tradingagents_lite.retrieval_v8_lora import add_adapter,load_verified_base
    import torch
    torch.manual_seed(CONFIG["shuffle_seed"])
    ranker=load_verified_base(MODEL_HOME)
    adapter=add_adapter(ranker,gradient_checkpointing=True);adapter.train()
    params=trainable_params(adapter)
    if any(".lora_" not in n for n,_ in params): raise ValueError("non-LoRA parameter trainable")
    optimizer=torch.optim.AdamW([p for _,p in params],lr=CONFIG["learning_rate"],weight_decay=CONFIG["weight_decay"])
    accumulation=CONFIG["training_gradient_accumulation"]
    updates=math.ceil(len(examples)/accumulation)
    warmup=max(1,math.ceil(updates*.05))
    torch.cuda.reset_peak_memory_stats()
    log=[];running=[]
    optimizer.zero_grad(set_to_none=True)
    for index,example in enumerate(examples,1):
        if (index-1)%accumulation==0: group_started=time.perf_counter()
        update=(index-1)//accumulation+1
        base_lr=CONFIG["learning_rate"]
        lr=base_lr*min(update/warmup,max(0,(updates-update+1)/(updates-warmup))) if updates>warmup else base_lr
        for group in optimizer.param_groups:group["lr"]=lr
        started=time.perf_counter()
        loss,margin=batch_loss(ranker,example,torch)
        (loss/accumulation).backward()
        running.append((float(loss.detach().float().item()),margin))
        if index%accumulation==0 or index==len(examples):
            grad=torch.nn.utils.clip_grad_norm_([p for _,p in params],CONFIG["max_grad_norm"])
            if not math.isfinite(float(grad.detach().float().item())): raise ValueError("nonfinite training gradient")
            optimizer.step();optimizer.zero_grad(set_to_none=True)
            torch.cuda.synchronize()
            log.append({"optimizer_step":len(log)+1,"query_microbatches":min(accumulation,index),
              "loss_mean":statistics.fmean(x[0] for x in running),"margin_mean":statistics.fmean(x[1] for x in running),
              "gradient_norm":float(grad.detach().float().item()),"learning_rate":lr,
              "step_seconds":time.perf_counter()-group_started})
            running=[]
            if len(log)%5==0: print(f"pilot epoch optimizer updates {len(log)}/{updates}",flush=True)
    adapter.eval()
    model_dir=RUN/"pilot-adapter-v1"
    if model_dir.exists(): raise FileExistsError("pilot-adapter-v1 exists")
    adapter.save_pretrained(model_dir,safe_serialization=True)
    report={"status":"one_epoch_completed","epochs":1,"train_queries":len(examples),"pair_count":sum(len(x["negatives"]) for x in examples),
      "optimizer_steps":len(log),"gradient_accumulation":accumulation,"freeze_sha256":freeze_before_training(freeze),
      "adapter_dir_local_only":str(model_dir.relative_to(ROOT)),"adapter_weights_sha256":digest(model_dir/"adapter_model.safetensors"),
      "adapter_config_sha256":digest(model_dir/"adapter_config.json"),"training_peak_allocated_bytes":torch.cuda.max_memory_allocated(),
      "training_peak_reserved_bytes":torch.cuda.max_memory_reserved(),"optimizer_state_bytes":optimizer_state_bytes(optimizer),
      "glm_requests":0,"glm_tokens":0}
    summary_path=OUT/"pilot-results-training.json"
    if summary_path.exists(): raise FileExistsError("pilot-results-training.json exists")
    summary_path.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    log_path=OUT/"pilot-training-log.csv"
    if log_path.exists(): raise FileExistsError("pilot-training-log.csv exists")
    with log_path.open("x",newline="",encoding="utf-8") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(log[0]))
        writer.writeheader();writer.writerows(log)
    print(json.dumps({k:report[k] for k in ("status","epochs","train_queries","pair_count","optimizer_steps","glm_tokens")},sort_keys=True))

def main():
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument("operation",choices=("preflight","train","evaluate"))
    args=p.parse_args()
    if args.operation=="preflight":preflight()
    elif args.operation=="train":train_one_epoch()
    else:evaluate_dev()

if __name__=="__main__":main()


def metric_summary(pages, support_pages, support_by_input):
    support={tuple(x) for x in support_pages}
    input_pages=[{tuple(p) for p in item["pages"]} for item in support_by_input]
    out={}
    for k in (1,5,10):
        top={tuple(x) for x in pages[:k]}
        out[f"any_page_hit_at_{k}"]=int(bool(top & support))
        out[f"support_page_recall_at_{k}"]=len(top & support)/max(1,len(support))
        out[f"all_required_inputs_at_{k}"]=int(bool(input_pages) and all(bool(top & pages_) for pages_ in input_pages))
        out[f"required_input_coverage_at_{k}"]=sum(bool(top & pages_) for pages_ in input_pages)/max(1,len(input_pages))
    out["candidate_oracle_at_100"]=int(any(tuple(x) in support for x in pages[:100]))
    first=next((i for i,page in enumerate(pages[:10],1) if tuple(page) in support),None)
    out["mrr_at_10"]=0.0 if first is None else 1.0/first
    return out

def probability_to_logit(value):
    probability=min(1.0-1e-7,max(1e-7,float(value)))
    return math.log(probability/(1.0-probability))

def candidate_oracle_metrics(candidate_pages,support_pages,support_by_input):
    support={tuple(x) for x in support_pages}
    best=[tuple(x) for x in candidate_pages if tuple(x) in support][:5]
    metrics=metric_summary(best,support_pages,support_by_input)
    return {"page_recall_at_5":metrics["support_page_recall_at_5"],
            "all_required_inputs_at_5":metrics["all_required_inputs_at_5"],
            "required_input_coverage_at_5":metrics["required_input_coverage_at_5"]}

def aggregate_metrics(rows):
    keys=[k for k in rows[0] if k!="ticker"]
    return {key:sum(float(row[key]) for row in rows)/len(rows) for key in keys}

def evaluate_dev():
    resource=read_json(OUT/"pilot-resource-profile.json")
    if resource.get("status")!="20_optimizer_steps_and_checkpoint_recovery_passed":
        raise ValueError("real optimizer preflight must pass before evaluation")
    if not (RUN/"pilot-adapter-v1/adapter_model.safetensors").is_file():
        raise FileNotFoundError("one-epoch Pilot adapter missing")
    from tradingagents_lite.retrieval_v8_lora import load_verified_base,input_ids,yes_no_scores
    from peft import PeftModel
    import torch
    dev=read_jsonl(DEV_FILE);dev_map={x["query_id"]:x for x in dev}
    result_rows=read_jsonl(RANK_FILE)
    selected=[x for x in result_rows if x["query_id"] in dev_map]
    if len(selected)!=50: raise ValueError("candidate archive does not contain all 50 Dev predictions")
    ranker=load_verified_base(MODEL_HOME)
    wrapped=PeftModel.from_pretrained(ranker.model,RUN/"pilot-adapter-v1",is_trainable=False)
    ranker.model=wrapped
    ranker.model.eval()
    if any(p.requires_grad for p in wrapped.parameters()): raise ValueError("evaluation adapter unexpectedly trainable")
    torch.cuda.reset_peak_memory_stats()
    base_rows=[];adapt_rows=[];paired={};oracle_rows=[];base_margins=[];adapt_margins=[];rank_deltas=[]
    for ix,item in enumerate(selected,1):
        record=dev_map[item["query_id"]]
        candidates=item["ranked_candidates"]
        texts=item.get("candidate_texts",[])
        if len(candidates)!=len(texts) or not texts: raise ValueError("frozen candidate texts differ from rankings")
        pages=[x["page"] for x in candidates]
        support=item["support_pages"];by_input=item["support_by_input"]
        base_metric=metric_summary(pages,support,by_input)
        oracle_rows.append({**candidate_oracle_metrics(pages,support,by_input),"ticker":record["ticker"]})
        base_scores=[probability_to_logit(x["reranker_score"]) for x in candidates]
        support_set={tuple(x) for x in support}
        positive_scores=[score for page,score in zip(pages,base_scores,strict=True) if tuple(page) in support_set]
        negative_scores=[score for page,score in zip(pages,base_scores,strict=True) if tuple(page) not in support_set]
        if positive_scores and negative_scores: base_margins.append(statistics.fmean(positive_scores)-statistics.fmean(negative_scores))
        all_ids=input_ids(ranker,record["question"],texts)
        scores=[]
        with torch.inference_mode():
            for start in range(0,len(all_ids),8):
                scores.extend(yes_no_scores(ranker,all_ids[start:start+8]).float().cpu().tolist())
        order=sorted(range(len(scores)),key=lambda j:(-scores[j],tuple(pages[j])))
        adapted_pages=[pages[j] for j in order]
        adapted_metric=metric_summary(adapted_pages,support,by_input)
        adapted_positive=[scores[j] for j,page in enumerate(pages) if tuple(page) in support_set]
        adapted_negative=[scores[j] for j,page in enumerate(pages) if tuple(page) not in support_set]
        if adapted_positive and adapted_negative: adapt_margins.append(statistics.fmean(adapted_positive)-statistics.fmean(adapted_negative))
        base_rank=next((j+1 for j,page in enumerate(pages) if tuple(page) in support_set),len(pages)+1)
        adapted_rank=next((j+1 for j,page in enumerate(adapted_pages) if tuple(page) in support_set),len(pages)+1)
        rank_deltas.append(base_rank-adapted_rank)
        base_rows.append({**base_metric,"ticker":record["ticker"]})
        adapt_rows.append({**adapted_metric,"ticker":record["ticker"]})
        paired[item["query_id"]]={k:adapted_metric[k]-base_metric[k] for k in base_metric}
        if ix%10==0:print(f"evaluated Dev {ix}/50",flush=True)
    base_summary=aggregate_metrics(base_rows)
    adapted_summary=aggregate_metrics(adapt_rows)
    del wrapped,ranker
    torch.cuda.empty_cache()
    result={"status":"pilot_dev_evaluated","model":"Qwen3-Reranker-0.6B","revision":CONFIG["revision"],
      "dev_count":50,"candidate_pool":"frozen P4-hybrid/100; same contexts and pages for Base and LoRA",
      "base":base_summary,"pilot_lora":adapted_summary,
      "candidate_oracle_at_5":aggregate_metrics(oracle_rows),
      "positive_minus_negative_candidate_logit_margin":{"base_mean":statistics.fmean(base_margins),
        "pilot_lora_mean":statistics.fmean(adapt_margins),"queries_scored":len(base_margins)},
      "gold_first_support_rank_migration":{"improved":sum(x>0 for x in rank_deltas),
        "declined":sum(x<0 for x in rank_deltas),"unchanged":sum(x==0 for x in rank_deltas),
        "mean_rank_improvement":statistics.fmean(rank_deltas)},
      "paired_mean_delta":{k:sum(v[k] for v in paired.values())/len(paired) for k in next(iter(paired.values()))},
      "per_query_delta_count":len(paired),"per_company":{"base":{},"pilot_lora":{}},
      "note":"Development issuer split used for pilot model selection; small sample, not independent generalization. Reranker page retrieval metrics are not end-to-end answer accuracy.",
      "by_type":{"base":{},"pilot_lora":{}},
      "candidate_input_coverage":read_json(OUT/"pilot-hard-negatives.json")["candidate_recall_by_input"],
      "candidate_archive_sha256":digest(RANK_FILE),"training_freeze_sha256":digest(OUT/"pilot-training-freeze.json"),
      "adapter_sha256":digest(RUN/"pilot-adapter-v1/adapter_model.safetensors"),
      "evaluation_peak_gpu_bytes":torch.cuda.max_memory_allocated(),"glm_requests":0,"glm_tokens":0}
    for kind in sorted({x["query_type"] for x in selected}):
        indices=[j for j,x in enumerate(selected) if x["query_type"]==kind]
        result["by_type"]["base"][kind]=aggregate_metrics([base_rows[j] for j in indices])
        result["by_type"]["pilot_lora"][kind]=aggregate_metrics([adapt_rows[j] for j in indices])
    for ticker in sorted({x["ticker"] for x in base_rows}):
        b=[r for r in base_rows if r["ticker"]==ticker];a=[r for r in adapt_rows if r["ticker"]==ticker]
        result["per_company"]["base"][ticker]=aggregate_metrics(b)
        result["per_company"]["pilot_lora"][ticker]=aggregate_metrics(a)
    target=OUT/"pilot-results.json"
    if target.exists():raise FileExistsError("pilot-results.json exists")
    target.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(json.dumps({"status":result["status"],"dev_count":50,
      "base_recall_at_5":base_summary["support_page_recall_at_5"],
      "pilot_lora_recall_at_5":adapted_summary["support_page_recall_at_5"],
      "glm_tokens":0},sort_keys=True))

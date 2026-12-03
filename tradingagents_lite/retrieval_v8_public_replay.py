"""One frozen V8 Pilot-LoRA rerank over cached V7 public inputs."""
from __future__ import annotations
import csv, hashlib, json, math, os, random, subprocess, time
from pathlib import Path
from .retrieval_v8 import V7_ARCHIVE, V7_DIR, OUT, RUN, digest, read, encoded
from .retrieval_v8_lora import MAX_LENGTH, input_ids, load_verified_base, yes_no_scores

ROOT=Path(__file__).resolve().parents[1]
INPUT=RUN/"v7-inputs/test.jsonl"
MODEL=V7_DIR/"data/a1-v7/models/Qwen3-Reranker-0.6B"
ADAPTER=RUN/"pilot-adapter-v1"
RANK_DIR=V7_DIR/"data/a1-v7/001/public-rank"
V7_WORK=V7_DIR/"data/a1-v7/001"
TRAIN_FREEZE=OUT/"pilot-training-freeze.json"
TRAIN_RESULT=OUT/"pilot-results-training.json"
DEV_RESULT=OUT/"pilot-results.json"
TRAIN_LOG=OUT/"pilot-training-log.csv"
TRAIN=RUN/"pilot-private/train-queries-v4.jsonl"
DEV=RUN/"pilot-private/dev-queries-v4.jsonl"
PAIRS=RUN/"pilot-p4-v1/negative-pairs-v2.jsonl"
RANKS=RUN/"pilot-p4-v1/retrieval-results-v2.jsonl"
INDEX_MANIFEST=RUN/"pilot-p4-v1/manifest.json"
PARITY=OUT/"v7-input-parity.json"
INPUT_MANIFEST=OUT/"v7-input-manifest.json"
RUNTIME=OUT/"public-replay-resource-profile-v2.json"
FREEZE=OUT/"public-replay-freeze.json"
PREDICTIONS=OUT/"public-replay-predictions.jsonl"
PREDICTION_FREEZE=OUT/"public-prediction-freeze.json"
RESULTS=OUT/"public-replay-results.json"
RUN_DIR=RUN/"public-replay-v1"
CHECKPOINTS=RUN_DIR/"per-query"
HEAD="ab914377d27503f93bcfdfb53104e77889c51229"
V7="3c9b9f26db28a92e35a6e2ac7bcaf92e99caf64c"
ADAPTER_SHA="476a63b479de9ec5140417db1ae0f8cab06ab352cbdac5fe647cba549bc6ded0"
INPUT_SHA="eb61049592b326ed5c91ae114b986325af6f3e617abfbb4b8214bcffe715a1f6"
INSTRUCTION="Given a web search query, retrieve relevant passages that answer the query"
N=99

def sha_bytes(value): return hashlib.sha256(value).hexdigest()
def sha_json(value): return sha_bytes(encoded(value))
def jsonl(path):
    with path.open(encoding="utf-8") as f: return [json.loads(line) for line in f if line.strip()]
def atomic_json(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+".tmp"); data=encoded(value)+b"\n"
    with tmp.open("wb") as f: f.write(data); f.flush(); os.fsync(f.fileno())
    os.replace(tmp,path)
def exclusive(path,value):
    path.parent.mkdir(parents=True,exist_ok=True); data=encoded(value)+b"\n"
    try:
        with path.open("xb") as f: f.write(data); f.flush(); os.fsync(f.fileno())
    except FileExistsError:
        if path.read_bytes()!=data: raise FileExistsError(f"Refusing to replace frozen artifact: {path}")
def head(): return subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()

def verify_training():
    if head()!=HEAD or subprocess.check_output(["git","branch","--show-current"],cwd=ROOT,text=True).strip()!="experiment/a1-v8-lora-reranker":
        raise ValueError("Replay must start from requested Pilot commit and branch")
    fr=read(TRAIN_FREEZE); tr=read(TRAIN_RESULT); dev=read(DEV_RESULT); cfg=fr["config"]
    if tr.get("status")!="one_epoch_completed" or (tr.get("epochs"),tr.get("optimizer_steps"),tr.get("train_queries"),tr.get("pair_count"))!=(1,50,200,600):
        raise ValueError("Pilot training record is incomplete or differs")
    if tr["freeze_sha256"]!=digest(TRAIN_FREEZE): raise ValueError("Training freeze SHA mismatch")
    actual={"train_queries":TRAIN,"dev_queries":DEV,"retrieval_index_manifest":INDEX_MANIFEST,
        "hard_negative_summary":OUT/"pilot-hard-negatives.json","retrieval_candidate_archive":RANKS,
        "training_pairs":PAIRS,"lora_code":ROOT/"tradingagents_lite/retrieval_v8_lora.py",
        "mining_code":ROOT/"tradingagents_lite/retrieval_v8_mining.py","audit_code":ROOT/"tradingagents_lite/retrieval_v8_data_audit.py"}
    for name,path in actual.items():
        if not path.is_file() or digest(path)!=fr["input_hashes"][name]: raise ValueError(f"Training input hash mismatch: {name}")
    weight=digest(ADAPTER/"adapter_model.safetensors"); config_hash=digest(ADAPTER/"adapter_config.json")
    if weight!=ADAPTER_SHA or weight!=tr["adapter_weights_sha256"] or config_hash!=tr["adapter_config_sha256"]:
        raise ValueError("Pilot adapter content does not match training record")
    if (cfg["model"],cfg["revision"],cfg["precision"],cfg["max_length"])!=("Qwen3-Reranker-0.6B","e61197ed45024b0ed8a2d74b80b4d909f1255473","fp16",2048):
        raise ValueError("Pilot Base/config identity mismatch")
    l=cfg["lora"]
    if (l["r"],l["alpha"],l["dropout"],tuple(l["target_modules"]))!=(16,32,0.05,("q_proj","k_proj","v_proj","o_proj")):
        raise ValueError("LoRA adapter shape differs from frozen config")
    if dev.get("dev_count")!=50 or round(dev["base"]["support_page_recall_at_5"]*100,2)!=49 or round(dev["pilot_lora"]["support_page_recall_at_5"]*100,2)!=79.91:
        raise ValueError("Pilot Dev gate differs from reported results")
    migration=dev["gold_first_support_rank_migration"]
    if (migration["improved"],migration["declined"],migration["unchanged"])!=(32,5,13): raise ValueError("Pilot Dev rank migration mismatch")
    base,adapt=dev["per_company"]["base"],dev["per_company"]["pilot_lora"]
    if set(base)!=set(adapt) or len(base)!=5 or any(adapt[k]["support_page_recall_at_5"]<base[k]["support_page_recall_at_5"] for k in base):
        raise ValueError("Pilot Dev company-level gate mismatch")
    if tr.get("glm_requests")!=0 or tr.get("glm_tokens")!=0: raise ValueError("Unexpected GLM usage in Pilot training")
    with TRAIN_LOG.open(encoding="utf-8",newline="") as f: log=list(csv.DictReader(f))
    if len(log)!=50: raise ValueError("Pilot log is missing optimizer steps")
    profile=read(OUT/"pilot-resource-profile.json")["one_epoch_pilot"]
    return {"adapter_weights_sha256":weight,"adapter_config_sha256":config_hash,
        "training_freeze_sha256":digest(TRAIN_FREEZE),"training_result_sha256":digest(TRAIN_RESULT),
        "development_result_sha256":digest(DEV_RESULT),"training_log_sha256":digest(TRAIN_LOG),
        "training_input_hashes":fr["input_hashes"],"base_model":cfg["model"],"base_revision":cfg["revision"],
        "training_config":cfg,"optimizer_steps":tr["optimizer_steps"],"epochs":tr["epochs"],
        "train_queries":tr["train_queries"],"training_pairs":tr["pair_count"],
        "peak_training_allocated_bytes":profile["peak_allocated_bytes"],
        "peak_training_reserved_bytes":profile["peak_reserved_bytes"],
        "mean_optimizer_step_seconds":profile["mean_optimizer_step_seconds"],
        "checkpoint_rule":"Sole final adapter from the completed one-epoch run; selected using the pre-frozen Dev gate; no competing checkpoint.",
        "development_gate":{"base_recall_at_5":dev["base"]["support_page_recall_at_5"],
            "pilot_lora_recall_at_5":dev["pilot_lora"]["support_page_recall_at_5"],
            "delta_percentage_points":(dev["pilot_lora"]["support_page_recall_at_5"]-dev["base"]["support_page_recall_at_5"])*100,
            "improved_queries":migration["improved"],"declined_queries":migration["declined"],
            "unchanged_queries":migration["unchanged"],"issuer_recall_declines":0,"issuers":5}}

def verify_inputs():
    archive=read(V7_ARCHIVE/"freeze.json"); manifest=read(INPUT_MANIFEST); parity=read(PARITY)
    v7_tag=subprocess.check_output(["git","rev-parse","archive/a1-v7-page-ranking^{commit}"],cwd=V7_DIR,text=True).strip()
    if v7_tag!=V7 or archive.get("base")!="1b2eab0486e8faa114779f4e06febf04e832e8f0" or (archive.get("pool"),archive.get("view"),archive.get("arm"),archive.get("return_k"))!=("P4-hybrid/100","joint","qwen-2048-generic",5):
        raise ValueError("V7 frozen configuration/tag mismatch")
    if manifest.get("base_commit")!=V7 or (manifest.get("pool"),manifest.get("view"))!=("P4-hybrid/100","joint"):
        raise ValueError("V7 cached input manifest mismatch")
    split=manifest["splits"]["test"]
    if split["input_jsonl_sha256"]!=INPUT_SHA or digest(INPUT)!=INPUT_SHA or (split["queries"],split["query_page_pairs"])!=(99,9876):
        raise ValueError("V7 frozen public input hash/count mismatch")
    if parity["test"]!={"candidate_order_and_chunk_pool_match":True,"input_sha256":INPUT_SHA,"queries":99}:
        raise ValueError("V8/V7 candidate parity mismatch")
    for name,fingerprint in archive["hashes"]["source"].items():
        path=ROOT/"tradingagents_lite"/name
        if not path.is_file() or digest(path)!=fingerprint: raise ValueError(f"V7 source code hash mismatch: {name}")
    rows=jsonl(INPUT)
    if len(rows)!=N or not RANK_DIR.is_dir(): raise ValueError("Frozen inputs or Base rankings missing")
    seen=set(); pairs=0
    for row in rows:
        qid=row["id"]
        if qid in seen: raise ValueError("Duplicate frozen public task")
        seen.add(qid); pages={tuple(c["page"]) for c in row["rows"]}
        if not 76<=len(row["rows"])<=100 or len(pages)!=len(row["rows"]): raise ValueError("Malformed frozen P4 page pool")
        pool={key for c in row["rows"] for key in c["chunks"]}; pairs+=len(row["rows"])
        base=read(RANK_DIR/f"{qid}.json")["cases"]["qwen-2048-generic"]["ranked"]
        if len(base)!=len(row["rows"]) or len(set(base))!=len(base) or not set(base)<=pool:
            raise ValueError(f"Cached V7 ranking does not match frozen input: {qid}")
    if pairs!=9876: raise ValueError("Frozen candidate pair count mismatch")
    return {"v7_commit":V7,"v7_freeze_sha256":digest(V7_ARCHIVE/"freeze.json"),
        "v7_input_manifest_sha256":digest(INPUT_MANIFEST),"v7_input_sha256":digest(INPUT),
        "v7_parity_sha256":digest(PARITY),"v7_base_ranking_files":99,"candidate_pairs":pairs,
        "candidate_retrieval_recomputed":False,"base_ranking_recomputed":False,
        "base_ranking_source":str(RANK_DIR),"model_prompt":"V7 Qwen3-Reranker-0.6B, qwen-2048-generic"}

def verify_artifacts():
    training=verify_training(); inputs=verify_inputs(); mf=read(V7_ARCHIVE/"freeze.json")
    expected=mf["hashes"]["weights"]["Qwen-Reranker"]
    for name,fingerprint in expected.items():
        if not (MODEL/name).is_file() or digest(MODEL/name)!=fingerprint: raise ValueError(f"Frozen Base model file mismatch: {name}")
    return {"training":training,"inputs":inputs,"v7_model_freeze_sha256":digest(V7_ARCHIVE/"freeze.json"),
        "v7_model_file_hashes":expected,"financebench_source_sha256":mf["hashes"]["data"]["financebench_open_source.jsonl"],
        "instruction":INSTRUCTION,"max_length":2048,"return_k":5,"candidate_pool":"P4-hybrid/100, cached order and text"}

def synthetic_preflight():
    import torch
    from peft import PeftModel
    base=load_verified_base(MODEL)
    if not torch.cuda.is_available(): raise RuntimeError("CUDA is required for frozen replay")
    if base.metadata["revision"]!="e61197ed45024b0ed8a2d74b80b4d909f1255473": raise ValueError("Loaded Base revision mismatch")
    base.model=PeftModel.from_pretrained(base.model,ADAPTER,is_trainable=False); base.model.eval()
    if base.model.training or any(p.requires_grad for p in base.model.parameters()): raise ValueError("Model not frozen/eval")
    docs=[f"SYNTHETIC RECORD LABEL CODE-{i:02d}. "+(("target marker alpha bravo " if i==17 else f"neutral marker group-{i:02d} ")+"supporting placeholder text ")*900 for i in range(32)]
    ids=input_ids(base,"Locate the synthetic record with label CODE-17 and target marker alpha bravo.",docs)
    if max(map(len,ids))!=MAX_LENGTH: raise ValueError("Synthetic preflight did not reach 2048 tokens")
    def score(model,batch):
        base.model=model; model.eval(); values=[]
        for start in range(0,len(ids),batch):
            with torch.inference_mode(): values.extend(yes_no_scores(base,ids[start:start+batch]).float().cpu().tolist())
        torch.cuda.synchronize(); return values
    start=time.perf_counter(); unmerged=score(base.model,4)
    try:
        merged=base.model.merge_and_unload(safe_merge=True); merged.eval()
        merged_scores=score(merged,4)
        diff=max(abs(a-b) for a,b in zip(unmerged,merged_scores,strict=True))
        order=lambda x:sorted(range(len(x)),key=lambda i:(-x[i],i))[:10]
        same=order(unmerged)==order(merged_scores)
        used=diff<=0.1 and same
        merge={"attempted":True,"used":used,"status":"equivalent" if used else "parity_failed",
            "max_abs_logit_margin_difference":diff,"top10_ranking_identical":same,
            "ranking_scope":"ordered Top-10 (reported metrics use ranks 1/3/5/10)",
            "tolerance":0.1,"input":"synthetic placeholders"}
        if used: model=merged
        else:
            del merged,base; torch.cuda.empty_cache()
            base=load_verified_base(MODEL); base.model=PeftModel.from_pretrained(base.model,ADAPTER,is_trainable=False); base.model.eval(); model=base.model
    except (RuntimeError,ValueError,TypeError) as e:
        merge={"attempted":True,"used":False,"status":"merge_unavailable","error_type":type(e).__name__,"input":"synthetic placeholders"}
        del base; torch.cuda.empty_cache()
        base=load_verified_base(MODEL); base.model=PeftModel.from_pretrained(base.model,ADAPTER,is_trainable=False); base.model.eval(); model=base.model
    reference=score(model,1); trials=[]; selected=1
    for batch in (2,4,8,16,32):
        torch.cuda.reset_peak_memory_stats(); tick=time.perf_counter()
        try:
            values=score(model,batch); diff=max(abs(a-b) for a,b in zip(reference,values,strict=True))
            order=lambda x:sorted(range(len(x)),key=lambda i:(-x[i],i))[:10]
            same=order(reference)==order(values); good=diff<=0.1 and same
            trials.append({"batch_size":batch,"status":"equivalent" if good else "parity_failed",
                "max_abs_logit_margin_difference":diff,"top10_ranking_identical":same,
                "ranking_scope":"ordered Top-10 (reported metrics use ranks 1/3/5/10)",
                "seconds_for_32_synthetic_2048_token_items":time.perf_counter()-tick,
                "peak_allocated_bytes":torch.cuda.max_memory_allocated(),
                "peak_reserved_bytes":torch.cuda.max_memory_reserved()})
            if good: selected=batch
            else: break
        except RuntimeError as e:
            trials.append({"batch_size":batch,"status":"runtime_error","error_type":type(e).__name__,
                "peak_allocated_bytes":torch.cuda.max_memory_allocated(),
                "peak_reserved_bytes":torch.cuda.max_memory_reserved()})
            torch.cuda.empty_cache(); break
    profile={"status":"synthetic_inference_preflight_passed","data":"synthetic placeholders only",
        "gpu":torch.cuda.get_device_name(),"cuda":torch.version.cuda,"torch":torch.__version__,
        "model_revision":base.metadata["revision"],"adapter_sha256":digest(ADAPTER/"adapter_model.safetensors"),
        "eval_mode":True,"all_parameters_frozen":True,"merge_probe":merge,"batch_trials":trials,
        "selected_batch_size":selected,"selected_merged":merge["used"],"max_sequence_length":MAX_LENGTH,
        "wall_seconds":time.perf_counter()-start,"glm_requests":0,"glm_tokens":0}
    del model,base; torch.cuda.empty_cache(); return profile

def preflight():
    verify_artifacts(); profile=synthetic_preflight(); exclusive(RUNTIME,profile)
    print(json.dumps({k:profile[k] for k in ("status","gpu","selected_batch_size","selected_merged","glm_tokens")},sort_keys=True),flush=True)

def freeze():
    checks=verify_artifacts()
    if not RUNTIME.is_file(): raise FileNotFoundError("Run synthetic preflight first")
    runtime=read(RUNTIME)
    if runtime.get("status")!="synthetic_inference_preflight_passed" or runtime.get("glm_tokens")!=0: raise ValueError("Preflight failed")
    record={"status":"frozen_before_public_inference","base_commit":HEAD,"branch":"experiment/a1-v8-lora-reranker",
        "v7_commit":V7,"checks":checks,"runtime_profile_sha256":digest(RUNTIME),
        "inference_code_sha256":digest(Path(__file__)),
        "test_code_sha256":digest(ROOT/"tests/test_retrieval_v8_public_replay.py"),
        "configuration":{"model":"Qwen3-Reranker-0.6B","revision":"e61197ed45024b0ed8a2d74b80b4d909f1255473",
            "adapter_sha256":digest(ADAPTER/"adapter_model.safetensors"),
            "adapter_config_sha256":digest(ADAPTER/"adapter_config.json"),"instruction":INSTRUCTION,
            "candidate_pool":"V7 P4-hybrid/100; no retrieval recompute; frozen candidate order",
            "input_view":"V7 R3-joint original Page + Chunk, max_length=2048",
            "batch_size":runtime["selected_batch_size"],"merge_lora":runtime["selected_merged"],
            "mode":"torch.inference_mode, model.eval, all parameters frozen",
            "tie_break":"stable frozen input row order","return_rule":"Top-5 page ranks; first original source chunk per frozen row",
            "base_ranking_reused":True,"scoring":"V7 page-level scorer after predictions freeze",
            "glm_requests":0,"glm_tokens":0},"prediction_count":99}
    exclusive(FREEZE,record); print(json.dumps({"status":record["status"],"freeze_sha256":digest(FREEZE)},sort_keys=True),flush=True)

def frozen_runtime():
    if not FREEZE.is_file() or not RUNTIME.is_file(): raise FileNotFoundError("Replay not frozen")
    f=read(FREEZE)
    if f.get("status")!="frozen_before_public_inference" or digest(RUNTIME)!=f["runtime_profile_sha256"]: raise ValueError("Freeze/runtime mismatch")
    if digest(Path(__file__))!=f["inference_code_sha256"] or digest(ROOT/"tests/test_retrieval_v8_public_replay.py")!=f["test_code_sha256"]:
        raise ValueError("Code changed after freeze")
    verify_artifacts(); return f

def run():
    f=frozen_runtime(); rows=jsonl(INPUT); fsha=digest(FREEZE); CHECKPOINTS.mkdir(parents=True,exist_ok=True)
    import torch
    from peft import PeftModel
    ranker=load_verified_base(MODEL)
    ranker.model=PeftModel.from_pretrained(ranker.model,ADAPTER,is_trainable=False); ranker.model.eval()
    if ranker.model.training or any(p.requires_grad for p in ranker.model.parameters()): raise ValueError("Model is not eval/frozen")
    if ranker.metadata["revision"]!=f["configuration"]["revision"]: raise ValueError("Base revision mismatch")
    if f["configuration"]["merge_lora"]: ranker.model=ranker.model.merge_and_unload(safe_merge=True).eval()
    batch=f["configuration"]["batch_size"]
    for n,item in enumerate(rows,1):
        qid=item["id"]; ihash=sha_json(item); cp=CHECKPOINTS/f"{qid}.json"
        if cp.exists():
            old=read(cp)
            if (old.get("status"),old.get("protocol_sha256"),old.get("query_input_sha256"),old.get("candidate_count"))!=("complete",fsha,ihash,len(item["rows"])):
                raise ValueError(f"Invalid resume checkpoint: {qid}")
            print(f"resume {n}/99 complete",flush=True); continue
        ids=input_ids(ranker,item["query"],[r["text"] for r in item["rows"]])
        tick=time.perf_counter(); scores=[]
        try:
            for i in range(0,len(ids),batch):
                with torch.inference_mode(): scores.extend(yes_no_scores(ranker,ids[i:i+batch]).float().cpu().tolist())
            torch.cuda.synchronize()
        except Exception as e:
            atomic_json(RUN_DIR/"last-failure.json",{"status":"failed","task_id":qid,"stage":"model_inference",
                "exception_type":type(e).__name__,"completed_before_failure":n-1,"protocol_sha256":fsha,"query_input_sha256":ihash})
            raise
        elapsed=(time.perf_counter()-tick)*1000
        if len(scores)!=len(item["rows"]) or not all(math.isfinite(x) for x in scores): raise ValueError(f"Bad scores: {qid}")
        order=sorted(range(len(scores)),key=lambda i:(-scores[i],i))
        ranked=[item["rows"][i]["chunks"][0] for i in order]; pool=[key for r in item["rows"] for key in r["chunks"]]
        if len(set(ranked))!=len(ranked) or not set(ranked)<=set(pool): raise ValueError(f"Ranking escaped candidates: {qid}")
        atomic_json(cp,{"status":"complete","task_id":qid,"protocol_sha256":fsha,"query_input_sha256":ihash,
            "candidate_count":len(item["rows"]),"ranked_chunk_ids":ranked,"candidate_scores":[float(x) for x in scores],
            "rerank_wall_ms":elapsed,"max_input_tokens":max(map(len,ids))})
        if n==1 or n%5==0 or n==99: print(f"predicted {n}/99; {elapsed/1000:.2f}s; batch={batch}",flush=True)
    predictions=[]
    for item in rows:
        c=read(CHECKPOINTS/f"{item['id']}.json")
        if c.get("status")!="complete" or c.get("protocol_sha256")!=fsha: raise ValueError(f"Missing checkpoint: {item['id']}")
        predictions.append({"id":item["id"],"ranked_chunk_ids":c["ranked_chunk_ids"],"candidate_count":c["candidate_count"],
            "candidate_scores":c["candidate_scores"],"rerank_wall_ms":c["rerank_wall_ms"],"query_input_sha256":c["query_input_sha256"]})
    body=b"".join(encoded(x)+b"\n" for x in predictions); phash=sha_bytes(body)
    if PREDICTIONS.exists():
        if PREDICTIONS.read_bytes()!=body: raise FileExistsError("Refusing to overwrite predictions")
    else:
        with PREDICTIONS.open("xb") as out: out.write(body); out.flush(); os.fsync(out.fileno())
    exclusive(PREDICTION_FREEZE,{"status":"predictions_frozen_before_scoring","prediction_count":99,
        "prediction_sha256":phash,"protocol_sha256":fsha,"input_sha256":digest(INPUT),"glm_requests":0,"glm_tokens":0})
    print(json.dumps({"status":"predictions_frozen_before_scoring","count":99,"prediction_sha256":phash,"glm_tokens":0},sort_keys=True),flush=True)

def cluster_bootstrap(rows,replicates=20000,seed=20261203):
    groups={}
    for r in rows: groups.setdefault(r["company"],[]).append(r["delta"])
    companies=sorted(groups)
    if not companies: raise ValueError("No company clusters")
    rng=random.Random(seed); vals=[]
    for _ in range(replicates):
        sample=[rng.choice(companies) for _ in companies]
        d=[x for company in sample for x in groups[company]]
        vals.append(sum(d)/len(d))
    vals.sort()
    return {"method":"paired company-cluster bootstrap; sample companies with replacement and retain all task deltas",
        "seed":seed,"replicates":replicates,"company_clusters":len(companies),
        "mean_delta":sum(r["delta"] for r in rows)/len(rows),
        "ci_95":[vals[int(.025*replicates)],vals[min(replicates-1,int(.975*replicates))]]}

def score():
    if not PREDICTION_FREEZE.is_file(): raise FileNotFoundError("Predictions must be frozen before scoring")
    pf=read(PREDICTION_FREEZE)
    if pf.get("status")!="predictions_frozen_before_scoring": raise ValueError("Predictions not frozen")
    if pf.get("protocol_sha256")!=digest(FREEZE) or pf.get("prediction_sha256")!=digest(PREDICTIONS): raise ValueError("Prediction/config hash mismatch")
    pred=jsonl(PREDICTIONS); inputs=jsonl(INPUT)
    if len(pred)!=99 or [x["id"] for x in pred]!=[x["id"] for x in inputs]: raise ValueError("Prediction denominator/order mismatch")
    # FinanceBench evidence labels are accessed only after prediction freeze.
    from .retrieval_v7 import query_rows
    from .retrieval_v7_index import Catalog,SOURCE
    from .retrieval_v7_score import profiles,score_records
    from .retrieval_v4 import query_hash
    from .retrieval_v6.experiment import project
    questions={r["id"]:r for r in query_rows("test")}
    if set(questions)!={r["id"] for r in inputs}: raise ValueError("Task metadata mismatch")
    by_input={r["id"]:r for r in inputs}; by_pred={r["id"]:r for r in pred}; cases={}
    for qid,item in by_input.items():
        pool=[k for row in item["rows"] for k in row["chunks"]]
        before=[row["chunks"][0] for row in item["rows"]]
        base=read(RANK_DIR/f"{qid}.json")["cases"]["qwen-2048-generic"]
        new=by_pred[qid]["ranked_chunk_ids"]
        if len(base["ranked"])!=len(item["rows"]) or len(new)!=len(item["rows"]): raise ValueError(f"Rank length mismatch: {qid}")
        cases[qid]={
            "V7-Base":{"pool":pool,"ranked":base["ranked"],"return":base["ranked"][:5],"pre_cap":pool,
                "before":base.get("before",before),"features":base.get("features",{}),"latency":base.get("latency",{})},
            "V8-Pilot-LoRA":{"pool":pool,"ranked":new,"return":new[:5],"pre_cap":pool,"before":before,"features":{},
                "latency":{"total_ms":by_pred[qid]["rerank_wall_ms"],"reranker_ms":by_pred[qid]["rerank_wall_ms"],
                    "retrieval_ms":0.0,"assemble_ms":0.0,"latency_scope":"cached input tokenization + reranking",
                    "peak_allocated_bytes":0,"peak_reserved_bytes":0}}}
    catalog=Catalog(V7_WORK,["bm25"]); grouped=score_records("test",questions,cases,catalog); summaries=profiles(grouped)
    if any(len(grouped[a])!=99 for a in ("V7-Base","V8-Pilot-LoRA")): raise ValueError("Scoring denominator mismatch")
    base,adapt=summaries["V7-Base"],summaries["V8-Pilot-LoRA"]
    if round(base["page"]["recall@5"]*100,2)!=68.01 or round(base["candidate_oracle_at_5"]*100,2)!=93.43:
        raise ValueError("Cached V7 rank/Oracle did not reproduce historical results")
    from .retrieval_v6.scoring import truth_for
    labels=project("test",questions,labels=True); truth=truth_for(labels,catalog.rows,SOURCE)
    base_id={query_hash(qid):r for qid,r in zip(questions,grouped["V7-Base"],strict=True)}
    lora_id={query_hash(qid):r for qid,r in zip(questions,grouped["V8-Pilot-LoRA"],strict=True)}
    per=[]
    for qid,q in questions.items():
        b=base_id[query_hash(qid)]; a=lora_id[query_hash(qid)]
        per.append({"id":qid,"company":q["company"],"page_recall_at_1":a["page"]["recall@1"],
            "page_recall_at_3":a["recall_at_3"],"page_recall_at_5":a["page"]["recall@5"],
            "page_recall_at_10":a["page"]["recall@10"],"mrr_at_10":a["page"]["mrr@10"],
            "multi_evidence":len(truth[qid][0])>1,"base_recall_at_5":b["page"]["recall@5"],
            "delta_recall_at_5":a["page"]["recall@5"]-b["page"]["recall@5"],
            "rerank_wall_ms":by_pred[qid]["rerank_wall_ms"]})
    up=sum(r["delta_recall_at_5"]>0 for r in per); down=sum(r["delta_recall_at_5"]<0 for r in per); same=99-up-down
    boot=cluster_bootstrap([{"company":r["company"],"delta":r["delta_recall_at_5"]} for r in per])
    singles=[r for r in per if not r["multi_evidence"]]; multis=[r for r in per if r["multi_evidence"]]
    def group(rows,key): return {"n":len(rows),"mean_page_recall_at_5":sum(r[key] for r in rows)/len(rows) if rows else None}
    hist7=read(V7_ARCHIVE/"public-test.json"); hist6=read(ROOT/"results/a1-v6-financial-retrieval/summary.json")
    hist={"V1_R3":hist6["public_baselines"]["R3"]["page"]["recall@5"],"V6":hist6["public_v6"]["page"]["recall@5"],
        "V7":hist7["V7"]["page"]["recall@5"],"V7_Candidate_Oracle@5":hist7["V7"]["candidate_oracle_at_5"]}
    if tuple(round(hist[k]*100,2) for k in ("V1_R3","V6","V7","V7_Candidate_Oracle@5"))!=(39.90,59.09,68.01,93.43):
        raise ValueError("Historical V1/V6/V7 references mismatch")
    result={"status":"predictions_frozen_and_independently_scored",
        "scope":"One 99-question repeatedly used public FinanceBench replay; not an independent test set",
        "prediction_sha256":digest(PREDICTIONS),"prediction_freeze_sha256":digest(PREDICTION_FREEZE),
        "protocol_freeze_sha256":digest(FREEZE),"candidate_retrieval_recomputed":False,"v7_base_ranking_reused":True,
        "denominator":99,"historical_page_recall_at_5":hist,"V7_Candidate_Oracle_at_5":base["candidate_oracle_at_5"],
        "base_v7":base,"pilot_lora":adapt,"paired_recall_at_5":{"improved":up,"declined":down,"unchanged":same,
            "mean_delta":boot["mean_delta"],"company_cluster_bootstrap_95_ci":boot},
        "single_evidence":{"V7_Base":group(singles,"base_recall_at_5"),"V8_Pilot_LoRA":group(singles,"page_recall_at_5")},
        "multi_evidence":{"V7_Base":group(multis,"base_recall_at_5"),"V8_Pilot_LoRA":group(multis,"page_recall_at_5")},
        "complete_financial_row_coverage":{"metric":"V7 v51_style numeric source-row proxy; top5_complete / identified",
            "V7_Base":base["line_proxies"]["v51_style"],"V8_Pilot_LoRA":adapt["line_proxies"]["v51_style"]},
        "latency_scope":"V8 cached-candidate tokenization + reranking only, excluding retrieval/index assembly; historical V7 is end-to-end and not directly comparable.",
        "pilot_training":verify_training(),"glm_requests":0,"glm_tokens":0,"per_query":per,
        "scoring_protocol":"Unchanged V7 page-level scorer"}
    if RESULTS.exists():
        previous=read(RESULTS)
        if previous.get("status")!="blocked_before_training": raise FileExistsError("Refusing to replace a non-placeholder replay result")
        atomic_json(RESULTS,result)
    else: exclusive(RESULTS,result)
    per_file=OUT/"public-replay-per-query.jsonl"; body=b"".join(encoded(r)+b"\n" for r in per)
    if per_file.exists() and per_file.read_bytes()!=body: raise FileExistsError("Refusing to replace per-query score archive")
    if not per_file.exists():
        with per_file.open("xb") as f: f.write(body); f.flush(); os.fsync(f.fileno())
    print(json.dumps({"status":result["status"],"v8_recall_at_5":adapt["page"]["recall@5"],
        "v7_recall_at_5":base["page"]["recall@5"],"candidate_oracle_at_5":base["candidate_oracle_at_5"],
        "improved":up,"declined":down,"unchanged":same,"glm_tokens":0},sort_keys=True),flush=True)

def main():
    import argparse
    p=argparse.ArgumentParser(); p.add_argument("operation",choices=("verify","preflight","freeze","run","score"))
    op=p.parse_args().operation
    if op=="verify": print(json.dumps(verify_artifacts(),sort_keys=True))
    elif op=="preflight": preflight()
    elif op=="freeze": freeze()
    elif op=="run": run()
    else: score()
if __name__=="__main__": main()

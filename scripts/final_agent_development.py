#!/usr/bin/env python3
"""Phase 3.2 V3 Development evaluation; predictions are sealed before settlement."""
from collections import Counter
from contextlib import closing, ExitStack
from datetime import UTC, datetime
from fcntl import flock, LOCK_EX, LOCK_NB
from hashlib import sha256 as H
import json, sqlite3, subprocess
from pathlib import Path
from time import perf_counter
from tradingagents_lite.data import close_available, sha256
from tradingagents_lite.local_reranker import BGEReranker
from tradingagents_lite.prompts import ANALYST_SYSTEM_PROMPT_V3, TRADER_SYSTEM_PROMPT_V3
from tradingagents_lite.schema import Action
from tradingagents_lite.structured_output import schema_hashes
from tradingagents_lite.token_budget import TokenBudget
from tradingagents_lite.vectors import VectorStore
from tradingagents_lite.final_pilot import data as pd, metrics as pm, retrieval as pr, run as run

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT.parent/"tradingagents-lite"; WORK=ROOT/"data/final-agent-development-001"
OUT=ROOT/"results/final-agent-development-001"; TASKS=ROOT/"tasks/data-expansion-v3"
PUBLIC=SOURCE/"data/data-expansion-v3"; LEDGER=SOURCE/"data/token-budget.sqlite"
RERANKER=ROOT.parent/"tradingagents-a1-retrieval-v3/data/a1-retrieval-v3/bge-reranker-v2-m3"
PILOT_OUT=ROOT/"results/final-agent-pilot-001"; PILOT_WORK=ROOT/"data/final-agent-pilot-001"
EXP="final-agent-development-001"; BASELINE="0f618961c20a4e6bcff2975b846b117c3830e7a9"
PILOT_FREEZE="0ae6744862a09eae9b5a45acaeaa9e58dc425af03492fb974c8b7340960412db"
MODEL="glm-5.3-flash"; PHASE="B2"; CHILD=1_650_000; EXPECTED=779_343
PROMPT=12_000; OUTPUT=768; CALLS=8; TOOLS=4
MAX_RES=TokenBudget.reservation_size(PROMPT,OUTPUT); STRESS=2*EXPECTED+MAX_RES
ARMS=("T0","T1","T2")
PHASES={"A1":2_500_000,"A2":1_500_000,"A3":2_000_000,"B1":1_000_000,
        "B2":2_500_000,"B3":4_000_000,"Reserve":1_500_000}


def fp(x): return H(json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
def load(p): return json.loads(Path(p).read_text(encoding="utf-8"))
def atomic(p,x):
    p=Path(p); p.parent.mkdir(parents=True,exist_ok=True); q=p.with_suffix(p.suffix+".tmp")
    q.write_text(json.dumps(x,sort_keys=True,ensure_ascii=False,indent=2)+"\n",encoding="utf-8"); q.replace(p)
def git(*a): return subprocess.check_output(["git",*a],cwd=ROOT,text=True).strip()
def tree(p):
    p=Path(p)
    return {x.relative_to(p).as_posix():sha256(x) for x in sorted(p.rglob("*"))
        if x.is_file() and x.name!=".lock" and not x.name.endswith(("-wal","-shm"))} if p.exists() else {}
def ledger(): return TokenBudget(LEDGER,global_limit=15_000_000,phase_limits=PHASES,experiment_limit=CHILD)
def budget_gate():
    b=ledger(); s=b.snapshot(experiment_id=EXP,phase=PHASE)
    db=sqlite3.connect(f"file:{LEDGER.resolve()}?mode=ro",uri=True)
    try:
        pending=db.execute("select count(*) from token_attempts where status='reserved'").fetchone()[0]
        unknown=db.execute("select count(*) from token_attempts where usage_missing=1").fetchone()[0]
        m=db.execute("select * from budget_migrations where migration_id=?",
          ("phase-3.1-pilot-budget-reallocation-2026-11-29",)).fetchone()
        if not m: raise ValueError("Authorized budget migration missing")
        detail=json.loads(m[6]); a=detail["after"]["allocation"]
        if (a["global_limit"],a["phase_limits"]["B2"],a["phase_limits"]["Reserve"],
            a["phase_limits"]["B3"],a["pilot_limit"])!=(15_000_000,2_500_000,1_500_000,4_000_000,900_000):
            raise ValueError("Budget migration allocation differs")
        if pending: raise ValueError("Unsettled global TokenBudget reservation")
        for name,used,remaining,limit in (("child",s["experiment_used"],s["experiment_remaining"],CHILD),
            ("B2",s["phase_used"],s["phase_remaining"],PHASES["B2"]),
            ("global",s["global_used"],s["global_remaining"],15_000_000)):
            if used+STRESS>limit or STRESS>remaining: raise ValueError(f"{name} budget stress gate failed")
        return {"status":"passed","snapshot":s,"pending_reservations":pending,"global_unknown_usage":unknown,
            "expected_new_estimate":EXPECTED,"two_times_stress":2*EXPECTED,"max_request":MAX_RES,
            "stress_plus_reservation":STRESS,"headroom":{"child":s["experiment_remaining"]-STRESS,
            "B2":s["phase_remaining"]-STRESS,"global":s["global_remaining"]-STRESS},
            "migration":{"id":m[0],"applied_at_utc":m[1],"configuration_fingerprint":m[5],
            "history_preserved":detail["request_history_preserved"],"allocation":a}}
    finally: db.close()


def inputs():
    ts,ev,m,hashes=pd.source_inputs(); dev=m["partitions"]["development"]
    if len(ts)!=80 or dev["count"]!=80 or sha256(TASKS/"development.jsonl")!=dev["sha256"]:
        raise ValueError("Frozen 80-task V3 Development file changed")
    if len({t.task_id for t in ts})!=80 or any(not t.task_id.startswith("v3-development-") or t.horizon_sessions!=5 for t in ts):
        raise ValueError("Development IDs or horizon changed")
    counts=Counter(t.symbol for t in ts)
    if len(counts)!=20 or any(v!=4 for v in counts.values()): raise ValueError("Ticker coverage changed")
    return ts,ev,m,hashes


def later_than(value, cutoff):
    if isinstance(value,str): value=datetime.fromisoformat(value.replace("Z","+00:00"))
    if value.tzinfo is None or cutoff.tzinfo is None: raise ValueError("PIT comparison requires aware timestamps")
    return value>cutoff


def validate_packet(p):
    view,_,_=pd.unpack(p); t=view.task; cutoff=close_available(t.decision_date)
    for e in p["evidence"]:
        if (e["ticker"]!=t.symbol or not e["eligible_at"] or later_than(e["eligible_at"],cutoff)
            or e["pit_level"] not in {"historical_proxy","verified_known_at"} or not e["source_url"]
            or not e["document_id"] or not e.get("content_hash")): raise ValueError("Evidence PIT/scope failure")
    if any(later_than(x["eligible_at"],cutoff) for x in p["xbrl"]["filings"].values()):
        raise ValueError("Future XBRL")
    if any(later_than(x["available_at"],cutoff) for x in p["bars"]): raise ValueError("Future bar")
    return view


def rag_audit(device):
    tasks,_,_,_=inputs(); emb=pd.encoder(WORK); rows=[]; start=perf_counter()
    with ExitStack() as stack:
        store=stack.enter_context(VectorStore(WORK/"rag",emb,"development_v3_chunks"))
        reranker=BGEReranker(RERANKER,device); search=pr.ProductionS3(store,reranker)
        for t in tasks:
            eligible,_=search._candidates(t.symbol,close_available(t.decision_date),pd.PARTITION,pr.PIT,True)
            cutoff=close_available(t.decision_date)
            for r in eligible.values():
                if r["ticker"]!=t.symbol or r["dataset_partition"]!=pd.PARTITION or r["pit_level"] not in pr.PIT or datetime.fromtimestamp(r["eligible_ts"],UTC)>cutoff:
                    raise ValueError("Future/ticker/partition retrieval leak")
            t0=perf_counter(); result=pr.PilotRag(search,t,"S3","C1-segments").search(pr.QUERY)
            trace=result["retrieval_trace"]
            if any(later_than(x["eligible_at"],cutoff) for x in result["items"]): raise ValueError("Future evidence delivered")
            rows.append({"task_id":t.task_id,"ticker":t.symbol,"decision_date":str(t.decision_date),
                "eligible_chunks":len(eligible),"bm25_top50":trace["bm25"],"dense_top50":trace["dense"],
                "candidate_union":trace["pool"],"delivered_evidence":len(result["items"]),
                "status":result["status"],"reranker_ms":trace["reranker_ms"],
                "elapsed_seconds":perf_counter()-t0,"delivered_ids":trace["selected_ids"]})
        metadata={"embedding":emb.metadata,"reranker":reranker.metadata}
    return {"status":"passed","task_count":80,"candidate_scope_checked":True,"delivery_pit_checked":True,
        "empty_result_tasks":[x["task_id"] for x in rows if not x["delivered_evidence"]],
        "tasks_with_delivery":sum(bool(x["delivered_evidence"]) for x in rows),
        "total_delivered_evidence":sum(x["delivered_evidence"] for x in rows),
        "retrieval":{"model_metadata":metadata,"elapsed_seconds":perf_counter()-start,"tasks":rows},
        "real_glm_requests":0,"real_glm_tokens":0}


def offline_audit(device):
    from tradingagents_lite.final_pilot.smoke import MockEndpoint
    ts,_,_,_=inputs(); packets={t.task_id:load(WORK/"packets"/f"{t.task_id}.json") for t in ts}
    info=load(WORK/"retrieval-preflight.json")
    eligible=[x["task_id"] for x in info["retrieval"]["tasks"] if x["delivered_evidence"]]
    if not eligible: raise ValueError("No legal evidence for offline T2 path")
    task_id=eligible[0]; b=TokenBudget(WORK/"offline-ledger.sqlite",experiment_limit=500_000)
    previous=run.EXPERIMENT; run.EXPERIMENT=EXP; rows={}
    try:
        with ExitStack() as stack:
            emb=pd.encoder(WORK); store=stack.enter_context(VectorStore(WORK/"rag",emb,"development_v3_chunks"))
            search=pr.ProductionS3(store,BGEReranker(RERANKER,device))
            for arm in ARMS:
                if arm=="T0": backend=run.MomentumBackend(pd.BUDGET)
                else:
                    backend=run.provider(MockEndpoint(),b)
                    backend.set_budget_context(experiment_id="offline-"+EXP,task_id=f"{arm}:{task_id}",phase=PHASE)
                rows[arm]=run.predict(arm,packets[task_id],backend,search,None,{"retriever":"S3","context":"C1-segments"})
                if rows[arm]["status"]!="ok" or rows[arm]["system_fault"] or rows[arm].get("memory") or rows[arm].get("debate") or rows[arm]["role_calls"]:
                    raise ValueError(f"Frozen offline arm failed: {arm}")
            if not any((e.get("retrieval_trace") or {}).get("selected_count",0) for e in rows["T2"]["tool_trace"]):
                raise ValueError("T2 mock path did not deliver RAG evidence")
            if any(e.get("retrieval_trace") for a in ("T0","T1") for e in rows[a]["tool_trace"]):
                raise ValueError("RAG unexpectedly active in T0/T1")
            empty=next((t for t in ts if not next(x for x in info["retrieval"]["tasks"] if x["task_id"]==t.task_id)["delivered_evidence"]),None)
            empty_result=None
            if empty:
                class Empty:
                    def search(self,q,t): return [],{"eligible":0,"bm25":0,"dense":0,"pool":0,"reranker_ms":0,"latency_ms":0}
                empty_result=pr.PilotRag(Empty(),empty,"S3","C1-segments").search(pr.QUERY)
                if empty_result["status"]!="unavailable" or empty_result["items"]: raise ValueError("Empty RAG status invalid")
            return {"status":"passed","task_id":task_id,
                "arms":{a:{"status":rows[a]["status"],"action":rows[a]["decision"]["action"],
                    "mock_calls":len(rows[a]["calls"]),"rag_delivered":sum(
                    (e.get("retrieval_trace") or {}).get("selected_count",0) for e in rows[a]["tool_trace"]),
                    "memory":bool(rows[a].get("memory")),"debate_role_calls":rows[a]["role_calls"]} for a in ARMS},
                "empty_result":{"task_id":empty.task_id if empty else None,
                    "status":empty_result["status"] if empty_result else "no_empty_task",
                    "items":len(empty_result["items"]) if empty_result else 0},
                "mock_tokens":b.snapshot(experiment_id="offline-"+EXP,phase=PHASE)["conservatively_charged_tokens"],
                "real_glm_requests":0,"real_glm_tokens":0,"note":"MockEndpoint only; not financial results"}
    finally: run.EXPERIMENT=previous


def audit_pilot(packet_hashes=None):
    if sha256(PILOT_OUT/"freeze.json")!=PILOT_FREEZE: raise ValueError("Pilot freeze changed")
    f=load(PILOT_OUT/"freeze.json"); s=load(PILOT_OUT/"summary.json")
    seal=load(PILOT_OUT/"prediction-seal.json"); m=load(PILOT_OUT/"pilot-manifest.json")
    cfg={"model":MODEL,"temperature":0,"reasoning":"low","retriever":"S3","context":"C1-segments",
        "transport":"local","fixed_retrieval_query":pr.QUERY,"max_prompt_bytes":PROMPT,
        "max_model_calls_per_cell":CALLS,"tools_per_round":TOOLS}
    if s.get("selected")!="T2" or any(f.get(k)!=v for k,v in cfg.items()) or f["budget"]["max_tokens"]!=OUTPUT:
        raise ValueError("Pilot selected arm or frozen config mismatch")
    if f.get("source_tree")!=git("rev-parse","HEAD:tradingagents_lite") or f.get("schemas")!=schema_hashes():
        raise ValueError("Pilot source/schema changed")
    prompts={"analyst":H(ANALYST_SYSTEM_PROMPT_V3.encode()).hexdigest(),"trader":H(TRADER_SYSTEM_PROMPT_V3.encode()).hexdigest()}
    if f.get("prompt_hashes")!=prompts or f["prediction_inputs"]["manifest_sha256"]!=sha256(PILOT_OUT/"pilot-manifest.json"):
        raise ValueError("Pilot prompt/manifest changed")
    if packet_hashes is not None and any(packet_hashes.get(k)!=v for k,v in f["prediction_inputs"]["packets"].items()):
        raise ValueError("Pilot input packet changed")
    if len(m["tasks"])!=20 or s["denominator"]!=100: raise ValueError("Pilot denominator changed")
    b=TokenBudget(LEDGER,global_limit=15_000_000,phase_limits=PHASES,experiment_limit=900_000)
    db=sqlite3.connect(f"file:{(PILOT_WORK/'predictions.sqlite').resolve()}?mode=ro",uri=True)
    try: rows=run.reconcile(b,db,sha256(PILOT_OUT/"freeze.json"),run.previous_smoke(PILOT_WORK,PILOT_OUT))
    finally: db.close()
    if len(rows)!=100 or pm.fingerprint(rows)!=seal["records_sha256"]: raise ValueError("Pilot seal/receipts mismatch")
    tasks={t.task_id:t for t in pd.source_inputs()[0]}; reused=[]
    for arm in ARMS:
        found=[row for key,row in rows.items() if key.startswith(arm+":") and key.split(":",1)[1] in tasks]
        if len(found)!=20: raise ValueError(f"{arm} Pilot reuse count != 20")
        for row in found:
            t=tasks[row["task_id"]]; models={c.get("actual_model") for c in row["calls"]}
            if (row["status"]!="ok" or row.get("system_fault") or row["ticker"]!=t.symbol
                or row["decision_date"]!=str(t.decision_date) or row["decision"]["action"] not in {"buy","sell","hold"}
                or (arm=="T0" and row["calls"]) or (arm!="T0" and models!={MODEL})):
                raise ValueError("Pilot row/model/task mismatch")
            reused.append({"cell":f"{arm}:{t.task_id}","task_id":t.task_id,"arm":arm,
                "status":row["status"],"row_sha256":fp(row),
                "packet_sha256":f["prediction_inputs"]["packets"][t.task_id],
                "model":MODEL if arm!="T0" else "deterministic","http_requests":len(row["calls"]),
                "charged_tokens":(row.get("usage") or {}).get("total_tokens_charged",0),
                "original_freeze_sha256":sha256(PILOT_OUT/"freeze.json")})
    if len(reused)!=60: raise ValueError("Exactly 60 Pilot rows must be reused")
    return {"status":"passed","pilot_freeze_sha256":sha256(PILOT_OUT/"freeze.json"),
        "pilot_seal":seal,"pilot_manifest_sha256":sha256(PILOT_OUT/"pilot-manifest.json"),
        "pilot_source_commit":f["code_git_sha"],"pilot_source_tree":f["source_tree"],
        "selected_development_arm":"T2","config_compatible":True,"data_inputs_match":True,
        "packet_hashes_match":True,"settlement_rule":load(TASKS/"manifest.json")["settlement"],
        "checkpoint_count":100,"reused_prediction_count":60,"reused_by_arm":dict(Counter(x["arm"] for x in reused)),
        "reused_requests_by_arm":{a:sum(x["http_requests"] for x in reused if x["arm"]==a) for a in ARMS},
        "reused_charged_tokens":sum(x["charged_tokens"] for x in reused),
        "pilot_total_receipts_reconciled":True,"reused_rows":reused,
        "excluded_arms":{"T3":20,"T4":20,"reason":"outside frozen comparison"}}


def qdrant_write_interval(path):
    storage=Path(path)/"collection"/"development_v3_chunks"/"storage.sqlite"
    created,modified=map(int,subprocess.check_output(["stat","-c","%W %Y",str(storage)],text=True).split())
    if created<=0 or modified<created: raise ValueError("Qdrant storage timestamps unavailable")
    return float(modified-created)


def source_fingerprints(ts, hashes):
    vm=load(TASKS/"manifest.json")
    market=pd.DevelopmentMarket(PUBLIC/"market",[t.symbol for t in ts],vm["market_manifest_sha256"])
    return {**hashes,"market_manifest":vm["market_manifest_sha256"],"market_prefixes":market.prefix_hashes,
        "fundamentals_manifest":sha256(PUBLIC/"sec/fundamentals/manifest.json"),
        "fundamentals_issuer_files":{sym:sha256(PUBLIC/"sec/fundamentals"/f"{sym}.json")
            for sym in sorted({t.symbol for t in ts})}}


def unique_chunks(rows):
    expected={}; duplicate_references=0
    for row in rows:
        key=row["chunk_id"]
        if key in expected:
            if expected[key]!=row: raise ValueError("Conflicting payload for shared Chunk ID")
            duplicate_references+=1
        else: expected[key]=row
    return expected,duplicate_references


def prepare(device="cuda"):
    WORK.mkdir(parents=True,exist_ok=True); OUT.mkdir(parents=True,exist_ok=True)
    statepath=WORK/"preparation-state.json"
    if (OUT/"development-manifest.json").exists():
        m=verify_prepared()
        print(json.dumps({"status":"already_prepared","task_count":m["task_count"],
            "manifest_sha256":sha256(OUT/"development-manifest.json")},sort_keys=True),flush=True)
        return
    if any(WORK.iterdir()) and not statepath.exists(): raise FileExistsError("Unrecognized Development work directory")
    if any(OUT.iterdir()) and not (OUT/"development-manifest.json").exists(): raise FileExistsError("Unrecognized results directory")
    ts,ev,task_manifest,hashes=inputs(); vm=load(TASKS/"manifest.json")
    sources=source_fingerprints(ts,hashes)
    market=pd.DevelopmentMarket(PUBLIC/"market",[t.symbol for t in ts],vm["market_manifest_sha256"])
    if statepath.exists():
        oldstate=load(statepath)
        if any(oldstate.get("source_fingerprints",{}).get(k)!=v for k,v in hashes.items()):
            raise ValueError("Preparation source changed")
    else: atomic(statepath,{"source_fingerprints":sources,"in_progress":True})
    packet_hashes={}; docs={}; task_rows=[]; visible=Counter()
    for t in ts:
        recs=[r for k in ("sec_filing","news") for r in ev.view(t).visible(k)]
        for item in recs:
            if item.ticker!=t.symbol or not item.eligible_at or item.eligible_at>close_available(t.decision_date):
                raise ValueError("Evidence outside task scope")
            raw=item.model_dump(mode="json")
            if item.evidence_id in docs and docs[item.evidence_id]!=raw: raise ValueError("Conflicting evidence version")
            docs[item.evidence_id]=raw
        visible.update(x.source_type for x in recs)
        packet={"task":t.model_dump(mode="json"),
            "bars":[x.model_dump(mode="json") for x in market.view(t).history],
            "evidence":[x.model_dump(mode="json") for x in recs],
            "xbrl":pd.xbrl_packet(t,PUBLIC/"sec/fundamentals")}
        validate_packet(packet); path=WORK/"packets"/f"{t.task_id}.json"
        if path.exists() and load(path)!=packet: raise ValueError("Existing packet differs")
        if not path.exists(): atomic(path,packet)
        packet_hashes[t.task_id]=sha256(path)
        task_rows.append({"task_id":t.task_id,"ticker":t.symbol,"decision_date":str(t.decision_date),
            "packet_sha256":packet_hashes[t.task_id],"visible_evidence_count":len(recs),
            "evidence_ids_sha256":fp(sorted(x.evidence_id for x in recs)),"xbrl_content_sha256":packet["xbrl"]["content_hash"]})
    pf=load(PILOT_OUT/"freeze.json"); pmf=load(PILOT_OUT/"pilot-manifest.json")
    if any(packet_hashes.get(k)!=v for k,v in pf["prediction_inputs"]["packets"].items()):
        raise ValueError("Rebuilt Pilot task packet changed")
    pilot_ids={x["task_id"] for x in pmf["tasks"]}
    if len(pilot_ids)!=20 or not pilot_ids<=packet_hashes.keys(): raise ValueError("Pilot tasks not in Development")
    chunks=[]
    for t in ts:
        p=load(WORK/"packets"/f"{t.task_id}.json")
        for raw in p["evidence"]: chunks.extend(pd.document_chunks(pd.Evidence.model_validate(raw)))
    expected,duplicate_references=unique_chunks(chunks)
    tickers={t.symbol for t in ts}
    if any(r["dataset_partition"]!=pd.PARTITION or r["ticker"] not in tickers or
        r["pit_level"] not in {"historical_proxy","verified_known_at"} or not r.get("eligible_at") or
        not r.get("source_url") or not r.get("document_id") for r in expected.values()):
        raise ValueError("Chunk missing PIT/source provenance")
    chunk_fp=fp([(k,fp(v)) for k,v in sorted(expected.items())]); emb=pd.encoder(WORK)
    if emb.metadata.get("dimension")!=384: raise ValueError("BGE-small dimension changed")
    cache_audit=load(WORK/"cache-reuse-audit.json")
    if (cache_audit.get("status")!="passed"
        or sha256(PILOT_WORK/"embedding/embeddings.sqlite")!=cache_audit["source_cache_sha256_after"]
        or cache_audit.get("encoder_identity")!={k:v for k,v in emb.metadata.items() if k!="device"}):
        raise ValueError("Pilot embedding cache provenance or identity mismatch")
    index_path=WORK/"rag"; started=perf_counter()
    with VectorStore(index_path,emb,"development_v3_chunks") as index:
        old={str(p.id):p.payload for p in index.scan()}
        if not set(old)<=expected.keys() or any(expected[k]!=v for k,v in old.items()):
            raise ValueError("Development index contains unexpected payload")
        missing=[r for k,r in sorted(expected.items()) if k not in old]
        for pos in range(0,len(missing),128):
            batch=missing[pos:pos+128]; index.put(batch,id_key="chunk_id",text_key="text")
            done=len(old)+min(pos+len(batch),len(missing))
            if done%1024<128 or done==len(expected): print(f"Development index {done}/{len(expected)}",flush=True)
        indexed={str(p.id):p.payload for p in index.scan()}
        if indexed!=expected: raise ValueError("Independent index completeness failed")
        info=index.client.get_collection(index.name)
        collection={"name":index.name,"status":str(info.status),"points_count":info.points_count,
            "vectors_count":len(indexed),"indexed_vectors_count":info.indexed_vectors_count}
    scan_seconds=perf_counter()-started
    build_seconds=qdrant_write_interval(index_path)
    oldpath=PILOT_WORK/"rag"; before=tree(oldpath)
    from qdrant_client import QdrantClient
    client=QdrantClient(path=str(oldpath)); oldpoints={}
    try:
        offset=None
        while True:
            batch,offset=client.scroll("pilot_chunks",limit=256,offset=offset,with_payload=True)
            oldpoints.update({str(p.id):p.payload for p in batch})
            if offset is None: break
    finally: client.close()
    after=tree(oldpath); overlap=oldpoints.keys()&expected.keys()
    if before!=after: raise ValueError("Read-only Pilot index scan changed files")
    if len(overlap)!=len(oldpoints) or any(expected[k]!=oldpoints[k] for k in overlap):
        raise ValueError("Development expansion changed/omitted Pilot chunks")
    audit={"collection":collection,"unique_source_documents":len(docs),"visible_evidence_records":sum(visible.values()),
        "source_types":dict(sorted(visible.items())),"unique_chunks":len(expected),
        "cross_task_duplicate_chunk_references":duplicate_references,"source_chunk_fingerprint":chunk_fp,
        "embedding":emb.metadata,"embedding_cache_reuse":cache_audit,"index_file_hashes":tree(index_path),
        "index_bytes":sum((index_path/k).stat().st_size for k in tree(index_path)),
        "index_build_seconds":build_seconds,"index_build_timing_basis":"Qdrant collection storage.sqlite creation to final write (whole initial local upsert interval)",
        "qdrant_scan_seconds_on_audit":scan_seconds,
        "qdrant_search_mode":"full scan because points remain below optimizer indexing threshold",
        "qdrant_indexing_threshold":info.config.optimizer_config.indexing_threshold,
        "previous_pilot_index":{"point_count":len(oldpoints),
        "equal_overlap_payloads":len(overlap),"unchanged":before==after,"file_hashes_before":before,"file_hashes_after":after},
        "provenance_complete":True}
    atomic(WORK/"index-audit.json",audit)
    atomic(statepath,{"source_fingerprints":sources,"packet_hashes":packet_hashes,
        "chunk_fingerprint":chunk_fp,"index_audit_sha256":sha256(WORK/"index-audit.json")})
    ra=rag_audit(device); atomic(WORK/"retrieval-preflight.json",ra)
    oa=offline_audit(device); atomic(WORK/"offline-preflight.json",oa)
    reuse=audit_pilot(packet_hashes); atomic(OUT/"pilot-reuse-audit.json",reuse)
    manifest={"experiment":EXP,"protocol":"Phase 3.2 V3 Development 80","baseline_sha":BASELINE,
        "created_at_utc":datetime.now(UTC).isoformat(),"partition":"development-v3","task_count":80,
        "pilot_reuse_per_arm":20,"additional_task_count":60,"arms":list(ARMS),
        "task_order":[t.task_id for t in ts],"tasks":task_rows,"source_fingerprints":sources,
        "index_audit_sha256":sha256(WORK/"index-audit.json"),
        "cache_reuse_audit_sha256":sha256(WORK/"cache-reuse-audit.json"),
        "retrieval_preflight_sha256":sha256(WORK/"retrieval-preflight.json"),
        "offline_preflight_sha256":sha256(WORK/"offline-preflight.json"),
        "pilot_reuse_audit_sha256":sha256(OUT/"pilot-reuse-audit.json"),
        "retrieval":{"name":"S3","fixed_query":pr.QUERY,"bm25_top_k":50,"dense_top_k":50,
        "candidate_merge":"deduplicate by chunk_id","reranker":"BAAI/bge-reranker-v2-m3",
        "reranker_revision":"953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e","final_top_k":5,
        "context":"C1-segments","context_bytes":pr.EVIDENCE_BYTES,"transport":"local"},
        "settlement_rule":task_manifest["settlement"],"holdout_task_file_opened":False}
    dest=OUT/"development-manifest.json"
    if dest.exists():
        old=load(dest)
        for k in ("task_order","tasks","source_fingerprints","index_audit_sha256","retrieval_preflight_sha256",
            "offline_preflight_sha256","pilot_reuse_audit_sha256"):
            if old.get(k)!=manifest.get(k): raise ValueError("Existing Development manifest differs")
    else: atomic(dest,manifest)
    print(json.dumps({"tasks":80,"new_tasks":60,"visible_evidence":sum(visible.values()),
        "documents":len(docs),"chunks":len(expected),"index_seconds":build_seconds,
        "retrieval_checks":ra["task_count"],"offline":oa["status"],"reuse":reuse["status"]},sort_keys=True),flush=True)


def verify_prepared():
    from math import isfinite, sqrt
    from qdrant_client import QdrantClient
    m=load(OUT/"development-manifest.json"); ts,_,_,hashes=inputs()
    if [t.task_id for t in ts]!=m["task_order"]: raise ValueError("Frozen task order changed")
    packet_hashes={}
    for x in m["tasks"]:
        path=WORK/"packets"/f"{x['task_id']}.json"
        packet_hashes[x["task_id"]]=sha256(path)
        if packet_hashes[x["task_id"]]!=x["packet_sha256"]: raise ValueError("Packet changed")
        validate_packet(load(path))
    state=load(WORK/"preparation-state.json")
    sources=source_fingerprints(ts,hashes)
    if state.get("source_fingerprints")!=sources or m["source_fingerprints"]!=sources:
        raise ValueError("Source fingerprint changed")
    if state.get("packet_hashes")!=packet_hashes: raise ValueError("Packet manifest changed")
    chunks=[]
    for t in ts:
        packet=load(WORK/"packets"/f"{t.task_id}.json")
        for raw in packet["evidence"]:
            chunks.extend(pd.document_chunks(pd.Evidence.model_validate(raw)))
    expected,_=unique_chunks(chunks)
    chunk_fp=fp([(key,fp(value)) for key,value in sorted(expected.items())])
    audit=load(WORK/"index-audit.json")
    cache_audit=load(WORK/"cache-reuse-audit.json")
    if (cache_audit.get("status")!="passed"
        or sha256(PILOT_WORK/"embedding/embeddings.sqlite")!=cache_audit["source_cache_sha256_after"]
        or sha256(WORK/"cache-reuse-audit.json")!=m["cache_reuse_audit_sha256"]):
        raise ValueError("Read-only Pilot cache integrity or reuse audit failed")
    if chunk_fp!=audit["source_chunk_fingerprint"] or len(expected)!=audit["unique_chunks"]:
        raise ValueError("Source Chunk set changed")
    if audit["index_build_seconds"]!=qdrant_write_interval(WORK/"rag"):
        raise ValueError("Qdrant build-time audit no longer matches index files")
    client=QdrantClient(path=str(WORK/"rag")); indexed={}; norm_error=0.0
    try:
        offset=None
        while True:
            points,offset=client.scroll("development_v3_chunks",limit=256,offset=offset,
                with_payload=True,with_vectors=True)
            for point in points:
                key=str(point.id); indexed[key]=point.payload
                vec=point.vector
                if not isinstance(vec,list) or len(vec)!=384 or any(not isfinite(float(v)) for v in vec):
                    raise ValueError("Indexed vector dimension or finiteness failed")
                norm_error=max(norm_error,abs(sqrt(sum(float(v)*float(v) for v in vec))-1.0))
            if offset is None: break
        info=client.get_collection("development_v3_chunks")
        marker=json.loads((WORK/"rag"/"development_v3_chunks-encoder.json").read_text())
    finally: client.close()
    expected_marker={k:v for k,v in pd.encoder(WORK).metadata.items() if k!="device"}
    if indexed!=expected or norm_error>1e-4 or marker!=expected_marker:
        raise ValueError("Independent vector index payload/normalization/identity mismatch")
    if info.points_count!=len(expected) or info.config.params.vectors.size!=384:
        raise ValueError("Independent vector index count/dimension mismatch")
    if norm_error>1e-6: raise ValueError("Indexed embeddings are not L2 normalized")
    for fn,key in (("index-audit.json","index_audit_sha256"),("retrieval-preflight.json","retrieval_preflight_sha256"),
        ("offline-preflight.json","offline_preflight_sha256")):
        if sha256(WORK/fn)!=m[key]: raise ValueError(f"{fn} changed")
    if sha256(OUT/"pilot-reuse-audit.json")!=m["pilot_reuse_audit_sha256"]: raise ValueError("Reuse audit changed")
    return m


def freeze():
    path=OUT/"freeze.json"
    if path.exists():
        m=verify_prepared(); old=load(path)
        if old.get("runner_sha256")!=sha256(Path(__file__).resolve()) or old.get("development_manifest_sha256")!=sha256(OUT/"development-manifest.json"):
            raise ValueError("Existing freeze no longer matches runner or manifest")
        print(json.dumps({"status":"already_frozen","freeze_sha256":sha256(path),
            "baseline_sha":old["baseline_sha"]},sort_keys=True),flush=True)
        return
    if git("rev-parse","HEAD")!=BASELINE: raise ValueError("Wrong Phase 3.2 baseline")
    m=verify_prepared()
    if load(OUT/"pilot-reuse-audit.json")["status"]!="passed" or load(WORK/"offline-preflight.json")["status"]!="passed":
        raise ValueError("Offline or Pilot reuse gate failed")
    gate=budget_gate()
    value={"experiment":EXP,"baseline_sha":BASELINE,"code_git_sha":git("rev-parse","HEAD"),
        "runner_sha256":sha256(Path(__file__).resolve()),"test_sha256":sha256(ROOT/"tests/test_final_development.py"),
        "source_tree_sha":git("rev-parse","HEAD:tradingagents_lite"),"created_at_utc":datetime.now(UTC).isoformat(),
        "task_set":{"partition":"development-v3","count":80,"order_sha256":fp(m["task_order"]),
        "pilot_reuse_per_arm":20,"new_per_arm":60,"predictions_expected":240,
        "new_instances_expected":180,"new_real_llm_instances_expected":120},
        "arms":{"T0":"MomentumBaseline deterministic","T1":"Basic LLM Agent + Financial Tools",
        "T2":"T1 + frozen S3 Hybrid RAG + C1-segments"},
        "model":MODEL,"temperature":0,"reasoning":"low","max_retries":0,
        "prompt_hashes":{"analyst":H(ANALYST_SYSTEM_PROMPT_V3.encode()).hexdigest(),
        "trader":H(TRADER_SYSTEM_PROMPT_V3.encode()).hexdigest()},"schema_hashes":schema_hashes(),
        "budget":{"max_output_tokens":OUTPUT,"max_prompt_bytes":PROMPT,"max_calls":CALLS,
        "tools_per_round":TOOLS,"max_reservation_per_request":MAX_RES,"development_child_limit":CHILD,
        "shared_sqlite_TokenBudget":True},
        "runtime":{"retriever":"S3","context":"C1-segments","fixed_query":pr.QUERY,
        "rag_context_bytes":pr.EVIDENCE_BYTES,"transport":"local","verifier":True,
        "risk_manager":True,"bounded_recovery":True,"max_steps":24,"memory":"off","debate":"off",
        "adaptive_routing":False,"autonomous_multi_round_rag":False},
        "data_fingerprints":m["source_fingerprints"],"development_manifest_sha256":sha256(OUT/"development-manifest.json"),
        "pilot_reuse_audit_sha256":sha256(OUT/"pilot-reuse-audit.json"),
        "cache_reuse_audit_sha256":sha256(WORK/"cache-reuse-audit.json"),
        "index_audit":load(WORK/"index-audit.json"),
        "offline_preflight_sha256":sha256(WORK/"offline-preflight.json"),
        "retrieval_preflight_sha256":sha256(WORK/"retrieval-preflight.json"),"budget_gate":gate,
        "prediction_frozen_before_settlement":True,"holdout_task_file_opened":False}
    atomic(path,value)
    print(json.dumps({"freeze_sha256":sha256(path),"budget_status":gate["status"],
        "stress_plus_max_request":STRESS,"available":gate["snapshot"]["available"]},sort_keys=True))


def init_db(path):
    db=sqlite3.connect(path,timeout=30); db.execute("PRAGMA journal_mode=WAL"); db.execute("PRAGMA synchronous=FULL")
    db.execute("""CREATE TABLE IF NOT EXISTS cells(name TEXT PRIMARY KEY,row TEXT NOT NULL,
        frozen_hash TEXT NOT NULL,origin TEXT NOT NULL CHECK(origin IN ('pilot_reuse','new')))""")
    return db


def reconcile(db,identity):
    rows,origins={},{}
    for name,raw,h,origin in db.execute("SELECT name,row,frozen_hash,origin FROM cells ORDER BY name"):
        r=json.loads(raw)
        if h!=identity or f"{r.get('arm')}:{r.get('task_id')}"!=name: raise ValueError("Checkpoint identity mismatch")
        if r.get("status") not in {"ok","failed"}: raise ValueError("Nonterminal prediction")
        rows[name]=r; origins[name]=origin
    if any(r.get("system_fault") for r in rows.values()): raise ValueError("System fault requires stop")
    expected,actual=Counter(),Counter()
    for name,origin in origins.items():
        if origin!="new": continue
        for c in rows[name].get("calls",[]):
            if c.get("attempt",0)>0 and c.get("status")!="blocked":
                if c.get("charged_tokens") is None or c.get("usage_missing"): raise ValueError("Unknown request receipt")
                expected[(name,c["request_sha256"],c["charged_tokens"])]+=1
    for item in ledger().attempts(experiment_id=EXP):
        if item["status"] in {"reserved","denied"} or item["task_id"] not in origins or item["model"]!=MODEL:
            raise ValueError("Unexpected, denied, or unsettled ledger attempt")
        actual[(item["task_id"],item["request_sha256"],item["charged_tokens"])]+=1
    if expected!=actual: raise ValueError("Checkpoint and SQLite receipts mismatch")
    return rows,origins,{"ledger_receipts_match":True,"new_requests":sum(actual.values()),
        "new_rows":sum(x=="new" for x in origins.values()),"reused_rows":sum(x=="pilot_reuse" for x in origins.values())}


def seed_pilot(db,identity):
    audit=load(OUT/"pilot-reuse-audit.json")
    olddb=sqlite3.connect(f"file:{(PILOT_WORK/'predictions.sqlite').resolve()}?mode=ro",uri=True)
    try: old={k:json.loads(v) for k,v,_ in olddb.execute("SELECT name,row,frozen_hash FROM cells")}
    finally: olddb.close()
    expected={x["cell"] for x in audit["reused_rows"]}
    for item in audit["reused_rows"]:
        name=item["cell"]; row=old.get(name)
        if row is None or fp(row)!=item["row_sha256"]: raise ValueError("Pilot row changed")
        existing=db.execute("SELECT row,frozen_hash,origin FROM cells WHERE name=?",(name,)).fetchone()
        if existing:
            if json.loads(existing[0])!=row or existing[1]!=identity or existing[2]!="pilot_reuse":
                raise ValueError("Reused checkpoint differs")
        else: db.execute("INSERT INTO cells VALUES (?,?,?,'pilot_reuse')",(name,json.dumps(row,sort_keys=True),identity))
    if {x[0] for x in db.execute("SELECT name FROM cells WHERE origin='pilot_reuse'")}!=expected:
        raise ValueError("Wrong Pilot reuse cells")


def execute(device="cuda"):
    f=load(OUT/"freeze.json"); identity=sha256(OUT/"freeze.json"); verify_prepared()
    if (f["code_git_sha"]!=git("rev-parse","HEAD") or f["runner_sha256"]!=sha256(Path(__file__).resolve())
        or f["source_tree_sha"]!=git("rev-parse","HEAD:tradingagents_lite")): raise ValueError("Code changed after freeze")
    budget_gate(); ts,_,_,_=inputs(); pilot_ids={x["task_id"] for x in load(PILOT_OUT/"pilot-manifest.json")["tasks"]}
    packets={t.task_id:load(WORK/"packets"/f"{t.task_id}.json") for t in ts}
    oldexp=run.EXPERIMENT; run.EXPERIMENT=EXP
    try:
        with (WORK/"runner.lock").open("a+") as lock, closing(init_db(WORK/"predictions.sqlite")) as db, ExitStack() as stack:
            flock(lock,LOCK_EX|LOCK_NB); seed_pilot(db,identity)
            with db: pass
            rows,origins,_=reconcile(db,identity)
            if len(rows)>240: raise ValueError("Checkpoint exceeds frozen plan")
            client=run.actual_client(); stack.callback(client.close)
            emb=pd.encoder(WORK); store=stack.enter_context(VectorStore(WORK/"rag",emb,"development_v3_chunks"))
            search=pr.ProductionS3(store,BGEReranker(RERANKER,device))
            for arm in ARMS:
                for t in ts:
                    cell=f"{arm}:{t.task_id}"
                    if t.task_id in pilot_ids or cell in rows: continue
                    validate_packet(packets[t.task_id])
                    if arm=="T0": backend=run.MomentumBackend(pd.BUDGET)
                    else:
                        backend=run.provider(client,ledger()); backend.set_budget_context(experiment_id=EXP,task_id=cell,phase=PHASE)
                    row=run.predict(arm,packets[t.task_id],backend,search,None,{"retriever":"S3","context":"C1-segments"})
                    with db: db.execute("INSERT INTO cells VALUES (?,?,?,'new')",
                        (cell,json.dumps(row,ensure_ascii=False,sort_keys=True),identity))
                    print(f"{arm} {t.task_id} {row['status']} fault={row['system_fault'] or '-'}",flush=True)
                    if row.get("system_fault"):
                        atomic(WORK/"system-stop.json",{"cell":cell,"fault":row["system_fault"],
                            "at_utc":datetime.now(UTC).isoformat(),
                            "ledger":ledger().snapshot(experiment_id=EXP,phase=PHASE)})
                        print("STOP: system fault checkpointed; no more requests",flush=True); return
                    rows,origins,_=reconcile(db,identity)
            rows,origins,receipt=reconcile(db,identity)
            if len(rows)!=240 or sum(x=="pilot_reuse" for x in origins.values())!=60:
                raise ValueError("Did not complete 240 predictions")
            atomic(WORK/"preseal-audit.json",{"status":"complete","rows":len(rows),
                "origins":dict(Counter(origins.values())),"receipts":receipt,
                "system_faults":0,"completed_at_utc":datetime.now(UTC).isoformat()})
    finally: run.EXPERIMENT=oldexp
    print("Prediction execution complete; run seal before settlement.",flush=True)


def seal():
    identity=sha256(OUT/"freeze.json")
    with closing(init_db(WORK/"predictions.sqlite")) as db: rows,origins,receipt=reconcile(db,identity)
    tasks=load(OUT/"development-manifest.json")["task_order"]
    expected={f"{a}:{t}" for a in ARMS for t in tasks}
    if set(rows)!=expected or len(rows)!=240 or dict(Counter(origins.values()))!={"pilot_reuse":60,"new":180}:
        raise ValueError("Cannot seal incomplete/mis-sourced predictions")
    data={"status":"sealed","experiment":EXP,"count":240,"freeze_sha256":identity,
        "records_sha256":fp({k:rows[k] for k in sorted(rows)}),"reused_count":60,"new_count":180,
        "new_real_llm_instances":120,"ledger_receipts":receipt,
        "sealed_at_utc":datetime.now(UTC).isoformat(),"settlement_executed":False}
    path=OUT/"prediction-seal.json"
    if path.exists():
        if load(path)["records_sha256"]!=data["records_sha256"]: raise ValueError("Seal differs")
    else: atomic(path,data)
    print(json.dumps({"status":"sealed","count":240,"freeze_sha256":identity,
        "records_sha256":data["records_sha256"],"new_requests":receipt["new_requests"]},sort_keys=True))


def settle():
    identity=sha256(OUT/"freeze.json"); sealdata=load(OUT/"prediction-seal.json")
    if sealdata.get("freeze_sha256")!=identity or sealdata.get("count")!=240: raise ValueError("Valid seal required")
    with closing(init_db(WORK/"predictions.sqlite")) as db: rows,origins,receipt=reconcile(db,identity)
    if fp({k:rows[k] for k in sorted(rows)})!=sealdata["records_sha256"] or any(x.get("system_fault") for x in rows.values()):
        raise ValueError("Prediction seal or system integrity failure")
    ts,_,task_manifest,_=inputs(); by_id={t.task_id:t for t in ts}
    manifest=load(OUT/"development-manifest.json")
    market=pd.DevelopmentMarket(PUBLIC/"market",[t.symbol for t in ts],load(TASKS/"manifest.json")["market_manifest_sha256"])
    if market.prefix_hashes!=manifest["source_fingerprints"]["market_prefixes"]: raise ValueError("Settlement data changed")
    settled,outcomes={},{}
    for cell,row in rows.items():
        task=by_id[row["task_id"]]; result=json.loads(json.dumps(row)); outcome=market.outcome(task)
        if outcome.available_at<=close_available(task.decision_date): raise ValueError("Settlement precedes decision")
        outcomes[task.task_id]=outcome; result["alpha"]=None; result["direction_hit"]=None
        if row["status"]=="ok":
            action=Action(row["decision"]["action"])
            result["alpha"]=action.direction*(outcome.asset_return-outcome.benchmark_return)
            result["direction_hit"]=action.direction*outcome.asset_return>0 if action.direction else None
        settled[cell]=result
    outcome_fp=fp({k:{"asset":outcomes[k].asset_return,"benchmark":outcomes[k].benchmark_return,
        "available_at":outcomes[k].available_at.isoformat()} for k in sorted(outcomes)})
    atomic(WORK/"settlement-analysis.json",{"freeze_sha256":identity,"prediction_seal_sha256":sha256(OUT/"prediction-seal.json"),
        "source_manifest_sha256":sha256(PUBLIC/"market/manifest.json"),"settlement_rule":task_manifest["settlement"],
        "outcome_count":len(outcomes),"outcome_fingerprint_sha256":outcome_fp,
        "prediction_rows_modified":False,"settled_at_utc":datetime.now(UTC).isoformat()})
    from final_agent_development_report import export_results
    export_results(settled,origins,receipt,market,outcomes,outcome_fp)
    print("Settlement/export complete. Holdout remains sealed.",flush=True)


def main():
    import argparse
    p=argparse.ArgumentParser(description=__doc__); p.add_argument("command",choices=("prepare","freeze","execute","seal","settle"))
    p.add_argument("--device",choices=("cuda","cpu"),default="cuda"); a=p.parse_args()
    if a.command=="prepare": prepare(a.device)
    elif a.command=="freeze": freeze()
    elif a.command=="execute": execute(a.device)
    elif a.command=="seal": seal()
    elif a.command=="settle": settle()


if __name__=="__main__": main()

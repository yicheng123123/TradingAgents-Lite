"""Actual Live S3 and V7/V8 retrieval over an isolated, versioned corpus."""
from collections import defaultdict
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
from time import perf_counter
from uuid import uuid4

import numpy as np

from ..data import close_available
from ..decision_retrieval import ProductionS3, QUERY
from ..evidence import retain_versions
from ..local_reranker import BGEReranker
from ..quality_v8 import ADAPTER_SHA256, BASE_REVISION, order_scores, sha256_file
from ..rag import bm25
from ..verifier import verify_citations
from ..vectors import VectorStore
from .corpus import CpuEncoders, PARTITION, check_embedding_assets
from .gpu import rank_remote
from .page_rank import packet, page_key, paired_text, select_pages
from .repository import ServiceError


def scope(rows, task):
    cutoff = close_available(task.decision_date).timestamp()
    eligible = {key:row for key,row in rows.items() if row["ticker"] == task.symbol
                and row["dataset_partition"] == PARTITION and row["eligible_ts"] <= cutoff
                and row["pit_level"] in {"historical_proxy","verified_known_at"}}
    latest = retain_versions({row["version_id"]:row for row in eligible.values()}.values(),
                             key=lambda r:(r["source_type"],r["document_id"],r["eligible_ts"]),
                             verified=lambda r:r["pit_level"]=="verified_known_at")
    legal = {row["version_id"] for row in latest}
    return {key:row for key,row in eligible.items() if row["version_id"] in legal}


def dense(rows, sorted_ids, matrix, vector, limit=100):
    index = [i for i,key in enumerate(sorted_ids) if key in rows]
    ids = [sorted_ids[i] for i in index]
    values = matrix[index] @ np.asarray(vector,dtype=np.float32)
    return sorted(zip(ids, map(float,values),strict=True),key=lambda item:(-item[1],item[0]))[:limit]


class ScopedCatalog:
    """Candidate assembly uses solely the per-task PIT and issuer filtered rows."""
    def __init__(self, chunks, pages, tables):
        self.chunks,self.pages,self.tables=chunks,pages,tables
        self.rows={**chunks,**pages,**tables}
        self.by_page={page_key(row):key for key,row in pages.items()}
        self.chunks_by_page=defaultdict(list)
        self.parts_by_page=defaultdict(list)
        for key,row in chunks.items():
            self.chunks_by_page[page_key(row)].append(key)
        for key,row in tables.items():
            self.parts_by_page[page_key(row)].append(key)

    def legal_chunks(self, _):
        return self.chunks

    def legal_pages(self, _):
        return self.pages

    def legal_parts(self, _):
        return self.tables

    def add_excerpt(self, page):
        import re
        row = self.pages[self.by_page[page]]
        words = list(re.finditer(r"\S+",row["text"]))
        left,right=words[0].start(),words[min(219,len(words)-1)].end()
        key = hashlib.sha256(f"{row['chunk_id']}:{left}:{right}".encode()).hexdigest()
        body = row["text"][left:right]
        self.rows[key] = {**row,"chunk_id":key,"text":body,"start":[row["start"][0],left],
                          "end":[row["end"][0],right],"source_spans":[[left,right]],
                          "source_span_hashes":[hashlib.sha256(body.encode()).hexdigest()]}
        return key


def evidence_view(row, order):
    return {"rank":order,"id":"chunk:"+row["chunk_id"],"document_id":row["document_id"],"page":row["page"],
            "source_url":row["source_url"],"eligible_at":row["eligible_at"],"pit_level":row["pit_level"]}


def verify_rows(rows, task):
    for row in rows:
        key = "chunk:"+row["chunk_id"]
        exposed = {**row,"evidence_id":key}
        if not verify_citations([key],{key:exposed},{key},task,partition=PARTITION)["passed"]:
            raise ServiceError(409,"evidence_provenance_failed")


class LiveIndex:
    def __init__(self, settings, cases):
        work = cases.source.parent/"index"
        self.work = work
        self.manifest = json.loads((work/"index.json").read_text())
        if (sha256_file(cases.source)!=self.manifest["source_sha256"] or
            sha256_file(work/"rows.json")!=self.manifest["rows_sha256"] or
            sha256_file(work/"vectors.npz")!=self.manifest["vectors_sha256"]):
            raise ValueError("live_index_manifest_mismatch")
        check_embedding_assets(settings.asset_root, work)
        for doc in cases.corpus["documents"]:
            from .corpus import read_local
            read_local(cases.source.parent,doc["file"],doc["sha256"])
        self.rows = json.loads((work/"rows.json").read_text())
        with np.load(work/"vectors.npz",allow_pickle=False) as matrices:
            self.matrices = dict(matrices.items())
        self.encoders = CpuEncoders(settings.asset_root,work)
        self.fast_store = None
        self.fast = None
        self.socket = settings.gpu_socket
        self.asset_root = settings.asset_root

    def profiles(self):
        index = self.manifest["id"]
        base = {"ready":True,"index_id":index}
        q = {**base,"config_id":"quality_v8-c1-"+index+"-"+ADAPTER_SHA256[:12]}
        fast_path = self.asset_root/"bge-reranker-v2-m3"/"model.safetensors"
        s = {**base,"config_id":"fast_s3-c1-"+index,"ready":fast_path.is_file(),
             "reranker":{"model_name":"BAAI/bge-reranker-v2-m3","device":"cpu","adapter_version":None}}
        return {"fast_s3":s,"quality_v8":q}

    def for_task(self, profile, claim, emit):
        if profile=="fast_s3" and self.fast is None:
            ranker = BGEReranker(self.asset_root/"bge-reranker-v2-m3","cpu")
            self.fast_store = VectorStore(self.work/"fast-qdrant",self.encoders.small,"live_chunks")
            # The fixed Live corpus uses an annual SEC filing that may be older
            # than the generic 180-day trading-document lookback. Keep PIT cutoff,
            # partition, issuer, and provenance filters while retaining that filing.
            self.fast = ProductionS3(self.fast_store,ranker,PARTITION,lookback=False)
        return SearchSession(self,profile,claim,emit)

    def close(self):
        if self.fast_store:
            self.fast_store.client.close()


@dataclass
class SearchSession:
    index: LiveIndex
    profile: str
    claim: object
    emit: object
    retrieval_id: str = ""
    began: float = 0
    failure: ServiceError | None = None
    delivery_count: int = 0

    partition = PARTITION

    def event(self, kind, **payload):
        self.emit(kind,{"retrieval_id":self.retrieval_id,"retrieval_profile":self.profile,
                        "config_id":self.claim.config_id,**payload})

    def search(self, query, task):
        try:
            return self._search(query,task)
        except ServiceError as exc:
            self.failure = exc
            raise

    def _search(self, query, task):
        self.retrieval_id, self.began = uuid4().hex, perf_counter()
        if self.profile=="fast_s3":
            rows,audit=self.index.fast.search(query,task)
            verify_rows(rows,task)
            self.event("retrieval_candidates_ready", bm25_count=audit["bm25"],dense_count=audit["dense"],
                       fused_candidate_count=audit["pool"],page_pool_count=None,index_id=self.index.manifest["id"],
                       channels=[{"method":name,"granularity":"chunk","count":audit[key]} for name,key in (
                           ("bm25","bm25"),("dense","dense"))])
            self.event("reranking_completed",reranker_name="BAAI/bge-reranker-v2-m3",device="cpu",
                       rerank_ms=audit["reranker_ms"],candidate_count=audit["pool"],
                       top_evidence=[evidence_view(row,i) for i,row in enumerate(rows,1)])
            return rows,audit
        return self._quality(query, task)

    def _quality(self,query,task):
        chunks,pages,tables,structured = (scope(self.index.rows[name],task)
                                          for name in ("chunks","pages","tables","structured"))
        if not chunks or not pages:
            raise ServiceError(409,"no_eligible_evidence")
        catalog=ScopedCatalog(chunks,pages,tables)
        encoders=self.index.encoders
        def query_embedding(name):
            cached = self.index.matrices.get("query_"+name)
            if query == QUERY and cached is not None:
                return cached[0]
            return encoders.encode(name,[query],query=True)[0]

        small,m3,qwen=(query_embedding(name) for name in ("small","m3","qwen"))
        raw = {"bm25": {key:bm25(query,list(group.values()),100) for key,group in (
            ("P1",chunks),("P2",pages),("P3",structured))},"small":{},"m3":{},"qwen":{}}
        for model,level,group,key,vector in (
            ("small","P1",chunks,"chunks",small), ("m3","P1",chunks,"chunks",m3),
            ("m3","P2",pages,"pages",m3), ("qwen","P2",pages,"pages",qwen),
            ("m3","P3",structured,"structured",m3),
        ):
            raw[model][level]=dense(group,sorted(self.index.rows[key]),
                                    self.index.matrices[f"{level.lower()}_{model}"],vector)
        pooled=select_pages(raw,catalog,"P4-hybrid",100)
        if not pooled or not pooled["pages"]:
            raise ServiceError(409,"no_eligible_evidence")
        request = {"company":task.symbol,"query":query}
        candidates,_ = packet(request,catalog,raw,pooled)
        passages=[paired_text(row,catalog,"joint") for row in candidates]
        allowed=[catalog.rows[row["chunks"][0]] for row in candidates]
        verify_rows(allowed,task)
        # Shadow views may influence scores, but their locators must also be in scope.
        channels=[{"method":"bm25" if model=="bm25" else "dense",
                   "encoder":model,"granularity":{"P1":"chunk","P2":"page","P3":"table"}[level],
                   "count":len(values)} for model,levels in raw.items() for level,values in levels.items()]
        self.event("retrieval_candidates_ready",index_id=self.index.manifest["id"],channels=channels,
                   bm25_count=sum(item["count"] for item in channels if item["method"]=="bm25"),
                   dense_count=sum(item["count"] for item in channels if item["method"]=="dense"),
                   page_pool_count=len(candidates),fused_candidate_count=len(candidates))

        def progress(kind, data):
            self.event("reranking_"+kind, reranker_name="Qwen3-Reranker-0.6B",base_revision=BASE_REVISION,
                       adapter_version="pilot-v1",device="cuda",gpu_queue_ms=data.get("gpu_queue_ms"))

        try:
            result=rank_remote(self.index.socket,query,passages,active=self.emit.check,event=progress)
        except ServiceError as exc:
            self.event("reranking_failed",error_code=exc.code)
            raise
        identity, scores = result["reranker"],result["scores"]
        if (identity["adapter_sha256"]!=ADAPTER_SHA256 or identity["base_revision"]!=BASE_REVISION
                or len(scores)!=len(allowed)):
            raise ServiceError(409,"invalid_rank_response")
        ordered=[allowed[i] for i in order_scores(scores)[:5]]
        self.event("reranking_completed",reranker_name=identity["model_name"],
                   base_revision=BASE_REVISION,adapter_version=identity["adapter_version"],
                   adapter_sha256=ADAPTER_SHA256,device=identity["device"],candidate_count=len(scores),
                   top_evidence=[evidence_view(row,i) for i,row in enumerate(ordered,1)],**result["metrics"])
        return ordered,{"eligible":len(pages),"pool":len(scores)}

    def delivered(self, items, audit, size):
        self.delivery_count = len(items)
        self.event("retrieval_completed", eligible_count=audit["eligible"],fused_candidate_count=audit["pool"],
                   delivered_count=len(items),delivered_evidence_ids=[item["evidence_id"] for item in items],
                   context_bytes=size,context_budget_bytes=3200,duration_ms=(perf_counter()-self.began)*1000)

"""Independent page views with source provenance and read-only frozen indexes."""
from __future__ import annotations

from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from hashlib import sha256 as digest
import json
from pathlib import Path
from time import perf_counter
from uuid import NAMESPACE_URL, uuid5

import numpy as np

from .data import sha256
from .embedding_v4 import BGEM3Encoder
from .retrieval_v6.engine import ROOT, SOURCE, V3_INDEX, V4_INDEX, M3, PARTITION, Search, read_points
def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write(path, value, *, replace=False):
    path = Path(path)
    if path.exists() and not replace:
        raise FileExistsError(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n"
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(data, encoding="utf-8")
    temporary.replace(path)
from .retrieval_v7_models import Qwen, SmallDense
from .vectors import LocalEmbedding

WORK = ROOT/"data/a1-v7/001"
OUT = ROOT/"results/a1-v7-page-ranking"
MODEL_HOME = ROOT/"data/a1-v7/models"
OLD = ROOT.parent/"tradingagents-a1-v6"
LAYOUT = OLD/"data/a1-v6/001/structure-index/collection/financial_layout/storage.sqlite"
V6_ARCHIVE = ROOT/"results/a1-v6-financial-retrieval"
MODEL_NAMES = ("bm25","small","m3","qwen")
CAPS = (50,100,150,300)


def page_key(row):
    return row["document_id"], row["page"]


def _read_document(job):
    import pypdfium2 as pdfium

    file, template, expected = job
    if sha256(file)!=expected or template["raw_hash"]!=expected:
        raise ValueError("Source PDF differs from V6 archive")
    rows = {}
    pdf = pdfium.PdfDocument(file)
    for number in range(len(pdf)):
        page = pdf[number]
        text_page = page.get_textpage()
        text = text_page.get_text_bounded()
        text_page.close()
        page.close()
        if not text.strip():
            continue
        key = str(uuid5(NAMESPACE_URL, f"v7:pdfium:{template['version_id']}:{number}"))
        rows[key] = {**template, "page":number,"chunk_id":key,"text":text,
            "parser":"pdfium-v7-page", "start":[f"pdf:{number}:pdfium",0],
            "end":[f"pdf:{number}:pdfium",len(text)], "source_spans":[[0,len(text)]],
            "source_span_hashes":[digest(text.encode()).hexdigest()]}
    pdf.close()
    return rows


def page_catalog(work):
    catalog = work/"pages.json"
    if catalog.is_file():
        return read(catalog)
    raise FileNotFoundError("Quality V8 uses prebuilt frozen page indexes; build them in the isolated V7 experiment.")
    v6_layout = read(V6_ARCHIVE/"freeze.json")["fingerprints"]["layout"]["sha256"]
    if sha256(LAYOUT)!=v6_layout:
        raise ValueError("Frozen structured layout fingerprint differs")
    manifest = inputs()["pdf_sha256"]
    templates = {}
    for _,row,_ in read_points(self.v3_index):
        templates.setdefault(row["document_id"],row)
    if len(templates)!=83:
        raise ValueError("Unexpected frozen PDF count")
    jobs = [(SOURCE/"data/financebench-pdfs"/f"{key}.pdf", row, manifest[key])
            for key,row in sorted(templates.items())]
    start = perf_counter()
    with ProcessPoolExecutor(max_workers=4) as pool:
        pages = {key:row for result in pool.map(_read_document,jobs) for key,row in result.items()}
    write(catalog,pages)
    write(work/"source-build.json", {"documents":len(jobs), "pages":len(pages),
        "seconds":perf_counter()-start,"sha256":sha256(catalog)})
    return pages


def encoder(name, *, model_home=MODEL_HOME, m3_path=M3, legacy_small_root=None):
    if name=="small":
        return SmallDense(model_home/"BAAI-bge-small-en-v1.5")
    if name=="small-legacy":
        root = legacy_small_root or WORK.parent/"small-cache"
        models = root/"models"
        models.mkdir(parents=True, exist_ok=True)
        revision = models/LocalEmbedding.REVISION
        if not revision.exists():
            if legacy_small_root is not None:
                raise FileNotFoundError(f"Frozen small embedding model is missing: {revision}")
            revision.symlink_to(SOURCE/"data/local-models/models"/LocalEmbedding.REVISION)
        return LocalEmbedding(root, device="cpu", threads=3, allow_download=False)
    if name=="m3":
        return BGEM3Encoder(m3_path,device="cuda")
    if name=="qwen":
        return Qwen(model_home/"Qwen3-Embedding-0.6B",rerank=False)
    raise ValueError(name)


def embed(model, text, *, query=False):
    if isinstance(model,Qwen):
        return model.encode(text,query=query,length=512)
    if isinstance(model,SmallDense):
        return model.encode(text,query=query)
    if isinstance(model,BGEM3Encoder):
        return model.encode_with_stats(text)
    started=perf_counter()
    vectors=model.encode(text,query=query)
    return vectors, {"ms":(perf_counter()-started)*1000,"peak_allocated_bytes":0}


def _structured_parts(layout_path=LAYOUT):
    return {key:(row,vec) for key,row,vec in read_points(layout_path)}


def build_embeddings(work,names):
    import torch
    pages = page_catalog(work)
    for name in names:
        file = work/f"pages-{name}.npy"
        if file.exists():
            continue
        model = encoder(name)
        start=perf_counter()
        chunks,peak=[],0
        keys=sorted(pages)
        for i in range(0,len(keys),96):
            vectors,meta=embed(model,[pages[k]["text"] for k in keys[i:i+96]])
            chunks.append(np.asarray(vectors,dtype=np.float32))
            peak=max(peak,meta.get("peak_allocated_bytes") or 0)
            if i%480==0:
                print("index",name,i,len(keys),flush=True)
        matrix=np.concatenate(chunks)
        if not np.isfinite(matrix).all() or not np.allclose(np.linalg.norm(matrix,axis=1),1,atol=.002):
            raise ValueError("Page index contains invalid vectors")
        temp=file.with_suffix(".tmp.npy")
        np.save(temp,matrix)
        temp.replace(file)
        write(work/f"build-{name}.json",{"seconds":perf_counter()-start,"pages":len(keys),
            "peak_allocated_bytes":peak,"bytes":file.stat().st_size,"hash":sha256(file),
            "source_sha256":sha256(work/"pages.json")})
        del model
        torch.cuda.empty_cache()


def build_structured(work):
    """Build P3 from a filing title, source-located table units and its page body."""
    import torch
    file = work/"pages-structured.npy"
    if file.exists():
        return
    started = perf_counter()
    pages=page_catalog(work)
    by_page={page_key(row):row for row in pages.values()}
    groups=defaultdict(list)
    for key,row,_ in read_points(LAYOUT):
        groups[page_key(row)].append((key,row))
    combined={}
    for page,parts in sorted(groups.items()):
        if page not in by_page:
            continue
        source=by_page[page]
        # Bound headers/units are already included in the exact V6 source spans.
        ordered=sorted(parts,key=lambda x:(not bool(x[1].get("column_binding")),
                                          x[1]["unit_type"]!="row",x[1]["start"],x[0]))
        selected=ordered[:8]
        combined[source["chunk_id"]]={**source,
             "text":f"FILING {page[0]}\nTABLE AND ROWS\n"+"\n".join(row["text"] for _,row in selected)
                    +"\nPAGE BODY\n"+source["text"],
             "representation":"p3_title_layout_units_page",
             "indexed_components":[{"key":key,"spans":row["source_spans"],
                                    "span_hashes":row["source_span_hashes"]}
                                   for key,row in selected],
             "body_sha256":source["source_span_hashes"][0]}
    model=encoder("m3")
    keys=sorted(combined)
    batches,peak=[],0
    for i in range(0,len(keys),64):
        result,meta=embed(model,[combined[k]["text"] for k in keys[i:i+64]])
        batches.append(np.asarray(result,dtype=np.float32))
        peak=max(peak,meta.get("peak_allocated_bytes") or 0)
    write(work/"pages-structured.json",combined,replace=True)
    temp=file.with_suffix(".tmp.npy")
    np.save(temp,np.concatenate(batches))
    temp.replace(file)
    write(work/"build-structured.json",{"pages":len(keys),"seconds":perf_counter()-started,
          "peak_allocated_bytes":peak,"bytes":file.stat().st_size,"hash":sha256(file)},replace=True)
    del model
    torch.cuda.empty_cache()


def _search_for_rows(rows, vectors=None, *, cutoff=None, partition=None):
    if vectors is None:
        vectors=np.ones((len(rows),1),dtype=np.float32)
    return Search({key:(rows[key],v) for key,v in zip(sorted(rows),vectors,strict=True)},
                  cutoff=cutoff, partition=partition)


class DenseView:
    def __init__(self,scope,matrix):
        self.scope=scope
        self.matrix=matrix
        if len(matrix)!=len(scope.keys):
            raise ValueError("Dense rows differ from source")

    def dense(self,vector,company,k,cutoff=None,partition=None):
        keys=self.scope.legal(company,cutoff,partition)[0]
        section=self.matrix[[self.scope.positions[key] for key in keys]]
        results=section@vector
        return sorted(zip(keys,map(float,results),strict=True),key=lambda p:(-p[1],p[0]))[:k]


class Catalog:
    def __init__(self,work,variants,*,asset_paths=None,partition=PARTITION):
        self.work = work
        self.asset_paths = asset_paths or {}
        self.source_partition = partition
        self.cutoff = None
        self.v3_index = Path(self.asset_paths.get("v3_index", V3_INDEX))
        self.v4_index = Path(self.asset_paths.get("v4_index", V4_INDEX))
        self.layout_index = Path(self.asset_paths.get("layout_index", LAYOUT))
        self.model_home = Path(self.asset_paths.get("model_home", MODEL_HOME))
        self.m3_model = Path(self.asset_paths.get("m3_model", M3))
        self.legacy_small_root = (Path(self.asset_paths["legacy_small_root"])
                                  if self.asset_paths.get("legacy_small_root") else None)
        self.pages = read(work/"pages.json")
        self.chunk_m3 = Search.from_sqlite(self.v4_index, partition=partition)
        self.rows = dict(self.chunk_m3.rows)
        self.structure = Search(_structured_parts(self.layout_index), partition=partition)
        self.rows.update(self.structure.rows)
        self.struct_view=_search_for_rows(read(work/"pages-structured.json"),
            np.load(work/"pages-structured.npy",allow_pickle=False), partition=partition)
        self.rows.update(self.pages)
        self.page_indexes = {"bm25":_search_for_rows(self.pages, partition=partition)}
        for name in set(variants)-{"bm25"}:
            matrix=np.load(work/f"pages-{name}.npy",allow_pickle=False,mmap_mode="r")
            self.page_indexes[name]=DenseView(self.page_indexes["bm25"],matrix)
        self.chunk_small = None
        if "small" in variants:
            positions=self.chunk_m3.positions
            matrix=np.empty((len(positions),384),dtype=np.float32)
            seen=set()
            for key,_,vec in read_points(self.v3_index):
                matrix[positions[key]]=vec
                seen.add(key)
            if seen!=set(positions):
                raise ValueError("Legacy small/M3 IDs differ")
            self.chunk_small=DenseView(self.chunk_m3,matrix)
        self.by_page = {page_key(row):key for key,row in self.pages.items()}
        self.chunks_by_page = defaultdict(list)
        self.parts_by_page = defaultdict(list)
        for key,row in self.chunk_m3.rows.items():
            self.chunks_by_page[page_key(row)].append(key)
        for key,row in self.structure.rows.items():
            self.parts_by_page[page_key(row)].append(key)
        self.model_names = sorted(set(variants)-{"bm25"})
        self.models = {}
        self.fallback = {}

    def close_model(self, name):
        self.models.pop(name,None)
        import torch
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

    def set_cutoff(self, cutoff):
        self.cutoff = cutoff
        searches = [self.chunk_m3, self.structure, self.struct_view, *self.page_indexes.values()]
        for search in searches:
            scope_search = search.scope if isinstance(search, DenseView) else search
            scope_search.cutoff = cutoff
            scope_search.legal.cache_clear()
        self.legal_chunks.cache_clear()
        self.legal_parts.cache_clear()
        self.legal_pages.cache_clear()

    def query_vector(self, name,q):
        if name not in self.models:
            self.models[name]=encoder(name, model_home=self.model_home, m3_path=self.m3_model,
                                      legacy_small_root=self.legacy_small_root)
        return embed(self.models[name],[q["query"]],query=True)

    @lru_cache(maxsize=48)
    def legal_chunks(self, company):
        return frozenset(self.chunk_m3.legal(company)[0])

    @lru_cache(maxsize=48)
    def legal_parts(self, company):
        return frozenset(self.structure.legal(company)[0])

    @lru_cache(maxsize=48)
    def legal_pages(self, company):
        return frozenset(next(iter(self.page_indexes.values())).legal(company)[0])

    def add_excerpt(self,page):
        """Return an actual <=220-word PDF source span for a page absent in P1."""
        if page in self.fallback:
            return self.fallback[page]
        import re
        row=self.pages[self.by_page[page]]
        tokens=list(re.finditer(r"\S+",row["text"]))
        start,end=tokens[0].start(),tokens[min(219,len(tokens)-1)].end()
        text=row["text"][start:end]
        key=str(uuid5(NAMESPACE_URL,f"v7:page-excerpt:{row['chunk_id']}:{start}:{end}"))
        self.rows[key]={**row,"chunk_id":key,"text":text,"source_spans":[[start,end]],
            "start":[f"pdf:{row['page']}:pdfium",start],"end":[f"pdf:{row['page']}:pdfium",end],
            "source_span_hashes":[digest(text.encode()).hexdigest()]}
        self.fallback[page]=key
        return key

    def candidates(self,q,active,*,cutoff=None):
        if cutoff is not None:
            self.set_cutoff(cutoff)
        tick=perf_counter()
        company,query=q["company"],q["query"]
        bm=self.chunk_m3.lexical(query,company,300)
        pb=self.page_indexes["bm25"].lexical(query,company,300)
        sb=self.struct_view.lexical(query,company,300)
        rank = {"bm25":{"P1":bm,"P2":pb,"P3":sb}}
        seconds = {"bm25":{"ms":(perf_counter()-tick)*1000,
                           "peak_allocated_bytes":0}}
        for name in active:
            tick=perf_counter()
            vectors, meta=self.query_vector(name,q)
            vector=vectors[0]
            channels={"P2":self.page_indexes[name].dense(vector,company,300)}
            if name=="m3":
                channels.update(P1=self.chunk_m3.dense(vector,company,300),
                                P3=self.struct_view.dense(vector,company,300))
            elif name=="small":
                legacy,_=self.query_vector("small-legacy",q)
                channels["P1"]=self.chunk_small.dense(legacy[0],company,300)
            seconds[name]={"ms":(perf_counter()-tick)*1000,
                           "peak_allocated_bytes":meta.get("peak_allocated_bytes") or 0}
            rank[name]=channels
        return rank,seconds

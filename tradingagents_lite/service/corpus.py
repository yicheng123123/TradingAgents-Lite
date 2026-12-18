"""Build a dedicated Live PDF corpus without reading any benchmark candidate cache."""
import argparse

from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
from uuid import uuid5, NAMESPACE_URL

import numpy as np

from ..decision_retrieval import QUERY
from ..documents import Block, Document, chunk_document, digest
from ..quality_v8 import INSTRUCTION, sha256_file
from ..vectors import LocalEmbedding, VectorStore
from .repository import encode
from .table_layout import source_units

PARTITION = "service-live-v1"
PREFIX = "Represent this sentence for searching relevant passages: "


def read_local(base, relative, expected):
    path = (base / relative).resolve()
    if not path.is_relative_to(base.resolve()) or sha256_file(path) != expected:
        raise ValueError("Live source identity mismatch")
    return path


def id_for(document, page, span, label):
    return str(uuid5(NAMESPACE_URL, encode([document.version_id,page,span,label])))


def span_row(document, page, text, locator, span, label):
    item = document.model_dump(mode="json")
    return {**item, "version_id": document.version_id, "eligible_ts": document.eligible_at.timestamp(),
            "chunk_id": id_for(document,page,span,label), "page": page,
            "start": [locator,span[0]], "end": [locator,span[1]], "text": text,
            "source_spans": [span], "source_span_hashes": [digest(text.encode())]}


def pdf_rows(config, directory):
    import pypdfium2
    from pypdf import PdfReader

    pdf = read_local(directory, config["file"], config["sha256"])
    link = config["url"]
    # Seed sources are operator-configured, but the API never reads arbitrary links.
    if not link.startswith(("https://www.sec.gov/Archives/", "https://s201.q4cdn.com/141608511/files/")):
        raise ValueError("Live filing URL is not trusted")
    document = Document(document_id=config["id"], ticker=config["ticker"], source_type="sec_filing",
                        source_url=link, eligible_at=datetime.fromisoformat(config["eligible_at"]),
                        pit_level="historical_proxy", dataset_partition=PARTITION, raw_hash=config["sha256"],
                        title=config["title"], format="pdf", use_basis="public issuer annual report")
    plain, layout_pdf = pypdfium2.PdfDocument(pdf), PdfReader(pdf)
    pages, chunks, tables, structured = {}, {}, {}, {}
    try:
        for page in config["pages"]:
            pdf_page = plain[page]
            text_page = pdf_page.get_textpage()
            body = text_page.get_text_bounded()
            text_page.close()
            pdf_page.close()
            if not body.strip():
                continue
            loc = f"pdf:{page}:pdfium"
            row = span_row(document,page,body,loc,[0,len(body)],"page")
            # Keep the public page locator in every citation after construction.
            row["source_url"] = str(document.source_url) + f"#page={page+1}"
            pages[row["chunk_id"]] = row
            blocks = [Block(body, document.title, loc, page)]
            for item in chunk_document(document, blocks):
                item["source_url"] = row["source_url"]
                chunks[item["chunk_id"]] = item
            layout = layout_pdf.pages[page].extract_text(extraction_mode="layout") or ""
            members = []
            for span, kind, metadata, _ in source_units(layout):
                if kind not in {"row","block","paragraph"}:
                    continue
                ranges = [span] + [metadata[key] for key in ("header_span","unit_span") if metadata.get(key)]
                ranges = sorted(set(map(tuple,ranges)))
                pieces = [layout[a:b] for a,b in ranges]
                text = "\n[… omitted …]\n".join(pieces)
                item = span_row(document,page,text,f"pdf:{page}:layout",span,kind)
                item.update(metadata, unit_type=kind, source_spans=ranges,
                            source_span_hashes=[digest(x.encode()) for x in pieces], source_url=row["source_url"])
                tables[item["chunk_id"]] = item
                members.append(item)
            ordered = sorted(members,key=lambda x:(not bool(x.get("column_binding")),x["unit_type"]!="row",
                                                   x["start"],x["chunk_id"]))[:8]
            if ordered:
                structured[row["chunk_id"]] = {**row,"text":f"FILING {document.document_id}\nTABLE AND ROWS\n"
                                               +"\n".join(x["text"] for x in ordered)+"\nPAGE BODY\n"+body}
    finally:
        plain.close()
    return chunks, pages, tables, structured


class CpuEncoders:
    """P1 ONNX, BGE-M3 CLS, and Qwen last-token dense views."""
    def __init__(self, assets, work):
        # Do not open the embedding cache in the historical project directory.
        self.small = LocalEmbedding(work, allow_download=False, threads=2)
        self.assets = assets
        self.m3 = None
        self.qwen = None

    def encode(self, name, texts, *, query=False):
        if name == "small":
            return np.asarray(self.small.encode(texts, query=query),dtype=np.float32)
        if name == "m3":
            if self.m3 is None:
                from .embed_m3 import BGEM3Encoder
                self.m3 = BGEM3Encoder(self.assets/"baai-bge-m3", device="cpu")
            return np.asarray(self.m3.encode_with_stats(texts)[0], dtype=np.float32)
        import torch
        from transformers import AutoModel, AutoTokenizer

        if self.qwen is None:
            torch.set_num_threads(4)
            root = self.assets / "Qwen3-Embedding-0.6B"
            tokenizer = AutoTokenizer.from_pretrained(root, padding_side="left", local_files_only=True,
                                                      trust_remote_code=False)
            model = AutoModel.from_pretrained(root, local_files_only=True, trust_remote_code=False,
                use_safetensors=True, dtype=torch.float32, attn_implementation="sdpa").eval()
            self.qwen = tokenizer, model
        tokenizer, model = self.qwen
        if query:
            texts = [f"Instruct: {INSTRUCTION}\nQuery:{text}" for text in texts]
        vectors = []
        for i in range(0,len(texts),4):
            batch = tokenizer(texts[i:i+4], padding=True, truncation=True, max_length=512, return_tensors="pt")
            with torch.inference_mode():
                last = model(**batch, use_cache=False).last_hidden_state[:,-1].float()
                vectors.extend(torch.nn.functional.normalize(last,dim=-1).numpy())
        return np.asarray(vectors,dtype=np.float32)


def check_embedding_assets(assets, work):
    manifest = json.loads((Path(__file__).resolve().parents[2]/"docs/model-assets/live-encoders.json").read_text())
    roots = {"legacy_small": work/"models"/LocalEmbedding.REVISION,
             "frozen_m3":assets/"baai-bge-m3", "Qwen-Embedding":assets/"Qwen3-Embedding-0.6B"}
    for group, directory in roots.items():
        for key, hash_value in manifest[group].items():
            if sha256_file(directory/key) != hash_value:
                raise ValueError("embedding_identity_mismatch")


def build(source, assets, work):
    config = json.loads(source.read_text())
    if config["partition"] != PARTITION:
        raise ValueError("wrong Live partition")
    work.mkdir(parents=True,exist_ok=True)
    check_embedding_assets(assets,work)
    chunks,pages,tables,structured = {},{},{},{}
    for document in config["documents"]:
        for target, rows in zip((chunks,pages,tables,structured),pdf_rows(document,source.parent),strict=True):
            target.update(rows)
    if not all((chunks,pages,tables,structured)):
        raise ValueError("Live corpus needs Chunk, Page and Table evidence")
    cpu = CpuEncoders(assets,work)
    with VectorStore(work/"fast-qdrant",cpu.small,"live_chunks") as fast:
        fast.put(list(chunks.values()),id_key="chunk_id",text_key="text")

    matrices = {}
    for name, units, encoder in (
        ("p1_small",chunks,"small"),("p1_m3",chunks,"m3"),("p2_m3",pages,"m3"),
        ("p3_m3",structured,"m3"),("p2_qwen",pages,"qwen")):
        texts = [units[key]["text"] for key in sorted(units)]
        print(f"encoding {name} ({len(texts)})",flush=True)
        vectors = cpu.encode(encoder,texts)
        if not np.isfinite(vectors).all() or not np.allclose(np.linalg.norm(vectors,axis=1),1,atol=.002):
            raise ValueError("invalid Live embeddings")
        matrices[name] = vectors
        query_key = "query_"+encoder
        if query_key not in matrices:
            matrices[query_key] = cpu.encode(encoder,[QUERY],query=True)
        if name == "p3_m3":
            cpu.m3 = None
    rows = work/"rows.json"
    rows.write_text(encode({"chunks":chunks,"pages":pages,"tables":tables,"structured":structured}))
    vectors = work/"vectors.npz"
    np.savez(vectors,**matrices)
    index = {"id":sha256(rows.read_bytes()+vectors.read_bytes()).hexdigest()[:20],
             "source_sha256":sha256_file(source),"rows_sha256":sha256_file(rows),
             "vectors_sha256":sha256_file(vectors),
             "counts":{"chunk":len(chunks),"page":len(pages),"table":len(tables),"structured_page":len(structured)}}
    (work/"index.json").write_text(encode(index)+"\n")
    print(json.dumps(index))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("manifest","assets","work"):
        parser.add_argument("--"+name,type=Path,required=True)
    args=parser.parse_args()
    build(args.manifest,args.assets,args.work)


if __name__=="__main__":
    main()

"""P4 page fusion and joint serialization from V7 (3c9b9f26)."""
from collections import defaultdict
from time import perf_counter


def page_key(row):
    return row["document_id"], row["page"]


POOL_CHANNELS = {
    "P1-bm25":[("bm25","P1",1)],
    "P1-small":[("small","P1",1)],
    "P1-m3":[("m3","P1",1)],
    "P1-hybrid":[("bm25","P1",1),("small","P1",1),("m3","P1",1)],
    "P2-bm25":[("bm25","P2",1)],
    "P2-small":[("small","P2",1)],
    "P2-m3":[("m3","P2",1)],
    "P2-qwen":[("qwen","P2",1)],
    "P2-hybrid":[("bm25","P2",1),("small","P2",1),("m3","P2",1),("qwen","P2",1)],
    "P3-bm25":[("bm25","P3",1)],
    "P3-m3":[("m3","P3",1)],
    "P3-hybrid":[("bm25","P3",1),("m3","P3",1)],
    "P4-hybrid":[("bm25","P1",1),("m3","P1",1),("small","P1",1),
                 ("bm25","P2",1),("m3","P2",1),("qwen","P2",1),
                 ("bm25","P3",1),("m3","P3",1)],
}


def select_pages(raw, catalog, name, cap):
    channels=[(model,level,w) for model,level,w in POOL_CHANNELS[name]
              if level in raw.get(model,{})]
    if not channels:
        return None
    scores=defaultdict(float)
    units,raw_count=0,0
    for model,level,weight in channels:
        mentions=[page_key(catalog.rows[key]) for key,_ in raw[model][level][:cap]]
        unique=list(dict.fromkeys(mentions))
        raw_count+=len(mentions)
        units+=len(unique)
        for i,page in enumerate(unique,1):
            scores[page]+=weight/(60+i)
    ordered=sorted(scores,key=lambda p:(-scores[p],p))
    return {"pages":ordered[:cap],"pool_size":cap,
        "pre_cap_pages":len(ordered),"duplicate_rate":1-units/max(1,raw_count),
        "channels":[[m,l] for m,l,_ in channels]}


def packet(q, catalog, raw, pool):
    """Provide fixed original P1 representatives and one full page per candidate.

    If no original chunk covers a page, create an exact page-derived span.
    Representatives are chosen from legal company/PIT-scoped rows only.
    """
    tick=perf_counter()
    legal_chunks=catalog.legal_chunks(q["company"])
    legal_parts=catalog.legal_parts(q["company"])
    legal_pages=catalog.legal_pages(q["company"])
    chunk_scores=defaultdict(float)
    for model,channels in raw.items():
        for level in ("P1","P3"):
            for i,(key,_) in enumerate(channels.get(level,()),1):
                chunk_scores[key]+=1/(60+i)
    result=[]
    for page in pool["pages"]:
        page=tuple(page)
        page_id=catalog.by_page[page]
        if page_id not in legal_pages:
            raise ValueError("Page outside the frozen legal scope")
        ids=sorted((k for k in catalog.chunks_by_page[page] if k in legal_chunks),
                   key=lambda key:(-chunk_scores[key],key))[:2]
        if not ids:
            ids=[catalog.add_excerpt(page)]
        # Structured rows supply original layout/header evidence. Their text is an
        # extra ranking view; returned citations always point to an actual chunk.
        parts=sorted((k for k in catalog.parts_by_page[page] if k in legal_parts),
                     key=lambda key:(-chunk_scores[key],key))
        part=parts[0] if parts else None
        result.append({"page":page,"page_id":page_id,"chunks":ids,"structured":part})
    return result,(perf_counter()-tick)*1000


def paired_text(row,catalog,view):
    texts = catalog.rows
    page=texts[row["page_id"]]["text"]
    if view=="chunk":
        return texts[row["chunks"][0]]["text"]
    if view=="page":
        return page
    evidence=texts[row["chunks"][0]]["text"]
    layout="\nTABLE EXCERPT\n"+texts[row["structured"]]["text"] if row["structured"] else ""
    return f"FILING {row['page'][0]}\nCHUNK\n{evidence}{layout}\nPAGE\n{page}"

"""Offline synthetic invariants for V7. No model weights or real labels."""
from types import SimpleNamespace

import pytest

from tradingagents_lite.rag_benchmark import relevance
from tradingagents_lite.retrieval_v7 import response
from tradingagents_lite.retrieval_v7_rank import packet, page_rank, select_pages
from tradingagents_lite.retrieval_v7_score import coverage, choose_pool


def make_catalog():
    def row(doc,page):
        return {"document_id":doc,"page":page,"text":"Revenue was 23.50 (USD millions)."}
    return SimpleNamespace(rows={"a":row("X",0),"b":row("X",0),"c":row("Y",1),"p":row("X",0),"q":row("Y",1)})


def test_pool_uses_unique_document_pages_and_tracks_duplicate_chunks():
    cat=make_catalog()
    raw={"bm25":{"P1":[("a",5),("b",4),("c",3)]}}
    pool=select_pages(raw,cat,"P1-bm25",50)
    assert pool["pages"]==[("X",0),("Y",1)]
    assert pool["duplicate_rate"]==pytest.approx(1/3)


def test_page_recall_oracle_enforces_five_slot_ceiling():
    relevant={("X",i) for i in range(7)}
    p={"pages":sorted(relevant),"pre_cap_pages":7,"duplicate_rate":0}
    assert coverage(p,relevant)["oracle_at_5"]==5/7
    assert coverage(p,relevant)["candidate_document_recall"]==1
    assert relevance([("X",0),("X",0),("X",1)],relevant)["recall@5"]==2/7


def test_page_packet_checks_pit_scope_before_v7_model_inputs():
    cat=make_catalog()
    cat.by_page={("X",0):"p",("Y",1):"q"}
    cat.legal_chunks=lambda company:{"a"}
    cat.legal_parts=lambda company:set()
    cat.legal_pages=lambda company:{"p"}
    cat.chunks_by_page={("X",0):["a","b"],("Y",1):["c"]}
    cat.parts_by_page={("X",0):[],("Y",1):[]}
    q={"query":"Revenue?","company":"Fictional"}
    raw={"bm25":{"P1":[("b",5),("a",4)]}}
    result,_=packet(q,cat,raw,{"pages":[("X",0)]})
    assert result[0]["chunks"]==["a"]
    with pytest.raises(ValueError,match="legal scope"):
        packet(q,cat,raw,{"pages":[("Y",1)]})


def test_r4_selects_best_original_chunk_without_changing_page_rank():
    rows=[{"chunks":["a","b"]},{"chunks":["c"]}]
    assert page_rank(rows,[2,1])==["a","c"]
    assert page_rank(rows,[2,1],chunks={"a":.1,"b":.2,"c":.3},pick_best=True)==["b","c"]


def test_selection_prioritizes_oracle_target_then_small_pool():
    base={"n":49,"candidate_page_recall":.96,"retrieval_ms":10}
    assert choose_pool({f"P4-hybrid/{k}":{**base,"oracle_at_5":val}
        for k,val in [(50,.94),(100,.95),(150,.96)]})=="P4-hybrid/100"


def test_response_cap_and_provenance_checks():
    packet_=[{"chunks":[str(i)]} for i in range(8)]
    response_=response(packet_,[str(i) for i in range(8)],{"ms":10},7,2)
    assert response_["return"]==["0","1","2","3","4"]
    with pytest.raises(ValueError,match="out-of-pool"):
        response(packet_,["x"],{"ms":10},7,2)



def test_bad_freeze_refuses_public_questions_before_projection(monkeypatch, tmp_path):
    from tradingagents_lite import retrieval_v7 as experiment
    out=tmp_path/"out"
    work=tmp_path/"work"
    out.mkdir()
    work.mkdir()
    experiment.write(out/"freeze.json",{"hashes":{"code":"frozen"}})
    monkeypatch.setattr(experiment,"fingerprints",lambda work:{"code":"altered"})
    monkeypatch.setattr(experiment,"query_rows",lambda split:pytest.fail("public question accessed before preflight"))
    with pytest.raises(ValueError,match="Frozen engine"):
        experiment.public(work,out)
    assert not (work/"public-test-started.json").exists()


def test_cluster_holdout_pool_uses_only_other_companies():
    from tradingagents_lite.retrieval_v7_score import pool_oof
    def row(company, oracle):
        return {"company_group":company,"oracle_at_5":oracle,"candidate_page_recall":oracle,
                "retrieval_ms":3}
    groups={"P2-hybrid/50":[row("X",1),row("Y",.75)],
            "P4-hybrid/100":[row("X",.8),row("Y",1)]}
    result=pool_oof(groups)
    assert result["folds"]=={"X":{"pool":"P4-hybrid/100","n":1},"Y":{"pool":"P2-hybrid/50","n":1}}
    assert result["oracle_at_5"]==pytest.approx(.775)

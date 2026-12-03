from __future__ import annotations
import json
from tradingagents_lite.retrieval_v8_public_replay import cluster_bootstrap, jsonl, sha_json, verify_inputs

def test_frozen_v7_input_hash_and_denominator():
    x=verify_inputs()
    assert x["v7_input_sha256"]=="eb61049592b326ed5c91ae114b986325af6f3e617abfbb4b8214bcffe715a1f6"
    assert x["v7_base_ranking_files"]==99 and x["candidate_pairs"]==9876
    assert x["candidate_retrieval_recomputed"] is False

def test_frozen_agent_inputs_exclude_gold_fields():
    from tradingagents_lite.retrieval_v8_public_replay import INPUT
    rows=jsonl(INPUT)
    assert len(rows)==99
    for row in rows:
        assert set(row)=={"id","query","rows"}
        for c in row["rows"]:
            assert set(c)=={"chunks","page","text"}
            assert c["chunks"] and len(c["page"])==2 and c["text"]

def test_stable_tie_break_preserves_frozen_candidate_order():
    scores=[.5,.7,.7,-.1]
    assert sorted(range(4),key=lambda i:(-scores[i],i))==[1,2,0,3]

def test_input_hash_is_deterministic():
    x={"id":"synthetic","query":"query","rows":[]}
    assert sha_json(x)==sha_json(json.loads(json.dumps(x,sort_keys=True)))

def test_company_bootstrap_is_reproducible_and_paired():
    rows=[{"company":"A","delta":.5},{"company":"A","delta":0.0},{"company":"B","delta":-.5},{"company":"C","delta":1.0}]
    x=cluster_bootstrap(rows,replicates=1000,seed=7)
    assert x==cluster_bootstrap(rows,replicates=1000,seed=7)
    assert x["company_clusters"]==3 and x["mean_delta"]==.25

def test_scoring_requires_prediction_freeze(tmp_path,monkeypatch):
    from tradingagents_lite import retrieval_v8_public_replay as m
    path=tmp_path/"pf.json"; path.write_text(json.dumps({"status":"incomplete"}))
    monkeypatch.setattr(m,"PREDICTION_FREEZE",path)
    try: m.score()
    except (ValueError,FileNotFoundError): return
    raise AssertionError("scoring must reject unfrozen predictions")

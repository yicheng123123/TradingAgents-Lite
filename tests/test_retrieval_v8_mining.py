import numpy as np
import pytest
from tradingagents_lite.retrieval_v8_mining import candidate_channel_pages, classify_candidate, hard_negative_status, load_valid_matrix, score_usage_for_length, text_encoding_ambiguous
from tradingagents_lite.retrieval_v8_train import candidate_oracle_metrics, metric_summary, probability_to_logit

def record(metric="revenue", year=2024):
    return {"inputs":[{"metric":metric,"year":year,"display_value":"100"}]}

def test_qwen_usage_is_read_from_per_length_score_record():
    output={2048:([0.7],{"ms":12.5,"tokens":120,"pairs":1})}
    assert score_usage_for_length(output,2048)["pairs"]==1
    with pytest.raises(ValueError,match="missing Qwen score usage"):
        score_usage_for_length({},2048)

def test_hard_negative_gate_requires_all_train_queries_and_pair_range():
    assert hard_negative_status(200,400)=="passed"
    assert hard_negative_status(199,500)=="insufficient_safe_negatives"
    assert hard_negative_status(200,399)=="insufficient_safe_negatives"
    assert hard_negative_status(200,601)=="insufficient_safe_negatives"

def test_support_page_is_positive_and_partial_input_is_uncertain():
    inputs={("revenue",2024):{("doc",3)},("net_income",2024):{("doc",5)}}
    multi={"inputs":[{"metric":"revenue","year":2024},{"metric":"net_income","year":2024}]}
    assert classify_candidate(multi,"",("doc",3),inputs)=="uncertain_partial_support"
    assert classify_candidate(record(),"",("doc",3),inputs)=="positive"

def test_metric_mention_without_source_match_is_not_a_training_negative():
    assert classify_candidate(record(),"Revenue improved over the prior year.",("doc",7),{})=="uncertain_metric_mention_or_alternative"

def test_confident_unrelated_candidate_can_be_a_negative():
    assert classify_candidate(record("revenue",2024),"Item 1. Risk Factors and operating structure.",("doc",8),{})=="negative_other_high_rank"

def test_channel_candidates_are_deduplicated_by_document_page():
    rows={"a":{"document_id":"d","page":1},"b":{"document_id":"d","page":1},"c":{"document_id":"e","page":2}}
    ranked=candidate_channel_pages([("a",.9),("b",.8),("c",.7)],rows)
    assert ranked==[(("d",1),1,.9),(("e",2),3,.7)]

def test_interrupted_index_reuses_only_complete_normalized_matrix(tmp_path):
    path=tmp_path/"p1-m3.npy"
    np.save(path,np.asarray([[1.0,0.0],[0.0,1.0]],dtype=np.float32))
    loaded=load_valid_matrix(path,2)
    assert loaded.shape==(2,2)
    assert load_valid_matrix(tmp_path/"not-built.npy",2) is None

def test_interrupted_index_rejects_partial_or_invalid_matrix(tmp_path):
    path=tmp_path/"partial.npy"
    np.save(path,np.asarray([[1.0,0.0]],dtype=np.float32))
    with pytest.raises(ValueError,match="mismatched"):
        load_valid_matrix(path,2)

def test_base_probability_is_converted_to_comparable_logit():
    assert probability_to_logit(0.5)==0.0
    assert probability_to_logit(0.8)>0
    assert probability_to_logit(0.2)<0

def test_oracle_at_five_uses_only_candidate_support_pages():
    support=[["d",1],["d",2],["d",3],["d",4],["d",5],["d",6]]
    inputs=[{"metric":"revenue","year":2024,"pages":[["d",1],["d",2]]}]
    candidates=[["d",8],["d",2],["d",1],["d",4],["d",6],["d",3]]
    metrics=candidate_oracle_metrics(candidates,support,inputs)
    assert metrics["page_recall_at_5"]==5/6
    assert metrics["all_required_inputs_at_5"]==1

def test_metric_summary_includes_reciprocal_rank_at_ten():
    metrics=metric_summary([["d",9],["d",2]],[["d",2]],[])
    assert metrics["mrr_at_10"]==0.5

def test_metrics_keep_page_hit_separate_from_required_input_coverage():
    summary=metric_summary([["doc",1],["doc",2]],[["doc",1],["doc",2]],[
        {"metric":"revenue","year":2024,"pages":[["doc",1]]},
        {"metric":"assets","year":2024,"pages":[["doc",2]]},
    ])
    assert summary["any_page_hit_at_1"]==1
    assert summary["all_required_inputs_at_1"]==0
    assert summary["all_required_inputs_at_5"]==1

def test_corrupted_mixed_script_financial_text_is_not_used_as_a_negative():
    garbled="Cash flow statement Net income " + ("\u5e74\u635f\u76ca " * 80)
    assert text_encoding_ambiguous(garbled)
    assert classify_candidate(record(),garbled,("doc",9),{})=="uncertain_text_encoding"

def test_sparse_unicode_company_name_does_not_trigger_text_quality_filter():
    ordinary="Corporate governance and operations overview " + ("fiscal year 2024 " * 40)
    sparse="Caf\u00e9 " + ordinary
    assert not text_encoding_ambiguous(sparse)
    assert classify_candidate(record(),sparse,("doc",9),{})=="negative_other_high_rank"

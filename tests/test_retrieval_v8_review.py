from tradingagents_lite.retrieval_v8_mining import sha256_text
from tradingagents_lite.retrieval_v8_review import screen_cached_candidates


def test_cached_candidate_screen_rejects_encoding_corruption_as_negative():
    context = "ranker packet"
    candidate = {
        "reranker_rank": 1,
        "page": ["doc", 60],
        "text_sha256": sha256_text(context),
    }
    record = {
        "evidence": [],
        "inputs": [{"metric": "net_income", "year": 2023}],
    }
    result = {
        "ranked_candidates": [candidate],
        "candidate_texts": [context],
    }
    page_texts = {("doc", 60): "Cash flow statement Net income " + ("\u5e74\u635f\u76ca " * 80)}
    assert screen_cached_candidates(record, result, page_texts) == ["uncertain_text_encoding"]


def test_cached_candidate_screen_requires_context_hash_integrity():
    record = {"evidence": [], "inputs": [{"metric": "revenue", "year": 2024}]}
    result = {
        "ranked_candidates": [{
            "reranker_rank": 1,
            "page": ["doc", 1],
            "text_sha256": "wrong",
        }],
        "candidate_texts": ["ranker packet"],
    }
    try:
        screen_cached_candidates(record, result, {("doc", 1): "company overview"})
    except ValueError as exc:
        assert "context hash mismatch" in str(exc)
    else:
        raise AssertionError("cached contexts must be hash checked")

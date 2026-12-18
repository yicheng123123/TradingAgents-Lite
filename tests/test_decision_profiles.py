"""Match the released profiles against the immutable Pilot implementation."""
from types import SimpleNamespace

import pytest

from tradingagents_lite import decision_profiles
from tradingagents_lite.data import close_available
from tradingagents_lite.decision_retrieval import ProductionS3, QUERY
from tradingagents_lite.demo import MockEndpoint, synthetic_packet
from tradingagents_lite.documents import Block, Document, chunk_document, digest
from tradingagents_lite.final_pilot import retrieval as historical_retrieval, run as historical
from tradingagents_lite.final_pilot.smoke import MockEndpoint as HistoricalMock
from tradingagents_lite.schema import Task
from tradingagents_lite.token_budget import TokenBudget


class MemoryFixture:
    def before(self, task, query):
        return {"context": [{"episode_id": "historical-example", "lesson": "Mock lesson."}],
                "selected": [], "injected_ids": ["historical-example"]}


def local_search_fixture(packet):
    task = Task.model_validate(packet["task"])
    text = "Revenue increased 12% and management revised its financial outlook."
    doc = Document(document_id="fixture", ticker=task.symbol, source_type="news",
                   source_url="https://example.com/fixture", eligible_at=close_available(task.decision_date),
                   pit_level="historical_proxy", dataset_partition="development-v3",
                   raw_hash=digest(text.encode()), format="headline", use_basis="synthetic")
    evidence, = chunk_document(doc, [Block(text, "financial results", "headline")])
    candidate = SimpleNamespace(id=evidence["chunk_id"], payload=evidence, score=1.0)

    class Store:
        revision = 1

        def scan(self, filters):
            return iter([candidate])

        def search(self, query, filters, limit):
            assert query == QUERY and limit == 50
            return [candidate]

    class Reranker:
        def score(self, query, texts):
            assert query == QUERY
            return [1.0] * len(texts), {"milliseconds": 0, "peak_allocated_bytes": 0}

    return Store(), Reranker()


@pytest.mark.parametrize("name,arm", [("basic", "T1"), ("fast_s3", "T2")])
def test_profile_matches_archived_requests_and_decisions(name, arm, tmp_path):
    packet = synthetic_packet()
    store, reranker = local_search_fixture(packet)
    old_client = HistoricalMock()
    old_backend = historical.provider(old_client, TokenBudget(tmp_path / "historical.sqlite"))
    old_backend.set_budget_context(experiment_id="offline", task_id="mock", phase="B2")
    old = historical.predict(arm, packet, old_backend, historical_retrieval.ProductionS3(store, reranker),
                             None, {"retriever": "S3", "context": "C1-segments"})
    client = MockEndpoint()
    new = decision_profiles.predict_profile(name, packet, client=client, ledger=TokenBudget(tmp_path / "v1.sqlite"),
                                            search=ProductionS3(store, reranker) if name == "fast_s3" else None)
    assert old["status"] == "ok"
    assert new["decision"] == old["decision"]
    assert new["verification"] == old["verification"]
    assert client.calls == old_client.calls
    assert new["role_calls"] == 0 and not new["memory"]
    rag_events = [event for event in new["tool_trace"] if event.get("retrieval_trace")]
    assert bool(rag_events) == (name == "fast_s3")
    if rag_events:
        trace = rag_events[0]["retrieval_trace"]
        assert trace["selected_count"] == 1 and trace["context"] == "C1-segments"


def test_full_demo_options_are_explicit(tmp_path):
    packet = synthetic_packet()
    ledger = TokenBudget(tmp_path / "mock.sqlite")
    baseline = decision_profiles.predict_profile("full-demo", packet, client=MockEndpoint(), ledger=ledger)
    assert not baseline["role_calls"] and not baseline["memory"]
    enabled = decision_profiles.predict_profile("full-demo", packet, client=MockEndpoint(), ledger=ledger,
                                                debate=True, memory=MemoryFixture())
    assert enabled["role_calls"] == 2
    assert enabled["memory"]["passed_to_backend"]
    assert enabled["memory"]["injected_ids"] == ["historical-example"]
    assert enabled["errors"] == []


def test_rag_refuses_missing_or_wrong_partition_and_profiles_refuse_holdout(tmp_path):
    ledger = TokenBudget(tmp_path / "mock.sqlite")
    packet = synthetic_packet()
    with pytest.raises(ValueError, match="fast_s3"):
        decision_profiles.predict_profile("fast_s3", packet, client=MockEndpoint(), ledger=ledger)
    store, reranker = local_search_fixture(packet)
    with pytest.raises(ValueError, match="fast_s3"):
        decision_profiles.predict_profile("fast_s3", packet, client=MockEndpoint(), ledger=ledger,
                                          search=ProductionS3(store, reranker, "another-partition"))
    packet["task"]["task_id"] = "v3-holdout-demo"
    with pytest.raises(ValueError, match="Sealed"):
        decision_profiles.predict_profile("basic", packet, client=MockEndpoint(), ledger=ledger)
    assert ledger.attempts() == []


def test_rag_alias_uses_quality_v8_with_mock_searcher(tmp_path):
    from tradingagents_lite.quality_v8 import QualityV8Search

    packet = synthetic_packet()
    task = Task.model_validate(packet["task"])
    text = "Revenue increased 12% and management revised its financial outlook."
    doc = Document(document_id="v8-fixture", ticker=task.symbol, source_type="news",
                   source_url="https://example.com/fixture", eligible_at=close_available(task.decision_date),
                   pit_level="historical_proxy", dataset_partition="development-v3",
                   raw_hash=digest(text.encode()), format="headline", use_basis="synthetic")
    row, = chunk_document(doc, [Block(text, "financial results", "headline")])
    searcher = QualityV8Search(assets=object())
    searcher.search = lambda query, actual_task, *, partition: ([row], {
        "mode": "quality_v8", "candidate_pool": "P4-hybrid/100", "candidate_pages": 1,
        "returned_pages": 1, "reranker_model": "Qwen3-Reranker-0.6B+Pilot-LoRA",
        "max_input_tokens": 20, "return_k": 5,
    })
    client = MockEndpoint()
    result = decision_profiles.predict_profile("rag", packet, client=client,
        ledger=TokenBudget(tmp_path / "v8-mock.sqlite"), search=searcher)
    assert result["profile"] == "quality_v8"
    assert result["errors"] == []
    assert len(client.calls) == 3
    retrieval = [event["retrieval_trace"] for event in result["tool_trace"]
                 if event.get("retrieval_trace")]
    assert retrieval and retrieval[0]["mode"] == "quality_v8"
    assert retrieval[0]["context"] == "C1-segments"
    assert retrieval[0]["selected_count"] == 1

def test_rag_alias_requires_v8_assets_without_fallback(tmp_path, monkeypatch):
    from tradingagents_lite.quality_v8_assets import QualityV8ConfigurationError

    monkeypatch.delenv("TALITE_V8_ASSET_MANIFEST", raising=False)
    with pytest.raises(QualityV8ConfigurationError, match="refusing to fall back"):
        decision_profiles.predict_profile("rag", synthetic_packet(), client=MockEndpoint(),
            ledger=TokenBudget(tmp_path / "no-fallback.sqlite"))


def test_quality_v8_projection_preserves_source_provenance():
    from tradingagents_lite.quality_v8 import QualityV8Search

    source = {"ticker": "Microsoft", "dataset_partition": "financebench_public",
              "version_id": "source-version", "source_type": "10-K", "document_id": "doc-1",
              "raw_hash": "source-hash", "eligible_at": "2026-01-01T00:00:00+00:00"}
    projected = QualityV8Search._task_projection(source, "MSFT", "development-v3")
    assert projected["ticker"] == "MSFT"
    assert projected["dataset_partition"] == "development-v3"
    assert projected["source_company_name"] == "Microsoft"
    assert projected["source_ticker"] == "Microsoft"
    assert projected["source_dataset_partition"] == "financebench_public"
    assert projected["source_version_id"] == "source-version"
    assert projected["version_id"] != "source-version"

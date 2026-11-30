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


@pytest.mark.parametrize("name,arm", [("basic", "T1"), ("rag", "T2")])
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
                                            search=ProductionS3(store, reranker) if name == "rag" else None)
    assert old["status"] == "ok"
    assert new["decision"] == old["decision"]
    assert new["verification"] == old["verification"]
    assert client.calls == old_client.calls
    assert new["role_calls"] == 0 and not new["memory"]
    rag_events = [event for event in new["tool_trace"] if event.get("retrieval_trace")]
    assert bool(rag_events) == (name == "rag")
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
    with pytest.raises(ValueError, match="local S3"):
        decision_profiles.predict_profile("rag", packet, client=MockEndpoint(), ledger=ledger)
    store, reranker = local_search_fixture(packet)
    with pytest.raises(ValueError, match="local S3"):
        decision_profiles.predict_profile("rag", packet, client=MockEndpoint(), ledger=ledger,
                                          search=ProductionS3(store, reranker, "another-partition"))
    packet["task"]["task_id"] = "v3-holdout-demo"
    with pytest.raises(ValueError, match="Sealed"):
        decision_profiles.predict_profile("basic", packet, client=MockEndpoint(), ledger=ledger)
    assert ledger.attempts() == []

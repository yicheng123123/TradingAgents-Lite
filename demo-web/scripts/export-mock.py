"""Generate public synthetic fixtures using only the bundled MockEndpoint and temporary ledgers."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tradingagents_lite import decision_profiles as profiles
from tradingagents_lite.context_selection import _context_words, _render_segments, _selection_segments
from tradingagents_lite.data import close_available
from tradingagents_lite.decision_retrieval import EVIDENCE_BYTES, ProductionS3
from tradingagents_lite.demo import MockEndpoint, synthetic_packet
from tradingagents_lite.documents import Block, Document, chunk_document, digest
from tradingagents_lite.schema import Decision, MarketReport, Proposal, Task
from tradingagents_lite.token_budget import TokenBudget

RELEASE = "3590531e36be1ed59195490f895267f11cc57782"
URL = "https://github.com/yicheng123123/TradingAgents-Lite/blob"
SCENARIOS = (
    ("basic", "basic", False, False, False),
    ("rag", "rag", False, False, False),
    ("memory", "full-demo", True, False, False),
    ("debate", "full-demo", False, True, False),
    ("recovery", "basic", False, False, True),
)
FINANCIAL_TEXT = "Revenue increased 12% and management revised its financial outlook. Synthetic issuer DEMO."


class MockMemory:
    def before(self, task, query):
        return {"context": [{"episode_id": "synthetic-historical-01",
                             "lesson": "Check whether the prior trend survives a volatility increase."}],
                "selected": [], "injected_ids": ["synthetic-historical-01"]}


def mock_search(task):
    document = Document(
        document_id="synthetic-news-01", ticker=task.symbol, source_type="news",
        source_url="https://example.invalid/synthetic-news", eligible_at=close_available(task.decision_date),
        pit_level="historical_proxy", dataset_partition="development-v3",
        raw_hash=digest(FINANCIAL_TEXT.encode()), format="headline", use_basis="synthetic",
    )
    row, = chunk_document(document, [Block(FINANCIAL_TEXT, "financial results", "headline")])
    candidate = SimpleNamespace(id=row["chunk_id"], payload=row, score=1.0)

    class Store:
        revision = 1

        def scan(self, filters):
            return iter([candidate])

        def search(self, query, filters, limit):
            return [candidate]

    class Reranker:
        def score(self, query, texts):
            return [1.0] * len(texts), {"milliseconds": 0, "peak_allocated_bytes": 0}

    return ProductionS3(Store(), Reranker())


def event(node, *, output=None, error=None, elapsed=None):
    return {"node": node, "kind": "node", "tool": None, "error": error,
            "recovery": "not_needed", "retry": 0, "latencyMs": elapsed, "tokens": 0,
            "input": {}, "output": output or {}, "state": {}, "evidenceIds": []}


def export_replays():
    current = []
    BaseClass = profiles.DecisionRuntime

    class CaptureRuntime(BaseClass):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            current.append(self)

        def wrap(self, name, fn, backend):
            wrapped = super().wrap(name, fn, backend)

            def observed(state):
                before = len(backend.call_log)
                out = wrapped(state)
                report = out.get("report") or {}
                output = {key: out[key] for key in ("report", "proposal", "decision", "verification", "debate",
                                                     "memory_trace", "debate_trace") if key in out}
                output["provider_attempts"] = [
                    {key: call[key] for key in ("logical_call", "status", "structured_stage", "structured_repair",
                                                "tool_names", "charged_tokens", "error_code") if key in call}
                    for call in backend.call_log[before:]
                ]
                self.events[-1]["demo_output"] = deepcopy(output)
                self.events[-1]["demo_state"] = {"rounds": out.get("rounds", state.get("rounds", 0)),
                                                 "pending": len(out.get("pending", state.get("pending", []))),
                                                 "errors": out.get("errors", state.get("errors", [])),
                                                 "context_ids": out.get("context_ids", state.get("context_ids", []))}
                if report:
                    self.events[-1]["demo_evidence"] = report["evidence_ids"]
                return out

            return observed

    packet = synthetic_packet()
    task = Task.model_validate(packet["task"])
    out = {}
    with patch.object(profiles, "DecisionRuntime", CaptureRuntime), TemporaryDirectory(prefix="talite-web-mock-") as tmp:
        for key, profile, memory, debate, invalid in SCENARIOS:
            started = perf_counter()
            result = profiles.predict_profile(profile, packet, client=MockEndpoint(malformed=invalid),
                                              ledger=TokenBudget(Path(tmp) / f"{key}.sqlite"),
                                              search=mock_search(task) if profile == "rag" else None,
                                              memory=MockMemory() if memory else None, debate=debate)
            rows = [event("task", output=packet["task"]), event("pit", output={
                "cutoff": close_available(task.decision_date).isoformat(), "eligibleBars": len(packet["bars"]),
            })]
            for row in current.pop().events:
                output = {**row["output_summary"], **row.get("demo_output", {})}
                rows.append({
                    "node": row["node"], "kind": row["kind"], "tool": row["tool_name"],
                    "error": row["error_code"], "recovery": row["recovery_status"], "retry": row["retry_count"],
                    "latencyMs": round(row["latency_ms"], 3), "tokens": row["token_usage"]["charged_tokens"],
                    "input": row["input_summary"], "output": output, "state": row.get("demo_state", {}),
                    "evidenceIds": row.get("demo_evidence", output.get("proposal", {}).get("evidence_ids",
                                       output.get("decision", {}).get("evidence_ids", []))),
                })
            rows.append(event("decision", output=result["decision"]))
            evidence = {evidence_id: ("Synthetic headline · " + FINANCIAL_TEXT if evidence_id.startswith("chunk:")
                                      else "market_indicators · synthetic OHLC bars")
                        for evidence_id in result["decision"]["evidence_ids"]}
            for row in rows:
                for evidence_id in row["evidenceIds"]:
                    evidence.setdefault(evidence_id, FINANCIAL_TEXT if evidence_id.startswith("chunk:")
                                        else "market_indicators · synthetic OHLC bars")
            out[key] = {"events": rows, "decision": result["decision"]["action"].upper(),
                        "latencyMs": round((perf_counter() - started) * 1000, 3),
                        "tokens": result["usage"]["total_tokens_charged"],
                        "attempts": len(result["calls"]), "tools": len(result["tool_trace"]),
                        "evidence": evidence, "errors": result["errors"]}
    future = deepcopy(packet)
    future["bars"][-1]["available_at"] = "2024-02-07T21:00:00+00:00"
    try:
        profiles.unpack_inputs(future, "development-v3")
    except ValueError as exc:
        out["pit"] = {"events": [event("task", output=packet["task"]),
                                 event("pit", output={"cutoff": close_available(task.decision_date).isoformat(),
                                                      "availableAt": future["bars"][-1]["available_at"]},
                                       error=str(exc))],
                      "decision": "REJECTED", "latencyMs": None, "tokens": 0, "attempts": 0,
                      "tools": 0, "evidence": {}, "errors": [str(exc)]}
    else:
        raise RuntimeError("Expected future input to be rejected")
    return out


def context_samples():
    text = ("Consolidated statement of operations (USD millions) for fiscal years 2024 and 2023. "
            "The company prepares annual accounts following standard presentation conventions. "
            + "The facilities section describes the location of operating sites and the schedule of internal maintenance. " * 5
            + "Net operating cash flow 1,280 960. Revenue 4,320 3,940. Capital expenditure (410) (385). "
            "This synthetic company publishes illustrative data for a teaching exercise.")
    tokens = list(re.finditer(r"\S+", text))
    cases = []
    for question in ("What was net operating cash flow in 2024 and 2023?",
                     "What was revenue in 2024 and 2023?",
                     "What was capital expenditure in 2024 and 2023?"):
        options = []
        for item in _selection_segments(question, question, text):
            excerpt, spans = _render_segments(text, item["segments"])
            offsets = [[tokens[a].start(), tokens[b - 1].end()] for a, b in spans]
            size = len(json.dumps({"evidence_id": "chunk:demo-context", "excerpt": excerpt, "token_spans": spans},
                                  ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
            options.append({"excerpt": excerpt, "offsets": offsets, "spans": spans, "bytes": size,
                            "reason": item["selection_reason"]})
        # Include enough ranked candidates to show fitting and omission under several byte budgets.
        cases.append({"question": question, "terms": sorted(set(_context_words(question))), "options": options})
    return {"text": text, "bytes": len(text.encode()), "maxBudget": EVIDENCE_BYTES, "cases": cases}


def provenance(path, definition):
    source = subprocess.check_output(["git", "show", f"{RELEASE}:{path}"], cwd=ROOT)
    return {"path": path, "commit": RELEASE, "sha256": sha256(source).hexdigest(),
            "definition": definition, "type": "synthetic", "url": f"{URL}/{RELEASE}/{path}"}


if __name__ == "__main__":
    fixture = {
        "provenance": provenance("tradingagents_lite/demo.py", "Actual local Mock graph events, "
                                 "synthetic inputs and token receipts; latency varies by local run."),
        "exporterSha256": sha256(Path(__file__).read_bytes()).hexdigest(),
        "realHttpRequests": 0,
        "replays": export_replays(),
        "prices": [{"date": b["day"], "close": b["close"]} for b in synthetic_packet()["bars"]],
        "context": context_samples(),
        "d2": {"momentum": profiles.BUDGET.momentum_threshold, "volatility": profiles.BUDGET.volatility_limit,
               "reservation": TokenBudget.reservation_size(profiles.MAX_PROMPT_BYTES, profiles.BUDGET.max_tokens),
               "calls": 3},
        "schemas": {"market_report": MarketReport.model_json_schema(), "proposal": Proposal.model_json_schema(),
                    "decision": Decision.model_json_schema(), "task": Task.model_json_schema()},
    }
    (ROOT / "demo-web/src/data/mock.json").write_text(json.dumps(fixture, indent=2, ensure_ascii=False) + "\n",
                                                      encoding="utf-8")

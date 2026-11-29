"""Credential-free Mock financial decision demonstration with synthetic prices."""
import argparse
from datetime import date, timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from .data import close_available
from .decision_profiles import MODEL, predict_profile
from .token_budget import TokenBudget


def identities(value):
    if isinstance(value, dict):
        return ([value["evidence_id"]] if "evidence_id" in value else []) + [
            key for item in value.values() for key in identities(item)]
    if isinstance(value, list):
        return [key for item in value for key in identities(item)]
    return []


class MockEndpoint:
    def __init__(self, malformed=False, invalid_citation=False):
        self.malformed=malformed
        self.invalid_citation=invalid_citation
        self.calls=[]
        self.chat=SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **request):
        self.calls.append(request)
        system=request["messages"][0]["content"]
        objects=[]
        for msg in request["messages"][1:]:
            try:
                value=json.loads(msg.get("content") or "")
            except ValueError:
                continue
            objects.append(value)
        messages=SimpleNamespace(tool_calls=[],content="")
        finish="stop"
        if request.get("tools"):
            messages.tool_calls=[SimpleNamespace(id="mock-indicators",type="function",
                        function=SimpleNamespace(name="market_indicators",arguments="{}"))]
            finish="tool_calls"
        elif "Provide an independent argument" in system:
            inputs=objects[-1]
            ids=inputs["report"]["evidence_ids"]
            side=inputs["stance"]
            messages.content=json.dumps({"stance":side,"action":"buy" if side=="bull" else "sell",
                "claims":[{"kind":"inference","statement":"Synthetic workflow test only.","evidence_ids":ids[:1]}]})
        elif "MarketReport" in system or "Market Analyst" in system or "historical task" in system:
            ids=list(dict.fromkeys(key for value in objects for key in identities(value)))
            if self.malformed:
                self.malformed=False
                messages.content="not json"
            elif self.invalid_citation:
                self.invalid_citation=False
                messages.content=json.dumps({"view":"Malformed reference","evidence_ids":["nonexistent-citation"]})
            else:
                messages.content=json.dumps({"view":"Offline mock retrieval and volatility check.",
                                             "evidence_ids":ids[-2:]})
        else:
            ids=objects[0]["report"]["evidence_ids"]
            messages.content=json.dumps({"action":"buy","rationale":"Synthetic workflow test only.","evidence_ids":ids[:1]})
        return SimpleNamespace(id=f"offline-{len(self.calls)}",model=MODEL,
                  choices=[SimpleNamespace(message=messages,finish_reason=finish)],
                  usage=SimpleNamespace(prompt_tokens=160,completion_tokens=30))


def synthetic_packet():
    day = date(2024, 1, 2)
    days = [day + timedelta(days=i) for i in range(31) if (day + timedelta(days=i)).weekday() < 5]
    bars = [{"day": str(t), "open": 100 + i, "high": 102 + i, "low": 99 + i,
             "close": 101 + i, "volume": 1000, "available_at": close_available(t).isoformat()}
            for i, t in enumerate(days)]
    return {"task": {"task_id": "mock-example", "symbol": "DEMO", "decision_date": str(days[-1]),
                     "horizon_sessions": 5},
            "bars": bars, "evidence": [], "xbrl": {"filings": {}, "facts": [], "content_hash": "mock"}}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=("basic", "full-demo"), default="basic",
                        help="For the indexed RAG profile, use predict_profile with local S3 assets.")
    parser.add_argument("--debate", action="store_true", help="Enable conditional D2 in full-demo.")
    args = parser.parse_args(argv)
    if args.debate and args.profile != "full-demo":
        parser.error("--debate requires --profile full-demo")
    with TemporaryDirectory(prefix="talite-demo-") as folder:
        result = predict_profile(args.profile, synthetic_packet(), client=MockEndpoint(),
                                 ledger=TokenBudget(Path(folder) / "mock.sqlite"), debate=args.debate)
    print(json.dumps({"backend": "mock", "profile": args.profile, "real_http_requests": 0,
                      "decision": result["decision"], "errors": result["errors"],
                      "mock_calls": len(result["calls"]), "debate_trace": result["debate_trace"]}, indent=2))
    return 1 if result["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())

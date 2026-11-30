"""Offline integrity and denominator tests for Phase 3.2."""
from datetime import timedelta

import pytest

from test_stage1 import TASK, bars
from tradingagents_lite.data import close_available
from scripts.final_agent_development import MAX_RES, EXPECTED, STRESS, later_than, unique_chunks, validate_packet
from scripts.final_agent_development_report import paired, redacted, summarize, transitions


def row(task, arm, action, alpha, status="ok", evidence=None):
    return {"task_id":task,"arm":arm,"status":status,
        "decision":{"action":action,"evidence_ids":evidence or []},
        "alpha":alpha,"direction_hit":None if action=="hold" else bool(alpha and alpha>0),
        "usage":{"total_tokens_charged":12},"calls":[],"tool_trace":[],
        "verification":{"passed":True},"agent_trace":[],"errors":[],"latency_seconds":1.0}


def test_summary_keeps_failed_predictions_in_scheduled_denominator():
    data=[row("a","T1","buy",0.1),row("b","T1","hold",0.0,status="failed")]
    got=summarize(data,planned=3)
    assert got["observed_n"]==2 and got["completed_n"]==1
    assert got["failed_n"]==2 and got["completion_rate"]==pytest.approx(1/3)
    assert got["nonhold_coverage"]==pytest.approx(1/3)
    assert got["alpha_denominator"]==1
    assert got["mean_tokens_per_planned_task"]==pytest.approx(8)


def test_paired_time_block_bootstrap_is_reproducible_and_keeps_planned_n():
    rows={}
    for task, delta in (("a",0.2),("b",-0.1),("c",0.3)):
        rows[f"T1:{task}"]=row(task,"T1","buy",0.1)
        rows[f"T0:{task}"]=row(task,"T0","buy",0.1-delta)
    blocks={"a":1,"b":2,"c":20}
    rows["T1:missing"]=row("missing","T1","hold",None,status="failed")
    rows["T0:missing"]=row("missing","T0","hold",None,status="failed")
    first=paired(rows,"T1","T0",["a","b","c","missing"],blocks)
    second=paired(rows,"T1","T0",["a","b","c","missing"],blocks)
    assert first["planned_denominator"]==4
    assert first["common_successful_tasks"]==3 and first["excluded_tasks"]==1
    assert first["bootstrap_95_ci"]==second["bootstrap_95_ci"]
    assert first["paired_deltas"]==second["paired_deltas"]


def test_paired_interval_is_not_estimated_from_one_calendar_block():
    rows={}
    for task in ("a","b"):
        rows[f"T1:{task}"]=row(task,"T1","buy",0.1)
        rows[f"T0:{task}"]=row(task,"T0","buy",0.0)
    result=paired(rows,"T1","T0",["a","b"],{"a":2,"b":5})
    assert result["time_blocks"]==1
    assert result["bootstrap_95_ci"] is None


def test_action_transition_matrix_orientation_and_full_denominator():
    rows={}
    for task,left,right in (("a","hold","buy"),("b","buy","hold"),("c","sell","buy")):
        rows[f"T1:{task}"]=row(task,"T1",left,0.1)
        rows[f"T2:{task}"]=row(task,"T2",right,0.2)
    rows["T1:d"]=row("d","T1","hold",None,status="failed")
    rows["T2:d"]=row("d","T2","hold",None,status="failed")
    out=transitions(rows,["a","b","c","d"])
    matrix=out["matrix_rows_T1_columns_T2"]
    assert out["planned_denominator"]==4
    assert matrix["hold"]["buy"]==1 and matrix["buy"]["hold"]==1
    assert matrix["sell"]["buy"]==1
    assert out["hold_to_nonhold"]==1 and out["nonhold_to_hold"]==1


def test_prediction_export_redacts_task_ticker_and_evidence_ids():
    source=row("v3-development-SECRET","T2","buy",0.2,evidence=["chunk:private-id"])
    source["ticker"]="SECRET"
    item,=redacted({"T2:v3-development-SECRET":source},{"T2:v3-development-SECRET":"new"})
    assert "task_id" not in item and "ticker" not in item
    assert "v3-development-SECRET" not in str(item)
    assert "private-id" not in str(item)
    assert len(item["task_hash"])==24


def packet():
    return {"task":TASK.model_dump(mode="json"),
        "bars":[b.model_dump(mode="json") for b in bars() if b.day<=TASK.decision_date],
        "evidence":[],"xbrl":{"filings":{},"facts":[],"content_hash":""}}


def test_packet_rejects_future_market_bar():
    p=packet()
    future=TASK.decision_date+timedelta(days=1)
    bar=dict(p["bars"][-1]); bar["day"]=future.isoformat()
    bar["available_at"]=close_available(future).isoformat()
    with pytest.raises(ValueError,match="Forbidden future market data"):
        validate_packet({**p,"bars":[*p["bars"],bar]})


def test_packet_rejects_future_or_wrong_ticker_evidence():
    p=packet()
    future=TASK.decision_date+timedelta(days=1)
    evidence={"ticker":TASK.symbol,"source_type":"news","eligible_at":close_available(future).isoformat(),
        "ingested_at":close_available(future).isoformat(),"availability_basis":"test fixture",
        "pit_level":"historical_proxy","source_url":"https://example.test/doc",
        "document_id":"doc","content_hash":"0"*64,"excerpt":"Historical results."}
    with pytest.raises(ValueError,match="Forbidden evidence outside packet scope"):
        validate_packet({**p,"evidence":[evidence]})
    evidence["ticker"]="WRONG"
    evidence["eligible_at"]=close_available(TASK.decision_date).isoformat()
    with pytest.raises(ValueError,match="Forbidden evidence outside packet scope"):
        validate_packet({**p,"evidence":[evidence]})


def test_child_budget_stress_includes_largest_single_request():
    assert MAX_RES>0
    assert STRESS==2*EXPECTED+MAX_RES
    assert STRESS==1_572_350

def test_shared_chunk_ids_are_deduplicated_only_when_payloads_match():
    row={"chunk_id":"shared","text":"same"}
    unique,duplicates=unique_chunks([row,dict(row)])
    assert unique=={"shared":row}
    assert duplicates==1


def test_shared_chunk_id_with_changed_payload_is_rejected():
    with pytest.raises(ValueError,match="Conflicting payload"):
        unique_chunks([{"chunk_id":"shared","text":"old"},{"chunk_id":"shared","text":"changed"}])

def test_pit_comparison_uses_instants_across_timezone_offsets():
    cutoff=close_available(TASK.decision_date)
    assert later_than(cutoff.isoformat(),cutoff) is False
    assert later_than((cutoff+timedelta(microseconds=1)).isoformat(),cutoff) is True

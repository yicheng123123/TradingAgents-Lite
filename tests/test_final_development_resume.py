"""Offline checks for the single permitted Development timeout recovery."""
import json
import sqlite3

import pytest

from scripts import final_agent_development_resume as resume
from scripts.final_agent_development_report import redacted, summarize
from tradingagents_lite.token_budget import TokenBudget


def terminal(cell, fault=None):
    arm, task = cell.split(":")
    return {"arm": arm, "task_id": task, "status": "failed" if fault else "ok",
            "system_fault": fault, "decision": {"action": "hold"}}


def raw(cell, row):
    return cell, json.dumps(row), resume.ORIGINAL, "new"


def test_timeout_unknown_usage_uses_full_reservation(tmp_path):
    budget = TokenBudget(tmp_path / "budget.sqlite")
    attempt_id, _ = budget.reserve(experiment_id="local", task_id="mock", phase="B2", model="mock",
                             logical_call=1, attempt_number=1, request_sha256="hash",
                             request_bytes=7771, max_output_tokens=768)
    budget.settle_unknown(attempt_id, error_code="timeout", status="failed")
    receipt, = budget.attempts(experiment_id="local")
    assert receipt["charged_tokens"] == receipt["reservation_tokens"] == 9435
    assert receipt["usage_missing"] == 1 and receipt["usage_known"] == 0
    assert receipt["status"] == "failed"


def test_original_timeout_blocks_without_exact_authorization():
    cell = resume.TIMEOUT_CELL
    row = terminal(cell, "timeout")
    with pytest.raises(ValueError, match="Unresolved system fault"):
        resume.reconcile([raw(cell, row)], [], {"timeout_row_sha256": "different"})
    rows, _, _ = resume.reconcile([raw(cell, row)], [], {"timeout_row_sha256": resume.base.fp(row)})
    assert rows[cell]["status"] == "failed"


def test_mismatched_ledger_blocks_recovery():
    row = terminal("T1:a")
    row["calls"] = [{"attempt": 1, "logical_call": 1, "request_sha256": "abc",
                     "reserved_tokens": 10, "charged_tokens": 5, "actual_model": resume.base.MODEL}]
    with pytest.raises(ValueError, match="receipts differ"):
        resume.reconcile([raw("T1:a", row)], [], {})


def test_progress_executes_only_unstarted_and_protects_failed_checkpoint(monkeypatch):
    checkpoint = raw(resume.TIMEOUT_CELL, terminal(resume.TIMEOUT_CELL, "timeout"))
    monkeypatch.setattr(resume, "RECEIPTS", resume.base.fp([]))
    freeze = {"initial_rows": {resume.TIMEOUT_CELL: resume.base.fp(checkpoint)},
              "initial_receipt_last_id": 0, "remaining_order": ["T1:a", "T2:a"]}
    done = raw("T1:a", terminal("T1:a"))
    assert resume.verify_progress([checkpoint, done], [], freeze) == ["T2:a"]
    with pytest.raises(ValueError, match="original checkpoint changed"):
        resume.verify_progress([raw(resume.TIMEOUT_CELL, terminal(resume.TIMEOUT_CELL))], [], freeze)
    with pytest.raises(ValueError, match="order differs"):
        resume.verify_progress([checkpoint, raw("T2:a", terminal("T2:a"))], [], freeze)


def test_second_mock_timeout_is_persisted_and_stops(tmp_path):
    with sqlite3.connect(":memory:") as db:
        db.execute("CREATE TABLE cells(name TEXT PRIMARY KEY,row TEXT,frozen_hash TEXT,origin TEXT)")
        db.execute("INSERT INTO cells VALUES (?,?,?,?)", raw("T1:old", terminal("T1:old")))
        called = []

        def mock_predict(cell):
            called.append(cell)
            return terminal(cell, "timeout")

        stop = tmp_path / "r1-stop.json"
        with pytest.raises(ValueError, match="System fault: timeout"):
            resume.run_remaining(db, ["T1:new", "T2:new"], mock_predict, lambda: None, stop)
        assert called == ["T1:new"]
        assert resume.base.load(stop)["cell"] == "T1:new"
        assert json.loads(db.execute("SELECT row FROM cells WHERE name='T1:new'").fetchone()[0])["status"] == "failed"
        with pytest.raises(ValueError, match="already terminal"):
            resume.run_remaining(db, ["T1:old"], mock_predict, lambda: None, stop)
        assert called == ["T1:new"]


def test_authorization_is_required(monkeypatch, tmp_path):
    monkeypatch.setattr(resume.base, "OUT", tmp_path)
    monkeypatch.setattr(resume, "original_inputs", lambda: None)
    with pytest.raises(ValueError, match="No valid R1 authorization"):
        resume.load_authorization()


def test_incomplete_schedule_cannot_seal_or_settle(monkeypatch, tmp_path):
    with pytest.raises(ValueError, match="incomplete schedule"):
        resume.all_terminal({"T1:a": terminal("T1:a")}, {"T1:a": "new"}, ["T2:a"])
    monkeypatch.setattr(resume.base, "OUT", tmp_path)
    with pytest.raises(ValueError, match="prediction seal missing"):
        resume.settle()


def test_failed_action_is_excluded_and_reliability_retains_it():
    row = terminal("T1:a", "timeout")
    summary = summarize([row], 1)
    assert summary["actions"]["hold"] == 0
    assert summary["failed_n"] == 1 and summary["failure_rate"] == 1
    assert redacted({"T1:a": row}, {"T1:a": "new"})[0]["action"] is None


def test_budget_migration_only_appends_event():
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.execute("CREATE TABLE token_attempts(experiment_id,phase,charged_tokens,status)")
    db.execute("CREATE TABLE budget_migrations(migration_id PRIMARY KEY,applied_at_utc,reason,"
               "source_commit,freeze_sha256,configuration_fingerprint,details_json)")
    historical = [(resume.base.EXP, "B2", 137134, "failed"), ("pilot", "B2", 616009, "succeeded")]
    db.executemany("INSERT INTO token_attempts VALUES (?,?,?,?)", historical)
    prior = {"after":{"allocation":{"global_limit":15000000,"phase_limits":resume.base.PHASES,"pilot_limit":900000}}}
    db.execute("INSERT INTO budget_migrations VALUES (?,?,?,?,?,?,?)",
               ("phase-3.1-pilot-budget-reallocation-2026-11-29", "", "", "", "", "", json.dumps(prior)))
    db.commit()
    before = [tuple(row) for row in db.execute("SELECT * FROM token_attempts")]
    first = resume.migrate(db)
    assert resume.migrate(db) == first
    assert [tuple(row) for row in db.execute("SELECT * FROM token_attempts")] == before
    assert first["after"]["child_remaining"] == 1662866
    assert first["after"]["B2_remaining"] == 1746857


def test_original_runner_and_freeze_fingerprints():
    freeze, _ = resume.original_inputs() if (resume.base.WORK / "system-stop.json").exists() else (
        resume.base.load(resume.base.OUT / "freeze.json"), None)
    assert resume.base.sha256(resume.base.OUT / "freeze.json") == resume.ORIGINAL
    assert resume.base.sha256(resume.Path(resume.base.__file__)) == freeze["runner_sha256"]

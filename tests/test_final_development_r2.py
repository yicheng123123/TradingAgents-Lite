"""R2 policy tests with local mock transport and temporary ledger only."""
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from scripts import final_agent_development_r2 as r2


def failed_timeout(cell, token_budget):
    request = Mock(side_effect=TimeoutError("mock timeout"))
    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=request)))
    backend = r2.timeout_guard(r2.base.run.provider(client, token_budget))
    backend.set_budget_context(experiment_id=r2.base.EXP, task_id=cell, phase="B2")
    for _ in range(2):
        with pytest.raises(r2.ModelCallError, match="timeout"):
            backend._call([{"role": "user", "content": "mock"}], [])
    assert request.call_count == 1
    arm, task = cell.split(":")
    return {"arm": arm, "task_id": task, "status": "failed", "system_fault": "timeout",
            "calls": backend.call_log, "errors": [{"stage": "model", "code": "timeout"}],
            "decision": {"action": "hold"}}


def raw(cell, row):
    return (cell, json.dumps(row), r2.r1.ORIGINAL, "new")


def dispatch(faults, *, already=(), budget=True):
    order = [f"T1:{idx}" for idx in range(len(faults))]
    terminal = list(already)
    called = []
    events = {cell: {"request_sha256": cell, "id": idx, "reservation_tokens": 10, "charged_tokens": 10}
              for idx, (cell, fault) in enumerate(zip(order, faults, strict=True)) if fault == "timeout"}

    def boundary():
        _, threshold = r2.timeout_events(terminal, events)
        return {"remaining": order[len(terminal):], "budget": {"passes": budget}, "threshold": threshold}

    def predict(cell):
        called.append(cell)
        fault = faults[order.index(cell)]
        if fault == "auth":
            raise RuntimeError("auth")
        return {"arm": "T1", "task_id": cell.split(":")[1], "status": "failed" if fault else "ok"}

    def save(cell, _):
        terminal.append(cell)

    return lambda: r2.run_pending(boundary, predict, save), called, terminal


def test_single_timeout_continues_to_next_cell():
    run, calls, terminal = dispatch(["timeout", None])
    run()
    assert calls == terminal == ["T1:0", "T1:1"]


def test_unknown_transport_usage_is_fully_charged_and_no_second_call(tmp_path):
    ledger = r2.base.TokenBudget(tmp_path / "ledger.sqlite")
    row = failed_timeout("T1:x", ledger)
    result = ledger.attempts(experiment_id=r2.base.EXP)
    assert len(row["calls"]) == len(result) == 1
    assert result[0]["usage_missing"] == 1 and result[0]["usage_known"] == 0
    assert result[0]["charged_tokens"] == result[0]["reservation_tokens"] > 0


def test_terminal_failure_is_not_retried_after_interruption():
    run, calls, terminal = dispatch(["timeout", None], already=["T1:0"])
    run()
    assert calls == ["T1:1"] and terminal == ["T1:0", "T1:1"]


@pytest.mark.parametrize(("faults", "called_n"), [
    (["timeout", "timeout", "timeout", None], 3),
    (["timeout", None, "timeout", None, "timeout", None, "timeout", None, "timeout", None], 9),
])
def test_timeout_threshold_stops_without_next_call(faults, called_n):
    run, calls, terminal = dispatch(faults)
    with pytest.raises(ValueError, match="timeout threshold"):
        run()
    assert len(calls) == len(terminal) == called_n


def test_authentication_failure_stops_before_next_task():
    run, calls, terminal = dispatch(["auth", None])
    with pytest.raises(RuntimeError, match="auth"):
        run()
    assert calls == ["T1:0"] and terminal == []


def test_unmatched_receipt_blocks_timeout_recovery(tmp_path):
    ledger = r2.base.TokenBudget(tmp_path / "ledger.sqlite")
    row = failed_timeout("T1:x", ledger)
    attempts = ledger.attempts(experiment_id=r2.base.EXP)
    attempts[0]["request_sha256"] = "other"
    with pytest.raises(ValueError, match="ledger receipts differ"):
        r2.reconcile([raw("T1:x", row)], attempts, {}, {"T1:x"})


def test_remaining_budget_shrinks_by_twice_fixed_pilot_means():
    balance = {"child_remaining": 1571048, "B2_remaining": 1655039, "global_remaining": 13536700}
    order = [f"T1:{i}" for i in range(20)] + [f"T2:{i}" for i in range(60)]
    first = r2.budget_record(order, balance)
    assert first["expected"] == "547611.00" and first["required"] == "1108886.00"
    assert r2.budget_record(order[1:], balance)["required"] == "1097299.40"


def test_budget_below_required_stops_before_call():
    run, calls, _ = dispatch([None], budget=False)
    with pytest.raises(ValueError, match="Insufficient remaining-work budget"):
        run()
    assert calls == []


def test_successful_checkpoint_is_skipped_after_interruption():
    run, calls, terminal = dispatch([None, None, None], already=["T1:0", "T1:1"])
    run()
    assert calls == ["T1:2"] and len(terminal) == 3


def test_incomplete_checkpoint_cannot_seal_or_settle(tmp_path, monkeypatch):
    monkeypatch.setattr(r2.base, "OUT", tmp_path)
    monkeypatch.setattr(r2.base, "WORK", tmp_path)
    monkeypatch.setattr(r2, "load_authorization", lambda: ({}, {}, {}))
    monkeypatch.setattr(r2, "verified_state", lambda *_: {"rows": {}, "origins": {}, "remaining": ["T1:x"]})
    with pytest.raises(ValueError, match="incomplete"):
        r2.seal()
    with pytest.raises(ValueError, match="without the seal"):
        r2.settle()


def test_only_exact_authorized_timeout_can_enter_final_audit(tmp_path, monkeypatch):
    ledger = r2.base.TokenBudget(tmp_path / "ledger.sqlite")
    cell = "T1:x"
    row = failed_timeout(cell, ledger)
    attempts = ledger.attempts(experiment_id=r2.base.EXP)
    with pytest.raises(ValueError, match="Unresolved system fault"):
        r2.reconcile([raw(cell, row)], attempts, {}, set())
    historical = {cell: {"row_sha256": r2.base.fp(row), "ledger_receipt": attempts[0]}}
    rows, origins, _, receipt = r2.reconcile([raw(cell, row)], attempts, historical, set())
    for arm, count in (("T0", 80), ("T1", 79), ("T2", 80)):
        for index in range(count):
            name = f"{arm}:{index}"
            rows[name] = {"status": "ok"}
            origins[name] = "pilot_reuse" if index < 20 else "new"
    r2.r1.all_terminal(rows, origins, [])
    monkeypatch.setattr(r2.base, "OUT", tmp_path)
    (tmp_path / r2.FREEZE).write_text("{}")
    sealed = r2.seal_value({"rows":rows, "origins":origins, "receipt":receipt})
    assert sealed["status_counts"] == {"ok":239, "failed":1}
    assert sealed["timeout_failed_rows"] == 1

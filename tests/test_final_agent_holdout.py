import os
from pathlib import Path
import subprocess
import sys

import pytest

from scripts import final_agent_holdout as h
from scripts import final_agent_holdout_report as report


def test_remaining_budget_matches_preregistered_arithmetic():
    cells = [f"{arm}:{i}" for arm in h.d.ARMS for i in range(100)]
    limits = {"global_remaining": 15_000_000, "B3_remaining": 4_000_000, "child_remaining": 3_000_000}
    assert h.admission(cells, limits)["required_tokens"] == "2641844.0000"
    limits["child_remaining"] = 100
    assert not h.admission(cells, limits)["passes"]


def test_linux_worker_really_denies_local_scoring_and_other_tasks(tmp_path):
    allowed = tmp_path / "this-task"
    allowed.mkdir()
    (allowed / "packet").write_text("safe")
    denied = tmp_path / "future"
    denied.write_text("private returns")
    code = """
import sys
from pathlib import Path
from scripts.final_agent_holdout_isolation import isolate, require_denied
folder, private = map(Path, sys.argv[1:])
isolate([folder])
assert (folder / 'packet').read_text() == 'safe'
require_denied(private)
"""
    subprocess.run([sys.executable, "-c", code, str(allowed), str(denied)], check=True)


def test_token_broker_blocks_wrong_task_and_settles_timeout(tmp_path):
    budget = h.base.TokenBudget(tmp_path / "local.sqlite", phase_limits=h.base.PHASES, experiment_limit=h.LIMIT)
    broker = h.BudgetBroker(budget, "H1:x")
    kwargs = {"experiment_id": h.d.EXP, "phase":"B3", "task_id":"H1:y", "model":h.base.MODEL,
              "attempt_number":1, "max_output_tokens":768, "request_bytes":500, "logical_call":1,
              "request_sha256":"test"}
    with pytest.raises(ValueError, match="reservation scope"):
        broker.dispatch("reserve", (), kwargs)
    kwargs["task_id"] = "H1:x"
    id_, reserve = broker.dispatch("reserve", (), kwargs)
    assert broker.dispatch("settle_unknown", (id_,), {"error_code":"timeout", "status":"failed"}) == reserve
    assert not broker.open
    assert budget.attempts()[0]["usage_missing"] == 1


def test_pit_and_incomplete_settlement_rejected(tmp_path, monkeypatch):
    monkeypatch.setattr(h.d, "OUT", tmp_path)
    with pytest.raises(ValueError, match="sealed"):
        report.settlement_inputs()
    with pytest.raises(ValueError, match="order"):
        h.reconcile([("H0:b",'{"task_id":"b","arm":"H0","status":"ok","calls":[]}',"freeze")],
                     [], ["H0:a","H0:b"], "freeze")


def test_reliable_positive_requires_all_frozen_criteria():
    group = {"completed_n":100,"citation_task_validity":1,"pit_violation_tasks":0,"nonhold_coverage":0.5,
             "mean_tokens_per_planned_task":5000,"p95_latency_seconds":12}
    groups = {"H0":group, "H1":group, "H2":{**group, "mean_tokens_per_planned_task":6000}}
    pairs = {"H2-H1":{"common_successful_tasks":98,"mean_alpha_difference":.002,"bootstrap_95_ci":[-.002,.006]}}
    assert report.select(groups,pairs)["default"] == "H1"
    pairs["H2-H1"]["bootstrap_95_ci"] = [.001,.006]
    assert report.select(groups,pairs)["default"] == "H2"


def test_source_locators_use_numeric_html_blocks():
    assert h.d.ordered_locators(["html:64", 32], ["html:108", 5])
    assert not h.d.ordered_locators(["html:108", 5], ["html:64", 32])
    assert not h.d.ordered_locators(["html:8", 32], ["html:8", 5])
    assert h.d.ordered_locators(["headline", 0], ["headline", 5])

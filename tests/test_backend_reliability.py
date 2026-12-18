import hashlib
from dataclasses import replace
from uuid import uuid4

import pytest

from tradingagents_lite.service.config import Settings
from tradingagents_lite.service.contracts import TaskCreate
from tradingagents_lite.service.repository import Repository, ServiceError
from tradingagents_lite.service.cases import Cases


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now

    def advance(self, sec):
        self.now += sec


@pytest.fixture
def state(tmp_path):
    settings = replace(Settings(),database=tmp_path/"live.sqlite",lease=10)
    clock = Clock()
    repo = Repository(settings,clock=clock)
    repo.init()
    return repo, clock


def create(repo, engine="deterministic"):
    return repo.create("owner",uuid4().hex,TaskCreate(case_id="mock-basic",profile="basic",engine=engine),
                       Cases(None).public("mock-basic"),"test")[0]["id"]


def test_outbox_reoffers_after_lost_publish_and_fences_previous_worker(state):
    repo, clock = state
    id = create(repo)
    assert repo.due() == [(id,1)]
    repo.published(id,1)
    assert not repo.due()
    clock.advance(30)
    assert repo.due() == [(id,1)]
    before = repo.claim(id,1,"first")
    assert before and not repo.claim(id,1,"duplicate")
    clock.advance(12)
    assert repo.sweep()==1
    assert not repo.append(before,"node_started",{})
    clock.advance(5)
    assert repo.due() == [(id,2)]
    assert not repo.claim(id,1,"old-delivery")
    after = repo.claim(id,2,"second")
    assert after and not repo.finish(before,result={"old":True})
    assert repo.finish(after,result={"new":True})
    assert repo.result("owner",id)=={"new":True}
    events, terminal, seq = repo.events("owner",id,0)
    assert terminal and seq == len(events)
    assert [x["type"] for x in events].count("task_completed")==1


def test_committed_checkpoint_finishes_with_no_second_graph(state):
    repo, clock = state
    id = create(repo)
    claim = repo.claim(id,1,"first")
    result = {"result":"validated"}
    assert repo.checkpoint(claim,"RESULT_READY",result)
    clock.advance(12)
    repo.sweep()
    assert repo.result("owner",id)==result
    assert not repo.claim(id,1,"second")


@pytest.mark.parametrize("cancel_first", [True,False])
def test_cancel_completion_order(state,cancel_first):
    repo,_ = state
    id=create(repo)
    claim=repo.claim(id,1,"worker")
    if cancel_first:
        assert repo.cancel("owner",id)["status"]=="CANCEL_REQUESTED"
    assert repo.finish(claim,result={"result":True})
    assert repo.get("owner",id)["status"]==("CANCELLED" if cancel_first else "SUCCEEDED")
    if not cancel_first:
        with pytest.raises(ServiceError,match="task_terminal"):
            repo.cancel("owner",id)


def test_unknown_remote_is_never_requeued(state):
    repo,clock=state
    id=create(repo,"glm")
    assert repo.claim(id,1,"hypothetical-provider")
    clock.advance(12)
    repo.sweep()
    row=repo.get("owner",id)
    assert row["status"]=="FAILED" and row["execution_certainty"]=="unknown"
    assert not repo.due()


def test_atomic_idempotency_with_competing_submissions(state):
    from concurrent.futures import ThreadPoolExecutor
    repo,_=state
    body=TaskCreate(case_id="mock-basic",profile="basic")
    with ThreadPoolExecutor(max_workers=8) as pool:
        rows=list(pool.map(lambda _:repo.create("owner","consistent-key",body,Cases(None).public("mock-basic"),"test"),
                           range(20)))
    assert sum(created for _,created in rows)==1
    assert len({row["id"] for row,_ in rows})==1
    assert len(repo.due())==1


def test_budget_settlement_remains_conservative(state):
    from tradingagents_lite.token_budget import TokenBudget, TokenBudgetExceeded
    repo,_ = state
    ledger = TokenBudget(repo.settings.database, global_limit=1500, phase_limits={"B2":1500},
                         experiment_limit=1500)
    options = dict(experiment_id="task", task_id="task", phase="B2", model="mock",
                   logical_call=1, attempt_number=1,request_sha256=hashlib.sha256(b"input").hexdigest(),
                   request_bytes=100,max_output_tokens=500)
    id, reserved = ledger.reserve(**options)
    assert ledger.settle_unknown(id,error_code="timeout") == reserved
    try:
        ledger.reserve(**{**options,"logical_call":2,"max_output_tokens":1600})
    except TokenBudgetExceeded:
        pass
    else:
        pytest.fail("budget should reject further oversized reservations")
    assert ledger.attempts()[0]["usage_known"] == 0

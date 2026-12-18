"""Local Redis integration; set TALITE_TEST_REDIS to opt in."""
import hashlib
import json
import os
import subprocess
import sys
from dataclasses import replace
from time import monotonic, sleep
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from redis import Redis

from tradingagents_lite.service.api import create_app
from tradingagents_lite.service.config import Settings


@pytest.mark.skipif(not os.getenv("TALITE_TEST_REDIS"), reason="requires isolated local Redis")
def test_live_worker_sse_result_and_replay(tmp_path):
    token = "test-bearer-0000000000000000"
    ns = "test-"+uuid4().hex
    url = os.environ["TALITE_TEST_REDIS"]
    db = tmp_path/"live.sqlite"
    settings = replace(Settings(), database=db, redis_url=url, namespace=ns,
                       principals={hashlib.sha256(token.encode()).hexdigest():"test"})
    app = create_app(settings)
    with TestClient(app) as client:
        with subprocess.Popen([sys.executable, "-m", "tradingagents_lite.service.worker"],
                              env={**os.environ,"TALITE_LIVE_DB":str(db),"TALITE_REDIS_URL":url,
                                   "TALITE_NAMESPACE":ns}) as worker:
            try:
                start = monotonic()
                while not client.get("/api/v1/health?check=ready").is_success:
                    assert worker.poll() is None and monotonic()-start < 20
                    sleep(.1)
                head = {"Authorization":f"Bearer {token}","Idempotency-Key":"worker-integration-key"}
                row=client.post("/api/v1/tasks",headers=head,json={"case_id":"mock-basic","profile":"basic"})
                assert row.status_code == 202, row.text
                route=row.headers["Location"]
                with Redis.from_url(url) as redis:
                    task_id = row.json()["id"]
                    redis.xadd(ns+":tasks",{"task_id":task_id,"generation":1})
                    redis.xadd(ns+":tasks",{"task_id":task_id,"generation":1})
                while client.get(route,headers=head).json()["status"] not in {"SUCCEEDED","FAILED"}:
                    assert monotonic()-start < 25
                    sleep(.1)
                result=client.get(route+"/result",headers=head)
                assert result.status_code == 200, client.get(route,headers=head).text
                assert result.json()["usage"]["provider_attempts"] == 0
                events=client.get(route+"/events",headers=head)
                data=[json.loads(line[6:]) for line in events.text.splitlines() if line.startswith("data: ")]
                assert [x["seq"] for x in data] == list(range(1,len(data)+1))
                assert [x["type"] for x in data].count("task_started")==1
                assert data[-1]["type"]=="task_completed"
                assert {"node_started","tool_called","token_usage"} <= {x["type"] for x in data}
                since=client.get(route+"/events",headers={**head,"Last-Event-ID":str(data[-2]["seq"])})
                assert since.text.count("event: ")==1 and "task_completed" in since.text
            finally:
                worker.terminate()
                worker.wait(timeout=15)

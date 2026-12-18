import hashlib
from dataclasses import replace

from fastapi.testclient import TestClient

from tradingagents_lite.service.api import create_app
from tradingagents_lite.service.config import Settings
from tradingagents_lite.service.repository import Repository


class Bus:
    def __init__(self):
        self.calls = 0

    async def relay(self, _repo):
        import asyncio
        await asyncio.Future()

    async def close(self):
        pass

    async def available(self):
        return True

    async def admit(self, owner, limit):
        self.calls += 1
        return True

    async def wake(self, id):
        pass


def test_task_contract_history_and_cancel(tmp_path):
    a, b = "test-secret-owner-a", "test-secret-owner-b"
    settings = replace(Settings(), database=tmp_path/"db.sqlite",
                       principals={hashlib.sha256(v.encode()).hexdigest():v for v in (a,b)})
    repo = Repository(settings)
    bus = Bus()
    with TestClient(create_app(settings, bus=bus, repo=repo)) as client:
        repo.heartbeat("agent", {"profiles": {}})
        route = "/api/v1/tasks"
        head = {"Authorization": f"Bearer {a}", "Idempotency-Key": "same-request-0001"}
        assert client.get(route).status_code == 401
        body = {"case_id":"mock-basic","profile":"basic"}
        assert client.post(route, headers=head,json={**body,"engine":"glm"}).status_code == 403
        assert client.post(route, headers=head,json={**body,"retrieval_profile":"quality_v8"}).status_code == 422
        first = client.post(route, headers=head,json=body)
        assert first.status_code == 202, first.text
        row = first.json()
        id = row["id"]
        replay = client.post(route, headers=head,json=body)
        assert replay.status_code == 200 and replay.json()["id"] == id
        assert bus.calls == 1
        assert client.post(route, headers=head,json={**body,"case_id":"other"}).status_code == 409
        detail = route+"/"+id
        assert client.get(detail, headers={"Authorization": f"Bearer {b}"}).status_code == 404
        assert client.get(route,headers=head).json()["items"][0]["id"] == id
        assert client.get(detail+"/result",headers=head).status_code == 409
        assert client.post(detail+"/cancel",headers=head).json()["status"] == "CANCELLED"
        assert client.post(detail+"/cancel",headers=head).status_code == 200
        assert client.get("/docs").status_code == 200
        assert client.get("/api/v1/openapi.json").status_code == 200

"""Run registered inputs through the real financial graph with an in-process Mock endpoint."""
import asyncio
from contextlib import suppress
import hashlib
import json
import logging
from time import time
from types import SimpleNamespace
from uuid import uuid4

from redis.exceptions import RedisError

from ..decision_profiles import predict_profile
from ..demo import MockEndpoint, identities
from ..token_budget import TokenBudget
from .bus import RedisBus
from .cases import Cases
from .config import Settings
from .contracts import Usage
from .repository import Repository, ServiceError, encode, utc

LOG = logging.getLogger(__name__)


class TaskInterrupted(RuntimeError):
    pass


class ServiceMock(MockEndpoint):
    """Reports references that were actually delivered. No network client exists."""

    def create(self, **request):
        reply = super().create(**request)
        messages = request["messages"]
        model_reply = reply.choices[0].message
        if model_reply.content:
            value = json.loads(model_reply.content)
            if "view" in value:
                pieces = []
                for message in messages[1:]:
                    with suppress(ValueError, TypeError):
                        pieces += identities(json.loads(message.get("content") or ""))
                retrieved = list(dict.fromkeys(key for key in pieces if key.startswith("chunk:")))
                if retrieved:
                    value["evidence_ids"] = list(dict.fromkeys([*retrieved, *value["evidence_ids"]]))[:4]
                    value["view"] = "Mock Analyst selected filing evidence from this Live retrieval."
                    model_reply.content = json.dumps(value)
        return reply


class GraphRunner:
    def __init__(self, settings: Settings, repo: Repository, cases: Cases):
        self.settings, self.repo, self.cases = settings, repo, cases
        self.retrieval = None
        self.profile_failure = None
        if cases.corpus and settings.asset_root:
            try:
                from .live_retrieval import LiveIndex
                self.retrieval = LiveIndex(settings, cases)
            except (OSError, ValueError, ImportError, RuntimeError) as exc:
                self.profile_failure = type(exc).__name__
                LOG.error("Live retrieval initialization failed: %s", self.profile_failure)

    def profiles(self):
        if self.retrieval:
            return self.retrieval.profiles()
        return {id: {"ready": False, "reason_code": "live_index_unavailable"}
                for id in ("fast_s3","quality_v8")}

    def run(self, claim, notify):
        engine = claim.request["engine"]
        retrieval_profile = claim.request["retrieval_profile"]
        case_id = claim.request["case_id"]
        if engine != "deterministic":
            raise ServiceError(403, "engine_disabled")
        if self.cases.public(case_id) != claim.case:
            raise ServiceError(409, "configuration_changed")
        packet = self.cases.packet(case_id)
        if not self.repo.checkpoint(claim, "INPUT_FROZEN", {
            "packet_sha256": hashlib.sha256(encode(packet).encode()).hexdigest(), "case_id": case_id,
            "retrieval_profile": retrieval_profile,
        }):
            raise TaskInterrupted()

        def observe(kind, payload):
            if not self.repo.append(claim, kind, payload):
                raise TaskInterrupted()
            notify()

        observe.check = lambda: self.repo.active(claim)
        search = None
        if retrieval_profile:
            configuration = self.profiles().get(retrieval_profile, {})
            if not configuration.get("ready") or configuration["config_id"] != claim.config_id:
                raise ServiceError(409, "retrieval_profile_unavailable")
            search = self.retrieval.for_task(retrieval_profile, claim, observe)
        backend = ServiceMock()
        # This dedicated ledger bounds mock calls as well, without conflating mock
        # accounting with real provider usage. Historical ledgers are never opened.
        ledger = TokenBudget(self.settings.database, experiment_limit=30_000)
        graph = predict_profile(claim.request["profile"], packet, client=backend, ledger=ledger,
                                search=search, retrieval_profile=retrieval_profile,
                                partition="service-live-v1" if search else "development-v3",
                                run_id=claim.id, observer=observe)
        if search and search.failure:
            raise search.failure
        if search and search.delivery_count == 0:
            raise ServiceError(409,"no_evidence_delivered")
        if graph["errors"] or not graph["verification"].get("passed"):
            error = graph["errors"][-1]["code"] if graph["errors"] else "invalid_output"
            safe = {"future_evidence": "pit_violation", "evidence_version": "evidence_provenance_failed",
                    "token_budget_exhausted": "budget_exhausted", "invalid_citation": "invalid_output"}
            raise ServiceError(409, safe.get(error, "invalid_output"))
        citations = [{
            "id": item.get("evidence_id"), "source_type": item.get("source_type","market"),
            "source_url": item.get("source_url"), "page": item.get("page"), "eligible_at": item.get("eligible_at"),
            "pit_level": item.get("pit_level"),
        } for item in graph.get("citations", [])]
        usage = Usage().model_dump()
        observe("token_usage", {**usage, "usage_known": True, "mock_calls": len(backend.calls)})
        return {"task_id": claim.id, "schema_version": 1, "config_id": claim.config_id,
                "retrieval_profile": retrieval_profile, "cutoff": claim.case["cutoff"],
                "decision": graph["decision"], "citations": citations, "verification": graph["verification"],
                "usage": usage, "completed_at": utc(time())}

    def close(self):
        if self.retrieval:
            self.retrieval.close()


async def run_worker(settings, *, bus=None, repo=None, runner=None):
    bus = bus or RedisBus(settings.redis_url, settings.namespace)
    repo = repo or Repository(settings)
    await asyncio.to_thread(repo.init)
    # The UDS/GPU worker never opens these indexes. This lock also prevents two
    # agent processes from creating heavyweight indexes on the same WSL host.
    import fcntl
    lockfile = settings.database.parent / "agent.lock"
    with lockfile.open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        runner = runner or GraphRunner(settings, repo, Cases(settings.corpus_manifest))
        owner = uuid4().hex
        current = SimpleNamespace(claim=None)
        loop = asyncio.get_running_loop()

        def notify(id):
            loop.call_soon_threadsafe(asyncio.create_task, bus.wake(id))

        async def control():
            while True:
                if current.claim:
                    await asyncio.to_thread(repo.renew, current.claim)
                await asyncio.to_thread(repo.heartbeat, "agent", {"profiles": runner.profiles()})
                await asyncio.sleep(settings.heartbeat)

        pulse = asyncio.create_task(control())
        try:
            await bus.ensure()
            while True:
                if pulse.done():
                    pulse.result()
                try:
                    item = await bus.take(owner)
                except RedisError:
                    await asyncio.sleep(1)
                    with suppress(RedisError):
                        await bus.ensure()
                    continue
                if not item:
                    continue
                mid, message = item
                try:
                    id, gen = message["task_id"], int(message["generation"])
                except (KeyError, ValueError):
                    with suppress(RedisError):
                        await bus.ack(mid)
                    continue
                claim = await asyncio.to_thread(repo.claim, id, gen, owner)
                if claim:
                    current.claim = claim
                    notify(id)
                    execution = asyncio.create_task(asyncio.to_thread(runner.run, claim, lambda: notify(id)))
                    try:
                        result = await asyncio.shield(execution)
                        await asyncio.to_thread(repo.checkpoint, claim, "RESULT_READY", result)
                        await asyncio.to_thread(repo.finish, claim, result=result)
                    except asyncio.CancelledError:
                        # Do not destroy Qdrant or release its owner lock while the
                        # blocking executor still owns it. Compose bounds shutdown.
                        with suppress(Exception):
                            await execution
                        raise
                    except TaskInterrupted:
                        await asyncio.to_thread(repo.finish, claim, code="interrupted")
                    except ServiceError as exc:
                        await asyncio.to_thread(repo.finish, claim, code=exc.code, transient=exc.retryable)
                    except Exception as exc:
                        LOG.error("Worker task failed: %s", type(exc).__name__)
                        await asyncio.to_thread(repo.finish, claim, code="execution_failed")
                    finally:
                        current.claim = None
                    notify(id)
                with suppress(RedisError):
                    await bus.ack(mid)
        finally:
            pulse.cancel()
            with suppress(asyncio.CancelledError):
                await pulse
            runner.close()
            await bus.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(run_worker(Settings.from_env()))

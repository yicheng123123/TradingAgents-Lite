"""Versioned owner-scoped HTTP API and resumable SSE."""
import asyncio
from base64 import urlsafe_b64decode, urlsafe_b64encode
from contextlib import asynccontextmanager, suppress
import hashlib
import hmac
import json
import re
import sqlite3
from time import monotonic
from uuid import UUID, uuid4

from anyio import CancelScope
from fastapi import Depends, FastAPI, Header, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
from redis.exceptions import RedisError
from starlette.exceptions import HTTPException

from .bus import RedisBus
from .cases import BASIC_CASE, Cases
from .config import Settings
from .contracts import TaskCreate, TaskList, TaskResult, TaskStatus, TaskView
from .repository import Repository, ServiceError, encode

PREFIX = "/api/v1"
AUTH = HTTPBearer(auto_error=False)
HEX_KEY = re.compile(r"[!-~]{16,128}", re.ASCII)
MAX_BODY = 4096


def cursor_encode(key, status, boundary):
    raw = encode([status, *boundary]).encode()
    return urlsafe_b64encode(raw + hmac.digest(key, raw, "sha256")).decode().rstrip("=")


def cursor_decode(key, status, value):
    try:
        data = urlsafe_b64decode(value + "=" * (-len(value) % 4))
        raw, signature = data[:-32], data[-32:]
        if not hmac.compare_digest(signature, hmac.digest(key, raw, "sha256")):
            raise ValueError("invalid signature")
        selected, created, id = json.loads(raw)
        if selected != status or not isinstance(created, (float, int)) or str(UUID(id)) != id:
            raise ValueError("invalid cursor")
        return created, id
    except (TypeError, ValueError, UnicodeError) as exc:
        raise ServiceError(422, "invalid_cursor") from exc


def create_app(settings=None, *, bus=None, repo=None, cases=None):
    settings = settings or Settings.from_env()
    repo = repo or Repository(settings)
    bus = bus or RedisBus(settings.redis_url, settings.namespace)
    cases = cases or Cases(settings.corpus_manifest)
    sse_connections = {}

    @asynccontextmanager
    async def lifespan(_app):
        await asyncio.to_thread(repo.init)
        relay = asyncio.create_task(bus.relay(repo))
        try:
            yield
        finally:
            relay.cancel()
            with suppress(asyncio.CancelledError):
                await relay
            await bus.close()

    app = FastAPI(title="TradingAgents-Lite Live", version="1.0.0", lifespan=lifespan,
                  docs_url="/docs", openapi_url=PREFIX+"/openapi.json")
    app.state.repo = repo

    def error(request, status, code, message=None, retryable=False, details=None):
        content = {"code": code, "message": message or code.replace("_", " "),
                   "request_id": request.state.request_id, "retryable": retryable}
        if details:
            content["details"] = details
        headers = {"Cache-Control": "no-store"}
        if status == 401:
            headers["WWW-Authenticate"] = "Bearer"
        if status in {429, 503}:
            headers["Retry-After"] = "5"
        return JSONResponse({"error": content}, status_code=status, headers=headers)

    @app.middleware("http")
    async def request_limits(request, call_next):
        request.state.request_id = str(uuid4())
        if request.method == "POST" and request.url.path.startswith(PREFIX+"/tasks"):
            length = request.headers.get("content-length")
            if request.headers.get("transfer-encoding") or (length is not None and not length.isdecimal()):
                return error(request, 413, "request_too_large")
            if request.url.path.rstrip("/") == PREFIX+"/tasks":
                if length is None or int(length) > MAX_BODY:
                    return error(request, 413, "request_too_large")
                if request.headers.get("content-type", "").split(";")[0] != "application/json":
                    return error(request, 415, "unsupported_media_type")
            elif length not in {None, "0"}:
                return error(request, 422, "validation_error")
        response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        if request.url.path.startswith(PREFIX):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(ServiceError)
    async def business_error(req, exc):
        return error(req, exc.status, exc.code, exc.message, exc.retryable)

    @app.exception_handler(RequestValidationError)
    async def validation_error(req, exc):
        return error(req, 422, "validation_error", details=[
            {"field": ".".join(str(part) for part in item["loc"])
                if item["type"] != "extra_forbidden" else "<extra>", "code": item["type"]}
            for item in exc.errors()[:8]])

    @app.exception_handler(HTTPException)
    async def http_error(req, exc):
        return error(req, exc.status_code, {404: "not_found", 405: "method_not_allowed"}.get(exc.status_code,
                                                                                           "http_error"))

    @app.exception_handler(sqlite3.Error)
    @app.exception_handler(RedisError)
    async def storage_error(req, exc):
        return error(req, 503, "service_unavailable", retryable=True)

    @app.exception_handler(Exception)
    async def unexpected_error(req, exc):
        return error(req, 500, "internal_error")

    def principal(credentials: HTTPAuthorizationCredentials | None = Depends(AUTH)):
        if credentials is None:
            return None
        if len(credentials.credentials) > 512:
            raise ServiceError(401, "unauthenticated")
        digest = hashlib.sha256(credentials.credentials.encode()).hexdigest()
        for known, owner in settings.principals.items():
            if hmac.compare_digest(known, digest):
                return owner, bytes.fromhex(digest)
        raise ServiceError(401, "unauthenticated")

    def authorized(user=Depends(principal)):
        if user is None:
            raise ServiceError(401, "unauthenticated")
        return user

    async def readiness():
        agent = await asyncio.to_thread(repo.resource, "agent")
        gpu = await asyncio.to_thread(repo.resource, "gpu")
        return agent, gpu, await bus.available()

    @app.get(PREFIX+"/health")
    async def health(check: str = Query("live", pattern=r"^(live|ready)$")):
        agent, _, queue = await readiness()
        ready = bool(agent and queue)
        status = 503 if check == "ready" and not ready else 200
        return JSONResponse({"status": "ok" if ready else "degraded", "api": True,
                             "sqlite": True, "queue": queue, "worker": bool(agent)}, status_code=status)

    @app.get(PREFIX+"/capabilities")
    async def capabilities(user=Depends(principal)):
        agent, gpu, queue = await readiness()
        profiles = {}
        for name in ("quality_v8", "fast_s3"):
            resource = (agent or {}).get("profiles", {}).get(name) or {}
            available = bool(queue and resource.get("ready") and
                             (name == "fast_s3" or (gpu and gpu.get("ready"))))
            item = {
                "id": name, "recommended": name == "quality_v8", "enabled": True, "ready": available,
                "reason_code": None if available else resource.get("reason_code") or (
                    (gpu or {}).get("reason_code") if name == "quality_v8" else None) or "retrieval_profile_unavailable",
            }
            if user:
                item.update(config_id=resource.get("config_id"), candidate_plan=(
                    "v7_p4_hybrid_100" if name=="quality_v8" else "s3_union_50_50"),
                    context_policy="c1_segments_3200b", index_id=resource.get("index_id"),
                    reranker=(gpu or {}).get("reranker") if name=="quality_v8" else resource.get("reranker"),
                    resources=(gpu or {}).get("resources") if name=="quality_v8" else None)
            profiles[name] = item
        data = {"api_version": "1", "replay_available": True, "live_available": bool(agent and queue),
                "engines": [{"id": "deterministic", "enabled": True, "authorized": user is not None},
                            {"id": "glm", "enabled": False, "authorized": False}],
                "retrieval_profiles": list(profiles.values()),
                "limits": {"unsettled_per_owner": settings.owner_limit, "submit_per_minute": settings.submit_per_minute}}
        if user:
            data["cases"] = [{"id": id, **cases.public(id)} for id in cases.entries]
        return data

    @app.post(PREFIX+"/tasks", response_model=TaskView, status_code=202)
    async def submit(body: TaskCreate, response: Response, user=Depends(authorized),
                     key: str = Header(alias="Idempotency-Key")):
        owner = user[0]
        if not HEX_KEY.fullmatch(key):
            raise ServiceError(422, "invalid_idempotency_key")
        if previous := await asyncio.to_thread(repo.existing, owner, key, body):
            response.status_code = 200
            response.headers["Idempotent-Replay"] = "true"
            response.headers["Location"] = f"{PREFIX}/tasks/{previous['id']}"
            return previous
        if body.engine != "deterministic":
            raise ServiceError(403, "engine_disabled")
        case = cases.public(body.case_id)
        if case is None or (body.retrieval_profile and body.case_id == BASIC_CASE):
            raise ServiceError(422, "unknown_case")
        agent, gpu, queue = await readiness()
        if not queue or not agent:
            raise ServiceError(503, "service_unavailable", retryable=True)
        configuration = "mock-basic-v1"
        if body.retrieval_profile:
            profile = agent["profiles"].get(body.retrieval_profile, {})
            if not profile.get("ready") or (body.retrieval_profile == "quality_v8" and not (gpu or {}).get("ready")):
                raise ServiceError(409, "retrieval_profile_unavailable")
            configuration = profile["config_id"]
        if not await bus.admit(owner, settings.submit_per_minute):
            raise ServiceError(429, "rate_limited", retryable=True)
        row, created = await asyncio.to_thread(repo.create, owner, key, body, case, configuration)
        response.headers["Location"] = f"{PREFIX}/tasks/{row['id']}"
        if not created:
            response.status_code = 200
            response.headers["Idempotent-Replay"] = "true"
        return row

    @app.get(PREFIX+"/tasks", response_model=TaskList)
    async def tasks(limit: int = Query(25, ge=1, le=100), status: TaskStatus | None = None,
                    cursor: str | None = Query(None, max_length=256), user=Depends(authorized)):
        owner, key = user
        before = cursor_decode(key, status, cursor) if cursor else None
        rows, boundary = await asyncio.to_thread(repo.list, owner, limit, status, before)
        return {"items": rows, "next_cursor": cursor_encode(key, status, boundary) if boundary else None}

    @app.get(PREFIX+"/tasks/{id}", response_model=TaskView)
    async def task(id: UUID, user=Depends(authorized)):
        return await asyncio.to_thread(repo.get, user[0], str(id))

    @app.get(PREFIX+"/tasks/{id}/result", response_model=TaskResult)
    async def result(id: UUID, user=Depends(authorized)):
        return await asyncio.to_thread(repo.result, user[0], str(id))

    @app.post(PREFIX+"/tasks/{id}/cancel", response_model=TaskView)
    async def cancel(id: UUID, response: Response, user=Depends(authorized)):
        row = await asyncio.to_thread(repo.cancel, user[0], str(id))
        await bus.wake(str(id))
        response.status_code = 202 if row["status"] == "CANCEL_REQUESTED" else 200
        return row

    @app.get(PREFIX+"/tasks/{id}/events")
    async def events(id: UUID, request: Request, after: int = Query(0, ge=0, le=2**53-1), user=Depends(authorized),
                     last: str | None = Header(None, alias="Last-Event-ID")):
        owner, id = user[0], str(id)
        if last is not None and (not last.isascii() or not last.isdecimal() or len(last) > 16 or int(last)>2**53-1):
            raise ServiceError(422, "invalid_cursor")
        cursor = int(last) if last is not None else after
        row = await asyncio.to_thread(repo.get, owner, id)
        if cursor > row["last_event_id"]:
            raise ServiceError(409, "cursor_ahead")
        if sse_connections.get(owner, 0) >= 2:
            raise ServiceError(429, "stream_limit", retryable=True)
        sse_connections[owner] = sse_connections.get(owner, 0) + 1

        async def stream():
            current, tick, pubsub = cursor, monotonic(), None
            try:
                try:
                    pubsub = bus.redis.pubsub()
                    await pubsub.subscribe(bus.channel(id))
                except RedisError:
                    if pubsub:
                        await pubsub.aclose()
                    pubsub = None
                while not await request.is_disconnected():
                    rows, terminal, last_seq = await asyncio.to_thread(repo.events, owner, id, current)
                    for event in rows:
                        current = event["seq"]
                        yield f"id: {current}\nevent: {event['type']}\ndata: {encode(event)}\n\n"
                        tick = monotonic()
                    if terminal and current >= last_seq:
                        return
                    if rows:
                        continue
                    if monotonic() - tick >= 15:
                        yield ": heartbeat\n\n"
                        tick = monotonic()
                    if pubsub:
                        try:
                            await pubsub.get_message(ignore_subscribe_messages=True, timeout=2)
                        except RedisError:
                            await pubsub.aclose()
                            pubsub = None
                    else:
                        await asyncio.sleep(2)
            finally:
                sse_connections[owner] -= 1
                if not sse_connections[owner]:
                    del sse_connections[owner]
                if pubsub:
                    with CancelScope(shield=True), suppress(RedisError):
                        await pubsub.aclose()

        return StreamingResponse(stream(), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})

    if settings.frontend_root:
        app.mount("/TradingAgents-Lite", StaticFiles(directory=settings.frontend_root, html=True), name="web")
    return app

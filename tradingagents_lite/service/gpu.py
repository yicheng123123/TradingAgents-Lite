"""One GPU process owns the pinned LoRA model and a bounded local queue."""
import asyncio
from collections import deque
from contextlib import suppress
from dataclasses import dataclass
import json
import logging
import os
from pathlib import Path
import socket
import stat
from threading import Event
from time import monotonic

from ..quality_v8 import ADAPTER_SHA256, BASE_REVISION, InferenceCancelled, QualityRanker
from .config import Settings
from .repository import Repository, ServiceError, encode

LOG = logging.getLogger(__name__)
MAX_MESSAGE = 8_000_000
QUEUE_CAPACITY = 2
QUEUE_SECONDS = 45
RUN_SECONDS = 60


@dataclass(eq=False)
class Job:
    query: str
    passages: list[str]
    writer: asyncio.StreamWriter
    done: asyncio.Future
    cancelled: Event
    queued_at: float


class GpuQueue:
    def __init__(self, ranker):
        self.ranker = ranker
        self.waiting = deque()
        self.signal = asyncio.Event()
        self.running = False
        self.last_resources = {}

    def status(self):
        return {
            "ready": True, "reranker": self.ranker.identity,
            "resources": {"state": "busy" if self.running else "ready", "gpu_concurrency": 1,
                          "gpu_queue_depth": len(self.waiting), "gpu_queue_capacity": QUEUE_CAPACITY,
                          **self.last_resources},
        }

    @staticmethod
    async def send(writer, payload):
        writer.write((encode(payload)+"\n").encode())
        await asyncio.wait_for(writer.drain(), 5)

    async def handle(self, reader, writer):
        watcher = None
        job = None
        try:
            data = json.loads(await asyncio.wait_for(reader.readline(), 5))
            query, passages = data["query"], data["passages"]
            if (not isinstance(query, str) or not 1 <= len(query.encode()) <= 2048 or
                not isinstance(passages,list) or not 1 <= len(passages) <= 100 or any(
                    not isinstance(text,str) or len(text.encode()) > 512_000 for text in passages)):
                await self.send(writer, {"kind": "error", "code": "invalid_rank_request"})
                return
            if len(self.waiting) >= QUEUE_CAPACITY:
                await self.send(writer, {"kind": "error", "code": "gpu_queue_full"})
                return
            job = Job(query, passages, writer, asyncio.get_running_loop().create_future(), Event(), monotonic())
            self.waiting.append(job)
            await self.send(writer, {"kind": "queued"})
            self.signal.set()
            watcher = asyncio.create_task(reader.read(1))
            await asyncio.wait([watcher, job.done], return_when=asyncio.FIRST_COMPLETED)
        except (TimeoutError, OSError, ValueError, KeyError, TypeError):
            pass
        finally:
            if job and not job.done.done():
                job.cancelled.set()
                with suppress(ValueError):
                    self.waiting.remove(job)
            if watcher:
                watcher.cancel()
                with suppress(asyncio.CancelledError, OSError):
                    await watcher
            writer.close()
            with suppress(OSError):
                await writer.wait_closed()

    async def run(self):
        while True:
            await self.signal.wait()
            while self.waiting:
                job = self.waiting.popleft()
                if job.cancelled.is_set():
                    continue
                queued = monotonic()-job.queued_at
                self.running = True
                try:
                    if queued > QUEUE_SECONDS:
                        await self.send(job.writer, {"kind":"error","code":"gpu_timeout"})
                        continue
                    await self.send(job.writer, {"kind":"started","gpu_queue_ms":queued*1000})
                    started = monotonic()
                    scores, metrics = await asyncio.to_thread(
                        self.ranker.score, job.query, job.passages,
                        lambda: job.cancelled.is_set() or monotonic()-started >= RUN_SECONDS)
                    if not job.cancelled.is_set():
                        self.last_resources = {"last_peak_allocated_bytes": metrics["peak_allocated_bytes"],
                                               "last_peak_reserved_bytes": metrics["peak_reserved_bytes"]}
                        if metrics["peak_reserved_bytes"] > 6*1024**3:
                            raise RuntimeError("gpu_resource_limit")
                        await self.send(job.writer, {"kind":"completed","scores":scores,
                            "metrics": {**metrics,"gpu_queue_ms":queued*1000}, "reranker":self.ranker.identity})
                except (ConnectionError, TimeoutError):
                    job.cancelled.set()
                except InferenceCancelled:
                    if not job.cancelled.is_set():
                        with suppress(OSError):
                            await self.send(job.writer, {"kind":"error","code":"gpu_timeout"})
                except Exception as exc:
                    LOG.error("GPU scorer error: %s", type(exc).__name__)
                    with suppress(OSError):
                        await self.send(job.writer, {"kind":"error","code":"gpu_inference_failed"})
                finally:
                    self.running = False
                    if not job.done.done():
                        job.done.set_result(None)
            self.signal.clear()


def rank_remote(path, query, passages, *, active, event):
    started = monotonic()
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
            connection.settimeout(2)
            connection.connect(str(path))
            payload = (encode({"query": query, "passages": passages})+"\n").encode()
            if len(payload) > MAX_MESSAGE:
                raise ServiceError(409, "invalid_rank_request")
            connection.sendall(payload)
            connection.settimeout(.2)
            buffer = bytearray()
            while active() and monotonic()-started < QUEUE_SECONDS+RUN_SECONDS:
                try:
                    data = connection.recv(65536)
                except TimeoutError:
                    continue
                if not data:
                    break
                buffer.extend(data)
                if len(buffer) > MAX_MESSAGE:
                    raise ServiceError(409, "invalid_rank_response")
                while b"\n" in buffer:
                    line, _, suffix = buffer.partition(b"\n")
                    buffer = bytearray(suffix)
                    message = json.loads(line)
                    kind = message["kind"]
                    if kind == "completed":
                        return message
                    if kind == "error":
                        code = message["code"]
                        raise ServiceError(409, code, retryable=code in {"gpu_queue_full","gpu_timeout"})
                    event(kind, message)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise ServiceError(503, "gpu_worker_lost", retryable=True) from exc
    if not active():
        raise InferenceCancelled()
    raise ServiceError(503, "gpu_timeout", retryable=True)


def verify_acceptance(path):
    data = json.loads(path.read_text())
    identity = data["identity"]
    if (identity["adapter_sha256"] != ADAPTER_SHA256 or identity["base_revision"] != BASE_REVISION or
        not data.get("parity_passed") or not data.get("measured_resources_passed") or data.get("repeats",0)<10):
        raise ValueError("quality_deployment_gate_failed")


async def serve_gpu(settings):
    import fcntl

    repo = Repository(settings)
    repo.init()
    filepath = settings.gpu_socket
    filepath.parent.mkdir(parents=True, exist_ok=True)
    with filepath.with_suffix(".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            verify_acceptance(Path(os.environ["TALITE_V8_PARITY"]))
            ranker = QualityRanker(Path(os.environ["TALITE_V8_BASE"]), Path(os.environ["TALITE_V8_ADAPTER"]))
        except (OSError, KeyError, TypeError, ValueError, RuntimeError, ImportError) as exc:
            repo.heartbeat("gpu", {"ready":False,"reason_code":"quality_deployment_gate_failed"})
            raise RuntimeError("V8 weights, dependency check, or deployment gate failed") from exc
        if filepath.exists():
            if not stat.S_ISSOCK(filepath.lstat().st_mode):
                raise ValueError("GPU socket path is occupied")
            filepath.unlink()
        queue = GpuQueue(ranker)
        server = await asyncio.start_unix_server(queue.handle, path=filepath, limit=MAX_MESSAGE)
        os.chmod(filepath, 0o660)
        runner = asyncio.create_task(queue.run())
        try:
            async with server:
                while True:
                    await asyncio.to_thread(repo.heartbeat, "gpu", queue.status())
                    if runner.done():
                        runner.result()
                    await asyncio.sleep(2)
        finally:
            runner.cancel()
            with suppress(asyncio.CancelledError):
                await runner
            filepath.unlink(missing_ok=True)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(serve_gpu(Settings.from_env()))

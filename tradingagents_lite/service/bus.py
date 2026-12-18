"""Redis Streams dispatch and disposable SSE wake-ups."""
import asyncio
import logging
import sqlite3
from contextlib import suppress
from time import monotonic

from redis.asyncio import Redis
from redis.exceptions import RedisError, ResponseError

GROUP = "agents"
LOG = logging.getLogger(__name__)


class RedisBus:
    def __init__(self, url, namespace):
        self.redis = Redis.from_url(url, decode_responses=True, socket_connect_timeout=2, socket_timeout=3)
        self.stream = namespace + ":tasks"
        self.prefix = namespace
        self._reclaim_at = 0.0
        self._cursor = "0-0"

    async def available(self):
        try:
            return bool(await self.redis.ping())
        except RedisError:
            return False

    async def close(self):
        await self.redis.aclose()

    async def ensure(self):
        try:
            await self.redis.xgroup_create(self.stream, GROUP, id="0-0", mkstream=True)
        except ResponseError as exc:
            if "BUSYGROUP" not in str(exc):
                raise

    async def submit(self, task_id, generation):
        await self.redis.xadd(self.stream, {"task_id": task_id, "generation": generation})

    async def take(self, owner):
        if monotonic() >= self._reclaim_at:
            response = await self.redis.xautoclaim(self.stream, GROUP, owner, 60_000, self._cursor, count=1)
            self._cursor = response[0]
            self._reclaim_at = monotonic() + (10 if self._cursor == "0-0" else 0.1)
            if response[1]:
                return response[1][0]
        rows = await self.redis.xreadgroup(GROUP, owner, {self.stream: ">"}, count=1, block=500)
        return rows[0][1][0] if rows else None

    async def ack(self, message_id):
        await self.redis.xack(self.stream, GROUP, message_id)
        await self.redis.xdel(self.stream, message_id)

    async def wake(self, task_id):
        with suppress(RedisError):
            await self.redis.publish(self.channel(task_id), "1")

    def channel(self, task_id):
        return self.prefix + ":events:" + task_id

    async def admit(self, owner, limit):
        key = self.prefix + ":limit:" + owner
        script = "local n=redis.call('INCR',KEYS[1]); if n==1 then redis.call('EXPIRE',KEYS[1],60) end; return n"
        return await self.redis.eval(script, 1, key) <= limit

    async def relay(self, repo):
        while True:
            try:
                await asyncio.to_thread(repo.sweep)
                for id, gen in await asyncio.to_thread(repo.due):
                    await self.submit(id, gen)
                    await asyncio.to_thread(repo.published, id, gen)
            except (RedisError, sqlite3.Error) as exc:
                LOG.warning("Outbox dispatch paused: %s", type(exc).__name__)
            await asyncio.sleep(0.25)

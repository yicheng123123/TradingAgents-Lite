"""SQLite is authoritative for admission, leases, event ordering and results."""
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
import hashlib
import json
import sqlite3
from time import time
from uuid import uuid4

from .contracts import TERMINAL, TaskCreate

SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    id TEXT PRIMARY KEY, owner TEXT NOT NULL, idem TEXT NOT NULL, request_sha TEXT NOT NULL,
    request TEXT NOT NULL, case_data TEXT NOT NULL, config_id TEXT NOT NULL,
    status TEXT NOT NULL, generation INTEGER NOT NULL DEFAULT 1,
    fence INTEGER NOT NULL DEFAULT 0, attempt INTEGER NOT NULL DEFAULT 0,
    worker TEXT, lease_until REAL, queue_deadline REAL NOT NULL, deadline REAL,
    created REAL NOT NULL, updated REAL NOT NULL, started REAL, finished REAL,
    seq INTEGER NOT NULL DEFAULT 0, certainty TEXT NOT NULL DEFAULT 'known',
    error TEXT, result TEXT, checkpoint TEXT,
    UNIQUE(owner, idem)
);
CREATE INDEX IF NOT EXISTS task_history ON tasks(owner, created DESC, id DESC);
CREATE INDEX IF NOT EXISTS task_recovery ON tasks(status, lease_until, queue_deadline);
CREATE TABLE IF NOT EXISTS events (
    task_id TEXT NOT NULL REFERENCES tasks(id), seq INTEGER NOT NULL, attempt INTEGER NOT NULL,
    occurred REAL NOT NULL, kind TEXT NOT NULL, payload TEXT NOT NULL,
    PRIMARY KEY(task_id, seq)
);
CREATE TABLE IF NOT EXISTS outbox (
    task_id TEXT NOT NULL REFERENCES tasks(id), generation INTEGER NOT NULL,
    next_publish REAL NOT NULL, publish_count INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY(task_id, generation)
);
CREATE INDEX IF NOT EXISTS outbox_due ON outbox(next_publish);
CREATE TABLE IF NOT EXISTS heartbeats (
    name TEXT PRIMARY KEY, seen REAL NOT NULL, metadata TEXT NOT NULL
);
"""


class ServiceError(RuntimeError):
    def __init__(self, status, code, message=None, retryable=False):
        super().__init__(code)
        self.status, self.code = status, code
        self.message = message or code.replace("_", " ")
        self.retryable = retryable


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def utc(value):
    return datetime.fromtimestamp(value, UTC).isoformat() if value is not None else None


@dataclass(frozen=True)
class Claim:
    id: str
    owner: str
    worker: str
    fence: int
    generation: int
    attempt: int
    deadline: float
    request: dict
    case: dict
    config_id: str


class Repository:
    def __init__(self, settings, *, clock=time):
        self.settings, self.clock = settings, clock

    @contextmanager
    def connection(self, *, write=False):
        conn = sqlite3.connect(self.settings.database, timeout=5, isolation_level=None)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA foreign_keys=ON")
            conn.execute("PRAGMA synchronous=FULL")
            if write:
                conn.execute("BEGIN IMMEDIATE")
            yield conn
            if write:
                conn.commit()
        except BaseException:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init(self):
        self.settings.database.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.executescript(SCHEMA)

    @staticmethod
    def view(row):
        request, case = json.loads(row["request"]), json.loads(row["case_data"])
        return {
            "id": row["id"], **request, "symbol": case["symbol"], "cutoff": case["cutoff"],
            "horizon_sessions": case["horizon_sessions"], "config_id": row["config_id"],
            "status": row["status"], "attempt": row["attempt"], "last_event_id": row["seq"],
            "created_at": utc(row["created"]), "updated_at": utc(row["updated"]),
            "started_at": utc(row["started"]), "finished_at": utc(row["finished"]),
            "execution_certainty": row["certainty"], "error": json.loads(row["error"]) if row["error"] else None,
            "result_available": row["status"] == "SUCCEEDED",
        }

    @staticmethod
    def by_id(conn, task_id, owner=None):
        if owner is None:
            return conn.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
        row = conn.execute("SELECT * FROM tasks WHERE id=? AND owner=?", (task_id, owner)).fetchone()
        if row is None:
            raise ServiceError(404, "task_not_found")
        return row

    def existing(self, owner, key, body):
        with self.connection() as conn:
            return self._existing(conn, owner, key, self.request_data(body)[1])

    @staticmethod
    def request_data(body: TaskCreate):
        request = encode(body.model_dump())
        return request, hashlib.sha256(request.encode()).hexdigest()

    def _existing(self, conn, owner, key, digest):
        old = conn.execute("SELECT * FROM tasks WHERE owner=? AND idem=?", (owner, key)).fetchone()
        if old and old["request_sha"] != digest:
            raise ServiceError(409, "idempotency_conflict")
        return self.view(old) if old else None

    def create(self, owner, key, body, case, config_id):
        request, digest = self.request_data(body)
        now, task_id = self.clock(), str(uuid4())
        with self.connection(write=True) as conn:
            if old := self._existing(conn, owner, key, digest):
                return old, False
            row = conn.execute("""SELECT count(*) AS total, sum(owner=?) AS own FROM tasks
                               WHERE status IN ('QUEUED','RUNNING','CANCEL_REQUESTED')""", (owner,)).fetchone()
            if row["total"] >= self.settings.queue_limit or (row["own"] or 0) >= self.settings.owner_limit:
                raise ServiceError(429, "queue_full", retryable=True)
            conn.execute("""INSERT INTO tasks
                (id,owner,idem,request_sha,request,case_data,config_id,status,queue_deadline,created,updated)
                VALUES (?,?,?,?,?,?,?,'QUEUED',?,?,?)""",
                         (task_id, owner, key, digest, request, encode(case), config_id,
                          now + self.settings.queue_timeout, now, now))
            conn.execute("INSERT INTO outbox VALUES (?,1,?,0)", (task_id, now))
            self._event(conn, task_id, "task_queued", {"generation": 1, "config_id": config_id,
                        **body.model_dump(exclude={"case_id"})}, now)
            return self.view(self.by_id(conn, task_id)), True

    def get(self, owner, id):
        with self.connection() as conn:
            return self.view(self.by_id(conn, id, owner))

    def list(self, owner, limit, status=None, before=None):
        sql, values = "SELECT * FROM tasks WHERE owner=?", [owner]
        if status:
            sql += " AND status=?"
            values.append(status)
        if before:
            sql += " AND (created,id)<(?,?)"
            values.extend(before)
        sql += " ORDER BY created DESC,id DESC LIMIT ?"
        with self.connection() as conn:
            rows = conn.execute(sql, (*values, limit + 1)).fetchall()
        boundary = (rows[limit-1]["created"], rows[limit-1]["id"]) if len(rows) > limit else None
        return [self.view(row) for row in rows[:limit]], boundary

    def result(self, owner, id):
        with self.connection() as conn:
            row = self.by_id(conn, id, owner)
        if row["status"] != "SUCCEEDED":
            raise ServiceError(409, "result_unavailable" if row["status"] in TERMINAL else "result_not_ready")
        return json.loads(row["result"])

    def _event(self, conn, id, kind, payload, now):
        row = conn.execute("UPDATE tasks SET seq=seq+1 WHERE id=? RETURNING seq, attempt", (id,)).fetchone()
        conn.execute("INSERT INTO events VALUES (?,?,?,?,?,?)",
                     (id, row["seq"], row["attempt"], now, kind, encode(payload)))

    def events(self, owner, id, after):
        with self.connection() as conn:
            row = self.by_id(conn, id, owner)
            rows = conn.execute("""SELECT * FROM events WHERE task_id=? AND seq>? AND seq<=?
                                 ORDER BY seq LIMIT 100""", (id, after, row["seq"])).fetchall()
        return [
            {"schema_version": 1, "task_id": id, "seq": x["seq"], "attempt": x["attempt"],
             "occurred_at": utc(x["occurred"]), "type": x["kind"], "payload": json.loads(x["payload"])}
            for x in rows
        ], row["status"] in TERMINAL, row["seq"]

    def cancel(self, owner, id):
        now = self.clock()
        with self.connection(write=True) as conn:
            row = self.by_id(conn, id, owner)
            if row["status"] in {"SUCCEEDED", "FAILED"}:
                raise ServiceError(409, "task_terminal")
            if row["status"] == "QUEUED":
                self._terminal(conn, row, "CANCELLED", now)
            elif row["status"] == "RUNNING":
                conn.execute("UPDATE tasks SET status='CANCEL_REQUESTED', updated=? WHERE id=?", (now, id))
                self._event(conn, id, "cancel_requested", {}, now)
            return self.view(self.by_id(conn, id))

    def due(self):
        with self.connection() as conn:
            rows = conn.execute("""SELECT o.task_id,o.generation FROM outbox o JOIN tasks t ON t.id=o.task_id
                WHERE t.status='QUEUED' AND t.generation=o.generation AND o.next_publish<=?
                ORDER BY o.next_publish LIMIT 32""", (self.clock(),)).fetchall()
        return [(row["task_id"], row["generation"]) for row in rows]

    def published(self, id, generation):
        with self.connection(write=True) as conn:
            conn.execute("""UPDATE outbox SET next_publish=?,publish_count=publish_count+1
                         WHERE task_id=? AND generation=?""", (self.clock()+30, id, generation))

    def claim(self, id, generation, worker):
        now = self.clock()
        with self.connection(write=True) as conn:
            row = self.by_id(conn, id)
            if not row or row["status"] != "QUEUED" or row["generation"] != generation:
                return None
            if now >= row["queue_deadline"] or (row["deadline"] and now >= row["deadline"]):
                self._terminal(conn, row, "FAILED", now, "queue_timeout")
                return None
            deadline = row["deadline"] or (now + self.settings.run_timeout)
            conn.execute("""UPDATE tasks SET status='RUNNING',worker=?,fence=fence+1,attempt=attempt+1,
                         lease_until=?,deadline=?,started=coalesce(started,?),updated=? WHERE id=?""",
                         (worker, now+self.settings.lease, deadline, now, now, id))
            request = json.loads(row["request"])
            self._event(conn, id, "task_started", {"config_id": row["config_id"], **request}, now)
            return Claim(id, row["owner"], worker, row["fence"]+1, generation, row["attempt"]+1,
                         deadline, request, json.loads(row["case_data"]), row["config_id"])

    @staticmethod
    def owns(row, claim, now):
        return bool(row and row["status"] in {"RUNNING", "CANCEL_REQUESTED"} and row["fence"] == claim.fence
                    and row["worker"] == claim.worker and row["lease_until"] > now)

    def active(self, claim):
        now = self.clock()
        with self.connection() as conn:
            row = self.by_id(conn, claim.id)
        return self.owns(row, claim, now) and row["status"] == "RUNNING" and now < claim.deadline

    def renew(self, claim):
        now = self.clock()
        with self.connection(write=True) as conn:
            result = conn.execute("""UPDATE tasks SET lease_until=? WHERE id=? AND fence=? AND worker=?
                AND lease_until>? AND deadline>? AND status IN ('RUNNING','CANCEL_REQUESTED')""",
                (now+self.settings.lease, claim.id, claim.fence, claim.worker, now, now))
            return bool(result.rowcount)

    def append(self, claim, kind, payload):
        now = self.clock()
        with self.connection(write=True) as conn:
            row = self.by_id(conn, claim.id)
            if not self.owns(row, claim, now) or row["status"] != "RUNNING" or now >= claim.deadline:
                return False
            self._event(conn, claim.id, kind, payload, now)
            return True

    def checkpoint(self, claim, stage, body):
        now = self.clock()
        checkpoint = encode({"stage": stage, "fence": claim.fence, "config_id": claim.config_id,
                             "body": body, "sha256": hashlib.sha256(encode(body).encode()).hexdigest()})
        with self.connection(write=True) as conn:
            row = self.by_id(conn, claim.id)
            if not self.owns(row, claim, now) or row["status"] != "RUNNING" or now >= claim.deadline:
                return False
            conn.execute("UPDATE tasks SET checkpoint=? WHERE id=?", (checkpoint, claim.id))
            return True

    def _terminal(self, conn, row, status, now, code=None, result=None, certainty="known"):
        error = {"code": code, "message": code.replace("_", " "), "retryable": False} if code else None
        conn.execute("""UPDATE tasks SET status=?,fence=fence+1,worker=NULL,lease_until=NULL,
            updated=?,finished=?,error=?,result=?,certainty=? WHERE id=?""",
            (status, now, now, encode(error) if error else None, encode(result) if result else None,
             certainty, row["id"]))
        kind = {"FAILED": "task_failed", "CANCELLED": "task_cancelled", "SUCCEEDED": "task_completed"}[status]
        payload = {"execution_certainty": certainty}
        if code:
            payload["error_code"] = code
        if result:
            payload.update(result_available=True, result_url=f"/api/v1/tasks/{row['id']}/result")
        self._event(conn, row["id"], kind, payload, now)

    def _recover(self, conn, row, now, code, transient):
        if row["status"] == "CANCEL_REQUESTED":
            self._terminal(conn, row, "CANCELLED", now)
            return
        request = json.loads(row["request"])
        if request["engine"] != "deterministic":
            self._terminal(conn, row, "FAILED", now, "provider_outcome_unknown", certainty="unknown")
            return
        if row["checkpoint"]:
            ready = json.loads(row["checkpoint"])
            if ready["stage"] == "RESULT_READY" and ready["fence"] == row["fence"]:
                body = ready["body"]
                if (ready["config_id"] == row["config_id"] and
                    ready["sha256"] == hashlib.sha256(encode(body).encode()).hexdigest()):
                    self._terminal(conn, row, "SUCCEEDED", now, result=body)
                    return
                code, transient = "checkpoint_mismatch", False
        if transient and row["attempt"] < self.settings.max_attempts and now + 5 < min(
            row["deadline"], row["queue_deadline"]
        ):
            generation = row["generation"]+1
            conn.execute("""UPDATE tasks SET status='QUEUED', generation=?, fence=fence+1,worker=NULL,
                lease_until=NULL,checkpoint=NULL,updated=? WHERE id=?""", (generation, now, row["id"]))
            conn.execute("INSERT INTO outbox VALUES (?,?,?,0)", (row["id"], generation, now+5))
            self._event(conn, row["id"], "task_retry_scheduled", {
                "next_attempt": row["attempt"]+1, "reason_code": code, "not_before": utc(now+5)}, now)
            return
        self._terminal(conn, row, "FAILED", now, code)

    def finish(self, claim, *, result=None, code=None, transient=False):
        now = self.clock()
        with self.connection(write=True) as conn:
            row = self.by_id(conn, claim.id)
            if not self.owns(row, claim, now):
                return False
            if row["status"] == "CANCEL_REQUESTED":
                self._terminal(conn, row, "CANCELLED", now)
            elif result is not None and now < claim.deadline:
                self._terminal(conn, row, "SUCCEEDED", now, result=result)
            else:
                if now >= claim.deadline:
                    code, transient = "run_timeout", False
                self._recover(conn, row, now, code or "execution_failed", transient)
            return True

    def sweep(self):
        now = self.clock()
        with self.connection(write=True) as conn:
            queued = conn.execute("""SELECT * FROM tasks WHERE status='QUEUED' AND
                                    (queue_deadline<=? OR deadline<=?) LIMIT 64""", (now,now)).fetchall()
            for row in queued:
                self._terminal(conn, row, "FAILED", now, "queue_timeout")
            expired = conn.execute("""SELECT * FROM tasks WHERE status IN ('RUNNING','CANCEL_REQUESTED')
                                   AND (lease_until<=? OR deadline<=?) LIMIT 64""", (now,now)).fetchall()
            for row in expired:
                timeout = row["deadline"] <= now
                self._recover(conn, row, now, "run_timeout" if timeout else "worker_lost", not timeout)
            return len(queued) + len(expired)

    def heartbeat(self, name, metadata):
        with self.connection(write=True) as conn:
            conn.execute("""INSERT INTO heartbeats VALUES (?,?,?) ON CONFLICT(name)
                DO UPDATE SET seen=excluded.seen,metadata=excluded.metadata""",
                (name, self.clock(), encode(metadata)))

    def resource(self, name):
        with self.connection() as conn:
            row = conn.execute("SELECT * FROM heartbeats WHERE name=?", (name,)).fetchone()
        if not row or self.clock() - row["seen"] > self.settings.lease:
            return None
        return {**json.loads(row["metadata"]), "observed_at": utc(row["seen"])}

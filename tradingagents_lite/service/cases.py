"""Service-owned cases. Live input can only be enabled via a pinned local manifest."""
import hashlib
import json
from pathlib import Path

from ..data import close_available
from ..demo import synthetic_packet
from ..schema import Task

BASIC_CASE = "mock-basic"


class Cases:
    def __init__(self, manifest: Path | None):
        packet = synthetic_packet()
        self.entries = {BASIC_CASE: self._make(packet, "synthetic", None, "mock_packet_v1")}
        self.source = manifest
        self.corpus = None
        if manifest is None:
            return
        self.corpus = json.loads(manifest.read_text())
        if self.corpus.get("partition") != "service-live-v1":
            raise ValueError("Only the dedicated Live corpus is allowed")
        for entry in self.corpus["cases"]:
            path = (manifest.parent / entry["packet"]).resolve()
            if not path.is_relative_to(manifest.parent.resolve()):
                raise ValueError("Packet outside the Live corpus")
            data = path.read_bytes()
            if hashlib.sha256(data).hexdigest() != entry["sha256"]:
                raise ValueError("Live packet identity mismatch")
            case_id = entry["id"]
            if case_id == BASIC_CASE or case_id in self.entries:
                raise ValueError("Duplicate Live case")
            self.entries[case_id] = self._make(json.loads(data), "public_filing", path, entry["sha256"])

    @staticmethod
    def _make(packet, source, path, identity):
        task = Task.model_validate(packet["task"])
        if "holdout" in task.task_id.lower() or "private" in task.task_id.lower():
            raise ValueError("Sealed tasks are excluded from Live")
        return {
            "symbol": task.symbol, "decision_date": str(task.decision_date),
            "cutoff": close_available(task.decision_date).isoformat(), "horizon_sessions": task.horizon_sessions,
            "source": source, "path": path, "identity": identity,
        }

    def public(self, case_id):
        item = self.entries.get(case_id)
        return {k: v for k,v in item.items() if k != "path"} if item else None

    def packet(self, case_id):
        item = self.entries[case_id]
        if item["path"] is None:
            return synthetic_packet()
        body = item["path"].read_bytes()
        if hashlib.sha256(body).hexdigest() != item["identity"]:
            raise ValueError("Live packet changed")
        return json.loads(body)

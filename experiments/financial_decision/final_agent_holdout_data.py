"""Input projection for the sealed V3 Holdout population."""
from collections import Counter
from datetime import date, datetime
from pathlib import Path
import shutil

from qdrant_client import models
from tradingagents_lite.data import MarketView, read_tasks
from tradingagents_lite.schema import Bar

from . import final_agent_development as base

EXP = "final-agent-holdout-001"
PARTITION = "holdout-v3"
BASELINE = "b13fd5e24599a4df941d858031cf5b04568e8edf"
WORK = base.ROOT / "data" / EXP
OUT = base.ROOT / "results" / EXP
DEV = base.OUT
TASK_MANIFEST = base.TASKS / "manifest.json"
TASK_FILE = base.TASKS / "holdout.jsonl"
TASK_HASH = "85fac2965f9210fa25a3555ddca66eeaf6dbc5ff55f21ca95cffa81bb688b71d"
ARMS = ("H0", "H1", "H2")
INDEX = "holdout_v3_chunks"
DEV_MAP = dict(zip(ARMS, base.ARMS, strict=True))


def task_file_hash():
    return base.sha256(TASK_FILE)


def holdout_tasks():
    meta = base.load(TASK_MANIFEST)
    part = meta["partitions"]["holdout"]
    if part["sha256"] != TASK_HASH or task_file_hash() != TASK_HASH:
        raise ValueError("Sealed Holdout task digest differs")
    tasks = read_tasks(TASK_FILE)
    low, high = map(date.fromisoformat, part["selected_range"])
    if (len(tasks) != 100 or Counter(t.symbol for t in tasks) != part["tickers"]
            or any(not t.task_id.startswith("v3-holdout-") or not low <= t.decision_date <= high
                   or t.horizon_sessions != 5 for t in tasks)):
        raise ValueError("Frozen Holdout population differs")
    return tasks


def packet_dir(task_id):
    return WORK / "prediction" / task_id


def source_bars(task, market_manifest):
    """Read exactly through the decision bar; no next line is read."""
    entry = market_manifest["assets"][task.symbol]
    if entry["split_events"]:
        raise ValueError("Holdout ticker lacks a split-free price scale")
    bars = []
    path = base.PUBLIC / "market" / f"{task.symbol}.bars.jsonl"
    with path.open("rb", buffering=0) as stream:
        for line in stream:
            bar = Bar.model_validate_json(line)
            if (bar.day > task.decision_date or bar.available_at < base.close_available(bar.day)
                    or bar.available_at > base.close_available(task.decision_date)
                    or (bars and bars[-1].day >= bar.day)):
                raise ValueError("Historical price boundary or calendar violated")
            bars.append(bar)
            if bar.day == task.decision_date:
                break
    return MarketView(task, tuple(bars)).history


def source_chunks(evidence):
    # The frozen parser and chunker receive the same inputs with the Holdout partition tag.
    previous = base.pd.PARTITION
    base.pd.PARTITION = PARTITION
    try:
        return base.pd.document_chunks(evidence)
    finally:
        base.pd.PARTITION = previous


def ordered_locators(start, end):
    """Compare the frozen parser's numeric HTML block IDs and word offsets."""
    first, left = start
    last, right = end
    if not isinstance(left, int) or not isinstance(right, int) or left < 0 or right < 1:
        return False
    if first == last:
        return left < right
    if not first.startswith("html:") or not last.startswith("html:"):
        return False
    first_number, last_number = first[5:], last[5:]
    return first_number.isdecimal() and last_number.isdecimal() and int(first_number) < int(last_number)


def audit_scope(task, points):
    cutoff = base.close_available(task.decision_date)
    for point in points:
        row = point.payload
        if (row["ticker"] != task.symbol or row["dataset_partition"] != PARTITION
                or row["pit_level"] not in base.pr.PIT
                or datetime.fromtimestamp(row["eligible_ts"], cutoff.tzinfo) > cutoff
                or str(point.id) != row["chunk_id"] or not row["raw_hash"] or not row["source_url"]
                or not ordered_locators(row["start"], row["end"])):
            raise ValueError("Holdout index point outside the approved task scope")


class QueryEncoder:
    """The exactly cached frozen query embedding, without a cross-task cache mount."""
    def __init__(self, value):
        self.metadata = value["metadata"]
        self.vector = value["vector"]

    def encode(self, texts, *, query=False):
        if not query or texts != [base.pr.QUERY]:
            raise ValueError("Query differs from the frozen fixed S3 query")
        return [self.vector]


def prepare_inputs():
    if not (OUT / "preregistration.json").exists():
        raise ValueError("Holdout cannot be opened before preregistration")
    path = OUT / "holdout-manifest.json"
    if path.exists():
        raise ValueError("Holdout projections are already frozen")
    tasks = holdout_tasks()
    _, evidence, task_meta, fingerprints = base.pd.source_inputs()
    mpath = base.PUBLIC / "market" / "manifest.json"
    if base.sha256(mpath) != task_meta["market_manifest_sha256"]:
        raise ValueError("Frozen price snapshot manifest differs")
    prior = base.load(DEV / "r2-freeze.json")["immutable_data"]
    protected = {"development": base.WORK / "rag", "pilot": base.PILOT_WORK / "rag"}
    before = {name: base.tree(root) for name, root in protected.items()}
    if before["development"] != prior["index"]:
        raise ValueError("Original Development index differs")
    targets = WORK / "embedding"
    targets.mkdir(parents=True, exist_ok=True)
    source_cache = base.WORK / "embedding" / "embeddings.sqlite"
    if base.sha256(source_cache) != prior["embedding_cache"]["embeddings.sqlite"]:
        raise ValueError("Development vector cache differs")
    if not (targets / "embeddings.sqlite").exists():
        shutil.copyfile(source_cache, targets / "embeddings.sqlite")
    encoder = base.pd.encoder(WORK)
    if {k:v for k,v in encoder.metadata.items() if k != "device"} != base.load(DEV / "freeze.json")["index_audit"]["embedding_cache_reuse"]["encoder_identity"]:
        raise ValueError("Holdout encoder identity differs")
    query = {"metadata": encoder.metadata, "vector": encoder.encode([base.pr.QUERY], query=True)[0]}
    base.atomic(WORK / "query-vector.json", query)
    market = base.load(mpath)
    all_chunks = {}
    per_task = {}
    docs = {}
    for task in tasks:
        visible = [row for kind in ("sec_filing", "news") for row in evidence.view(task).visible(kind)]
        packet = {"task": task.model_dump(mode="json"),
                  "bars": [bar.model_dump(mode="json") for bar in source_bars(task, market)],
                  "evidence": [row.model_dump(mode="json") for row in visible],
                  "xbrl": base.pd.xbrl_packet(task, base.PUBLIC / "sec" / "fundamentals")}
        base.validate_packet(packet)
        folder = packet_dir(task.task_id)
        base.atomic(folder / "packet.json", packet)
        keys = set()
        for item in visible:
            if item.evidence_id not in docs:
                docs[item.evidence_id] = source_chunks(item)
            for row in docs[item.evidence_id]:
                key = row["chunk_id"]
                if key in all_chunks and all_chunks[key] != row:
                    raise ValueError("Conflicting frozen Holdout chunk")
                all_chunks[key] = row
                keys.add(key)
        per_task[task.task_id] = {"keys": sorted(keys), "documents": len(visible)}
    vectors = {}
    ordered = sorted(all_chunks)
    for start in range(0, len(ordered), 96):
        keys = ordered[start:start+96]
        vectors.update(zip(keys, encoder.encode([all_chunks[key]["text"] for key in keys]), strict=True))
        if start % 960 == 0:
            print(f"Embedding cache projection {start + len(keys)}/{len(ordered)}", flush=True)
    metadata = {}
    for task in tasks:
        folder = packet_dir(task.task_id)
        item = per_task[task.task_id]
        records = [models.PointStruct(id=key, vector=vectors[key], payload=all_chunks[key])
                   for key in item["keys"]]
        audit_scope(task, records)
        path = folder / "rag"
        with base.VectorStore(path, encoder, INDEX) as store:
            existing = {str(point.id): point.payload for point in store.scan()}
            if existing and existing != {str(point.id): point.payload for point in records}:
                raise ValueError("Existing Holdout shard differs")
            if not existing:
                for start in range(0, len(records), 128):
                    store.client.upsert(INDEX, records[start:start+128], wait=True)
            stored = list(store.scan())
            audit_scope(task, stored)
            if {str(point.id): point.payload for point in stored} != {str(point.id): point.payload for point in records}:
                raise ValueError("Task-scoped Qdrant projection differs")
        metadata[task.task_id] = {"packet_sha256": base.sha256(folder / "packet.json"),
                                  "index_file_sha256": base.tree(path), "chunk_count": len(records),
                                  "document_count": item["documents"]}
        if len(metadata) % 10 == 0:
            print(f"Scoped task indexes {len(metadata)}/100", flush=True)
    if before != {name: base.tree(root) for name, root in protected.items()} or base.sha256(source_cache) != prior["embedding_cache"]["embeddings.sqlite"]:
        raise ValueError("An original index or cache was modified")
    manifest = {"experiment": EXP, "count": 100, "partition": PARTITION, "task_file_sha256": TASK_HASH,
                "task_order": [t.task_id for t in tasks], "metadata": metadata, "arms": list(ARMS),
                "source_manifest_sha256": base.sha256(TASK_MANIFEST),
                "market_manifest_sha256": base.sha256(mpath), "evidence_sha256": fingerprints,
                "eligible_document_versions": len(docs), "unique_chunks": len(all_chunks),
                "query_vector_sha256": base.sha256(WORK / "query-vector.json"),
                "original_indexes_unchanged": True, "scoring_returns_read": False}
    base.atomic(OUT / "holdout-manifest.json", manifest)
    return manifest

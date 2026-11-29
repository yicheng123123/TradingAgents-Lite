"""Phase 3.3 control plane for preregistration, isolated prediction and sealing."""
import argparse
from collections import Counter
from contextlib import closing
from decimal import Decimal
from fcntl import flock, LOCK_EX, LOCK_NB
from multiprocessing.connection import Connection
import os
from pathlib import Path
import socket
import subprocess
import sys

from tradingagents_lite.token_budget import TokenBudgetExceeded

from . import final_agent_development_r2 as r2
from . import final_agent_holdout_data as d
from .final_agent_holdout_isolation import landlock_abi, receive, send

base, r1, require = d.base, r2.r1, r2.require
LIMIT = 3_000_000
MEAN = {"H0": Decimal(0), "H1": Decimal(463833)/80, "H2": Decimal(587439)/80}
THRESHOLDS = {"completion_n": 90, "common_pairs_n": 90, "citation_validity": 0.95,
              "pit_violations": 0, "coverage_delta_abs_max": 0.15, "cost_ratio_max": 2, "p95_ratio_max": 2}
MOCK_ROOT = d.WORK / "offline"


def ledger():
    return base.TokenBudget(base.LEDGER, global_limit=15_000_000, phase_limits=base.PHASES,
                            experiment_limit=LIMIT)


def capacity_and_receipts():
    with closing(r1.read_db(base.LEDGER)) as db, db:
        db.execute("BEGIN")
        db.row_factory = r2.r1.sqlite3.Row
        used = db.execute("SELECT coalesce(sum(charged_tokens),0) FROM token_attempts").fetchone()[0]
        b3 = db.execute("SELECT coalesce(sum(charged_tokens),0) FROM token_attempts WHERE phase='B3'").fetchone()[0]
        pending = db.execute("SELECT count(*) FROM token_attempts WHERE status='reserved'").fetchone()[0]
        require(pending == 0, "Unresolved shared TokenBudget reservations")
        attempts = [dict(row) for row in db.execute(
            "SELECT * FROM token_attempts WHERE experiment_id=? ORDER BY id", (d.EXP,))]
        child = sum(a["charged_tokens"] for a in attempts)
    return {"global_remaining": 15_000_000-used, "B3_remaining": base.PHASES["B3"]-b3,
            "child_remaining": LIMIT-child, "child_used": child, "pending_reservations": pending}, attempts


def admission(remaining, limits):
    n = Counter(cell.split(":", 1)[0] for cell in remaining)
    require(n.keys() <= MEAN.keys(), "Invalid Holdout arm")
    expected = sum((MEAN[arm] * n[arm] for arm in d.ARMS), Decimal(0))
    required = 2*expected + base.MAX_RES
    allowed = min(limits[key] for key in ("global_remaining", "B3_remaining", "child_remaining"))
    return {"remaining": {arm: n[arm] for arm in d.ARMS}, "expected_tokens": str(expected),
            "pressure_factor": 2, "required_tokens": str(required), "max_request_reservation": base.MAX_RES,
            "limits": limits, "passes": allowed >= required}


def archive_hashes():
    return {name: base.sha256(path) for name, path in {
        "protocol": base.ROOT / "docs" / "final-benchmark-protocol.md",
        "pilot": base.PILOT_OUT / "REPORT.md",
        **{name: d.DEV / name for name in
           ("REPORT.md", "summary.json", "prediction-seal.json", "r2-freeze.json",
            "budget-summary.json", "fault-tolerance-policy.json", "execution-audit.json", "freeze.json")},
        "v3_manifest": d.TASK_MANIFEST,
    }.items()}


def codes():
    files = [Path(__file__), Path(d.__file__)]
    for name in ("final_agent_holdout_worker.py", "final_agent_holdout_isolation.py", "final_agent_holdout_report.py"):
        files.append(base.ROOT / "scripts" / name)
    files.append(base.ROOT / "tests" / "test_final_agent_holdout.py")
    return {path.name: base.sha256(path) for path in files}


def preregister():
    require(base.git("rev-parse", "HEAD") == d.BASELINE, "Wrong Holdout baseline")
    r2_state = r2.completed_state()
    seal = base.load(d.DEV / "prediction-seal.json")
    require(seal["records_sha256"] == base.fp(r2_state["rows"])
            and seal["count"] == 240 and seal["status_counts"] == {"ok": 238, "failed": 2}
            and seal["ledger_receipts"]["ledger_receipts_match"], "Development seal differs")
    settlement = base.load(base.WORK / "settlement-analysis.json")
    execution = base.load(d.DEV / "execution-audit.json")
    summary = base.load(d.DEV / "summary.json")
    cost = base.load(d.DEV / "budget-summary.json")
    require(settlement["prediction_seal_sha256"] == base.sha256(d.DEV / "prediction-seal.json")
            and settlement["outcome_fingerprint_sha256"] == execution["outcome_fingerprint_sha256"]
            and execution["predictions_sealed_before_settlement"] and not execution["holdout_task_file_opened"]
            and execution["future_evidence_violations"] == 0
            and cost["global_pending_reservations"] == 0
            and base.load(d.DEV / "fault-tolerance-policy.json") == r2.POLICY, "Development settlement or policy differs")
    expected_pairs = {"development_80": 4.1, "additional_60": -1.9}
    for key, bp in expected_pairs.items():
        pair = summary["paired_comparisons"][key]["T2-T1"]
        require(round(10000*pair["mean_alpha_difference"], 1) == bp
                and pair["bootstrap_95_ci"][0] < 0 < pair["bootstrap_95_ci"][1], "Development contrast differs")
    groups = summary["groups"]["development_80"]
    require(groups["T1"]["total_tokens_charged"] == 463833
            and groups["T2"]["total_tokens_charged"] == 587439, "Frozen cost means differ")
    meta = base.load(d.TASK_MANIFEST)
    require(meta["partitions"]["holdout"]["count"] == 100 and meta["partitions"]["holdout"]["sha256"] == d.TASK_HASH
            and not meta["holdout_agent_executed"] and not meta["holdout_label_exported"], "Holdout manifest differs")
    limits, attempts = capacity_and_receipts()
    gate = admission([f"{arm}:{i}" for arm in d.ARMS for i in range(100)], limits)
    require(gate["passes"] and not attempts, "Initial Holdout budget pressure check failed")
    offline = d.OUT / "offline-audit.json"
    require(offline.exists() and base.load(offline)["status"] == "passed", "Offline isolation or Mock audit missing")
    require(landlock_abi() >= 3, "OS filesystem isolation unavailable")
    data = {"baseline": d.BASELINE, "protocol_sha256": base.sha256(d.OUT / "holdout-protocol.md"),
            "config_mapping": d.DEV_MAP, "H1": "cost-first default candidate", "H2": "research candidate",
            "development_archive_sha256": archive_hashes(), "algorithm": base.load(d.DEV / "freeze.json"),
            "holdout_task_sha256": d.TASK_HASH, "policy": r2.POLICY, "promotion_thresholds": THRESHOLDS,
            "offline_audit_sha256": base.sha256(offline), "code_sha256": codes(),
            "initial_budget": gate, "at_utc": r1.now(), "holdout_body_opened": False}
    base.atomic(d.OUT / "preregistration.json", data)
    print("Preregistered Holdout protocol and verified Development. Required:", gate["required_tokens"], flush=True)


def preparation_amendment():
    path = d.OUT / "preparation-audit-amendment.json"
    return base.sha256(path) if path.exists() else None


def verify_preregistered_code(old):
    current = codes()
    if old == current:
        return
    path = d.OUT / "preparation-audit-amendment.json"
    require(path.exists(), "Preregistered code differs without an audit amendment")
    value = base.load(path)
    changed = {name for name, digest in current.items() if old.get(name) != digest}
    require(value["previous_code_sha256"] == old and value["revised_code_sha256"] == current
            and set(old) == set(current)
            and changed == {"final_agent_holdout.py", "final_agent_holdout_data.py", "test_final_agent_holdout.py"}
            and value["reason"] == "Correct numeric HTML source locator audit"
            and value["preregistration_sha256"] == base.sha256(d.OUT / "preregistration.json")
            and value["algorithm_unchanged"] is True,
            "Preparation amendment does not match the corrected code")


def check_preregistration():
    path = d.OUT / "preregistration.json"
    require(path.exists(), "Missing Holdout preregistration")
    value = base.load(path)
    require(value["baseline"] == d.BASELINE and value["protocol_sha256"] == base.sha256(d.OUT / "holdout-protocol.md")
            and value["development_archive_sha256"] == archive_hashes()
            and value["promotion_thresholds"] == THRESHOLDS
            and value["config_mapping"] == d.DEV_MAP and value["policy"] == r2.POLICY
            and value["offline_audit_sha256"] == base.sha256(d.OUT / "offline-audit.json"),
            "Preregistered configuration or archives changed")
    verify_preregistered_code(value["code_sha256"])
    require(base.git("merge-base", d.BASELINE, "HEAD") == d.BASELINE
            and not base.git("diff", "--name-only", d.BASELINE, "--", "tradingagents_lite", "tasks"),
            "Frozen algorithm or task source changed")
    return value


class BudgetBroker:
    def __init__(self, budget, cell):
        self.budget = budget
        self.cell = cell
        self.open = set()

    def dispatch(self, method, args, kwargs):
        if method == "reserve":
            expected = {"experiment_id": d.EXP, "phase": "B3", "task_id": self.cell,
                        "model": base.MODEL, "attempt_number": 1, "max_output_tokens": base.OUTPUT}
            require(not args and all(kwargs.get(k) == v for k, v in expected.items())
                    and not self.open and 0 < kwargs["request_bytes"] <= base.PROMPT
                    and 1 <= kwargs["logical_call"] <= base.CALLS, "Invalid Holdout reservation scope")
            receipt = self.budget.reserve(**kwargs)
            self.open.add(receipt[0])
            return receipt
        if method == "can_reserve":
            require(kwargs == {"experiment_id": d.EXP, "phase": "B3"} and len(args) == 1,
                    "Invalid Holdout capacity scope")
            return self.budget.can_reserve(*args, **kwargs)
        require(method in {"settle_usage", "settle_unknown"} and len(args) == 1 and args[0] in self.open,
                "Invalid Holdout settlement scope")
        result = getattr(self.budget, method)(*args, **kwargs)
        self.open.remove(args[0])
        return result


def isolated_prediction(arm, packet, query, scratch, budget, deny, *, mock=False):
    """Only sanitized packet paths and the atomic budget RPC cross the process boundary."""
    scratch.mkdir(parents=True, exist_ok=True)
    cell = f"{arm}:{packet.parent.name}"
    a, b = socket.socketpair()
    fd = b.fileno()
    cmd = [sys.executable, "-m", "scripts.final_agent_holdout_worker", "--fd", str(fd),
           "--arm", arm, "--packet", str(packet), "--query", str(query), "--scratch", str(scratch)]
    for path in deny:
        cmd.extend(("--deny", str(path)))
    if mock:
        cmd.append("--mock")
    broker = BudgetBroker(budget, cell)
    # A one-process transport per cell keeps the Landlock grant specific to this packet/shard.
    with Connection(a.detach()) as channel, b:
        proc = subprocess.Popen(cmd, cwd=base.ROOT, pass_fds=(fd,), close_fds=True)
        b.close()
        try:
            while channel.poll(180):
                message = receive(channel)
                if message[0] == "prediction":
                    require(not broker.open and proc.wait(timeout=20) == 0, "Predictor ended with unsettled reservations")
                    return message[1]
                require(message[0] == "budget", "Unexpected predictor message")
                try:
                    result = broker.dispatch(*message[1:])
                except TokenBudgetExceeded as exc:
                    send(channel, ("denied", (exc.reason, exc.required, exc.available)))
                else:
                    send(channel, ("ok", result))
            raise RuntimeError("Isolated predictor stopped responding")
        except EOFError as exc:
            raise RuntimeError(f"Isolated predictor exited without a terminal result (exit {proc.poll()})") from exc
        finally:
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=15)


def preflight_offline():
    """Actual Landlock and frozen H0/H1/H2 paths using only Development inputs."""
    dev = base.load(d.DEV / "development-manifest.json")
    preflight = base.load(base.WORK / "retrieval-preflight.json")
    task_ids = {row["task_id"]: row for row in preflight["retrieval"]["tasks"]}
    task_id = next(t for t in dev["task_order"] if task_ids[t]["delivered_evidence"])
    no_evidence = next(t for t in dev["task_order"] if not task_ids[t]["eligible_chunks"])
    guard = MOCK_ROOT / "scoring-canary"
    guard.parent.mkdir(parents=True, exist_ok=True)
    guard.write_text("mock future score", encoding="utf-8")
    encoder = base.pd.encoder(base.WORK)
    fixed_query = base.pr.QUERY
    query = MOCK_ROOT / "query.json"
    base.atomic(query, {"metadata": encoder.metadata, "vector": encoder.encode([fixed_query], query=True)[0]})
    budget = base.TokenBudget(MOCK_ROOT / f"mock-{os.getpid()}.sqlite",
                              global_limit=15_000_000, phase_limits=base.PHASES, experiment_limit=LIMIT)
    results = []
    for name, task in (("with-evidence", task_id), ("empty", no_evidence)):
        packet = MOCK_ROOT / task / "packet.json"
        value = base.load(base.WORK / "packets" / f"{task}.json")
        base.atomic(packet, value)
        local_cache = base.pd.encoder(MOCK_ROOT)
        with base.VectorStore(packet.parent / "rag", local_cache, d.INDEX) as store:
            points, _ = base.unique_chunks([row for item in value["evidence"]
                                            for row in d.source_chunks(base.pd.Evidence.model_validate(item))])
            if points:
                store.put(list(points.values()), id_key="chunk_id", text_key="text")
        selected = d.ARMS if name == "with-evidence" else ("H2",)
        for arm in selected:
            row = isolated_prediction(arm, packet, query, MOCK_ROOT / "temp", budget, [guard], mock=True)
            evidence = sum((event.get("retrieval_trace") or {}).get("selected_count", 0)
                           for event in row["tool_trace"])
            require(row["status"] == "ok" and not row["system_fault"], f"Mock path failed: {arm}")
            require(bool(evidence) == (arm == "H2" and name == "with-evidence"), "Wrong mock RAG delivery")
            require(row["verification"].get("passed"), "Mock citation check failed")
            results.append({"arm": arm, "case": name, "calls": len(row["calls"]), "retrieval_items": evidence})
    base.atomic(d.OUT / "offline-audit.json", {"status": "passed", "results": results,
                "real_requests": 0, "landlock_abi": landlock_abi(), "scoring_canary_denied": True})
    print("Offline Mock and Landlock passed.", flush=True)


def freeze():
    check_preregistration()
    path = d.OUT / "freeze.json"
    require(not path.exists(), "Holdout execution freeze already exists")
    manifest = base.load(d.OUT / "holdout-manifest.json")
    live, attempts = capacity_and_receipts()
    cells = [f"{arm}:{t}" for arm in d.ARMS for t in manifest["task_order"]]
    gate = admission(cells, live)
    require(len(cells) == 300 and not attempts and gate["passes"], "Holdout budget or order differs")
    value = {"baseline": d.BASELINE, "preregistration_sha256": base.sha256(d.OUT / "preregistration.json"),
             "manifest_sha256": base.sha256(d.OUT / "holdout-manifest.json"),
             "cells_sha256": base.fp(cells), "algorithm": base.load(d.DEV / "freeze.json"),
             "code_sha256": codes(), "policy": r2.POLICY, "thresholds": THRESHOLDS, "initial_admission": gate,
             "preparation_amendment_sha256": preparation_amendment(),
             "limits": {"global": 15_000_000, "phase_limits": base.PHASES, "child": LIMIT}, "at_utc": r1.now()}
    base.atomic(path, value)
    print("Frozen 300 Holdout cells.", flush=True)


def verified_freeze():
    check_preregistration()
    path = d.OUT / "freeze.json"
    v = base.load(path)
    m = base.load(d.OUT / "holdout-manifest.json")
    cells = [f"{arm}:{t}" for arm in d.ARMS for t in m["task_order"]]
    require(v["baseline"] == d.BASELINE and v["preregistration_sha256"] == base.sha256(d.OUT / "preregistration.json")
            and v["manifest_sha256"] == base.sha256(d.OUT / "holdout-manifest.json") and v["code_sha256"] == codes()
            and v["cells_sha256"] == base.fp(cells) and len(set(cells)) == len(cells) == 300
            and v["algorithm"] == base.load(d.DEV / "freeze.json") and v["policy"] == r2.POLICY
            and v["thresholds"] == THRESHOLDS
            and v["preparation_amendment_sha256"] == preparation_amendment()
            and v["limits"] == {"global": 15_000_000, "phase_limits": base.PHASES, "child": LIMIT},
            "Freeze no longer matches authorized plan")
    return m, cells, base.sha256(path)


def reconcile(raw, attempts, cells, identity):
    rows = {}
    requests = Counter()
    allowed = set(cells)
    grouped = {}
    for item in attempts:
        require(item["task_id"] in allowed and item["phase"] == "B3" and item["model"] == base.MODEL
                and item["status"] in {"succeeded", "failed"} and item["attempt_number"] == 1
                and not item["is_retry"], "Unapproved, retried or unsettled B3 receipt")
        grouped.setdefault(item["task_id"], []).append(item)
    faults = {}
    for cell, raw_row, digest in raw:
        row = base.json.loads(raw_row)
        require(digest == identity and f"{row['arm']}:{row['task_id']}" == cell and cell in allowed
                and row["status"] in {"ok", "failed"}, "Illegal Holdout checkpoint identity")
        require(not any(e.get("code") in r2.report.PIT_CODES for e in row.get("errors", []))
                and not (set(row.get("verification", {}).get("violations", [])) & r2.report.PIT_CODES),
                "PIT violation")
        rows[cell] = row
        calls = row["calls"]
        receipts = grouped.pop(cell, [])
        require((row["arm"] == "H0" and not calls) or (row["arm"] != "H0" and calls),
                "Unexpected real-call count for Holdout arm")
        require(all(c.get("attempt") == 1 and c.get("status") != "blocked" for c in calls),
                "Blocked or retried Holdout call")
        require([r2.row_receipt_key(cell, c) for c in calls] == [r2.ledger_receipt_key(r) for r in receipts],
                "Holdout checkpoint request hashes or receipts differ")
        requests[cell] = len(receipts)
        if row.get("system_fault"):
            faults[cell] = r2.timeout_receipt(cell, row, calls, receipts)
            calls, receipts = calls[:-1], receipts[:-1]
        for call, receipt in zip(calls, receipts, strict=True):
            require(call.get("actual_model") == base.MODEL and not call.get("usage_unknown")
                    and receipt["usage_known"] == 1 and not receipt["usage_missing"], "Unknown usage or model identity")
    require(not grouped, "Unmatched Holdout billing receipts")
    executed = cells[:len(rows)]
    require(set(rows) == set(executed), "Missing or out-of-order Holdout terminal checkpoints")
    rank = {cell: index for index, cell in enumerate(executed)}
    receipt_order = [item["task_id"] for item in attempts]
    require(receipt_order == sorted(receipt_order, key=rank.get), "Holdout receipts violate plan order")
    events, threshold = r2.timeout_events(executed, faults)
    return rows, events, threshold


def init_checkpoint(path):
    db = r1.sqlite3.connect(path, timeout=30)
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA synchronous=FULL")
    db.execute("CREATE TABLE IF NOT EXISTS cells(name TEXT PRIMARY KEY,row TEXT NOT NULL,freeze TEXT NOT NULL)")
    return db


def verified_state(db, cells, identity):
    limits, attempts = capacity_and_receipts()
    raw = db.execute("SELECT name,row,freeze FROM cells ORDER BY name").fetchall()
    rows, events, threshold = reconcile(raw, attempts, cells, identity)
    return {"raw": raw, "rows": rows, "events": events, "threshold": threshold, "attempts": attempts,
            "remaining": cells[len(rows):], "budget": admission(cells[len(rows):], limits)}


def record_boundary(state):
    path = d.OUT / "remaining-budget-audit.json"
    event = {"at_utc": r1.now(), "terminal": len(state["rows"]), "checkpoint_sha256": base.fp(state["raw"]),
             "receipts_sha256": base.fp(state["attempts"]), "threshold_reached": state["threshold"], **state["budget"]}
    log = base.load(path) if path.exists() else []
    if log:
        last = log[-1]
        expected = last["checkpoint_sha256"]
        # Recreate the old prefix by consuming the validated task order, never the outcomes.
        if len(state["rows"]) == last["terminal"]:
            require(event["checkpoint_sha256"] == expected, "Previously audited checkpoint differs")
        else:
            require(len(state["rows"]) == last["terminal"]+1, "Checkpoint grew outside the dispatch boundary")
            old_rows = [row for row in state["raw"] if row[0] != state["last_executed"]]
            require(base.fp(old_rows) == expected, "Previously audited checkpoint was lost")
    log.append(event)
    base.atomic(path, log)
    r2.save_jsonl(d.OUT / "fault-events.jsonl", state["events"])


def execute():
    m, cells, identity = verified_freeze()
    require(not (d.WORK / "system-stop.json").exists(), "Unresolved Holdout stop")
    require(not (d.OUT / "prediction-seal.json").exists(), "Holdout predictions already sealed")
    query = d.WORK / "query-vector.json"
    require(base.sha256(query) == m["query_vector_sha256"], "Frozen query embedding changed")
    deny = [base.PUBLIC / "market" / "SPY.bars.jsonl", d.TASK_FILE,
            base.LEDGER, base.WORK / "settlement-analysis.json", d.WORK / "offline" / "scoring-canary"]
    budget = ledger()
    with closing(init_checkpoint(d.WORK / "predictions.sqlite")) as db:
        try:
            while True:
                state = verified_state(db, cells, identity)
                state["last_executed"] = cells[len(state["rows"])-1] if state["rows"] else None
                record_boundary(state)
                require(not state["threshold"], "Holdout timeout threshold reached")
                require(state["budget"]["passes"], "Insufficient remaining Holdout budget")
                if not state["remaining"]:
                    break
                cell = state["remaining"][0]
                arm, task = cell.split(":", 1)
                folder = d.packet_dir(task)
                metadata = m["metadata"][task]
                packet = folder / "packet.json"
                require(base.sha256(packet) == metadata["packet_sha256"]
                        and base.tree(folder / "rag") == metadata["index_file_sha256"],
                        "Task packet or index fingerprint differs")
                other = next(t for t in m["task_order"] if t != task)
                row = isolated_prediction(arm, packet, query, folder / "scratch", budget,
                                          [*deny, d.packet_dir(other) / "packet.json"])
                require(cell == f"{row['arm']}:{row['task_id']}", "Isolated predictor returned another cell")
                require(base.tree(folder / "rag") == metadata["index_file_sha256"], "Scoped index changed during prediction")
                with db:
                    db.execute("INSERT INTO cells VALUES (?,?,?)",
                               (cell, base.json.dumps(row, ensure_ascii=False, sort_keys=True), identity))
                print(f"{cell} {row['status']} fault={row.get('system_fault') or '-'}", flush=True)
        except Exception as exc:
            base.atomic(d.WORK / "system-stop.json", {"at_utc": r1.now(), "error_type": type(exc).__name__,
                         "reason": str(exc) if isinstance(exc, ValueError) else None})
            raise
    print("All 300 terminal predictions accounted for.", flush=True)


def completed():
    require(not (d.WORK / "system-stop.json").exists(), "Unresolved Holdout stop")
    _, cells, identity = verified_freeze()
    with closing(r1.read_db(d.WORK / "predictions.sqlite")) as db:
        state = verified_state(db, cells, identity)
    require(len(state["rows"]) == 300 and not state["remaining"] and not state["threshold"],
            "Unresolved or incomplete Holdout predictions")
    last = base.load(d.OUT / "remaining-budget-audit.json")[-1]
    require(last["terminal"] == 300 and last["passes"] and last["checkpoint_sha256"] == base.fp(state["raw"])
            and last["receipts_sha256"] == base.fp(state["attempts"]), "Final budget/admission checkpoint differs")
    return state, identity


def seal_value(state, identity):
    return {"status": "sealed", "count": 300, "experiment": d.EXP, "freeze_sha256": identity,
            "records_sha256": base.fp(state["rows"]), "checkpoint_sha256": base.fp(state["raw"]),
            "ledger_receipts_sha256": base.fp(state["attempts"]),
            "statuses": dict(Counter(r["status"] for r in state["rows"].values())),
            "timeouts": len(state["events"])}


def seal():
    state, identity = completed()
    value = seal_value(state, identity)
    path = d.OUT / "prediction-seal.json"
    if path.exists():
        existing = base.load(path)
        require({**value, "at_utc": existing["at_utc"]} == existing, "Holdout seal differs")
    else:
        base.atomic(path, {**value, "at_utc": r1.now()})
    print("Sealed 300 verified terminal Holdout rows.", flush=True)


def main():
    commands = {"offline": preflight_offline, "preregister": preregister, "prepare": d.prepare_inputs,
                "freeze": freeze, "execute": execute, "seal": seal}
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("command", choices=commands)
    command = ap.parse_args().command
    d.WORK.mkdir(parents=True, exist_ok=True)
    with (d.WORK / "runner.lock").open("a+") as lock:
        flock(lock, LOCK_EX | LOCK_NB)
        if command == "preregister":
            require(not (d.OUT / "preregistration.json").exists(), "Holdout already preregistered")
        if command == "prepare":
            check_preregistration()
        commands[command]()


if __name__ == "__main__":
    main()

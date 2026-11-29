"""Phase 3.2-R2: bounded transport-timeout tolerance for frozen Development."""
import argparse
from collections import Counter, defaultdict
from contextlib import closing, ExitStack
from decimal import Decimal
import json
from pathlib import Path
import subprocess

from tradingagents_lite.provider import ModelCallError

from . import final_agent_development_resume as r1

base, report, require = r1.base, r1.report, r1.require
BASELINE = "16bdf71928bc8e5c80e143ceb915936b94538e7e"
R1_FREEZE = "cfdc2e23080fb7f96289ddee8b0c746ba28865fe1c866c08f658c4938e50db84"
INITIAL_ROWS = "516fd7d8d9e10383823ebe8b817a2ba53f75fb905afdc2bec3e8c17b3de27f5b"
INITIAL_RECEIPTS = "db2fa7e8de1be670ddb9fdc91a212ba752e56bd29d6fede0fe648fabf5a30ebf"
FREEZE = "r2-freeze.json"
POLICY = {"timeout_seconds": 25, "sdk_retries": 0, "backend_retries": 0,
          "consecutive_timeout_stop": 3, "cumulative_r2_timeout_stop": 5,
          "retry_terminal_failure": False, "only_reconciled_provider_timeout_is_tolerated": True}
MEANS = {"T1": Decimal("5793.30"), "T2": Decimal("7195.75")}
AUDIT_FILES = ("r2-protocol-amendment.md", "r2-timeout-resolution.json", "fault-tolerance-policy.json")


def budget_record(remaining, balance):
    counts = Counter(cell.split(":", 1)[0] for cell in remaining)
    require(counts.keys() <= MEANS.keys(), "Unapproved arm in remaining budget")
    expected = sum((MEANS[arm] * counts[arm] for arm in MEANS), Decimal(0))
    required = 2 * expected + base.MAX_RES
    available = min(balance[key] for key in ("child_remaining", "B2_remaining", "global_remaining"))
    return {
        "remaining_by_arm": {arm: counts[arm] for arm in MEANS},
        "pilot_mean_tokens_by_arm": {arm: str(tokens) for arm, tokens in MEANS.items()},
        "expected": str(expected), "stress_multiplier": 2, "max_request_reservation": base.MAX_RES,
        "required": str(required), "balance": balance, "pending_reservations": 0,
        "passes": available >= required,
    }


def remaining_order(manifest, completed):
    pilot = {row["task_id"] for row in base.load(base.PILOT_OUT / "pilot-manifest.json")["tasks"]}
    full = [f"{arm}:{task}" for arm in base.ARMS for task in manifest["task_order"] if task not in pilot]
    return [cell for cell in full if cell not in completed]


def row_receipt_key(cell, call):
    return (cell, call["request_sha256"], call["charged_tokens"], call["reserved_tokens"],
            call["logical_call"], call["attempt"], call["request_bytes"], call.get("error_code"))


def ledger_receipt_key(item):
    return (item["task_id"], item["request_sha256"], item["charged_tokens"], item["reservation_tokens"],
            item["logical_call"], item["attempt_number"], item["request_bytes"], item["error_code"])


def timeout_receipt(cell, row, calls, receipts):
    fault_call = calls[-1] if calls else {}
    require(row["status"] == "failed" and row.get("system_fault") == "timeout"
            and sum(c.get("error_code") == "timeout" for c in calls) == 1
            and fault_call.get("error_code") == "timeout" and fault_call.get("status") == "error"
            and fault_call.get("usage_unknown") is True
            and fault_call.get("attempt") == 1 and fault_call.get("http_status") is None
            and not fault_call.get("response_id"), "Terminal row lacks a unique final provider timeout")
    require(bool(receipts) and ledger_receipt_key(receipts[-1]) == row_receipt_key(cell, fault_call),
            "Timeout receipt missing or request followed the timeout")
    receipt = receipts[-1]
    require(receipt["status"] == "failed" and receipt["usage_known"] == 0 and receipt["usage_missing"] == 1
            and receipt["charged_tokens"] == receipt["reservation_tokens"]
            and receipt["reservation_tokens"] == base.TokenBudget.reservation_size(
                receipt["request_bytes"], base.OUTPUT), "Timeout reservation was not settled conservatively")
    errors = row.get("errors", [])
    serious = {e.get("code") for e in errors} | {e.get("error_code") for e in row.get("agent_trace", [])}
    require(any(e.get("code") == "timeout" and e.get("stage") == "model" for e in errors)
            and not (serious & (base.run.SYSTEM - {"timeout"}))
            and not any(e.get("name") == "rag_search" and e.get("status") == "error"
                        for e in row.get("tool_trace", [])), "Timeout has a second unresolved fault")
    return receipt


def reconcile(raw, attempts, permitted_historical, r2_cells):
    """Verify every receipt and allow only a frozen or policy-covered timeout."""
    indexed = defaultdict(list)
    for item in attempts:
        require(item["phase"] == base.PHASE and item["model"] == base.MODEL
                and item["status"] in {"succeeded", "failed"} and item["attempt_number"] == 1
                and not item["is_retry"], "Invalid, pending, retried or denied receipt")
        indexed[item["task_id"]].append(item)
    rows, origins, faults = {}, {}, {}
    for cell, serialized, identity, origin in raw:
        row = json.loads(serialized)
        require(identity == r1.ORIGINAL and cell == f"{row['arm']}:{row['task_id']}"
                and row["status"] in {"ok", "failed"} and origin in {"new", "pilot_reuse"},
                "Checkpoint identity, origin or terminal status differs")
        require(not any(e.get("code") in report.PIT_CODES for e in row.get("errors", []))
                and not (set(row.get("verification", {}).get("violations", [])) & report.PIT_CODES),
                "PIT or citation scope violation")
        rows[cell], origins[cell] = row, origin
        receipts = indexed.pop(cell, [])
        if origin == "pilot_reuse":
            require(not receipts and not row.get("system_fault"), "Unexpected Pilot fault or recharged request")
            continue
        calls = row.get("calls", [])
        require(all(c.get("attempt") == 1 and c.get("status") != "blocked" for c in calls),
                "Blocked or retried request")
        require([row_receipt_key(cell, c) for c in calls] == [ledger_receipt_key(i) for i in receipts],
                "Checkpoint and ledger receipts differ")
        if row.get("system_fault"):
            require(cell in permitted_historical or cell in r2_cells, "Unresolved system fault")
            item = timeout_receipt(cell, row, calls, receipts)
            if cell in permitted_historical:
                old = permitted_historical[cell]
                require(old["row_sha256"] == base.fp(row) and old["ledger_receipt"] == item,
                        "Historical timeout differs from authorized receipt")
            faults[cell] = item
            calls, receipts = calls[:-1], receipts[:-1]
        for call, item in zip(calls, receipts, strict=True):
            require(item["usage_known"] == 1 and item["usage_missing"] == 0
                    and call.get("actual_model") == base.MODEL and not call.get("usage_unknown")
                    and not call.get("usage_missing"), "Unknown usage or invalid model identity")
    require(not indexed, "Ledger contains requests without terminal checkpoints")
    require(permitted_historical.keys() <= faults.keys(), "Historical timeout checkpoint lost")
    receipt = {"ledger_receipts_match": True, "new_requests": len(attempts),
               "authorized_system_faults": len(faults),
               "new_rows": sum(x == "new" for x in origins.values()),
               "reused_rows": sum(x == "pilot_reuse" for x in origins.values())}
    return rows, origins, faults, receipt


def timeout_events(executed, faults):
    """Replay thresholds from the frozen suffix, including after interruption."""
    total = consecutive = 0
    events = []
    stopped = False
    for cell in executed:
        require(not stopped, "A request ran after the frozen timeout threshold")
        if cell not in faults:
            consecutive = 0
            continue
        total += 1
        consecutive += 1
        stopped = (consecutive >= POLICY["consecutive_timeout_stop"]
                   or total >= POLICY["cumulative_r2_timeout_stop"])
        item = faults[cell]
        events.append({"task_hash": base.H(cell.encode()).hexdigest()[:24], "arm": cell.split(":")[0],
                       "kind": "provider_timeout", "request_sha256": item["request_sha256"],
                       "ledger_receipt_id": item["id"], "provider_usage": "UNKNOWN",
                       "reservation_tokens": item["reservation_tokens"],
                       "charged_tokens": item["charged_tokens"], "terminal_status": "failed",
                       "r2_consecutive_timeouts": consecutive, "r2_cumulative_timeouts": total,
                       "threshold_reached": stopped})
    return events, stopped


def original_events():
    first = base.load(base.OUT / "timeout-resolution.json")
    second = base.load(base.OUT / "r1-stop-audit.json")
    return {
        first["cell"]: {"row_sha256": first["timeout_row_sha256"], "ledger_receipt": first["timeout_receipt"]},
        second["runner_stop_event"]["cell"]: {"row_sha256": second["terminal_checkpoint_sha256"],
                                             "ledger_receipt": second["ledger_receipt"]},
    }


def read_state():
    with closing(r1.read_db(base.WORK / "predictions.sqlite")) as db:
        raw = r1.rows_from(db)
    with closing(r1.read_db(base.LEDGER)) as db, db:
        db.execute("BEGIN")
        attempts = r1.ledger_rows(db)
        balance = r1.capacity(db, r1.LIMIT)
        migration = db.execute("SELECT details_json FROM budget_migrations WHERE migration_id=?",
                               (r1.MIGRATION,)).fetchone()
        require(migration is not None and json.loads(migration[0]) ==
                base.load(base.OUT / "budget-reallocation.json"), "Original child migration differs")
    return raw, attempts, balance


def audit_initial():
    require(base.git("rev-parse", "HEAD") == BASELINE, "Wrong R2 baseline")
    _, manifest = r1.original_inputs()
    r1_freeze_path = base.OUT / "resume-freeze.json"
    require(base.sha256(r1_freeze_path) == R1_FREEZE, "R1 freeze changed")
    old = base.load(r1_freeze_path)
    execution = base.load(base.OUT / "execution-audit.json")
    budget = base.load(base.OUT / "budget-summary.json")
    require(old["code_sha256"] == r1.code_hashes()
            and old["audit_sha256"] == {name: base.sha256(base.OUT / name) for name in r1.AUDIT_FILES}
            and old["stop_archive_sha256"] == base.tree(base.OUT / "phase-3.2-stop"), "R1 freeze provenance differs")
    require(execution["settlement_executed"] is False and execution["holdout_accessed"] is False
            and budget["child_limit"] == r1.LIMIT
            and execution["r1_stop_event_sha256"] == base.sha256(base.WORK / "resume-system-stop.json"),
            "R1 archived status differs")
    require(not any(path.exists() for path in (base.OUT / "prediction-seal.json",
                base.WORK / "settlement-analysis.json", base.WORK / "r2-system-stop.json")),
            "Unexpected seal, settlement or stop")
    raw, attempts, balance = read_state()
    require(base.fp(raw) == INITIAL_ROWS and base.fp(attempts) == INITIAL_RECEIPTS
            and balance["child_used"] == 228952, "R1 checkpoint or ledger differs")
    rows, origins, faults, receipt = reconcile(raw, attempts, original_events(), set())
    require(Counter(row["status"] for row in rows.values()) == {"ok": 158, "failed": 2}
            and len(faults) == 2 and receipt["reused_rows"] == 60
            and Counter((row["arm"], row["status"]) for row in rows.values()) ==
            {("T0", "ok"): 80, ("T1", "ok"): 58, ("T1", "failed"): 2, ("T2", "ok"): 20},
            "Archived terminal counts differ")
    require(len(attempts) == 117 and sum(x["usage_known"] for x in attempts) == 115
            and sum(x["charged_tokens"] for x in attempts if x["usage_known"]) == 214450
            and sorted(x["charged_tokens"] for x in faults.values()) == [5067, 9435], "Usage totals differ")
    order = remaining_order(manifest, rows)
    require(order == r1.verify_progress(raw, attempts, old)
            and Counter(cell.split(":")[0] for cell in order) == {"T1": 20, "T2": 60},
            "Remaining cells differ from R1 and original plan")
    require(all(base.fp(rows[item["cell"]]) == item["row_sha256"] and origins[item["cell"]] == "pilot_reuse"
                for item in base.load(base.OUT / "pilot-reuse-audit.json")["reused_rows"]), "Pilot checkpoint differs")
    return raw, attempts, balance, order


def code_hashes():
    return {str(path.relative_to(base.ROOT)): base.sha256(path) for path in
            (Path(__file__), Path(r1.__file__), Path(base.__file__), Path(report.__file__),
             base.ROOT / "tradingagents_lite/provider.py",
             base.ROOT / "tests/test_final_development_r2.py")}


def save_jsonl(path, items):
    temp = path.with_suffix(".tmp")
    temp.write_text("".join(json.dumps(item, ensure_ascii=False, sort_keys=True) + "\n"
                            for item in items), encoding="utf-8")
    temp.replace(path)


def authorize():
    raw, attempts, balance, order = audit_initial()
    admission = budget_record(order, balance)
    require(admission["passes"], "Insufficient remaining-work budget")
    manifest = base.verify_prepared()
    old = base.load(base.OUT / "resume-freeze.json")
    require(r1.immutable_data() == old["immutable_data"], "Index or embedding cache changed")
    pilot = base.audit_pilot({item["task_id"]: item["packet_sha256"] for item in manifest["tasks"]})
    require(pilot == base.load(base.OUT / "pilot-reuse-audit.json"), "Original Pilot audit differs")
    archive = base.OUT / "phase-3.2-r1-stop"
    archive.mkdir(exist_ok=True)
    for name in ("REPORT.md", "summary.json", "execution-audit.json", "budget-summary.json",
                 "predictions.jsonl", "paired-ablation.json", "action-transition-analysis.json",
                 "failure-attribution.json", "TESTS.md", "COMMANDS.md", "r1-stop-audit.json",
                 "r1-system-stop.json"):
        recorded = subprocess.check_output(["git", "show", f"{BASELINE}:results/{base.EXP}/{name}"],
                                           cwd=base.ROOT)
        require((base.OUT / name).read_bytes() == recorded, f"Original R1 archive differs: {name}")
        (archive / name).write_bytes(recorded)
    base.atomic(base.OUT / "r2-timeout-resolution.json", {
        "event": "authorize_continuation_past_r1_timeout_only",
        "authorized_at_utc": r1.now(), "baseline": BASELINE, "r1_resume_freeze_sha256": R1_FREEZE,
        "r1_stop_sha256": base.sha256(base.WORK / "resume-system-stop.json"),
        "historical_terminal_failures": original_events(), "retry_authorized": False,
        "amount_refunded": 0, "provider_usage": "UNKNOWN",
    })
    base.atomic(base.OUT / "fault-tolerance-policy.json", POLICY)
    base.atomic(base.OUT / FREEZE, {
        "baseline": BASELINE, "status": "authorized", "created_at_utc": r1.now(),
        "original_freeze_sha256": r1.ORIGINAL, "r1_freeze_sha256": R1_FREEZE,
        "task_manifest_sha256": base.sha256(base.OUT / "development-manifest.json"),
        "initial_checkpoint_sha256": INITIAL_ROWS, "initial_receipts_sha256": INITIAL_RECEIPTS,
        "initial_rows": {row[0]: base.fp(row) for row in raw},
        "initial_receipt_last_id": attempts[-1]["id"], "remaining_order": order,
        "fixed_configuration": base.load(base.OUT / "freeze.json"),
        "limits": {"development": r1.LIMIT, "global": 15_000_000, "phases": base.PHASES},
        "initial_budget_admission": admission, "immutable_data": old["immutable_data"],
        "r1_archive_sha256": base.tree(archive), "code_sha256": code_hashes(),
        "audit_sha256": {name: base.sha256(base.OUT / name) for name in AUDIT_FILES},
    })
    print(f"R2 frozen for {len(order)} cells. Initial required Tokens: {admission['required']}", flush=True)


def load_authorization():
    original, manifest = r1.original_inputs()
    path = base.OUT / FREEZE
    require(path.exists(), "No R2 authorization")
    freeze = base.load(path)
    require(freeze["baseline"] == BASELINE and freeze["status"] == "authorized"
            and base.git("merge-base", BASELINE, "HEAD") == BASELINE
            and freeze["original_freeze_sha256"] == r1.ORIGINAL
            and freeze["r1_freeze_sha256"] == base.sha256(base.OUT / "resume-freeze.json") == R1_FREEZE
            and freeze["fixed_configuration"] == original and freeze["code_sha256"] == code_hashes()
            and freeze["task_manifest_sha256"] == base.sha256(base.OUT / "development-manifest.json")
            and freeze["initial_checkpoint_sha256"] == INITIAL_ROWS
            and freeze["initial_receipts_sha256"] == INITIAL_RECEIPTS
            and freeze["limits"] == {"development": r1.LIMIT, "global": 15_000_000, "phases": base.PHASES},
            "R2 freeze identity or code differs")
    require(len(freeze["initial_rows"]) == 160 and len(freeze["remaining_order"]) == 80
            and freeze["remaining_order"] == remaining_order(manifest, freeze["initial_rows"]),
            "R2 ordered suffix differs")
    require(freeze["audit_sha256"] == {name: base.sha256(base.OUT / name) for name in AUDIT_FILES}
            and freeze["r1_archive_sha256"] == base.tree(base.OUT / "phase-3.2-r1-stop")
            and base.load(base.OUT / "fault-tolerance-policy.json") == POLICY,
            "R2 authorization or stop archive differs")
    resolution = base.load(base.OUT / "r2-timeout-resolution.json")
    require(resolution["r1_stop_sha256"] == base.sha256(base.WORK / "resume-system-stop.json")
            and resolution["historical_terminal_failures"] == original_events()
            and resolution["event"] == "authorize_continuation_past_r1_timeout_only"
            and resolution["amount_refunded"] == 0 and resolution["retry_authorized"] is False,
            "R1 stop is not explicitly resolved for R2")
    require(freeze["immutable_data"] == r1.immutable_data(), "Frozen index, cache or reranker differs")
    return freeze, resolution["historical_terminal_failures"], manifest


def progress(raw, attempts, freeze):
    indexed = {row[0]: row for row in raw}
    order, initial = freeze["remaining_order"], freeze["initial_rows"]
    require(all(cell in indexed and base.fp(indexed[cell]) == fp for cell, fp in initial.items()),
            "An original terminal checkpoint was modified or lost")
    require(base.fp([row for row in raw if row[0] in initial]) == INITIAL_ROWS
            and base.fp([item for item in attempts if item["id"] <= freeze["initial_receipt_last_id"]])
            == INITIAL_RECEIPTS, "Historical checkpoint or ledger fingerprint differs")
    new = indexed.keys() - initial.keys()
    prefix = order[:len(new)]
    require(new == set(prefix) and all(indexed[cell][3] == "new" for cell in new),
            "Continuation is outside the frozen schedule")
    receipt_order = [item["task_id"] for item in attempts if item["id"] > freeze["initial_receipt_last_id"]]
    rank = {cell: index for index, cell in enumerate(prefix)}
    require(all(cell in rank for cell in receipt_order)
            and receipt_order == sorted(receipt_order, key=rank.get), "R2 ledger order differs")
    return prefix, order[len(prefix):]


def verified_state(freeze, historical):
    raw, attempts, balance = read_state()
    executed, remaining = progress(raw, attempts, freeze)
    rows, origins, faults, receipt = reconcile(raw, attempts, historical, set(executed))
    events, threshold = timeout_events(executed, faults)
    return {"raw": raw, "attempts": attempts, "rows": rows, "origins": origins, "receipt": receipt,
            "executed": executed, "remaining": remaining, "events": events,
            "threshold": threshold, "budget": budget_record(remaining, balance)}


def record_boundary(state):
    path = base.OUT / "remaining-budget-audit.json"
    identity = base.sha256(base.OUT / FREEZE)
    audit = base.load(path) if path.exists() else {"r2_freeze_sha256": identity, "admissions": []}
    count = len(state["executed"])
    raw = state["raw"]
    require(audit["r2_freeze_sha256"] == identity, "Budget audit freeze differs")
    if audit["admissions"]:
        last = audit["admissions"][-1]
        checkpoint = {row[0]: base.fp(row) for row in raw}
        require(last["r2_terminal_count"] <= count
                and all(checkpoint.get(cell) == fp for cell, fp in last["r2_rows"].items()),
                "A previously audited terminal result was changed or lost")
    executed = set(state["executed"])
    event = {"at_utc": r1.now(), "r2_terminal_count": count,
             "r2_rows": {row[0]: base.fp(row) for row in raw if row[0] in executed},
             "checkpoint_sha256": base.fp(raw), "ledger_receipts_sha256": base.fp(state["attempts"]),
             "timeout_threshold_reached": state["threshold"], **state["budget"]}
    audit["admissions"].append(event)
    base.atomic(path, audit)
    save_jsonl(base.OUT / "r2-fault-events.jsonl", state["events"])


def timeout_guard(backend):
    """Leave Agent recovery intact while disallowing model I/O after a timeout."""
    original = backend._call

    def guarded(*args, **kwargs):
        if backend.call_log and backend.call_log[-1].get("error_code") == "timeout":
            raise ModelCallError("timeout", 0)
        return original(*args, **kwargs)

    backend._call = guarded
    return backend


def run_pending(boundary, predict, save):
    """Run only the first unstarted cell after each successful boundary audit."""
    while True:
        state = boundary()
        require(not state["threshold"], "R2 timeout threshold reached")
        require(state["budget"]["passes"], "Insufficient remaining-work budget")
        if not state["remaining"]:
            return state
        cell = state["remaining"][0]
        row = predict(cell)
        require(cell == f"{row['arm']}:{row['task_id']}" and row["status"] in {"ok", "failed"},
                "Prediction identity or terminal status differs")
        save(cell, row)
        print(f"{cell} {row['status']} fault={row.get('system_fault') or '-'}", flush=True)


def execute():
    require(not (base.WORK / "r2-system-stop.json").exists(), "Unresolved R2 stop")
    require(not (base.OUT / "prediction-seal.json").exists(), "Predictions already sealed")
    freeze, historical, manifest = load_authorization()
    packet_hashes = {item["task_id"]: item["packet_sha256"] for item in manifest["tasks"]}
    with ExitStack() as stack:
        def boundary():
            state = verified_state(freeze, historical)
            record_boundary(state)
            return state

        db = stack.enter_context(closing(base.init_db(base.WORK / "predictions.sqlite")))
        live = {}

        def predict(cell):
            arm, task_id = cell.split(":", 1)
            packet_path = base.WORK / "packets" / f"{task_id}.json"
            require(base.sha256(packet_path) == packet_hashes[task_id], "Input packet fingerprint differs")
            packet = base.load(packet_path)
            base.validate_packet(packet)
            if not live:
                client = base.run.actual_client()
                stack.callback(client.close)
                require(client.timeout == POLICY["timeout_seconds"] and client.max_retries == POLICY["sdk_retries"],
                        "Provider timeout or SDK retry setting differs")
                encoder = base.pd.encoder(base.WORK)
                query_key = base.H(json.dumps([encoder.cache_identity, True, base.pr.QUERY],
                                             sort_keys=True).encode()).hexdigest()
                with closing(r1.read_db(encoder.path)) as cache:
                    require(cache.execute("SELECT 1 FROM vectors WHERE key=?", (query_key,)).fetchone(),
                            "Frozen query embedding is absent")
                store = stack.enter_context(base.VectorStore(base.WORK / "rag", encoder, "development_v3_chunks"))
                live.update(client=client, search=base.pr.ProductionS3(store, base.BGEReranker(base.RERANKER, "cuda")),
                            token_budget=r1.budget())
            backend = timeout_guard(base.run.provider(live["client"], live["token_budget"]))
            require(backend.max_retries == POLICY["backend_retries"], "Backend retry setting differs")
            backend.set_budget_context(experiment_id=base.EXP, task_id=cell, phase=base.PHASE)
            previous = base.run.EXPERIMENT
            base.run.EXPERIMENT = base.EXP
            try:
                return base.run.predict(arm, packet, backend, live["search"], None,
                                        {"retriever": "S3", "context": "C1-segments"})
            finally:
                base.run.EXPERIMENT = previous

        def save(cell, row):
            with db:
                db.execute("INSERT INTO cells VALUES (?,?,?,'new')",
                           (cell, json.dumps(row, ensure_ascii=False, sort_keys=True), r1.ORIGINAL))

        try:
            run_pending(boundary, predict, save)
        except Exception as exc:
            base.atomic(base.WORK / "r2-system-stop.json", {
                "at_utc": r1.now(), "exception_type": type(exc).__name__,
                "reason": str(exc) if isinstance(exc, ValueError) else None})
            raise
    require(r1.immutable_data() == freeze["immutable_data"], "Index or cache changed during continuation")
    print("R2 complete. Seal in a separate command.", flush=True)


def completed_state():
    require(not (base.WORK / "r2-system-stop.json").exists(), "Unresolved R2 stop")
    freeze, historical, _ = load_authorization()
    state = verified_state(freeze, historical)
    r1.all_terminal(state["rows"], state["origins"], state["remaining"])
    require(not state["threshold"], "Unresolved timeout threshold stop")
    budget = base.load(base.OUT / "remaining-budget-audit.json")
    require(budget["admissions"][-1]["checkpoint_sha256"] == base.fp(state["raw"])
            and budget["admissions"][-1]["remaining_by_arm"] == {"T1": 0, "T2": 0}
            and budget["admissions"][-1]["passes"], "Final budget audit missing")
    return state


def seal_value(state):
    return {"status": "sealed", "experiment": base.EXP, "count": 240,
            "original_freeze_sha256": r1.ORIGINAL, "resume_freeze_sha256": R1_FREEZE,
            "r2_freeze_sha256": base.sha256(base.OUT / FREEZE),
            "records_sha256": base.fp(state["rows"]), "origins_sha256": base.fp(state["origins"]),
            "ledger_receipts": state["receipt"], "timeout_failed_rows": state["receipt"]["authorized_system_faults"],
            "status_counts": dict(Counter(r["status"] for r in state["rows"].values()))}


def seal():
    state = completed_state()
    value = seal_value(state)
    path = base.OUT / "prediction-seal.json"
    if path.exists():
        old = base.load(path)
        require(old == {**value, "sealed_at_utc": old["sealed_at_utc"]}, "Existing seal differs")
    else:
        base.atomic(path, {**value, "sealed_at_utc": r1.now()})
    print("Sealed 240 verified terminal rows.", flush=True)


def settle():
    path = base.OUT / "prediction-seal.json"
    require(path.exists(), "Incomplete predictions cannot be settled without the seal")
    state = completed_state()
    old = base.load(path)
    require(old == {**seal_value(state), "sealed_at_utc": old["sealed_at_utc"]}, "R2 prediction seal differs")
    tasks, _, protocol, _ = base.inputs()
    market = base.pd.DevelopmentMarket(base.PUBLIC / "market", [t.symbol for t in tasks],
                                     protocol["market_manifest_sha256"])
    manifest = base.load(base.OUT / "development-manifest.json")
    require(market.prefix_hashes == manifest["source_fingerprints"]["market_prefixes"], "Settlement data changed")
    outcomes = {task.task_id: market.outcome(task) for task in tasks}
    for task in tasks:
        require(outcomes[task.task_id].available_at > base.close_available(task.decision_date),
                "Settlement precedes decision")
    settled = {}
    for cell, row in state["rows"].items():
        result = {**row, "alpha": None, "direction_hit": None}
        if row["status"] == "ok":
            outcome = outcomes[row["task_id"]]
            action = base.Action(row["decision"]["action"])
            result["alpha"] = action.direction * (outcome.asset_return - outcome.benchmark_return)
            if action.direction:
                result["direction_hit"] = action.direction * outcome.asset_return > 0
        settled[cell] = result
    outcome_fp = base.fp({key: {"asset": val.asset_return, "benchmark": val.benchmark_return,
                               "available_at": val.available_at.isoformat()}
                          for key, val in outcomes.items()})
    base.atomic(base.WORK / "settlement-analysis.json", {
        "prediction_seal_sha256": base.sha256(path), "settlement_rule": protocol["settlement"],
        "outcome_fingerprint_sha256": outcome_fp, "outcome_count": len(outcomes),
        "prediction_rows_modified": False, "settled_at_utc": r1.now()})
    report.export_results(settled, state["origins"], state["receipt"], market, outcomes, outcome_fp,
                          child_limit=r1.LIMIT, resume_baseline=r1.BASELINE)
    add_r2_reporting(state)
    print("Settled the sealed 80 Development tasks.", flush=True)


def request_usage(attempts):
    return {"requests": len(attempts),
            "successful_requests": sum(x["status"] == "succeeded" for x in attempts),
            "provider_confirmed_tokens": sum(x["charged_tokens"] for x in attempts if x["usage_known"]),
            "unknown_usage_conservative_tokens": sum(x["charged_tokens"] for x in attempts if x["usage_missing"]),
            "ledger_charged_tokens": sum(x["charged_tokens"] for x in attempts)}


def add_r2_reporting(state):
    out = base.OUT
    freeze = base.load(out / FREEZE)
    r2_attempts = [x for x in state["attempts"] if x["id"] > freeze["initial_receipt_last_id"]]
    historical = [x["ledger_receipt"] for x in original_events().values()]
    details = {"r2_freeze_sha256": base.sha256(out / FREEZE), "baseline": BASELINE,
               "r2_terminal_rows": len(state["executed"]), "r2_timeouts": len(state["events"]),
               "historical_timeouts": len(historical), "r2_usage": request_usage(r2_attempts),
               "development_total_usage": request_usage(state["attempts"]),
               "policy_sha256": base.sha256(out / "fault-tolerance-policy.json"),
               "budget_audit_sha256": base.sha256(out / "remaining-budget-audit.json"),
               "fault_events_sha256": base.sha256(out / "r2-fault-events.jsonl"),
               "pending_reservations": 0}
    for name in ("execution-audit.json", "summary.json", "failure-attribution.json", "budget-summary.json"):
        path = out / name
        data = base.load(path)
        data["r2"] = details
        if name == "budget-summary.json":
            data["r1_historical_stress_requirement"] = data.pop("stress_requirement")
            data["r2_initial_required_remaining"] = freeze["initial_budget_admission"]["required"]
            data["r2_final_budget"] = state["budget"]
        if name == "failure-attribution.json":
            data["historical_timeout_charges"] = [item["charged_tokens"] for item in historical]
            data["r2_timeout_charges"] = [event["charged_tokens"] for event in state["events"]]
        base.atomic(path, data)
    text = (out / "REPORT.md").read_text(encoding="utf-8")
    total = details["development_total_usage"]
    r2_run = details["r2_usage"]
    extra = [
        "", "## R2 continuation protocol and reliability", "",
        "R1 stopped the batch on a single provider timeout. Before settlement, R2 changed this to a bounded task failure after full checkpoint and ledger reconciliation. The threshold was three consecutive R2 timeouts or five total R2 timeouts. The provider timeout remained 25 seconds and automatic retries remained disabled. All experimental inputs and scoring rules came from the original freeze.", "",
        f"Both earlier timeouts remain failed predictions. R2 added {len(state['events'])} timeout failures. The full plan contains {sum(r['status']=='ok' for r in state['rows'].values())} successful and {sum(r['status']=='failed' for r in state['rows'].values())} failed predictions out of 240. The main paired comparisons exclude tasks without a successful settled prediction in both arms.", "",
        f"R2 used {r2_run['requests']} HTTP attempts. Provider-confirmed usage was {r2_run['provider_confirmed_tokens']:,} Tokens, with {r2_run['unknown_usage_conservative_tokens']:,} Tokens charged from reservations where usage was unknown. Across Development the ledger charged {total['ledger_charged_tokens']:,} Tokens, including {total['provider_confirmed_tokens']:,} provider-confirmed Tokens and {total['unknown_usage_conservative_tokens']:,} conservative charges. Historical unknown-usage charges were 9,435 and 5,067 Tokens.", "",
        "The R2 budget admissions used the remaining T1 and T2 cells and fixed Pilot means. The initial requirement was 1,108,886 Tokens. The original global, B2, B3 and Development child limits applied at every admission. The full calculation is in [the admission log](remaining-budget-audit.json).",
    ]
    (out / "REPORT.md").write_text(text + "\n".join(extra) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("audit", "authorize", "execute", "seal", "settle"))
    command = parser.parse_args().command
    with r1.runner_lock():
        if command == "audit":
            raw, attempts, balance, order = audit_initial()
            print(f"Audited {len(raw)} checkpoints and {len(attempts)} ledger receipts.")
            print(json.dumps(budget_record(order, balance), sort_keys=True))
        elif command == "authorize":
            require(not (base.OUT / FREEZE).exists(), "R2 freeze already exists")
            authorize()
        else:
            {"execute": execute, "seal": seal, "settle": settle}[command]()


if __name__ == "__main__":
    main()

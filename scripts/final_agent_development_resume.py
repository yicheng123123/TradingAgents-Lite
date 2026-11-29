#!/usr/bin/env python3
"""Audited Phase 3.2-R1 continuation of the frozen Development plan."""
import argparse
from collections import Counter
from contextlib import closing, contextmanager, ExitStack
from datetime import UTC, datetime
from fcntl import flock, LOCK_EX, LOCK_NB
import json
from pathlib import Path
import sqlite3

if __package__:
    from . import final_agent_development as base
    from . import final_agent_development_report as report
else:
    import final_agent_development as base
    import final_agent_development_report as report

BASELINE = "ac1b3b86978a7b1550508139e77b9dac988a1b27"
ORIGINAL = "c8bea95297f6f1cdf0b7b9f95f5cdcfa3ef8a5589853c4c9bc1ac5598a598ce0"
CHECKPOINT = "82dbc217add86bb465f9b0863a9170dff5212437a6167d53074f82c35adad33b"
RECEIPTS = "82a9e38cfc2bb1b2f6e6c6d208866cbe0ee64116bbd063a6076bab58858a5694"
STOP = "e45fd02f641473c33bfa98d73c42a62b3d502032f1ed6de38b64902833f78ab1"
TIMEOUT_CELL = "T1:v3-development-pfe-02"
TIMEOUT_REQUEST = "0299bdd520008e1be09fac67fefaca5faa71bc47005f9d14cc921000274006ef"
LIMIT = 1_800_000
MIGRATION = "phase-3.2-r1-development-child"
AUDIT_FILES = ("resume-protocol-amendment.md", "timeout-resolution.json", "budget-reallocation.json")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def now():
    return datetime.now(UTC).isoformat()


def read_db(path):
    return sqlite3.connect(f"file:{path.resolve()}?mode=ro", uri=True)


def budget():
    return base.TokenBudget(base.LEDGER, global_limit=15_000_000,
                            phase_limits=base.PHASES, experiment_limit=LIMIT)


def rows_from(db):
    return db.execute("SELECT name,row,frozen_hash,origin FROM cells ORDER BY name").fetchall()


def ledger_rows(db):
    db.row_factory = sqlite3.Row
    return [dict(r) for r in db.execute(
        "SELECT * FROM token_attempts WHERE experiment_id=? ORDER BY id", (base.EXP,))]


def original_inputs():
    path = base.OUT / "freeze.json"
    require(base.sha256(path) == ORIGINAL, "Original freeze hash differs")
    freeze = base.load(path)
    for key, path in (
        ("runner_sha256", Path(base.__file__)),
        ("test_sha256", base.ROOT / "tests/test_final_development.py"),
        ("development_manifest_sha256", base.OUT / "development-manifest.json"),
        ("pilot_reuse_audit_sha256", base.OUT / "pilot-reuse-audit.json"),
    ):
        require(base.sha256(path) == freeze[key], f"Original freeze mismatch: {path.name}")
    require(base.git("rev-parse", "HEAD:tradingagents_lite") == freeze["source_tree_sha"],
            "Frozen algorithm tree changed")
    require(not base.git("diff", "--name-only", "HEAD", "--", "tradingagents_lite", "tasks"),
            "Algorithm or task files differ from committed version")
    require(base.sha256(base.WORK / "system-stop.json") == STOP, "Original stop event changed")
    return freeze, base.load(base.OUT / "development-manifest.json")


def reconcile(raw_rows, attempts, authorization):
    rows, origins = {}, {}
    expected = Counter()
    for cell, raw, identity, origin in raw_rows:
        row = json.loads(raw)
        require(identity == ORIGINAL and cell == f"{row['arm']}:{row['task_id']}",
                "Checkpoint identity differs")
        require(row["status"] in {"ok", "failed"}, "Nonterminal checkpoint")
        if row.get("system_fault"):
            require(cell == TIMEOUT_CELL and row["status"] == "failed"
                    and row["system_fault"] == "timeout" and origin == "new"
                    and base.fp(row) == authorization["timeout_row_sha256"],
                    "Unresolved system fault")
        require(not any(e.get("code") in report.PIT_CODES for e in row.get("errors", []))
                and not (set(row.get("verification", {}).get("violations", [])) & report.PIT_CODES),
                "PIT violation in checkpoint")
        rows[cell], origins[cell] = row, origin
        if origin != "new":
            continue
        for call in row.get("calls", []):
            if call.get("attempt", 0) == 0:
                require(call.get("status") != "blocked", "Blocked request in checkpoint")
                continue
            require(call.get("charged_tokens") is not None, "Missing request charge")
            key = (cell, call["request_sha256"])
            is_timeout = key == (TIMEOUT_CELL, TIMEOUT_REQUEST)
            require(is_timeout or (not call.get("usage_missing") and call.get("actual_model") == base.MODEL),
                    "Missing usage or model identity in checkpoint")
            expected[key + (call["charged_tokens"], call["logical_call"], call["attempt"],
                            call["reserved_tokens"], call.get("error_code"))] += 1
    actual = Counter()
    for item in attempts:
        require(item["phase"] == base.PHASE and item["model"] == base.MODEL
                and item["status"] in {"succeeded", "failed"} and not item["is_retry"],
                "Invalid, pending or denied ledger receipt")
        key = (item["task_id"], item["request_sha256"])
        is_timeout = key == (TIMEOUT_CELL, TIMEOUT_REQUEST)
        if is_timeout:
            require(item == authorization["timeout_receipt"], "Authorized timeout receipt changed")
        else:
            require(item["usage_known"] == 1 and item["usage_missing"] == 0, "Unknown request usage")
        actual[key + (item["charged_tokens"], item["logical_call"], item["attempt_number"],
                      item["reservation_tokens"], item["error_code"])] += 1
    require(actual == expected, "Ledger and checkpoint receipts differ")
    return rows, origins, {"ledger_receipts_match": True, "new_requests": sum(actual.values()),
                           "authorized_system_faults": int(TIMEOUT_CELL in rows),
                           "new_rows": sum(o == "new" for o in origins.values()),
                           "reused_rows": sum(o == "pilot_reuse" for o in origins.values())}


def verify_progress(raw_rows, attempts, freeze):
    by_cell = {row[0]: row for row in raw_rows}
    initial = freeze["initial_rows"]
    require(all(cell in by_cell and base.fp(by_cell[cell]) == fingerprint
                for cell, fingerprint in initial.items()), "An original checkpoint changed")
    previous = [row for row in attempts if row["id"] <= freeze["initial_receipt_last_id"]]
    require(base.fp(previous) == RECEIPTS, "Original ledger receipts changed")
    new_cells = set(by_cell) - initial.keys()
    order = freeze["remaining_order"]
    require(new_cells == set(order[:len(new_cells)])
            and all(by_cell[cell][3] == "new" for cell in new_cells), "Continuation order differs")
    return order[len(new_cells):]


def capacity(db, limit):
    used = db.execute("SELECT coalesce(sum(charged_tokens),0) FROM token_attempts").fetchone()[0]
    phase = db.execute("SELECT coalesce(sum(charged_tokens),0) FROM token_attempts WHERE phase=?",
                       (base.PHASE,)).fetchone()[0]
    child = db.execute("SELECT coalesce(sum(charged_tokens),0) FROM token_attempts WHERE experiment_id=?",
                       (base.EXP,)).fetchone()[0]
    require(not db.execute("SELECT 1 FROM token_attempts WHERE status='reserved' LIMIT 1").fetchone(),
            "Unsettled TokenBudget reservation")
    return {"child_used": child, "child_remaining": limit - child,
            "B2_remaining": base.PHASES["B2"] - phase, "global_remaining": 15_000_000 - used}


def stress_gate(balance):
    require(min(balance[key] for key in ("child_remaining", "B2_remaining", "global_remaining"))
            >= base.STRESS, "Remaining Tokens are below the original pressure gate")


def migrate(db):
    """Append an idempotent budget event without updating any request record."""
    db.execute("BEGIN IMMEDIATE")
    before = capacity(db, base.CHILD)
    after = capacity(db, LIMIT)
    require((before["child_used"], before["child_remaining"], after["child_remaining"],
             after["B2_remaining"]) == (137134, 1512866, 1662866, 1746857),
            "Live balances differ from the stopped run")
    stress_gate(after)
    pilot = db.execute("SELECT details_json FROM budget_migrations WHERE migration_id=?",
                       ("phase-3.1-pilot-budget-reallocation-2026-11-29",)).fetchone()
    require(pilot is not None, "Original phase allocation migration is missing")
    allocation = json.loads(pilot[0])["after"]["allocation"]
    require(allocation == {"global_limit": 15_000_000, "phase_limits": base.PHASES, "pilot_limit": 900_000},
            "Global or phase allocation changed")
    configuration = {"experiment": base.EXP, "before": base.CHILD, "after": LIMIT,
                     "unchanged_allocation": allocation, "stress_requirement": base.STRESS}
    fingerprint = base.fp(configuration)
    reason = "Phase 3.2-R1 user-authorized increase of Development child cap after timeout"
    previous = db.execute("SELECT * FROM budget_migrations WHERE migration_id=?", (MIGRATION,)).fetchone()
    event = {"migration_id": MIGRATION, "at_utc": previous[1] if previous else now(),
             "reason": reason, "configuration": configuration, "configuration_sha256": fingerprint,
             "before": before, "after": after, "historical_request_rows_preserved": True}
    if previous:
        require(tuple(previous)[:6] == (MIGRATION, event["at_utc"], reason, BASELINE, ORIGINAL, fingerprint)
                and json.loads(previous[6]) == event, "Existing migration differs")
    else:
        db.execute("INSERT INTO budget_migrations VALUES (?,?,?,?,?,?,?)",
                   (MIGRATION, event["at_utc"], reason, BASELINE, ORIGINAL, fingerprint, json.dumps(event)))
    db.commit()
    return event


def code_hashes():
    return {p.name: base.sha256(p) for p in (
        Path(__file__), Path(base.__file__), Path(report.__file__),
        base.ROOT / "tests/test_final_development_resume.py")}


def audit_initial():
    require(base.git("rev-parse", "HEAD") == BASELINE, "Wrong recovery baseline")
    _, manifest = original_inputs()
    with closing(read_db(base.WORK / "predictions.sqlite")) as db:
        raw = rows_from(db)
    with closing(read_db(base.LEDGER)) as db:
        attempts = ledger_rows(db)
        before = capacity(db, base.CHILD)
    require(base.fp(raw) == CHECKPOINT and base.fp(attempts) == RECEIPTS,
            "Local checkpoint or ledger differs from Phase 3.2 stop")
    require((before["child_used"], before["B2_remaining"]) == (137134, 1746857),
            "Live starting TokenBudget differs")
    require(not any(p.exists() for p in (base.OUT / "prediction-seal.json",
                base.WORK / "settlement-analysis.json", base.WORK / "preseal-audit.json",
                base.WORK / "resume-system-stop.json")), "Unexpected seal, settlement or system stop")
    historical = base.load(base.OUT / "execution-audit.json")
    require(historical["scores_and_sealing"]["holdout_accessed"] is False
            and historical["http_receipts"]["ledger_attempts"] == len(attempts), "Stop archive differs")
    old_budget = base.load(base.OUT / "budget-summary.json")
    require(old_budget["at_stop"]["total_conservative_charge"] == before["child_used"],
            "Archived budget differs")
    stopped_row = json.loads(next(r[1] for r in raw if r[0] == TIMEOUT_CELL))
    call = next(c for c in stopped_row["calls"] if c["request_sha256"] == TIMEOUT_REQUEST)
    item = next(i for i in attempts if i["request_sha256"] == TIMEOUT_REQUEST)
    require(item["status"] == "failed" and item["error_code"] == "timeout"
            and item["usage_missing"] == 1 and item["usage_known"] == 0
            and item["reservation_tokens"] == item["charged_tokens"] == 9435, "Timeout receipt differs")
    resolution = {"event": "authorize_resolution_of_original_run_stop", "authorized_at_utc": now(),
                  "cell": TIMEOUT_CELL, "timeout_row_sha256": base.fp(stopped_row),
                  "system_stop_original_sha256": STOP, "request_sha256": TIMEOUT_REQUEST,
                  "provider_request_id": call.get("response_id"), "response_bytes": call.get("response_bytes"),
                  "prior_successful_response_id": stopped_row["calls"][0].get("response_id"),
                  "provider_usage": "UNKNOWN", "timeout_receipt": item, "status_transition": ["reserved", "failed"],
                  "checkpoint_persisted": True, "terminal_failure_preserved": True,
                  "retry_authorized": False, "server_execution": "unknown"}
    rows, origins, _ = reconcile(raw, attempts, resolution)
    pilot_ids = {x["task_id"] for x in base.load(base.PILOT_OUT / "pilot-manifest.json")["tasks"]}
    schedule = [f"{arm}:{t}" for arm in base.ARMS for t in manifest["task_order"] if t not in pilot_ids]
    remaining = [cell for cell in schedule if cell not in rows]
    require(len(rows) == 144 and sum(o == "pilot_reuse" for o in origins.values()) == 60
            and Counter(c.split(":")[0] for c in remaining) == {"T1": 36, "T2": 60},
            "Initial counts or schedule differ")
    return raw, attempts, resolution, remaining


def immutable_data():
    return {"index": base.tree(base.WORK / "rag"),
            "embedding_cache": base.tree(base.WORK / "embedding"),
            "reranker": base.tree(base.RERANKER)}


def authorize():
    raw, attempts, resolution, order = audit_initial()
    manifest = base.verify_prepared()
    packet_hashes = {item["task_id"]: item["packet_sha256"] for item in manifest["tasks"]}
    pilot = base.audit_pilot(packet_hashes)
    original_reuse = base.load(base.OUT / "pilot-reuse-audit.json")
    require(pilot == original_reuse, "Pilot reuse audit changed")
    archive = base.OUT / "phase-3.2-stop"
    archive.mkdir(exist_ok=True)
    for name in ("REPORT.md", "summary.json", "execution-audit.json", "budget-summary.json",
                 "predictions.jsonl", "paired-ablation.json", "action-transition-analysis.json",
                 "failure-attribution.json", "TESTS.md", "COMMANDS.md"):
        source = base.OUT / name
        target = archive / name
        if not target.exists():
            target.write_bytes(source.read_bytes())
        require(base.sha256(source) == base.sha256(target), "Original stop archive differs")
    target = archive / "system-stop.json"
    if not target.exists():
        target.write_bytes((base.WORK / "system-stop.json").read_bytes())
    require(base.sha256(target) == STOP, "Archived system fault differs")
    with closing(sqlite3.connect(base.LEDGER, timeout=30)) as db:
        db.row_factory = sqlite3.Row
        event = migrate(db)
    base.atomic(base.OUT / "timeout-resolution.json", resolution)
    base.atomic(base.OUT / "budget-reallocation.json", event)
    freeze = {
        "status": "authorized", "baseline_sha": BASELINE, "created_at_utc": now(),
        "original_freeze_sha256": ORIGINAL, "original_checkpoint_sha256": CHECKPOINT,
        "original_stop_sha256": STOP, "original_ledger_receipts_sha256": RECEIPTS,
        "task_manifest_sha256": base.sha256(base.OUT / "development-manifest.json"),
        "initial_rows": {row[0]: base.fp(row) for row in raw},
        "initial_receipt_last_id": attempts[-1]["id"], "remaining_order": order,
        "code_sha256": code_hashes(), "immutable_data": immutable_data(),
        "audit_sha256": {name: base.sha256(base.OUT / name) for name in AUDIT_FILES},
        "stop_archive_sha256": base.tree(archive),
        "child_limit": LIMIT, "stress_requirement": base.STRESS,
    }
    base.atomic(base.OUT / "resume-freeze.json", freeze)
    print("Authorized 36 remaining T1 and 60 remaining T2 cells.", flush=True)


def load_authorization():
    original_inputs()
    path = base.OUT / "resume-freeze.json"
    require(path.exists(), "No valid R1 authorization")
    freeze = base.load(path)
    require((freeze["status"], freeze["baseline_sha"], freeze["original_freeze_sha256"],
             freeze["original_checkpoint_sha256"], freeze["original_ledger_receipts_sha256"],
             freeze["child_limit"], freeze["stress_requirement"]) ==
            ("authorized", BASELINE, ORIGINAL, CHECKPOINT, RECEIPTS, LIMIT, base.STRESS)
            and base.git("merge-base", BASELINE, "HEAD") == BASELINE
            and freeze["code_sha256"] == code_hashes(), "R1 freeze or code differs")
    require(freeze["audit_sha256"] == {name: base.sha256(base.OUT / name) for name in AUDIT_FILES}
            and freeze["stop_archive_sha256"] == base.tree(base.OUT / "phase-3.2-stop"),
            "Recovery event or archived results changed")
    require(immutable_data() == freeze["immutable_data"], "Index, cached embeddings or reranker changed")
    require(not (base.WORK / "resume-system-stop.json").exists(), "A second system stop needs review")
    resolution = base.load(base.OUT / "timeout-resolution.json")
    with closing(read_db(base.LEDGER)) as db:
        migration = db.execute("SELECT details_json FROM budget_migrations WHERE migration_id=?",
                               (MIGRATION,)).fetchone()
        require(migration is not None and json.loads(migration[0]) ==
                base.load(base.OUT / "budget-reallocation.json"), "Budget migration event differs")
    return freeze, resolution


def verified_checkpoint(db, freeze, resolution):
    raw = rows_from(db)
    with closing(read_db(base.LEDGER)) as ledger:
        attempts = ledger_rows(ledger)
        capacity(ledger, LIMIT)
    remaining = verify_progress(raw, attempts, freeze)
    rows, origins, receipt = reconcile(raw, attempts, resolution)
    return rows, origins, receipt, remaining


def run_remaining(db, order, predict, after_write, stop_file):
    for cell in order:
        require(db.execute("SELECT 1 FROM cells WHERE name=?", (cell,)).fetchone() is None,
                "Refusing to execute an already terminal cell")
        try:
            row = predict(cell)
            require(cell == f"{row['arm']}:{row['task_id']}" and row["status"] in {"ok", "failed"},
                    "Prediction does not match the scheduled cell")
            with db:
                db.execute("INSERT INTO cells VALUES (?,?,?,'new')",
                           (cell, json.dumps(row, ensure_ascii=False, sort_keys=True), ORIGINAL))
            require(not row.get("system_fault"), f"System fault: {row.get('system_fault')}")
            after_write()
        except Exception as exc:
            base.atomic(stop_file, {"cell": cell, "at_utc": now(),
                                    "fault": type(exc).__name__, "detail": str(exc)
                                    if isinstance(exc, ValueError) else None})
            raise
        print(f"{cell} {row['status']}", flush=True)


def execute(device):
    freeze, resolution = load_authorization()
    require(not (base.OUT / "prediction-seal.json").exists(), "Predictions are already sealed")
    base.verify_prepared()
    with closing(read_db(base.LEDGER)) as ledger:
        stress_gate(capacity(ledger, LIMIT))
    with closing(base.init_db(base.WORK / "predictions.sqlite")) as db, ExitStack() as stack:
        _, _, _, remaining = verified_checkpoint(db, freeze, resolution)
        if not remaining:
            return
        client = base.run.actual_client()
        stack.callback(client.close)
        encoder = base.pd.encoder(base.WORK)
        query_key = base.H(json.dumps([encoder.cache_identity, True, base.pr.QUERY],
                                      sort_keys=True).encode()).hexdigest()
        with closing(read_db(encoder.path)) as cache:
            require(cache.execute("SELECT 1 FROM vectors WHERE key=?", (query_key,)).fetchone(),
                    "Frozen query embedding is absent from the cache")
        store = stack.enter_context(base.VectorStore(base.WORK / "rag", encoder, "development_v3_chunks"))
        search = base.pr.ProductionS3(store, base.BGEReranker(base.RERANKER, device))
        token_budget = budget()

        def predict(cell):
            arm, task_id = cell.split(":", 1)
            packet_path = base.WORK / "packets" / f"{task_id}.json"
            manifest_task = next(task for task in manifest["tasks"] if task["task_id"] == task_id)
            require(base.sha256(packet_path) == manifest_task["packet_sha256"], "Packet changed before execution")
            packet = base.load(packet_path)
            base.validate_packet(packet)
            backend = base.run.provider(client, token_budget)
            backend.set_budget_context(experiment_id=base.EXP, task_id=cell, phase=base.PHASE)
            previous_experiment = base.run.EXPERIMENT
            base.run.EXPERIMENT = base.EXP
            try:
                return base.run.predict(arm, packet, backend, search, None,
                                        {"retriever": "S3", "context": "C1-segments"})
            finally:
                base.run.EXPERIMENT = previous_experiment

        manifest = base.load(base.OUT / "development-manifest.json")
        run_remaining(db, remaining, predict, lambda: verified_checkpoint(db, freeze, resolution),
                      base.WORK / "resume-system-stop.json")
    require(immutable_data() == freeze["immutable_data"], "Index or cache changed during continuation")
    print("Continuation completed. Use the separate seal command.", flush=True)


def all_terminal(rows, origins, remaining):
    require(not remaining and len(rows) == 240
            and Counter(origins.values()) == {"pilot_reuse": 60, "new": 180},
            "Cannot seal or settle an incomplete schedule")


def sealed_checkpoint():
    freeze, resolution = load_authorization()
    with closing(read_db(base.WORK / "predictions.sqlite")) as db:
        rows, origins, receipt, remaining = verified_checkpoint(db, freeze, resolution)
    all_terminal(rows, origins, remaining)
    return rows, origins, receipt


def seal():
    rows, origins, receipt = sealed_checkpoint()
    seal_path = base.OUT / "prediction-seal.json"
    value = {"status": "sealed", "experiment": base.EXP, "count": len(rows),
             "original_freeze_sha256": ORIGINAL, "resume_freeze_sha256": base.sha256(base.OUT / "resume-freeze.json"),
             "records_sha256": base.fp(rows), "origins_sha256": base.fp(origins),
             "ledger_receipts": receipt, "status_counts": dict(Counter(r["status"] for r in rows.values())),
             "sealed_at_utc": now()}
    if seal_path.exists():
        previous = base.load(seal_path)
        require({**value, "sealed_at_utc": previous["sealed_at_utc"]} == previous, "Prediction seal differs")
    else:
        base.atomic(seal_path, value)
    print("240 terminal predictions sealed.", flush=True)


def settle():
    seal_path = base.OUT / "prediction-seal.json"
    require(seal_path.exists(), "Cannot settle: prediction seal missing")
    rows, origins, receipt = sealed_checkpoint()
    seal_data = base.load(seal_path)
    require(seal_data["status"] == "sealed" and seal_data["count"] == 240
            and seal_data["original_freeze_sha256"] == ORIGINAL
            and seal_data["resume_freeze_sha256"] == base.sha256(base.OUT / "resume-freeze.json")
            and seal_data["records_sha256"] == base.fp(rows) and seal_data["origins_sha256"] == base.fp(origins)
            and seal_data["ledger_receipts"] == receipt, "Prediction seal differs")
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
    for cell, row in rows.items():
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
        "prediction_seal_sha256": base.sha256(seal_path), "settlement_rule": protocol["settlement"],
        "outcome_fingerprint_sha256": outcome_fp, "outcome_count": len(outcomes),
        "prediction_rows_modified": False, "settled_at_utc": now()})
    report.export_results(settled, origins, receipt, market, outcomes, outcome_fp,
                          child_limit=LIMIT, resume_baseline=BASELINE)
    print("Development settlement and report completed.", flush=True)


@contextmanager
def runner_lock():
    with (base.WORK / "runner.lock").open("a+") as lock:
        flock(lock, LOCK_EX | LOCK_NB)
        yield


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("audit", "authorize", "execute", "seal", "settle"))
    args = parser.parse_args()
    with runner_lock():
        if args.command == "audit":
            raw, attempts, _, order = audit_initial()
            print(f"Audited {len(raw)} checkpoints, {len(attempts)} receipts and {len(order)} unstarted cells.")
        elif args.command == "authorize":
            require(not (base.OUT / "resume-freeze.json").exists(), "R1 authorization already exists")
            authorize()
        elif args.command == "execute":
            execute("cuda")
        elif args.command == "seal":
            seal()
        else:
            settle()


if __name__ == "__main__":
    main()

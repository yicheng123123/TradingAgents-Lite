"""Independent scoring and report rendering for a fully sealed Holdout."""
from collections import Counter

from tradingagents_lite.data import HistoricalData

from . import final_agent_development_report as metrics
from . import final_agent_holdout as run

d, base = run.d, run.base
PAIRS = (("H1", "H0"), ("H2", "H1"), ("H2", "H0"))
COLORS = dict(zip(d.ARMS, ("#2171a6", "#289482", "#b46736"), strict=True))


class AuthorizedSettlement(HistoricalData):
    """Use the frozen outcome method only for the verified sealed schedule."""
    def __init__(self, directory, manifest, tasks):
        super().__init__(directory, manifest)
        self.allowed = {task.task_id: task for task in tasks}

    def is_sealed(self, task):
        return self.allowed.get(task.task_id) != task


def settlement_inputs():
    path = d.OUT / "prediction-seal.json"
    run.require(path.is_file(), "Holdout predictions must be sealed before settlement")
    state, identity = run.completed()
    seal = base.load(path)
    run.require(seal == {**run.seal_value(state, identity), "at_utc": seal["at_utc"]},
                "Holdout prediction seal does not match the checkpoint and billing")
    return state


def select(groups, pairs):
    h1, h2 = groups["H1"], groups["H2"]
    pair = pairs["H2-H1"]
    t = run.THRESHOLDS
    checks = {
        "completion": h2["completed_n"] >= t["completion_n"],
        "common_pairs": pair["common_successful_tasks"] >= t["common_pairs_n"],
        "citation": (h2["citation_task_validity"] or 0) >= t["citation_validity"],
        "PIT": sum(item["pit_violation_tasks"] for item in groups.values()) == 0,
        "Non-Hold coverage": abs(h2["nonhold_coverage"] - h1["nonhold_coverage"]) <= t["coverage_delta_abs_max"] + 1e-12,
        "Token cost": h2["mean_tokens_per_planned_task"] <= t["cost_ratio_max"] * h1["mean_tokens_per_planned_task"],
        "P95 latency": h2["p95_latency_seconds"] <= t["p95_ratio_max"] * h1["p95_latency_seconds"],
    }
    delta, ci = pair["mean_alpha_difference"], pair["bootstrap_95_ci"]
    supported = bool(ci and ci[0] > 0 and all(checks.values()))
    category = ("A" if supported else "B" if delta is not None and delta > 0
                and checks["Token cost"] and checks["P95 latency"] else "C")
    return {"category": category, "positive_increment_supported": supported,
            "default": "H2" if supported else "H1", "research": "H2",
            "checks": checks, "criteria": t, "mean_alpha_delta": delta, "bootstrap_95_ci": ci}


def summarize_settled(state, tasks, market, outcomes):
    rows = {}
    for cell, row in state["rows"].items():
        result = {**row, "alpha": None, "direction_hit": None}
        if row["status"] == "ok":
            action = base.Action(row["decision"]["action"])
            outcome = outcomes[row["task_id"]]
            result["alpha"] = action.direction * (outcome.asset_return - outcome.benchmark_return)
            result["direction_hit"] = action.direction * outcome.asset_return > 0 if action.direction else None
        rows[cell] = result
    ids = [task.task_id for task in tasks]
    calendar = {bar.day: i for i, bar in enumerate(market.series[market.manifest["benchmark"]])}
    blocks = {task.task_id: calendar[task.decision_date] for task in tasks}
    groups = {arm: metrics.summarize([rows[f"{arm}:{task}"] for task in ids], len(ids)) for arm in d.ARMS}
    pairs = {f"{a}-{b}": metrics.paired(rows, a, b, ids, blocks) for a, b in PAIRS}
    mapped = {f"T{arm[1:]}:{task}": rows[f"{arm}:{task}"] for arm in ("H1", "H2") for task in ids}
    transitions = metrics.transitions(mapped, ids)
    for key in list(transitions):
        if "T1" in key or "T2" in key:
            transitions[key.replace("T1", "H1").replace("T2", "H2")] = transitions.pop(key)
    for group in transitions["transition_summary"].values():
        for key in list(group):
            if "T1" in key or "T2" in key:
                group[key.replace("T1", "H1").replace("T2", "H2")] = group.pop(key)
    return rows, groups, pairs, transitions


def chart(path, title, subtitle, labels, series, percent=False):
    metrics.svg_bars(d.OUT / path, title, subtitle, labels, series, percent)


def charts(groups, pairs, transitions, dev):
    titles = (
        ("mean-alpha.svg", "Holdout mean Alpha", "mean_alpha", False),
        ("direction-accuracy.svg", "Conditional direction accuracy", "conditional_direction_accuracy", True),
        ("token-cost.svg", "Charged Tokens", "total_tokens_charged", False),
        ("latency.svg", "P95 Agent latency (seconds)", "p95_latency_seconds", False),
        ("completion.svg", "Successful task completion", "completion_rate", True),
    )
    for file, title, field, percent in titles:
        chart(file, title, "V3 Final Holdout · 100 scheduled cases per arm", list(d.ARMS),
              [(title, [groups[arm][field] for arm in d.ARMS], "#2171a6")], percent)
    archive_pairs = dev["paired_comparisons"]
    comparisons = {"pilot_20": archive_pairs["pilot_20"], "additional_60": archive_pairs["additional_60"],
                   "development_80": {f"T{a[1:]}-T{b[1:]}": pairs[f"{a}-{b}"] for a, b in PAIRS}}
    metrics.svg_ci(d.OUT / "paired-alpha.svg", comparisons)
    path = d.OUT / "paired-alpha.svg"
    path.write_text(path.read_text().replace("development 80 · T", "holdout 100 · H")
                    .replace("H1-T0", "H1-H0").replace("H2-T1", "H2-H1").replace("H2-T0", "H2-H0"))
    tp = d.OUT / "action-transitions.svg"
    metrics.svg_matrix(tp, {**transitions, "matrix_rows_T1_columns_T2": transitions["matrix_rows_H1_columns_H2"]})
    tp.write_text(tp.read_text().replace("T1", "H1").replace("T2", "H2"))
    chart("development-holdout.svg", "Development and Holdout mean Alpha", "Matching frozen arms",
          ["Development 80", "Holdout 100"],
          [(arm, [dev["groups"]["development_80"][f"T{arm[1:]}"]["mean_alpha"], groups[arm]["mean_alpha"]], COLORS[arm])
           for arm in d.ARMS])
    quality = {"pilot_20": dev["groups"]["pilot_20"], "additional_60": dev["groups"]["development_80"],
               "development_80": {f"T{arm[1:]}": value for arm, value in groups.items()}}
    qp = d.OUT / "quality-cost.svg"
    metrics.svg_quality(qp, quality)
    qp.write_text(qp.read_text().replace("P/T", "Pilot/T").replace("A/T", "Dev/T").replace("D/T", "Holdout/H")
                  .replace("20 / 60 / 80", "20 / 80 / 100"))


def write_reports(groups, pairs, transitions, selection, usage, audit, dev):
    def fmt(value):
        return "—" if value is None else f"{value:.5f}"

    p = pairs["H2-H1"]
    pilot = dev["paired_comparisons"]["pilot_20"]["T2-T1"]["mean_alpha_difference"]
    extra = dev["paired_comparisons"]["additional_60"]["T2-T1"]["mean_alpha_difference"]
    full = dev["paired_comparisons"]["development_80"]["T2-T1"]["mean_alpha_difference"]
    lines = [
        "# Phase 3.3 Final Holdout 100-task evaluation", "",
        f"Sealed {audit['predictions']} terminal predictions before independent settlement. "
        f"The final recommendation is **{selection['default']}**. H2 remains the full RAG research configuration.", "",
        "## Holdout outcomes", "",
        "| Arm | Success / scheduled | Buy / Sell / Hold | Non-Hold | Direction accuracy (n) | Mean / median Alpha | Charged Tokens | HTTP | Mean / P50 / P95 seconds |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for arm in d.ARMS:
        g = groups[arm]
        count = g["conditional_direction_accuracy"]
        accuracy = f"{count:.1%}" if count is not None else "Unavailable"
        actions = "/".join(str(g["actions"][key]) for key in ("buy", "sell", "hold"))
        lines.append(f"| {arm} | {g['completed_n']}/100 | {actions} | {g['nonhold_coverage']:.1%} | "
                     f"{accuracy} ({g['direction_denominator']}) | {fmt(g['mean_alpha'])} / {fmt(g['median_alpha'])} | "
                     f"{g['total_tokens_charged']:,} | {g['http_requests']} | "
                     f"{g['mean_latency_seconds']:.2f} / {g['p50_latency_seconds']:.2f} / {g['p95_latency_seconds']:.2f} |")
    lines += ["", "## Paired Alpha", ""]
    for pair, value in pairs.items():
        ci = value["bootstrap_95_ci"]
        interval = f"[{fmt(ci[0])}, {fmt(ci[1])}]" if ci else "Unavailable"
        lines.append(f"- **{pair}** mean {fmt(value['mean_alpha_difference'])}, median {fmt(value['median_alpha_difference'])}, "
                     f"95% CI {interval}, {value['common_successful_tasks']}/100 valid pairs and {value['excluded_tasks']} excluded.")
    lines += ["", "The time-block bootstrap uses 10 market sessions, 2,000 draws and seed 42031. "
              "Failed instances stay in completion denominators and have no action or Alpha. Direction accuracy uses successful non-Hold predictions.",
              "", "## Comparison to Pilot and Development", "",
              f"H2−H1 Holdout mean {fmt(p['mean_alpha_difference'])}. The matching Pilot point estimate was {fmt(pilot)}. "
              f"The full Development point estimate was {fmt(full)} and the additional Development 60 point estimate was {fmt(extra)}."]
    if p["mean_alpha_difference"] is not None:
        signed = p["mean_alpha_difference"] > 0
        similarity = "matches" if signed == (pilot > 0) else "does not match"
        devel = "matches" if signed == (extra > 0) else "differs from"
        lines += ["", f"The Holdout point estimate {similarity} the Pilot direction and {devel} the additional Development 60 direction. "
                  f"Preregistered conclusion category is **{selection['category']}**. "
                  + ("The interval and all reliability and cost gates support the increment in this evaluation."
                     if selection["positive_increment_supported"] else "The evidence does not justify making H2 the default.")]
    lines += ["", "## Execution, evidence and limits", "",
              f"- The B3 ledger records {usage['requests']} HTTP attempts, {usage['provider_confirmed_tokens']:,} confirmed Tokens "
              f"and {usage['unknown_usage_conservative_tokens']:,} Tokens charged conservatively for unknown usage.",
              f"- Holdout recorded {audit['timeouts']} reconciled transport timeouts and {audit['PIT_violations']} recorded PIT violations.",
              f"- H2 changed {transitions['hold_to_nonhold']} successful H1 Holds to Buy/Sell and "
              f"{transitions['nonhold_to_hold']} successful Buy/Sell actions to Hold.",
              "- S3 uses a fixed query with local transport. Citation legality checks scope and availability and does not establish semantic factual accuracy.",
              "- The provider may encode public-market knowledge in its model parameters. Release dates and input PIT controls do not identify its full training or update boundary.",
              "- Alpha measures five-session price movement relative to SPY after applying the decision direction. Actual investments, portfolio sizing, slippage, execution and trading costs were outside this evaluation.",
              "", "Tool success, citation denominators, recovery events, failure causes, admission history and per-arm latencies are in the adjacent JSON files.",
              "", "## Charts", ""]
    for path in sorted(d.OUT.glob("*.svg")):
        lines.append(f"- [{path.stem.replace('-', ' ').title()}]({path.name})")
    (d.OUT / "REPORT.md").write_text("\n".join(lines)+"\n", encoding="utf-8")
    selected = [ "# Final configuration selection", "", f"**Default configuration: {selection['default']}.**",
                 f"Preregistered outcome category: {selection['category']}. H2 remains the research configuration.",
                 "", f"H2−H1 paired mean Alpha was {fmt(p['mean_alpha_difference'])} on {p['common_successful_tasks']}/100 paired successes.",
                 "", "## Preregistered gates", ""]
    selected.extend(f"- {name}: {'pass' if passed else 'fail'}." for name, passed in selection["checks"].items())
    selected += ["", "The paired 95% interval lower bound must exceed zero to promote H2. See the [complete Holdout report](REPORT.md)."]
    (d.OUT / "final-selection.md").write_text("\n".join(selected)+"\n", encoding="utf-8")


def settle():
    state = settlement_inputs()  # The scoring snapshot is opened only below this boundary.
    tasks = d.holdout_tasks()
    path = base.PUBLIC / "market" / "manifest.json"
    manifest = base.load(d.OUT / "holdout-manifest.json")
    run.require(base.sha256(path) == manifest["market_manifest_sha256"], "Scoring source manifest differs")
    market = AuthorizedSettlement(path.parent, base.load(path), tasks)
    outcomes = {task.task_id: market.outcome(task) for task in tasks}
    run.require(all(outcomes[t.task_id].available_at > base.close_available(t.decision_date) for t in tasks),
                "Invalid settlement window")
    rows, groups, pairs, transitions = summarize_settled(state, tasks, market, outcomes)
    selection = select(groups, pairs)
    # Aggregates are publishable. Per-task paired deltas could reveal private returns.
    for pair in pairs.values():
        pair.pop("paired_deltas")
    usage = run.r2.request_usage(state["attempts"])
    audit = {"predictions": len(rows), "statuses": dict(Counter(row["status"] for row in rows.values())),
             "state": "complete", "baseline": d.BASELINE, "PIT_violations": sum(g["pit_violation_tasks"] for g in groups.values()),
             "timeouts": len(state["events"]), "prediction_seal_sha256": base.sha256(d.OUT / "prediction-seal.json"),
             "outcome_fingerprint_sha256": base.fp({key: value.model_dump(mode="json") for key, value in outcomes.items()}),
             "separate_scoring_invocation": True, "prediction_worker_scoring_files_denied": True,
             "receipt_count": len(state["attempts"]), "pending_reservations": 0,
             "fixed_query": True, "transport": "local"}
    dev = base.load(d.DEV / "summary.json")
    paths = {
        "summary.json": {"groups": groups, "pairs": pairs, "selection": selection, "execution": audit, "budget": usage},
        "execution-audit.json": audit,
        "paired-ablation.json": {"pairs": pairs, "blocks": "10 trading sessions", "draws": 2000, "seed": 42031},
        "action-transition-analysis.json": transitions,
        "failure-attribution.json": {"failures": {a:groups[a]["failed_n"] for a in groups}, "timeouts": state["events"],
                                     "errors": dict(Counter(f"{row['arm']}:{e.get('stage')}:{e.get('code')}"
                                                            for row in rows.values() for e in row.get("errors", [])))},
        "budget-summary.json": {"B3_limit": base.PHASES["B3"], "global_limit": 15_000_000, "child_limit": run.LIMIT,
                                "usage": usage, "final_admission": state["budget"]},
    }
    for filename, value in paths.items():
        base.atomic(d.OUT / filename, value)
    sanitized = metrics.redacted(rows, {cell:"holdout" for cell in rows})
    for row in sanitized:
        # Export metrics and prediction directions, never labels/returns as standalone fields or evidence text.
        row.pop("evidence_hashes")
        row.pop("alpha")
        row.pop("direction_hit")
    run.r2.save_jsonl(d.OUT / "predictions.jsonl", sanitized)
    charts(groups, pairs, transitions, dev)
    write_reports(groups, pairs, transitions, selection, usage, audit, dev)
    print("Settled and reported all sealed Holdout tasks.", flush=True)


if __name__ == "__main__":
    with (d.WORK / "runner.lock").open("a+") as lock:
        run.flock(lock, run.LOCK_EX | run.LOCK_NB)
        settle()

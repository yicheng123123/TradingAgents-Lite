"""Export sealed R2 outcomes with a compatibility alias for the Pilot audit."""
from pathlib import Path

from . import final_agent_development_r2 as r2

base, report = r2.base, r2.report


def export_sealed():
    with r2.r1.runner_lock():
        seal_path = base.OUT / "prediction-seal.json"
        r2.require(seal_path.exists(), "Sealed predictions required for export")
        seal_hash = base.sha256(seal_path)
        summarize = report.summarize

        def summarize_with_pilot_field(rows, planned):
            summary = summarize(rows, planned)
            # The frozen Pilot checksum reads the legacy name for the same aggregate.
            return {**summary, "total_tokens": summary["total_tokens_charged"]}

        bindings = {"summarize": summarize_with_pilot_field,
                    "seal": base.load(seal_path), "load": base.load}
        previous = {name: report.__dict__[name] for name in bindings if name in report.__dict__}
        report.__dict__.update(bindings)
        try:
            r2.settle()
        finally:
            for name in bindings.keys() - previous.keys():
                del report.__dict__[name]
            report.__dict__.update(previous)
        r2.require(base.sha256(seal_path) == seal_hash, "Export altered the prediction seal")
        base.atomic(base.OUT / "post-seal-export-audit.json", {
            "adapter_sha256": base.sha256(Path(__file__)),
            "r2_freeze_sha256": base.sha256(base.OUT / r2.FREEZE),
            "prediction_seal_sha256": seal_hash,
            "frozen_report_sha256": base.sha256(Path(report.__file__)),
            "compatibility_alias": {"total_tokens": "total_tokens_charged"},
            "report_render_bindings": ["sealed prediction metadata", "JSON artifact reader"],
            "scoring_formulas_changed": False,
            "prediction_rows_modified": False,
        })


if __name__ == "__main__":
    export_sealed()

"""Source-checkout compatibility for archived Pilot experiment imports.

Reproduce the frozen run at its original commit. Runtime profiles are in
tradingagents_lite.decision_profiles and do not import this archive.
"""
from pathlib import Path

_archive = Path(__file__).resolve().parents[2] / "experiments" / "final_pilot"
if _archive.is_dir():
    __path__.append(str(_archive))

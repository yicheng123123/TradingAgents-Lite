"""Compatibility imports for the archived source-checkout experiment scripts."""
from pathlib import Path

_experiments = Path(__file__).resolve().parents[1] / "experiments"
__path__.extend(map(str, (_experiments, _experiments / "financial_decision")))

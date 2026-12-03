from __future__ import annotations
import pytest
from tradingagents_lite.retrieval_v8_public_score import validate_task_metadata

def test_score_metadata_must_be_task_keyed_map():
    inputs = [{"id": "a"}, {"id": "b"}]
    questions = {"a": {"company": "X"}, "b": {"company": "Y"}}
    assert validate_task_metadata(questions, inputs) is questions
    with pytest.raises(ValueError, match="Task metadata mismatch"):
        validate_task_metadata([{"id": "a"}, {"id": "b"}], inputs)
    with pytest.raises(ValueError, match="Task metadata mismatch"):
        validate_task_metadata({"a": {"company": "X"}}, inputs)

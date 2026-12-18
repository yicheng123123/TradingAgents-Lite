"""Wire contracts for the v1 task service."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator

TaskStatus = Literal["QUEUED", "RUNNING", "SUCCEEDED", "FAILED", "CANCEL_REQUESTED", "CANCELLED"]
RetrievalProfile = Literal["fast_s3", "quality_v8"]
TERMINAL = frozenset({"SUCCEEDED", "FAILED", "CANCELLED"})


class TaskCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    case_id: str = Field(min_length=1, max_length=64, pattern=r"^[a-zA-Z0-9_-]+$")
    profile: Literal["basic", "rag", "full-demo"]
    retrieval_profile: RetrievalProfile | None = None
    engine: Literal["deterministic", "glm"] = "deterministic"

    @model_validator(mode="after")
    def check_profile(self):
        if (self.profile == "basic") != (self.retrieval_profile is None):
            raise ValueError("Only basic omits retrieval_profile")
        return self


class ErrorInfo(BaseModel):
    code: str
    message: str
    retryable: bool = False


class TaskView(BaseModel):
    id: str
    case_id: str
    symbol: str
    cutoff: str
    horizon_sessions: int
    engine: str
    profile: str
    retrieval_profile: RetrievalProfile | None
    config_id: str
    status: TaskStatus
    attempt: int
    created_at: str
    updated_at: str
    started_at: str | None
    finished_at: str | None
    last_event_id: int
    execution_certainty: Literal["known", "unknown"] = "known"
    error: ErrorInfo | None
    result_available: bool


class TaskList(BaseModel):
    items: list[TaskView]
    next_cursor: str | None


class Usage(BaseModel):
    provider_attempts: int = 0
    charged_tokens: int = 0
    known_input_tokens: int = 0
    known_output_tokens: int = 0
    unknown_usage_attempts: int = 0
    dispatch_uncertain_attempts: int = 0


class TaskResult(BaseModel):
    task_id: str
    schema_version: Literal[1] = 1
    config_id: str
    retrieval_profile: RetrievalProfile | None
    cutoff: str
    decision: dict
    citations: list[dict]
    verification: dict
    usage: Usage
    completed_at: str

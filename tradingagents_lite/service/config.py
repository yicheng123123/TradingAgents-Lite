"""Service settings. There is no outbound LLM provider in the offline deployment."""
from dataclasses import dataclass, field
import hashlib
import json
import os
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    database: Path = Path(".be-runtime/live.sqlite")
    redis_url: str = "redis://127.0.0.1:6379/0"
    namespace: str = "talite"
    principals: dict[str, str] = field(default_factory=dict)
    queue_limit: int = 32
    owner_limit: int = 2
    submit_per_minute: int = 10
    lease: float = 35
    heartbeat: float = 10
    queue_timeout: float = 300
    run_timeout: float = 180
    max_attempts: int = 2
    gpu_socket: Path = Path(".be-runtime/v8.sock")
    corpus_manifest: Path | None = None
    asset_root: Path | None = None
    frontend_root: Path | None = None

    @classmethod
    def from_env(cls):
        def optional(name):
            value = os.getenv(name)
            return Path(value) if value else None

        principals = {}
        if path := optional("TALITE_AUTH_FILE"):
            principals = json.loads(path.read_text())
        if token := os.getenv("TALITE_SERVICE_TOKEN"):
            if len(token) < 24:
                raise ValueError("Service bearer token must contain at least 24 characters")
            principals[hashlib.sha256(token.encode()).hexdigest()] = "operator"
        if not isinstance(principals, dict) or any(
            len(digest) != 64 or not isinstance(owner, str) or not owner for digest, owner in principals.items()
        ):
            raise ValueError("Auth file must map SHA256 digests to owner IDs")
        return cls(
            database=Path(os.getenv("TALITE_LIVE_DB", ".be-runtime/live.sqlite")),
            redis_url=os.getenv("TALITE_REDIS_URL", "redis://127.0.0.1:6379/0"),
            namespace=os.getenv("TALITE_NAMESPACE", "talite"),
            principals=principals,
            gpu_socket=Path(os.getenv("TALITE_GPU_SOCKET", ".be-runtime/v8.sock")),
            corpus_manifest=optional("TALITE_CORPUS_MANIFEST"),
            asset_root=optional("TALITE_ASSET_ROOT"),
            frontend_root=optional("TALITE_FRONTEND_ROOT"),
        )

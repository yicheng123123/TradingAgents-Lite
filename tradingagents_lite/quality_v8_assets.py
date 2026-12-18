"""Local-only, hash-pinned assets for the production Quality V8 retriever."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path

V7_FREEZE_SHA256 = "be22014577992bf5a76376058733d760d7bbd6b7bd8042f3b9db2e188f30f7db"
V8_PUBLIC_FREEZE_SHA256 = "bf8f00c56816f970a49a1ee45883eec7424ae1851cce2f17a1e49d6aa849cd60"
BASE_REVISION = "e61197ed45024b0ed8a2d74b80b4d909f1255473"
BASE_WEIGHT_SHA256 = "27cd75a405b9c1b46b59abfd88aaa209e6fed2a1972cde9b70e7659537c5e65b"
ADAPTER_WEIGHT_SHA256 = "476a63b479de9ec5140417db1ae0f8cab06ab352cbdac5fe647cba549bc6ded0"
ADAPTER_CONFIG_SHA256 = "b3f15d28cf95d56c0460ba02e6406a12767ed52fcde138e4159659ec54c58ca9"
# These are the V7 frozen page-view arrays and text maps used by the V8 public replay.
PAGE_HASHES = {
    "pages-m3.npy": "128f0335005a3bd773337ea1a0e6e30af5e7e1130290b80006464713273f4645",
    "pages-qwen.npy": "bc69fc30c1b8af2f0df5f5550c6fcd0105bdebc9832e0937eeed25eda75a5bab",
    "pages-small.npy": "9fca6edef464113613a7e8ed45b1cc1889e351e773cdac645167ab41de91c3d3",
    "pages-structured.json": "cc0a23d4c1776114dd7f06cc15378632a4b50fd29429e691b4f92537f08b795f",
    "pages-structured.npy": "00c52102d4c29d23be30368857557229b4cf05e3a319e978afed4d2a151510c3",
    "pages.json": "26c3c59e7b08826a8b0cf7334cc47aa6fa83d6a56b0bdac1bad03c7d34976a4c",
}
SOURCE_INDEX_HASHES = {
    "v3_index": "6a46bb273cb0dd64da517d510d9ba1351d039d997865c5d114cf7ec3d0801409",
    "v4_index": "840d4631dc78c2412f0af13c8fb0528e27a38db3e1fc7f3b95f678efc2eeddbb",
    "layout_index": "2f4679647c4b38dd201b3a84cc8fcad94fe3fc658f41628763139640889907e5",
}
COMPANY_ALIASES = {
    "PEP": "PepsiCo",
    "JPM": "JPMorgan",
    "AWK": "American Water Works",
    "MGM": "MGM Resorts",
    "CVS": "CVS Health",
    "WMT": "Walmart",
    "KO": "Coca-Cola",
    "MMM": "3M",
    "GLW": "Corning",
    "AMCR": "Amcor",
    "NKE": "Nike",
    "LMT": "Lockheed Martin",
    "GIS": "General Mills",
    "AMD": "AMD",
    "ADBE": "Adobe",
    "BA": "Boeing",
    "BBY": "Best Buy",
    "AXP": "American Express",
    "AES": "AES Corporation",
    "VZ": "Verizon",
    "MSFT": "Microsoft",
    "JNJ": "Johnson & Johnson",
    "PFE": "Pfizer",
    "ATVI": "Activision Blizzard",
    "AMZN": "Amazon",
    "KHC": "Kraft Heinz",
    "NFLX": "Netflix",
    "PYPL": "Paypal",
    "ULTA": "Ulta Beauty",
    "COST": "Costco",
    "FL": "Foot Locker",
}

class QualityV8ConfigurationError(RuntimeError):
    pass

def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()

def _path(base: Path, value: str) -> Path:
    result = Path(value).expanduser()
    return (base / result).resolve() if not result.is_absolute() else result.resolve()

@dataclass(frozen=True)
class QualityV8Assets:
    manifest_path: Path
    page_index_dir: Path
    v3_index: Path
    v4_index: Path
    layout_index: Path
    model_home: Path
    m3_model: Path
    legacy_small_root: Path
    adapter_dir: Path
    v7_freeze: Path
    v8_public_freeze: Path
    source_partition: str
    company_aliases: dict[str, str]
    peft_runtime: Path | None

    @classmethod
    def from_environment(cls) -> "QualityV8Assets":
        value = os.getenv("TALITE_V8_ASSET_MANIFEST", "").strip()
        if not value:
            raise QualityV8ConfigurationError(
                "Quality V8 needs TALITE_V8_ASSET_MANIFEST. Create the local manifest with "
                "scripts/create_quality_v8_manifest.py; refusing to fall back to S3."
            )
        return cls.from_file(Path(value))

    @classmethod
    def from_file(cls, manifest_path: Path) -> "QualityV8Assets":
        manifest_path = manifest_path.expanduser().resolve()
        if not manifest_path.is_file():
            raise QualityV8ConfigurationError(f"Quality V8 asset manifest is missing: {manifest_path}")
        try:
            data = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise QualityV8ConfigurationError("Quality V8 asset manifest is unreadable") from exc
        if data.get("schema_version") != 1 or data.get("profile") != "quality_v8":
            raise QualityV8ConfigurationError("Unsupported Quality V8 asset manifest schema/profile")
        base = manifest_path.parent
        paths = data.get("paths", {})
        required = ("page_index_dir", "v3_index", "v4_index", "layout_index", "model_home",
                    "m3_model", "legacy_small_root", "adapter_dir", "v7_freeze", "v8_public_freeze")
        if any(not isinstance(paths.get(key), str) or not paths[key].strip() for key in required):
            raise QualityV8ConfigurationError("Quality V8 asset manifest is incomplete")
        resolved = {key: _path(base, paths[key]) for key in required}
        checks = {
            "v7_freeze": V7_FREEZE_SHA256,
            "v8_public_freeze": V8_PUBLIC_FREEZE_SHA256,
        }
        for key, expected in checks.items():
            path = resolved[key]
            if not path.is_file() or _sha256(path) != expected:
                raise QualityV8ConfigurationError(f"Quality V8 frozen {key} does not match its pinned SHA-256")
        v7 = json.loads(resolved["v7_freeze"].read_text(encoding="utf-8"))
        if v7.get("pool") != "P4-hybrid/100" or v7.get("view") != "joint":
            raise QualityV8ConfigurationError("V7 source freeze is not P4-hybrid/100 with the joint view")
        for filename, expected in PAGE_HASHES.items():
            path = resolved["page_index_dir"] / filename
            if not path.is_file() or _sha256(path) != expected:
                raise QualityV8ConfigurationError(f"Quality V8 frozen page index mismatch: {filename}")
        for key, expected in SOURCE_INDEX_HASHES.items():
            path = resolved[key]
            if not path.is_file() or _sha256(path) != expected:
                raise QualityV8ConfigurationError(f"Quality V8 source index mismatch: {key}")
        model_files = v7["hashes"]["weights"]
        model_dirs = {
            "Small": resolved["model_home"] / "BAAI-bge-small-en-v1.5",
            "Qwen-Embedding": resolved["model_home"] / "Qwen3-Embedding-0.6B",
            "Qwen-Reranker": resolved["model_home"] / "Qwen3-Reranker-0.6B",
        }
        for name, directory in model_dirs.items():
            expected_files = model_files.get(name)
            if not isinstance(expected_files, dict):
                raise QualityV8ConfigurationError(f"V7 freeze lacks model fingerprints for {name}")
            for filename, fingerprint in expected_files.items():
                path = directory / filename
                if not path.is_file() or _sha256(path) != fingerprint:
                    raise QualityV8ConfigurationError(f"Frozen V7 {name} asset mismatch: {filename}")
        for filename, expected in v7["hashes"]["frozen_m3"].items():
            path = resolved["m3_model"] / filename
            if not path.is_file() or _sha256(path) != expected:
                raise QualityV8ConfigurationError(f"Frozen BGE-M3 asset mismatch: {filename}")
        for filename, expected in v7["hashes"]["legacy_small"].items():
            path = resolved["legacy_small_root"] / "models" / "ea104dacec62c0de699686887e3f920caeb4f3e3" / filename
            if not path.is_file() or _sha256(path) != expected:
                raise QualityV8ConfigurationError(f"Frozen legacy small embedding asset mismatch: {filename}")
        base_dir = model_dirs["Qwen-Reranker"]
        if not (base_dir / "REVISION").is_file() or (base_dir / "REVISION").read_text().strip() != BASE_REVISION:
            raise QualityV8ConfigurationError("Qwen3-Reranker-0.6B base revision mismatch")
        adapter = resolved["adapter_dir"]
        for filename, expected in (("adapter_model.safetensors", ADAPTER_WEIGHT_SHA256),
                                   ("adapter_config.json", ADAPTER_CONFIG_SHA256)):
            path = adapter / filename
            if not path.is_file() or _sha256(path) != expected:
                raise QualityV8ConfigurationError(f"Quality V8 LoRA asset mismatch: {filename}")
        if _sha256(base_dir / "model.safetensors") != BASE_WEIGHT_SHA256:
            raise QualityV8ConfigurationError("Qwen3-Reranker-0.6B base weight SHA-256 mismatch")
        aliases = data.get("company_aliases", {})
        if not isinstance(aliases, dict) or not aliases:
            raise QualityV8ConfigurationError("Quality V8 company aliases are required")
        pages = json.loads((resolved["page_index_dir"] / "pages.json").read_text(encoding="utf-8"))
        available = {row.get("ticker") for row in pages.values()}
        if any(not isinstance(symbol, str) or not symbol.isupper()
               or not isinstance(company, str) or company not in available
               for symbol, company in aliases.items()):
            raise QualityV8ConfigurationError("Company aliases do not match the frozen page corpus")
        if data.get("source_partition") != "financebench_public":
            raise QualityV8ConfigurationError("Quality V8 corpus partition must remain financebench_public")
        peft_value = paths.get("peft_runtime")
        peft_runtime = _path(base, peft_value) if peft_value else None
        if peft_runtime is not None and not peft_runtime.is_dir():
            raise QualityV8ConfigurationError("Configured local PEFT runtime directory is missing")
        return cls(
            manifest_path=manifest_path,
            page_index_dir=resolved["page_index_dir"],
            v3_index=resolved["v3_index"], v4_index=resolved["v4_index"],
            layout_index=resolved["layout_index"], model_home=resolved["model_home"],
            m3_model=resolved["m3_model"], legacy_small_root=resolved["legacy_small_root"],
            adapter_dir=resolved["adapter_dir"], v7_freeze=resolved["v7_freeze"],
            v8_public_freeze=resolved["v8_public_freeze"],
            source_partition=data["source_partition"], company_aliases=dict(aliases),
            peft_runtime=peft_runtime)

    def catalog_paths(self) -> dict[str, str]:
        return {
            "v3_index": str(self.v3_index), "v4_index": str(self.v4_index),
            "layout_index": str(self.layout_index), "model_home": str(self.model_home),
            "m3_model": str(self.m3_model), "legacy_small_root": str(self.legacy_small_root),
        }

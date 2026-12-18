from __future__ import annotations

import argparse
import json
from pathlib import Path

from tradingagents_lite.quality_v8_assets import (
    ADAPTER_CONFIG_SHA256, ADAPTER_WEIGHT_SHA256, BASE_REVISION, BASE_WEIGHT_SHA256,
    COMPANY_ALIASES, PAGE_HASHES, SOURCE_INDEX_HASHES, V7_FREEZE_SHA256, V8_PUBLIC_FREEZE_SHA256,
    QualityV8ConfigurationError, _sha256,
)

def main():
    parser = argparse.ArgumentParser(description="Create a local-only Quality V8 asset manifest.")
    parser.add_argument("--v7-root", type=Path, required=True)
    parser.add_argument("--v8-root", type=Path, required=True)
    parser.add_argument("--v3-root", type=Path, required=True)
    parser.add_argument("--v4-root", type=Path, required=True)
    parser.add_argument("--v6-root", type=Path, required=True)
    parser.add_argument("--legacy-small-root", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--peft-runtime", type=Path)
    args = parser.parse_args()
    v7_root, v8_root = args.v7_root.expanduser().resolve(), args.v8_root.expanduser().resolve()
    v3_root, v4_root, v6_root = (item.expanduser().resolve() for item in
                                 (args.v3_root, args.v4_root, args.v6_root))
    legacy_small_root = (args.legacy_small_root.expanduser().resolve() if args.legacy_small_root else v7_root / "data/a1-v7/small-cache")
    page_dir = v7_root / "data/a1-v7/001"
    model_home = v7_root / "data/a1-v7/models"
    adapter_dir = v8_root / "data/a1-v8/pilot-adapter-v1"
    paths = {
        "page_index_dir": str(page_dir),
        "v3_index": str(v3_root / "data/a1-retrieval-v3/002/original-index/collection/chunks/storage.sqlite"),
        "v4_index": str(v4_root / "data/a1-retrieval-v4/001/bge-m3-index/collection/chunks_bge_m3_v4/storage.sqlite"),
        "layout_index": str(v6_root / "data/a1-v6/001/structure-index/collection/financial_layout/storage.sqlite"),
        "model_home": str(model_home),
        "m3_model": str(v4_root / "data/a1-retrieval-v4/001/models/baai-bge-m3"),
        "legacy_small_root": str(legacy_small_root),
        "adapter_dir": str(adapter_dir),
        "v7_freeze": str(v7_root / "results/a1-v7-page-ranking/freeze.json"),
        "v8_public_freeze": str(v8_root / "results/a1-v8-lora-reranker/public-replay-freeze.json"),
    }
    if args.peft_runtime:
        paths["peft_runtime"] = str(args.peft_runtime.expanduser().resolve())
    missing = [key for key, value in paths.items() if key != "peft_runtime" and not Path(value).exists()]
    if missing:
        raise QualityV8ConfigurationError("Missing local V8 assets: " + ", ".join(missing))
    if _sha256(Path(paths["v7_freeze"])) != V7_FREEZE_SHA256:
        raise QualityV8ConfigurationError("V7 freeze SHA does not match the pinned release")
    if _sha256(Path(paths["v8_public_freeze"])) != V8_PUBLIC_FREEZE_SHA256:
        raise QualityV8ConfigurationError("V8 replay freeze SHA does not match the pinned release")
    base = model_home / "Qwen3-Reranker-0.6B"
    if ((base / "REVISION").read_text().strip() != BASE_REVISION
            or _sha256(base / "model.safetensors") != BASE_WEIGHT_SHA256
            or _sha256(adapter_dir / "adapter_model.safetensors") != ADAPTER_WEIGHT_SHA256
            or _sha256(adapter_dir / "adapter_config.json") != ADAPTER_CONFIG_SHA256):
        raise QualityV8ConfigurationError("Base or Adapter does not match the V8 freeze")
    v7 = json.loads(Path(paths["v7_freeze"]).read_text(encoding="utf-8"))
    if v7.get("hashes", {}).get("index") != PAGE_HASHES:
        raise QualityV8ConfigurationError("V7 page index does not match the pinned public replay")
    for key, expected in SOURCE_INDEX_HASHES.items():
        if _sha256(Path(paths[key])) != expected:
            raise QualityV8ConfigurationError(f"Frozen retrieval index mismatch: {key}")
    aliases = {key: value for key, value in COMPANY_ALIASES.items()}
    manifest = {
        "schema_version": 1, "profile": "quality_v8", "source_partition": "financebench_public",
        "paths": paths, "company_aliases": aliases,
        "frozen": {
            "v7_freeze_sha256": V7_FREEZE_SHA256, "v8_public_freeze_sha256": V8_PUBLIC_FREEZE_SHA256,
            "page_hashes": PAGE_HASHES, "source_index_hashes": SOURCE_INDEX_HASHES,
            "base_revision": BASE_REVISION, "base_weight_sha256": BASE_WEIGHT_SHA256,
            "adapter_weight_sha256": ADAPTER_WEIGHT_SHA256, "adapter_config_sha256": ADAPTER_CONFIG_SHA256,
        },
    }
    out = args.out.expanduser().resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": "manifest_created", "manifest": str(out),
                      "aliases": len(aliases), "model": "Qwen3-Reranker-0.6B+frozen-LoRA"}))

if __name__ == "__main__":
    main()

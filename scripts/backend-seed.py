"""Prepare the allowlisted NVDA Live case from an issuer PDF and development bars."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil

from tradingagents_lite.decision_profiles import unpack_inputs
from tradingagents_lite.service.corpus import PARTITION
from tradingagents_lite.service.repository import encode

PDF_SHA = "757b344ab62ba282f6e44e0702e8ce5f190d88fb23b5e0a2beaf4cb277a395cc"
URL = "https://s201.q4cdn.com/141608511/files/doc_financials/2025/annual/NVIDIA-2025-Annual-Report.pdf"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("pdf","development-packet","out"):
        parser.add_argument("--"+name,type=Path,required=True)
    args=parser.parse_args()
    project=Path(__file__).resolve().parents[1]
    reference=json.loads((project/"demo-web/src/data/execution-v4.json").read_text())["decision"]
    raw=args.development_packet.read_bytes()
    if sha256(raw).hexdigest()!=reference["packetSha256"]:
        parser.error("Only the reviewed NVDA Development packet can seed this demo")
    parsed=json.loads(raw)
    if parsed["task"]!={"task_id":"v3-development-nvda-02","symbol":"NVDA",
                        "decision_date":"2026-03-24","horizon_sessions":5}:
        parser.error("Development input identity mismatch")
    if sha256(args.pdf.read_bytes()).hexdigest()!=PDF_SHA:
        parser.error("Issuer PDF differs from the pinned source")
    parsed.update(evidence=[],xbrl={"filings":{},"facts":[],"content_hash":"live-no-xbrl"})
    unpack_inputs(parsed,PARTITION)
    packet=encode(parsed).encode()
    args.out.mkdir(parents=True,exist_ok=True)
    manifest=args.out/"manifest.json"
    if manifest.exists():
        parser.error("Live manifest already exists; use a fresh output directory")
    target=args.out/"nvda-2025.pdf"
    if target.resolve()!=args.pdf.resolve():
        shutil.copyfile(args.pdf,target)
    (args.out/"nvda-packet.json").write_bytes(packet)
    manifest.write_text(encode({
        "partition":PARTITION,
        "cases":[{"id":"nvda-annual","packet":"nvda-packet.json","sha256":sha256(packet).hexdigest()}],
        "documents":[{"id":"NVDA-2025-ARS","ticker":"NVDA","title":"NVIDIA FY2025 Annual Report",
                      "file":"nvda-2025.pdf","sha256":PDF_SHA,"url":URL,
                      "eligible_at":"2025-06-01T00:00:00+00:00","pages":list(range(140,164))}],
    })+"\n")
    print(manifest)


if __name__=="__main__":
    main()

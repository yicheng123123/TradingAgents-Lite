"""Landlock-confined single-cell predictor with remote SQLite metering."""
import argparse
from contextlib import ExitStack
from multiprocessing.connection import Connection
import os
from pathlib import Path
import sys

from tradingagents_lite.token_budget import TokenBudgetExceeded

from . import final_agent_development_r2 as r2
from . import final_agent_holdout_data as data
from .final_agent_holdout_isolation import isolate, receive, require_denied, send

base = data.base


class Meter:
    def __init__(self, channel):
        self.channel = channel

    def request(self, method, *args, **kwargs):
        send(self.channel, ("budget", method, args, kwargs))
        status, payload = receive(self.channel)
        if status == "denied":
            raise TokenBudgetExceeded(*payload)
        if status != "ok":
            raise RuntimeError("Metering supervisor rejected the budget event")
        return payload

    def reserve(self, **kwargs):
        return self.request("reserve", **kwargs)

    def settle_usage(self, *args, **kwargs):
        return self.request("settle_usage", *args, **kwargs)

    def settle_unknown(self, *args, **kwargs):
        return self.request("settle_unknown", *args, **kwargs)

    def can_reserve(self, *args, **kwargs):
        return self.request("can_reserve", *args, **kwargs)


def worker_scope(packet, query, scratch, arm, denied_paths):
    runtime = Path(sys.prefix).resolve()
    readonly = [base.ROOT / "tradingagents_lite", base.ROOT / "scripts", runtime, packet]
    libraries = [Path(p) for p in ("/usr", "/lib", "/lib64") if Path(p).exists()]
    for path in ("/etc/hosts", "/etc/resolv.conf", "/etc/nsswitch.conf", "/etc/gai.conf",
                 "/etc/ssl", "/etc/localtime", "/etc/ld.so.cache", "/dev/urandom", "/dev/random",
                 "/sys/devices", "/sys/class", "/proc/meminfo", "/proc/cpuinfo", "/proc/self/maps"):
        if Path(path).exists():
            readonly.append(Path(path))
    writable = [scratch, Path("/dev/null")]
    if arm == "H2":
        readonly.extend((query, base.RERANKER))
        writable.append(packet.parent / "rag")
        writable.extend(path for path in [Path("/dev/dxg"), *Path("/dev").glob("nvidia*")] if path.exists())
    os.environ["TMPDIR"] = str(scratch)
    os.environ["XDG_CACHE_HOME"] = str(scratch)
    os.environ["HF_HOME"] = str(scratch)
    os.environ["CUDA_CACHE_PATH"] = str(scratch)
    isolate(readonly, writable, libraries)
    for path in denied_paths:
        require_denied(path)


def predict(channel, args):
    # WSL CUDA must open its driver before the Landlock filter. This step reads
    # only pinned local weights and does not open task data or the HTTP client.
    ranker = base.BGEReranker(base.RERANKER, "cuda") if args.arm == "H2" else None
    worker_scope(args.packet, args.query, args.scratch, args.arm, args.deny)
    raw = base.load(args.packet)
    task = base.validate_packet(raw).task
    base.pd.PARTITION = base.pr.PARTITION = base.run.PARTITION = data.PARTITION
    base.run.EXPERIMENT = data.EXP
    with ExitStack() as stack:
        search = None
        if args.arm == "H2":
            encoder = data.QueryEncoder(base.load(args.query))
            store = stack.enter_context(base.VectorStore(args.packet.parent / "rag", encoder, data.INDEX))
            data.audit_scope(task, store.scan())
            search = base.pr.ProductionS3(store, ranker)
        if args.arm == "H0":
            backend = base.run.MomentumBackend(base.pd.BUDGET)
        else:
            if args.mock:
                from tradingagents_lite.final_pilot.smoke import MockEndpoint
                client = MockEndpoint()
            else:
                client = base.run.actual_client()
                stack.callback(client.close)
                if client.timeout != 25 or client.max_retries != 0:
                    raise ValueError("Frozen SDK timeout or retries differ")
            backend = r2.timeout_guard(base.run.provider(client, Meter(channel)))
            if backend.max_retries != 0:
                raise ValueError("Frozen backend retry limit differs")
            backend.set_budget_context(experiment_id=data.EXP, task_id=f"{args.arm}:{task.task_id}", phase="B3")
        result = base.run.predict(data.DEV_MAP[args.arm], raw, backend, search, None,
                                  {"retriever": "S3", "context": "C1-segments"})
        return {**result, "arm": args.arm}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fd", type=int, required=True)
    parser.add_argument("--arm", choices=data.ARMS, required=True)
    for name in ("packet", "query", "scratch"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--deny", type=Path, action="append", default=[])
    parser.add_argument("--mock", action="store_true")
    args = parser.parse_args()
    with Connection(args.fd) as channel:
        row = predict(channel, args)
        send(channel, ("prediction", row))


if __name__ == "__main__":
    main()

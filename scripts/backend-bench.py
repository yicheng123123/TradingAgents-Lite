"""Local-only Mock task load test. No provider credentials or calls."""
import argparse
import asyncio
from datetime import datetime
import json
from pathlib import Path
from time import perf_counter
from urllib.parse import urlparse
from uuid import uuid4

import httpx


def percentile(sorted_values, q):
    if not sorted_values:
        return None
    n = (len(sorted_values)-1)*q
    i = int(n)
    return round(sorted_values[i]+(sorted_values[min(i+1,len(sorted_values)-1)]-sorted_values[i])*(n-i),3)


def distribution(values):
    ordered = sorted(values)
    return {f"p{int(q*100)}":percentile(ordered,q) for q in (.5,.95,.99)}


async def task(client, token):
    headers={"Authorization":"Bearer "+token,"Idempotency-Key":uuid4().hex}
    started=perf_counter()
    response=await client.post("tasks",headers=headers,json={"case_id":"mock-basic","profile":"basic"})
    if response.status_code!=202:
        return {"status":f"http_{response.status_code}","ms":(perf_counter()-started)*1000}
    created = response.json()
    route = "tasks/"+created["id"]
    repeated=await client.post("tasks",headers=headers,json={"case_id":"mock-basic","profile":"basic"})
    same = repeated.status_code==200 and repeated.json()["id"]==created["id"]
    frames, subscriber = [], {**headers,"Accept":"text/event-stream"}
    # Terminate the first subscription on the first persisted event and replay
    # the remainder using the advertised resume cursor.
    async with client.stream("GET",route+"/events",headers=subscriber) as stream:
        stream.raise_for_status()
        async for line in stream.aiter_lines():
            if line.startswith("data: "):
                frames.append(json.loads(line[6:]))
                break
    async with client.stream("GET",route+"/events",headers={**subscriber,"Last-Event-ID":str(frames[-1]["seq"])}) as stream:
        stream.raise_for_status()
        async for line in stream.aiter_lines():
            if line.startswith("data: "):
                frames.append(json.loads(line[6:]))
    elapsed=(perf_counter()-started)*1000
    final=(await client.get(route,headers=headers)).json()
    start_event=next((frame for frame in frames if frame["type"]=="task_started"),None)
    queued=1000*(datetime.fromisoformat(start_event["occurred_at"])-
                 datetime.fromisoformat(created["created_at"])).total_seconds() if start_event else None
    seq=[frame["seq"] for frame in frames]
    succeeded=final["status"]=="SUCCEEDED"
    summary=(await client.get(route+"/result",headers=headers)).json() if succeeded else {}
    return {"status":final["status"],"ms":elapsed,"queue_ms":queued,
            "sequence_errors":int(seq!=list(range(1,final["last_event_id"]+1))),
            "duplicate_starts":max(0,sum(frame["type"]=="task_started" for frame in frames)-1),
            "idempotency_errors":int(not same),"real_requests":summary.get("usage",{}).get("provider_attempts",0)}


async def run(base, tokens, iterations):
    report=[]
    async with httpx.AsyncClient(base_url=base,timeout=60,
                                  limits=httpx.Limits(max_connections=80,max_keepalive_connections=40)) as client:
        offset = 0
        for concurrent in (1,5,10,20):
            cohort = tokens[offset:offset+concurrent]
            offset += concurrent
            tick=perf_counter()
            rows=[]
            for _ in range(iterations):
                rows.extend(await asyncio.gather(*(task(client,token) for token in cohort)))
            wall=perf_counter()-tick
            successes=sum(row["status"]=="SUCCEEDED" for row in rows)
            result={"concurrency":concurrent,"count":len(rows),"succeeded":successes,
                    "success_rate":successes/len(rows),"throughput_tasks_s":round(successes/wall,3),
                    "task_latency_ms":distribution([row["ms"] for row in rows]),
                    "queue_latency_ms":distribution([row["queue_ms"] for row in rows if row.get("queue_ms") is not None]),
                    "errors":{status:sum(row["status"]==status for row in rows) for status in sorted(
                        {row["status"] for row in rows if row["status"]!="SUCCEEDED"})}}
            for key in ("sequence_errors","duplicate_starts","idempotency_errors","real_requests"):
                result[key]=sum(row.get(key,0) for row in rows)
            report.append(result)
            print(json.dumps(result),flush=True)
    return {"engine":"Mock Basic; genuine Redis/SQLite/Graph/SSE; no reranker or external model",
            "cases":report,"gpu_peak_bytes":None,"real_glm_requests":sum(row["real_requests"] for row in report)}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base",default="http://127.0.0.1:8765/api/v1/")
    parser.add_argument("--tokens",required=True,type=Path)
    parser.add_argument("--out",required=True,type=Path)
    parser.add_argument("--iterations",type=int,default=3)
    args=parser.parse_args()
    url=urlparse(args.base)
    if url.scheme!="http" or url.hostname not in {"localhost","127.0.0.1","::1"}:
        parser.error("Benchmark is restricted to the local API")
    tokens=json.loads(args.tokens.read_text())
    if len(set(tokens))<36 or args.iterations<1:
        parser.error("Provide 36 unique local test tokens and positive iterations")
    report=asyncio.run(run(args.base,tokens,args.iterations))
    args.out.write_text(json.dumps(report,indent=2)+"\n")
    if any(row["errors"] or row["sequence_errors"] or row["duplicate_starts"] or
           row["idempotency_errors"] or row["real_requests"] for row in report["cases"]):
        raise SystemExit(1)


if __name__=="__main__":
    main()

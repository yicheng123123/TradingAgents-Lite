"""Phase 3.2 metrics, charts and de-identified report generation."""
from collections import Counter, defaultdict
from datetime import date
from html import escape
from hashlib import sha256 as H
from math import ceil
from random import Random
from statistics import mean, median
import json, math, sqlite3
from pathlib import Path

from tradingagents_lite.data import sha256
from tradingagents_lite.token_budget import TokenBudget
from tradingagents_lite.final_pilot import data as pd

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"results/final-agent-development-001"
WORK=ROOT/"data/final-agent-development-001"
SOURCE=ROOT.parent/"tradingagents-lite"
LEDGER=SOURCE/"data/token-budget.sqlite"
PILOT_OUT=ROOT/"results/final-agent-pilot-001"
ARMS=("T0","T1","T2")
SUBSETS=("pilot_20","additional_60","development_80")
PAIRS=(("T1","T0"),("T2","T1"),("T2","T0"))
COLORS={"T0":"#2171a6","T1":"#289482","T2":"#b46736"}
PHASES={"A1":2_500_000,"A2":1_500_000,"A3":2_000_000,"B1":1_000_000,
        "B2":2_500_000,"B3":4_000_000,"Reserve":1_500_000}
PIT_CODES={"future_evidence","evidence_version","evidence_scope","evidence_time_missing",
           "citation_out_of_scope","partition_mismatch"}


def atomic(path,value):
    path=Path(path); temp=path.with_suffix(path.suffix+".tmp")
    temp.write_text(json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+"\n",encoding="utf-8")
    temp.replace(path)


def row_tokens(row):
    return int((row.get("usage") or {}).get("total_tokens_charged") or 0)


def pct(values,p):
    return sorted(values)[max(0,ceil(p*len(values))-1)] if values else None


def summarize(rows,planned):
    good=[r for r in rows if r["status"]=="ok"]
    actions=Counter(r["decision"]["action"] for r in good)
    nonhold=actions["buy"]+actions["sell"]
    alphas=[r["alpha"] for r in good if r.get("alpha") is not None]
    directions=[r["direction_hit"] for r in good if r.get("direction_hit") is not None]
    calls=[c for r in rows for c in r.get("calls",[]) if c.get("attempt",0)>0 and c.get("status")!="blocked"]
    tools=[x for r in rows for x in r.get("tool_trace",[])]
    citation_rows=[r for r in good if r["decision"].get("evidence_ids")]
    citation_ok=sum(bool(r.get("verification",{}).get("passed")) for r in citation_rows)
    recoveries=[x for r in rows for x in r.get("agent_trace",[]) if x.get("recovery_status") in {"recovered","failed"}]
    rag=[x["retrieval_trace"] for x in tools if x.get("retrieval_trace")]
    rag_n=sum(int(x.get("selected_count") or 0) for x in rag)
    lats=[float(r.get("latency_seconds") or 0) for r in rows]
    pit=sum(any(e.get("code") in PIT_CODES for e in r.get("errors",[]))
            or any(v in PIT_CODES for v in r.get("verification",{}).get("violations",[])) for r in rows)
    token_total=sum(row_tokens(r) for r in rows)
    dirs=sum(bool(x) for x in directions)
    return {
        "planned_n":planned,"observed_n":len(rows),"completed_n":len(good),
        "completion_rate":len(good)/planned if planned else None,"failed_n":planned-len(good),
        "failure_rate":(planned-len(good))/planned if planned else None,
        "actions":{x:actions[x] for x in ("buy","sell","hold")},
        "nonhold_count":nonhold,"nonhold_coverage":nonhold/planned if planned else None,
        "direction_hit_count":dirs,"direction_denominator":len(directions),
        "conditional_direction_accuracy":mean(directions) if directions else None,
        "mean_alpha":mean(alphas) if alphas else None,"median_alpha":median(alphas) if alphas else None,
        "alpha_success_sum":sum(alphas),"alpha_denominator":len(alphas),
        "alpha_sum_per_planned_task":sum(alphas)/planned if planned else None,
        "citation_tasks":len(citation_rows),"citation_tasks_valid":citation_ok,
        "citation_task_validity":citation_ok/len(citation_rows) if citation_rows else None,
        "citation_ids_attempted":sum(len(x.get("cited_ids",[])) for r in rows for x in r.get("citations",[])),
        "http_requests":len(calls),"total_tokens_charged":token_total,
        "mean_tokens_per_planned_task":token_total/planned if planned else None,
        "input_tokens":sum(int((r.get("usage") or {}).get("prompt_tokens") or 0) for r in rows),
        "output_tokens":sum(int((r.get("usage") or {}).get("completion_tokens") or 0) for r in rows),
        "reasoning_tokens":sum(int((r.get("usage") or {}).get("reasoning_tokens") or 0) for r in rows),
        "cached_tokens":sum(int((r.get("usage") or {}).get("cached_tokens") or 0) for r in rows),
        "tool_calls":len(tools),"successful_tool_calls":sum(x.get("status")=="ok" for x in tools),
        "mean_latency_seconds":mean(lats) if lats else None,
        "p50_latency_seconds":median(lats) if lats else None,
        "p95_latency_seconds":pct(lats,.95),
        "recovery_events":len(recoveries),
        "successful_recoveries":sum(x.get("recovery_status")=="recovered" for x in recoveries),
        "pit_violation_tasks":pit,
        "rag_calls":len(rag),"rag_tasks_with_delivery":sum(any((x.get("retrieval_trace") or {}).get("selected_count") for x in r.get("tool_trace", [])) for r in rows),
        "rag_evidence_delivered":rag_n,
        "rag_mean_evidence_per_call":rag_n/len(rag) if rag else None,
        "rag_mean_reranker_ms":mean([float(x.get("reranker_ms") or 0) for x in rag]) if rag else None,
        "memory_injected_tasks":sum(bool((r.get("memory") or {}).get("passed_to_backend")
            and (r.get("memory") or {}).get("injected_ids")) for r in rows),
        "debate_triggered_tasks":sum(bool(r.get("debate_trace")) or bool(r.get("role_calls")) for r in rows),
    }


def paired(rows,a,b,task_ids,blocks):
    ds=[]; grouped=defaultdict(list); win=loss=tie=0
    for key in task_ids:
        x,y=rows[f"{a}:{key}"],rows[f"{b}:{key}"]
        if x["status"]!="ok" or y["status"]!="ok" or x.get("alpha") is None or y.get("alpha") is None: continue
        d=x["alpha"]-y["alpha"]; ds.append((key,d)); grouped[blocks[key]//10].append(d)
        if d>1e-12: win+=1
        elif d < -1e-12: loss+=1
        else: tie+=1
    ci=None
    if len(grouped)>=2:
        rng=Random(42031); groups=list(grouped.values())
        draws=[mean(v for block in rng.choices(groups,k=len(groups)) for v in block) for _ in range(2000)]
        ci=[pct(draws,.025),pct(draws,.975)]
    abs_sum=sum(abs(d) for _,d in ds)
    top3=sum(sorted((abs(d) for _,d in ds),reverse=True)[:3])
    loo=[mean(d for k,d in ds if k!=omit) for omit,_ in ds] if len(ds)>1 else []
    sums=lambda arm:sum(rows[f"{arm}:{key}"].get("alpha") or 0 for key in task_ids)
    return {
        "comparison":f"{a}-{b}","planned_denominator":len(task_ids),
        "common_successful_tasks":len(ds),"excluded_tasks":len(task_ids)-len(ds),
        "win_loss_tie":{"improved":win,"declined":loss,"tied":tie},
        "mean_alpha_difference":mean(d for _,d in ds) if ds else None,
        "median_alpha_difference":median(d for _,d in ds) if ds else None,
        "full_plan_alpha_sum_difference_per_task":(sums(a)-sums(b))/len(task_ids) if task_ids else None,
        "full_plan_note":"Sensitivity analysis assumes zero Alpha for failed tasks; primary inference uses common successful tasks",
        "time_blocks":len(grouped),"bootstrap_draws":2000,"bootstrap_seed":42031,
        "bootstrap_95_ci":ci,"top3_absolute_delta_share":top3/abs_sum if abs_sum else 0,
        "leave_one_task_out_mean_range":[min(loo),max(loo)] if loo else None,
        "paired_deltas":[{"task_hash":H(k.encode()).hexdigest()[:24],"alpha_difference":d} for k,d in ds],
    }


def transitions(rows,task_ids):
    names=("buy","sell","hold")
    matrix={a:{b:0 for b in names} for a in names}; deltas=defaultdict(list); statuses=Counter()
    for task in task_ids:
        x,y=rows[f"T1:{task}"],rows[f"T2:{task}"]
        statuses[f"{x['status']}|{y['status']}"]+=1
        if x["status"] != "ok" or y["status"] != "ok":
            continue
        a,b=x["decision"]["action"],y["decision"]["action"]; matrix[a][b]+=1
        if x.get("alpha") is not None and y.get("alpha") is not None:
            deltas[f"{a}->{b}"].append(y["alpha"]-x["alpha"])
    summary={}
    for a in names:
        for b in names:
            key=f"{a}->{b}"; vals=deltas[key]
            summary[key]={"n":matrix[a][b],"paired_alpha_n":len(vals),
                "mean_T2_minus_T1_alpha":mean(vals) if vals else None,
                "median_T2_minus_T1_alpha":median(vals) if vals else None}
    return {"planned_denominator":len(task_ids),"matrix_rows_T1_columns_T2":matrix,
        "status_pairs":dict(statuses),"transition_summary":summary,
        "valid_action_pairs":sum(sum(v.values()) for v in matrix.values()),
        "excluded_failure_pairs":len(task_ids)-sum(sum(v.values()) for v in matrix.values()),
        "unchanged":sum(matrix[a][a] for a in names),
        "hold_to_nonhold":matrix["hold"]["buy"]+matrix["hold"]["sell"],
        "nonhold_to_hold":matrix["buy"]["hold"]+matrix["sell"]["hold"],
        "buy_sell_reversals":matrix["buy"]["sell"]+matrix["sell"]["buy"]}


def redacted(rows,origins):
    out=[]
    for cell,r in sorted(rows.items()):
        out.append({"task_hash":H(r["task_id"].encode()).hexdigest()[:24],"arm":r["arm"],
            "origin":origins[cell],"status":r["status"],
            "action":r["decision"]["action"] if r["status"]=="ok" else None,
            "risk_veto":r["decision"].get("risk_veto"),"alpha":r.get("alpha"),
            "direction_hit":r.get("direction_hit"),
            "evidence_hashes":[H(x.encode()).hexdigest()[:24] for x in r["decision"].get("evidence_ids",[])],
            "verification":{"passed":r.get("verification",{}).get("passed"),
                "violation_count":len(r.get("verification",{}).get("violations",[]))},
            "rag":[{"selected_count":(x.get("retrieval_trace") or {}).get("selected_count",0),
                "reranker_ms":(x.get("retrieval_trace") or {}).get("reranker_ms")}
                for x in r.get("tool_trace",[]) if x.get("name")=="rag_search"],
            "recovery_count":sum(x.get("retry_count",0) for x in r.get("agent_trace",[])),
            "system_fault":r.get("system_fault"),
            "error_codes":sorted({x.get("code") for x in r.get("errors",[]) if x.get("code")}),
            "http_requests":len([x for x in r.get("calls",[]) if x.get("attempt",0)>0]),
            "tokens_charged":row_tokens(r),"latency_seconds":r.get("latency_seconds")})
    return out


def svg_bars(path,title,subtitle,labels,series,percent=False):
    from html import escape
    width,height=1000,500; left,right,top,bottom=88,965,82,385
    vals=[x for _,arr,_ in series for x in arr if x is not None]
    if not vals: vals=[0,1]
    lo=min(0,min(vals)); hi=max(0,max(vals))
    if hi==lo: hi=lo+1
    pad=(hi-lo)*.08; lo-=pad; hi+=pad
    y=lambda v:bottom-(v-lo)/(hi-lo)*(bottom-top)
    svg=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">','<rect width="100%" height="100%" fill="#f7f9fc"/>']
    def text(x,yy,s,size=12,anchor="middle",fill="#24364b"):
        svg.append(f'<text x="{x:.1f}" y="{yy:.1f}" text-anchor="{anchor}" font-family="sans-serif" font-size="{size}" fill="{fill}">{escape(str(s))}</text>')
    text(25,30,title,21,"start"); text(25,53,subtitle,12,"start","#52667d")
    for i in range(5):
        v=lo+(hi-lo)*i/4; yy=y(v); text(left-9,yy+4,f"{v:.0%}" if percent else f"{v:.4f}",10,"end","#52667d")
        svg.append(f'<line x1="{left}" x2="{right}" y1="{yy:.1f}" y2="{yy:.1f}" stroke="#d6dee8"/>')
    zero=y(0); svg.append(f'<line x1="{left}" x2="{right}" y1="{zero:.1f}" y2="{zero:.1f}" stroke="#718096"/>')
    step=(right-left)/len(labels); gw=step*.72; bw=gw/len(series)
    for i,label in enumerate(labels):
        mid=left+(i+.5)*step; text(mid,bottom+20,label,10)
        for j,(name,arr,color) in enumerate(series):
            v=arr[i]
            if v is None: continue
            x=mid-gw/2+j*bw+2; yy=min(y(v),zero); hh=max(1,abs(y(v)-zero))
            svg.append(f'<rect x="{x:.1f}" y="{yy:.1f}" width="{bw-4:.1f}" height="{hh:.1f}" fill="{color}"><title>{escape(name)} {v}</title></rect>')
    for i,(name,_,color) in enumerate(series):
        x=left+i*205; svg.append(f'<rect x="{x}" y="435" width="12" height="10" fill="{color}"/>'); text(x+19,444,name,11,"start")
    text(25,480,"Source: sealed Development predictions and post-seal settlements",10,"start","#52667d")
    svg.append("</svg>"); path.write_text("\n".join(svg)+"\n",encoding="utf-8")


def svg_ci(path,paired_data):
    rows=[(subset.replace("_"," "),f"{a}-{b}",paired_data[subset][f"{a}-{b}"])
          for subset in SUBSETS for a,b in PAIRS]
    bounds=[z for _,_,r in rows for z in ([r["mean_alpha_difference"]]+(r["bootstrap_95_ci"] or [])) if z is not None]
    if not bounds: bounds=[-1,1]
    lo=min(0,min(bounds)); hi=max(0,max(bounds)); pad=(hi-lo)*.1 or 1; lo-=pad; hi+=pad
    W,H=1120,570; left,right,top,bottom=270,1080,85,490
    x=lambda v:left+(v-lo)/(hi-lo)*(right-left)
    svg=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">','<rect width="100%" height="100%" fill="#f7f9fc"/>',
        '<text x="28" y="32" font-family="sans-serif" font-size="21" fill="#24364b">Paired Alpha Differences with 95% Time-block Bootstrap Intervals</text>',
        '<text x="28" y="54" font-family="sans-serif" font-size="12" fill="#52667d">2000 draws · 10-session blocks · seed 42031</text>']
    for i in range(5):
        v=lo+(hi-lo)*i/4; xx=x(v); svg.append(f'<line x1="{xx:.1f}" x2="{xx:.1f}" y1="{top}" y2="{bottom}" stroke="#d6dee8"/>')
        svg.append(f'<text x="{xx:.1f}" y="{bottom+24}" text-anchor="middle" font-family="sans-serif" font-size="10" fill="#52667d">{v:.4f}</text>')
    svg.append(f'<line x1="{x(0):.1f}" x2="{x(0):.1f}" y1="{top}" y2="{bottom}" stroke="#445"/>')
    for i,(subset,pair,r) in enumerate(rows):
        y=top+(i+.5)*(bottom-top)/len(rows); color={"T1-T0":"#2171a6","T2-T1":"#289482","T2-T0":"#b46736"}[pair]
        svg.append(f'<text x="{left-12}" y="{y+4:.1f}" text-anchor="end" font-family="sans-serif" font-size="11" fill="#24364b">{subset} · {pair} n={r["common_successful_tasks"]}/{r["planned_denominator"]}</text>')
        ci=r["bootstrap_95_ci"]
        if ci:
            svg.append(f'<line x1="{x(ci[0]):.1f}" x2="{x(ci[1]):.1f}" y1="{y:.1f}" y2="{y:.1f}" stroke="{color}" stroke-width="3"/>')
        if r["mean_alpha_difference"] is not None:
            svg.append(f'<circle cx="{x(r["mean_alpha_difference"]):.1f}" cy="{y:.1f}" r="5" fill="{color}"/>')
    svg+=['<text x="670" y="555" text-anchor="middle" font-family="sans-serif" font-size="12" fill="#24364b">Mean paired alpha difference</text>','</svg>']
    path.write_text("\n".join(svg)+"\n",encoding="utf-8")


def svg_matrix(path,transition):
    matrix=transition["matrix_rows_T1_columns_T2"]; labels=("buy","sell","hold"); W,H=720,480
    svg=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">','<rect width="100%" height="100%" fill="#f7f9fc"/>',
      '<text x="24" y="32" font-family="sans-serif" font-size="21" fill="#24364b">T1 to T2 Action Transition</text>',
      '<text x="24" y="54" font-family="sans-serif" font-size="12" fill="#52667d">Rows: T1 · columns: T2 · all 80 scheduled tasks</text>']
    x0,y0,size=245,112,110; maximum=max(1,max(matrix[a][b] for a in labels for b in labels))
    for j,label in enumerate(labels):
        svg.append(f'<text x="{x0+j*size+size/2}" y="{y0-16}" text-anchor="middle" font-family="sans-serif" font-size="12">{label}</text>')
    for i,a in enumerate(labels):
        svg.append(f'<text x="{x0-18}" y="{y0+i*size+size/2}" text-anchor="end" font-family="sans-serif" font-size="12">{a}</text>')
        for j,b in enumerate(labels):
            n=matrix[a][b]; op=.18+.7*n/maximum; color="#2171a6" if a==b else "#289482"
            svg.append(f'<rect x="{x0+j*size}" y="{y0+i*size}" width="104" height="104" rx="4" fill="{color}" fill-opacity="{op:.2f}"/>')
            svg.append(f'<text x="{x0+j*size+52}" y="{y0+i*size+61}" text-anchor="middle" font-family="sans-serif" font-size="25">{n}</text>')
    svg.append('<text x="490" y="465" text-anchor="middle" font-family="sans-serif" font-size="12">T2 action</text>')
    svg.append("</svg>"); path.write_text("\n".join(svg)+"\n",encoding="utf-8")


def svg_cost(path,groups):
    keys=[(s,a) for s in SUBSETS for a in ARMS]; W,H=1120,520; left,right,top,bottom=80,1060,90,415
    token=[groups[s][a]["mean_tokens_per_planned_task"] or 0 for s,a in keys]
    latency=[groups[s][a]["p95_latency_seconds"] or 0 for s,a in keys]
    max_t=max(token+[1]); max_l=max(latency+[1]); step=(right-left)/len(keys)
    svg=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">','<rect width="100%" height="100%" fill="#f7f9fc"/>',
      '<text x="24" y="32" font-family="sans-serif" font-size="21" fill="#24364b">Token and Latency Cost</text>',
      '<text x="24" y="54" font-family="sans-serif" font-size="12" fill="#52667d">Token bars per scheduled task · red X is task P95 latency on right axis</text>']
    for i in range(5):
        v=max_t*1.1*i/4; yy=bottom-v/(max_t*1.1)*(bottom-top)
        svg.append(f'<line x1="{left}" x2="{right}" y1="{yy:.1f}" y2="{yy:.1f}" stroke="#d6dee8"/>')
        svg.append(f'<text x="{left-8}" y="{yy+4:.1f}" text-anchor="end" font-family="sans-serif" font-size="9">{v:.0f}</text>')
        lv=max_l*1.1*i/4; svg.append(f'<text x="{right+7}" y="{yy+4:.1f}" font-family="sans-serif" font-size="9" fill="#9c3d46">{lv:.1f}s</text>')
    for i,((subset,arm),tv,lv) in enumerate(zip(keys,token,latency)):
        cx=left+(i+.5)*step; yy=bottom-tv/(max_t*1.1)*(bottom-top)
        svg.append(f'<rect x="{cx-13:.1f}" y="{yy:.1f}" width="26" height="{bottom-yy:.1f}" fill="{COLORS[arm]}"/>')
        ly=bottom-lv/(max_l*1.1)*(bottom-top)
        svg.append(f'<path d="M{cx-4:.1f} {ly-4:.1f}L{cx+4:.1f} {ly+4:.1f}M{cx-4:.1f} {ly+4:.1f}L{cx+4:.1f} {ly-4:.1f}" stroke="#9c3d46" stroke-width="2"/>')
        svg.append(f'<text x="{cx:.1f}" y="{bottom+17}" text-anchor="middle" font-family="sans-serif" font-size="9">{subset[0].upper()}/{arm}</text>')
    svg.append('<text x="28" y="505" font-family="sans-serif" font-size="10" fill="#52667d">Source: TokenBudget ledger and archived execution traces</text>')
    svg.append("</svg>"); path.write_text("\n".join(svg)+"\n",encoding="utf-8")


def svg_rag(path,groups):
    labels=("pilot_20","additional_60","development_80"); counts=[groups[x]["T2"]["rag_evidence_delivered"] for x in labels]
    tasks=[groups[x]["T2"]["rag_tasks_with_delivery"] for x in labels]; maxv=max(counts+[1])
    W,H=960,430; base,top=330,100; x0=145
    svg=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">','<rect width="100%" height="100%" fill="#f7f9fc"/>',
      '<text x="24" y="32" font-family="sans-serif" font-size="21" fill="#24364b">T2 S3/C1 Evidence Delivered</text>',
      '<text x="24" y="54" font-family="sans-serif" font-size="12" fill="#52667d">Real prediction trace counts, separate from retrieval candidates</text>']
    for i,label in enumerate(labels):
        x=x0+i*260; h=counts[i]/maxv*210
        svg.append(f'<rect x="{x}" y="{base-h:.1f}" width="78" height="{h:.1f}" fill="#2171a6"/>')
        svg.append(f'<text x="{x+39}" y="{base-h-8:.1f}" text-anchor="middle" font-family="sans-serif" font-size="11">{counts[i]} evidence</text>')
        svg.append(f'<text x="{x+39}" y="{base+20}" text-anchor="middle" font-family="sans-serif" font-size="11">{label}</text>')
        n=20 if i==0 else 60 if i==1 else 80
        svg.append(f'<text x="{x+39}" y="{base+40}" text-anchor="middle" font-family="sans-serif" font-size="10">{tasks[i]}/{n} tasks delivered</text>')
    svg.append('<text x="24" y="410" font-family="sans-serif" font-size="10" fill="#52667d">Source: actual archived T2 retrieval traces</text>')
    svg.append("</svg>"); path.write_text("\n".join(svg)+"\n",encoding="utf-8")


def svg_quality(path,groups):
    points=[(s,a,groups[s][a]["mean_tokens_per_planned_task"],groups[s][a]["mean_alpha"])
        for s in SUBSETS for a in ARMS if groups[s][a]["mean_alpha"] is not None]
    xvals=[p[2] for p in points] or [0,1]; yvals=[p[3] for p in points] or [0,1]
    xmin,xmax=min([0]+xvals),max([1]+xvals); ymin,ymax=min([0]+yvals),max([.001]+yvals)
    if xmin==xmax: xmax=xmin+1
    if ymin==ymax: ymax=ymin+1
    px= (xmax-xmin)*.1; py=(ymax-ymin)*.1; xmin-=px; xmax+=px; ymin-=py; ymax+=py
    W,H=980,500; left,right,top,bottom=90,925,85,395
    X=lambda v:left+(v-xmin)/(xmax-xmin)*(right-left)
    Y=lambda v:bottom-(v-ymin)/(ymax-ymin)*(bottom-top)
    color={"pilot_20":"#2171a6","additional_60":"#289482","development_80":"#b46736"}
    svg=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">','<rect width="100%" height="100%" fill="#f7f9fc"/>',
      '<text x="24" y="32" font-family="sans-serif" font-size="21" fill="#24364b">Observed Alpha and Token Cost</text>',
      '<text x="24" y="54" font-family="sans-serif" font-size="12" fill="#52667d">Descriptive points from archived runs; no fitted or simulated curve</text>']
    for i in range(5):
        xv=xmin+(xmax-xmin)*i/4; yv=ymin+(ymax-ymin)*i/4
        svg += [f'<line x1="{X(xv):.1f}" x2="{X(xv):.1f}" y1="{top}" y2="{bottom}" stroke="#d6dee8"/>',
            f'<line x1="{left}" x2="{right}" y1="{Y(yv):.1f}" y2="{Y(yv):.1f}" stroke="#d6dee8"/>',
            f'<text x="{X(xv):.1f}" y="{bottom+18}" text-anchor="middle" font-family="sans-serif" font-size="9">{xv:.0f}</text>',
            f'<text x="{left-8}" y="{Y(yv)+4:.1f}" text-anchor="end" font-family="sans-serif" font-size="9">{yv:.4f}</text>']
    for s,a,x,y in points:
        svg += [f'<circle cx="{X(x):.1f}" cy="{Y(y):.1f}" r="6" fill="{color[s]}"/>',
            f'<text x="{X(x)+8:.1f}" y="{Y(y)-7:.1f}" font-family="sans-serif" font-size="9">{s[0].upper()}/{a}</text>']
    svg += ['<text x="500" y="475" text-anchor="middle" font-family="sans-serif" font-size="12">Charged tokens per planned task</text>','</svg>']
    path.write_text("\n".join(svg)+"\n",encoding="utf-8")


def export_results(rows,origins,receipt,market,outcomes,outcome_fp, *,
                   child_limit=1_650_000, resume_baseline=None):
    manifest=json.loads((OUT/"development-manifest.json").read_text())
    task_order=manifest["task_order"]; pilot_ids={x["task_id"] for x in json.loads((PILOT_OUT/"pilot-manifest.json").read_text())["tasks"]}
    subsets={"pilot_20":[x for x in task_order if x in pilot_ids],
        "additional_60":[x for x in task_order if x not in pilot_ids],"development_80":task_order}
    groups={s:{a:summarize([rows[f"{a}:{t}"] for t in ids],len(ids)) for a in ARMS} for s,ids in subsets.items()}
    calendar={bar.day:i for i,bar in enumerate(market.series[market.manifest["benchmark"]])}
    dates={x:date.fromisoformat(next(t["decision_date"] for t in manifest["tasks"] if t["task_id"]==x)) for x in task_order}
    blocks={x:calendar[dates[x]] for x in task_order}
    pairs={s:{f"{a}-{b}":paired(rows,a,b,ids,blocks) for a,b in PAIRS} for s,ids in subsets.items()}
    trans={s:transitions(rows,ids) for s,ids in subsets.items()}
    # The A slice must reproduce the historical settlement summary before reporting the 80-task result.
    pilot_summary=json.loads((PILOT_OUT/"summary.json").read_text())
    for arm in ARMS:
        old=pilot_summary["groups"][arm]; new=groups["pilot_20"][arm]
        if old["ok"]!=new["completed_n"] or old["actions"]!=new["actions"]:
            raise ValueError(f"Recomputed Pilot outcomes differ for {arm}")
        if abs(old["mean_alpha"]-new["mean_alpha"])>1e-12 or old["total_tokens"]!=new["total_tokens"]:
            raise ValueError(f"Pilot outcome/token checksum differs for {arm}")

    rag_counts={}
    rag_lat={}
    for t in task_order:
        row=rows[f"T2:{t}"]
        traces=[x["retrieval_trace"] for x in row.get("tool_trace",[]) if x.get("retrieval_trace")]
        rag_counts[t]=sum(int(x.get("selected_count") or 0) for x in traces)
        rag_lat[t]=sum(float(x.get("reranker_ms") or 0) for x in traces)
    def subset_delivery(ids):
        yes=[rows[f"T2:{t}"] for t in ids if rag_counts[t]>0]
        no=[rows[f"T2:{t}"] for t in ids if rag_counts[t]==0]
        def desc(rs):
            vals=[r["alpha"] for r in rs if r["status"]=="ok" and r.get("alpha") is not None]
            d=[r["direction_hit"] for r in rs if r["status"]=="ok" and r.get("direction_hit") is not None]
            return {"planned_n":len(rs),"completed_n":sum(r["status"]=="ok" for r in rs),
                "mean_alpha":mean(vals) if vals else None,"direction_accuracy":mean(d) if d else None,
                "direction_denominator":len(d)}
        return {"with_evidence":desc(yes),"without_evidence":desc(no),
            "evidence_items":sum(rag_counts[t] for t in ids),
            "tasks_with_delivery":sum(rag_counts[t]>0 for t in ids)}
    action_analysis={"matrix_orientation":"rows T1 action, columns T2 action","subsets":trans,
        "T2_evidence_conditioned_descriptive":{s:subset_delivery(ids) for s,ids in subsets.items()},
        "RAG_cost":{"T1_tokens":groups["development_80"]["T1"]["total_tokens_charged"],
            "T2_tokens":groups["development_80"]["T2"]["total_tokens_charged"],
            "incremental_tokens_T2_minus_T1":groups["development_80"]["T2"]["total_tokens_charged"]-groups["development_80"]["T1"]["total_tokens_charged"],
            "T2_rag_calls":groups["development_80"]["T2"]["rag_calls"],
            "T2_tasks_with_evidence":groups["development_80"]["T2"]["rag_tasks_with_delivery"],
            "T2_evidence_items":groups["development_80"]["T2"]["rag_evidence_delivered"],
            "reranker_ms_total":sum(rag_lat.values()),"reranker_ms_mean_per_task":mean(rag_lat.values()),
            "paired_task_latency_T2_minus_T1_mean":mean(rows[f"T2:{t}"]["latency_seconds"]-rows[f"T1:{t}"]["latency_seconds"] for t in task_order),
            "fixed_query":manifest["retrieval"]["fixed_query"],"transport":"local","autonomous_multi_round_rag":False},
        "memory_injected":0,"debate_triggered":0}
    atomic(OUT/"paired-ablation.json",{"method":"paired 10-session time-block bootstrap",
        "draws":2000,"seed":42031,"subsets":pairs,"planned_denominators":{k:len(v) for k,v in subsets.items()}})
    atomic(OUT/"action-transition-analysis.json",action_analysis)

    failures=Counter()
    for cell,row in rows.items():
        for e in row.get("errors",[]): failures[f"{row['arm']}:{e.get('stage','unknown')}:{e.get('code','unknown')}"]+=1
    fault_total=sum(bool(r.get("system_fault")) for r in rows.values())
    atomic(OUT/"failure-attribution.json",{"planned_predictions":240,"observed_predictions":len(rows),
        "failed_by_arm":{a:sum(r["status"]!="ok" for r in rows.values() if r["arm"]==a) for a in ARMS},
        "task_error_counts":dict(failures),"system_faults":fault_total,"unexecuted":240-len(rows),
        "ordinary_failures_retained_in_denominator":True})

    budget_obj=TokenBudget(LEDGER,global_limit=15_000_000,phase_limits=PHASES,experiment_limit=child_limit)
    new=budget_obj.snapshot(experiment_id="final-agent-development-001",phase="B2")
    db=sqlite3.connect(f"file:{LEDGER.resolve()}?mode=ro",uri=True)
    try:
        glob=db.execute("select coalesce(sum(charged_tokens),0) from token_attempts").fetchone()[0]
        b2=db.execute("select coalesce(sum(charged_tokens),0) from token_attempts where phase='B2'").fetchone()[0]
        pending=db.execute("select count(*) from token_attempts where status='reserved'").fetchone()[0]
        unknown=db.execute("select count(*) from token_attempts where usage_missing=1").fetchone()[0]
    finally: db.close()
    reused=sum(row_tokens(r) for c,r in rows.items() if origins[c]=="pilot_reuse")
    budget_summary={"global_limit":15_000_000,"global_used":glob,"global_remaining":15_000_000-glob,
        "B2_limit":2_500_000,"B2_used":b2,"B2_remaining":2_500_000-b2,
        "B3_holdout_limit":4_000_000,"Reserve_limit":1_500_000,
        "development_child_limit":child_limit,"new_experiment":new,
        "new_real_glm_tokens":new["conservatively_charged_tokens"],
        "new_real_glm_http_requests":new["http_attempts"],"new_known_usage_tokens":new["usage_known_tokens"],
        "new_input_tokens":new["input_tokens"],"new_output_tokens":new["output_tokens"],
        "new_reasoning_tokens":new["reasoning_tokens"],"new_cached_tokens":new["cached_tokens"],
        "reused_pilot_tokens_not_recharged":reused,
        "all_80_arm_predictions_charged_tokens_including_reuse":sum(row_tokens(r) for r in rows.values()),
        "global_usage_unknown_attempts":unknown,"global_pending_reservations":pending,
        "stress_requirement":2*779343+13664,"B3_budget_transferred":False}
    budget_summary["unknown_usage_conservative_tokens"] = (
        new["conservatively_charged_tokens"] - new["usage_known_tokens"])
    if resume_baseline:
        budget_summary["budget_migration_sha256"] = sha256(OUT/"budget-reallocation.json")
    atomic(OUT/"budget-summary.json",budget_summary)
    audit={"status":"complete","baseline_sha":"0f618961c20a4e6bcff2975b846b117c3830e7a9",
        "freeze_sha256":sha256(OUT/"freeze.json"),"manifest_sha256":sha256(OUT/"development-manifest.json"),
        "prediction_seal_sha256":sha256(OUT/"prediction-seal.json"),"prediction_count":len(rows),
        "statuses":dict(Counter(r["status"] for r in rows.values())),
        "arm_counts":{a:sum(r["arm"]==a for r in rows.values()) for a in ARMS},
        "pilot_reused":sum(x=="pilot_reuse" for x in origins.values()),
        "new_predictions":sum(x=="new" for x in origins.values()),
        "new_real_llm_instances":sum(origins[c]=="new" and r["arm"] in {"T1","T2"} for c,r in rows.items()),
        "actual_model":"glm-5.3-flash","new_http_requests":new["http_attempts"],
        "ledger_receipts_reconciled":receipt["ledger_receipts_match"],"receipt_audit":receipt,
        "system_faults":fault_total,"future_evidence_violations":sum(g["pit_violation_tasks"] for g in groups["development_80"].values()),
        "citation_validity_is_not_semantic_fact_accuracy":True,
        "fixed_query":manifest["retrieval"]["fixed_query"],"transport":"local",
        "autonomous_multi_round_RAG_validated":False,"remote_MCP_end_to_end_validated":False,
        "memory_active":False,"debate_active":False,"predictions_sealed_before_settlement":True,
        "settlement_modified_prediction_rows":False,"outcome_count":len(outcomes),
        "outcome_fingerprint_sha256":outcome_fp,"holdout_task_file_opened":False,
        "holdout_agent_executed":False,"final_holdout_started":False,"T2_reselected":False}
    if resume_baseline:
        audit.update({"resume_baseline_sha":resume_baseline,
                      "resume_freeze_sha256":sha256(OUT/"resume-freeze.json"),
                      "timeout_resolution_sha256":sha256(OUT/"timeout-resolution.json"),
                      "system_faults_after_resume":fault_total-receipt["authorized_system_faults"]})
    atomic(OUT/"execution-audit.json",audit)
    summary={"status":"complete","study":"Phase 3.2 V3 Development 80",
        "denominators":{"pilot_20":20,"additional_60":60,"development_80":80},
        "prediction_rows":len(rows),"arms":list(ARMS),"pilot_selected_arm":"T2",
        "configuration_search_reopened":False,"holdout_started":False,
        "groups":groups,"paired_comparisons":pairs,"action_transitions":trans,
        "T2_development_judgment":{
            "pilot_T2_minus_T1":pairs["pilot_20"]["T2-T1"],
            "additional_60_T2_minus_T1":pairs["additional_60"]["T2-T1"],
            "full_80_T2_minus_T1":pairs["development_80"]["T2-T1"],
            "top3_absolute_delta_share":{s:pairs[s]["T2-T1"]["top3_absolute_delta_share"] for s in SUBSETS},
            "additional_60_is_independent_test":False,
            "final_holdout_authorized":False,
            "holdout_requires":"separate config, entry-criteria, budget freeze and unseal authorization"},
        "budget":{"new_glm_tokens_charged":new["conservatively_charged_tokens"],
            "provider_confirmed_tokens":new["usage_known_tokens"],
            "unknown_usage_conservative_tokens":budget_summary["unknown_usage_conservative_tokens"],
            "all_arm_tokens_including_pilot_reuse":budget_summary["all_80_arm_predictions_charged_tokens_including_reuse"],
            "new_http_requests":new["http_attempts"],"new_child_limit":child_limit},
        "interpretation_limits":{"alpha_is_not_portfolio_return":True,
            "citation_legality_is_not_semantic_correctness":True,
            "fixed_query_local_RAG_is_not_agentic_RAG_or_remote_MCP":True,
            "development_is_not_final_holdout":True}}
    atomic(OUT/"summary.json",summary)
    with (OUT/"predictions.jsonl").open("w",encoding="utf-8") as f:
        for item in redacted(rows,origins): f.write(json.dumps(item,sort_keys=True,ensure_ascii=False)+"\n")
    svg_bars(OUT/"alpha-subsets.svg","Mean Direction-adjusted Alpha by Subset",
        "Successful predictions · five-session stock return relative to SPY",
        ["Pilot 20","Additional 60","Development 80"],
        [(a,[groups[s][a]["mean_alpha"] for s in SUBSETS],COLORS[a]) for a in ARMS])
    svg_bars(OUT/"direction-accuracy.svg","Conditional Direction Accuracy",
        "Settled non-HOLD decisions only; denominator in summary.json",
        ["Pilot 20","Additional 60","Development 80"],
        [(a,[groups[s][a]["conditional_direction_accuracy"] for s in SUBSETS],COLORS[a]) for a in ARMS],True)
    svg_ci(OUT/"paired-alpha-ci.svg",pairs); svg_matrix(OUT/"action-transitions.svg",trans["development_80"])
    svg_cost(OUT/"token-latency-cost.svg",groups)
    svg_bars(OUT/"completion-rate.svg","Prediction Completion Rate",
        "Ordinary failures stay in scheduled denominator",
        ["Pilot 20","Additional 60","Development 80"],
        [(a,[groups[s][a]["completion_rate"] for s in SUBSETS],COLORS[a]) for a in ARMS],True)
    svg_rag(OUT/"rag-evidence-delivery.svg",groups); svg_quality(OUT/"quality-cost.svg",groups)
    render_report(groups,pairs,action_analysis,budget_summary,audit,seal,load(OUT/"pilot-reuse-audit.json"))
    return summary

def render_report(groups,pairs,action_analysis,budget,audit,seal,reuse):
    def n(v): return "n/a" if v is None else f"{v:,}"
    def f(v,dec=4): return "n/a" if v is None else f"{v:.{dec}f}"
    def pc(v): return "n/a" if v is None else f"{v:.1%}"
    def ci(x):
        z=x["bootstrap_95_ci"]
        return "not estimable" if not z else f"[{f(z[0])}, {f(z[1])}]"
    labels={"pilot_20":"A - Pilot 20","additional_60":"B - Additional 60","development_80":"C - Development 80"}
    L=["# Phase 3.2 - V3 Development 80-task evaluation","",
       f"Status: {audit['status']} | Baseline: {audit['baseline_sha']} | Freeze: {audit['freeze_sha256']}","",
       "## Scope and provenance","",
       "This compares frozen T0, T1 and T2 only. T2 was selected by the Phase 3.1 Pilot rule and was not reselected. T3/T4 and Holdout remain excluded. Twenty Pilot rows per arm are reused after receipt, packet, model and seal audits; 180 additional predictions are generated. Predictions are sealed before separate settlement.","",
       f"- Rows: {audit['prediction_count']}/240; Pilot reused: {audit['pilot_reused']}; newly executed: {audit['new_predictions']}.",
       f"- New real LLM instances: {audit['new_real_llm_instances']}; model: {audit['actual_model']}; HTTP attempts: {audit['new_http_requests']}.",
       f"- SQLite receipts reconciled: {audit['ledger_receipts_reconciled']}; system faults: {audit['system_faults']}; PIT violations: {audit['future_evidence_violations']}.",
       "- S3 uses a fixed query and local transport; this is not autonomous multi-round Agentic RAG or remote MCP end-to-end validation.",
       "- Citation validity is not semantic factual correctness. Alpha is five-session direction-adjusted stock return relative to SPY, not a portfolio return.","",
       "## A / B / C results","",
       "| Subset | Arm | Complete/planned | Buy/Sell/Hold | Non-Hold | Direction hit rate (n) | Mean/median Alpha | Tokens total/per task | Requests | Tools | Latency mean/P50/P95 sec | Citation valid/tasks | PIT tasks | Recovery |",
       "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for subset,label in labels.items():
        for arm in ARMS:
            g=groups[subset][arm]; a=g["actions"]
            cv=f"{g['citation_tasks_valid']}/{g['citation_tasks']}" if g["citation_tasks"] else "0/0"
            L.append(f"| {label} | {arm} | {g['completed_n']}/{g['planned_n']} | {a['buy']}/{a['sell']}/{a['hold']} | {pc(g['nonhold_coverage'])} | {pc(g['conditional_direction_accuracy'])} ({g['direction_denominator']}) | {f(g['mean_alpha'])}/{f(g['median_alpha'])} | {n(g['total_tokens_charged'])}/{f(g['mean_tokens_per_planned_task'],1)} | {g['http_requests']} | {g['tool_calls']} | {f(g['mean_latency_seconds'],2)}/{f(g['p50_latency_seconds'],2)}/{f(g['p95_latency_seconds'],2)} | {cv} | {g['pit_violation_tasks']} | {g['recovery_events']} ({g['successful_recoveries']} recovered) |")
    L += ["","Direction hit rate uses successful non-HOLD decisions; its denominator is shown. Alpha mean/median use successful settled rows. The full-plan sensitivity calculation assumes zero Alpha for failures. Primary paired estimates use only jointly successful, settled decisions.","",
      "## Paired comparisons","",
      "| Subset | Contrast | Common success/planned | Improved/declined/tied | Mean paired Alpha delta | 95% time-block CI | Top 3 absolute delta share |","|---|---|---:|---:|---:|---:|---:|"]
    for subset,label in labels.items():
        for pair in ("T1-T0","T2-T1","T2-T0"):
            x=pairs[subset][pair]; w=x["win_loss_tie"]
            L.append(f"| {label} | {pair} | {x['common_successful_tasks']}/{x['planned_denominator']} | {w['improved']}/{w['declined']}/{w['tied']} | {f(x['mean_alpha_difference'])} | {ci(x)} | {pc(x['top3_absolute_delta_share'])} |")
    L += ["","Intervals resample contiguous 10-session calendar blocks (2,000 draws, seed 42031), keeping same-day tasks and overlapping five-session settlement windows together. Intervals are omitted when fewer than two populated blocks exist. Full-plan differences in paired-ablation.json keep the scheduled denominator.","",
      "## T2 action transitions and evidence delivery","",
      "Transition matrix rows are T1 actions; columns are T2 actions. Failed decisions are excluded from the matrix and counted separately in the status pairs.","",
      "| Subset | Unchanged | HOLD to BUY/SELL | BUY/SELL to HOLD | BUY/SELL reversal | T2 evidence tasks | Evidence items |","|---|---:|---:|---:|---:|---:|---:|"]
    for subset,label in labels.items():
        x=action_analysis["subsets"][subset]; g=groups[subset]["T2"]
        L.append(f"| {label} | {x['unchanged']} | {x['hold_to_nonhold']} | {x['nonhold_to_hold']} | {x['buy_sell_reversals']} | {g['rag_tasks_with_delivery']}/{g['planned_n']} | {g['rag_evidence_delivered']} |")
    c=action_analysis["RAG_cost"]
    L += ["","Evidence-present and evidence-absent results are descriptive, not causal. T2 incremental tokens, retrieval calls, evidence, reranker time and paired latency are in action-transition-analysis.json.","",
      "## Budget and execution","",
      f"- New charged usage: {n(budget['new_real_glm_tokens'])} Tokens across {budget['new_real_glm_http_requests']} HTTP attempts; provider-confirmed usage: {n(budget['new_known_usage_tokens'])}; conservative charge for unknown usage: {n(budget['unknown_usage_conservative_tokens'])}.",
      f"- Development child limit: {n(budget['development_child_limit'])}; B2 and global balances: budget-summary.json.",
      f"- RAG token difference: T2 {n(c['T2_tokens'])} - T1 {n(c['T1_tokens'])} = {n(c['incremental_tokens_T2_minus_T1'])}.",
      f"- Prediction seal: {seal['records_sha256']} ({seal['count']} rows); outcome fingerprint: {audit['outcome_fingerprint_sha256']}.",
      "- No Holdout task file access, Holdout execution, T2 reselection or prediction mutation during settlement.","",
      "## T2 Development judgment",""]
    if "resume_freeze_sha256" in audit:
        L += [f"R1 freeze SHA-256 is {audit['resume_freeze_sha256']}. The original timeout is a terminal T1 failure with unknown provider usage and a 9,435-Token reservation charged in full. The stop archive and recovery authorization record document its disposition.", ""]
    for subset,label in labels.items():
        x=pairs[subset]["T2-T1"]
        L.append(f"- {label} T2-T1 paired Alpha: mean {f(x['mean_alpha_difference'])}, CI {ci(x)}, n={x['common_successful_tasks']}/{x['planned_denominator']}; top-three absolute delta share {pc(x['top3_absolute_delta_share'])}.")
    extra = pairs["additional_60"]["T2-T1"]
    estimate, interval = extra["mean_alpha_difference"], extra["bootstrap_95_ci"]
    if estimate is not None:
        direction = "positive" if estimate > 0 else "negative" if estimate < 0 else "zero"
        uncertainty = " The interval spans zero." if interval and interval[0] <= 0 <= interval[1] else ""
        L += [f"The additional 60 have a {direction} T2−T1 point estimate.{uncertainty} "
              "Use this slice to judge whether the Pilot direction persists, alongside the concentration and cost diagnostics."]
    L += ["","Additional 60 is not an independent final test. This result may inform whether Pilot-selected T2 remains a plausible Holdout candidate; it does not authorize or start Holdout. A separate config, entry criteria, budget freeze and unseal authorization are required.","",
      "## Charts","",
      "- alpha-subsets.svg - Alpha for Pilot 20, Additional 60 and Development 80.",
      "- direction-accuracy.svg - conditional direction accuracy; denominator in summary.json.",
      "- paired-alpha-ci.svg - paired Alpha deltas and time-block intervals.",
      "- action-transitions.svg - T1-to-T2 action matrix.",
      "- token-latency-cost.svg - actual charged Tokens and P95 latency.",
      "- completion-rate.svg - scheduled-task completion.",
      "- rag-evidence-delivery.svg - actual T2 evidence trace counts.",
      "- quality-cost.svg - observed Alpha and token points only; no fitted curve.","",
      "## Reproduction","",
      "See COMMANDS.md for preparation, execution, sealing and post-seal settlement. TESTS.md records regression results and the historical test-count audit.",""]
    (OUT/"REPORT.md").write_text(chr(10).join(L)+chr(10),encoding="utf-8")

"""Render aggregate research figures and report from frozen results."""
from collections import Counter
from html import escape
from pathlib import Path
import json

HERE=Path(__file__).resolve().parent


def read(name):
    return json.loads((HERE/name).read_text(encoding="utf-8"))


def text(x,y,value,size=13,weight=400):
    return (f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
            f'fill="#24354b">{escape(str(value))}</text>')


def rect(x,y,w,h,color):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{color}"/>'


def svg(file,title,sub,body,height):
    parts=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 880 {height}" role="img">',
           f"<title>{escape(title)}</title>",rect(0,0,880,height,"#f8fafc"),
           '<g font-family="system-ui,sans-serif">',text(28,36,title,24,700),text(28,59,sub),
           *body,"</g>","</svg>"]
    (HERE/file).write_text("\n".join(parts)+"\n",encoding="utf-8")


def bars(file,title,sub,values,limit=100,unit="%"):
    bits=[]
    for i,(name,value) in enumerate(values):
        y=90+i*27
        w=530*value/max(1,limit)
        bits.extend([text(28,y+14,name),rect(230,y,530,17,"#e3eaf2"),
                     rect(230,y,w,17,"#3d7194"),text(772,y+14,f"{value:.2f}{unit}",13,650)])
    svg(file,title,sub,bits,109+len(values)*27)


def lines(file,title,sub,values):
    bits=[]
    coords=[]
    for i,(label,val) in enumerate(values):
        x=105+i*154
        y=305-val*2
        coords.append((x,y))
        bits.extend([text(x-17,332,label),text(x-21,y-12,f"{val:.2f}%",14,650)])
    for i in range(6):
        y=305-40*i
        bits.extend([rect(65,y,762,1,"#dce5eb"),text(28,y+4,f"{i*20}%")])
    coords_text=" ".join(f"{x},{y}" for x,y in coords)
    bits.insert(0,f'<polyline points="{coords_text}" fill="none" stroke="#356b8c" stroke-width="3"/>')
    for x,y in coords:
        bits.append(f'<circle cx="{x}" cy="{y}" r="5" fill="#356b8c"/>')
    svg(file,title,sub,bits,350)


def latency(groups):
    svg_bits=[]
    maximum=max(g["latency"]["total_ms"]["mean"] for _,g in groups)*1.08
    for i in range(6):
        x=86+i*147
        svg_bits.extend([rect(x,93,1,310,"#d9e1e9"),text(x-5,422,f"{maximum*i/5000:.1f}")])
    for i in range(6):
        y=403-i*62
        svg_bits.extend([rect(86,y,735,1,"#d9e1e9"),text(49,y+4,f"{i*20}%")])
    for i,(arm,g) in enumerate(groups):
        x=86+735*g["latency"]["total_ms"]["mean"]/maximum
        y=403-310*g["page"]["recall@5"]
        svg_bits.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="6" fill="#356b8c"><title>{escape(arm)}</title></circle>')
        svg_bits.append(text(min(x+8,735),y+(-8 if i%2 else 15),arm,11,600))
    svg_bits.append(text(86,447,"Mean per-question latency (seconds)"))
    svg("quality-latency.svg","Page Recall@5 vs measured latency",
        "49 Calibration questions · one page pool · Qwen shares measured batch time between prompts",svg_bits,470)


def pct(x):
    return f"{100*x:.2f}%"


def main():
    base=read("baseline-audit.json")
    c=read("candidate-coverage.json")
    r=read("reranker-comparison.json")
    s=read("selection.json")
    formal=read("public-test.json")
    page=read("page-ranking-ablation.json")["groups"]
    q=s["profiles"][s["selected"]]
    r2_line=page["R2-page"]["line_proxies"]["v51_style"]
    r3_line=page["R3-joint"]["line_proxies"]["v51_style"]
    v=formal["V7"]
    hist=base["public_historical"]
    counters=q["loss_attribution"]
    scores=[json.loads(line) for line in (HERE/"calibration-rows.jsonl").read_text().splitlines()]
    before,after=Counter(),Counter()
    def bucket(i):
        return "pool absent" if i is None else "1–5" if i<=5 else "6–10" if i<=10 else "11–20" if i<=20 else "21+"
    for row in scores:
        if row["arm"]==s["selected"]:
            for item in row["gold_page_ranks"]:
                before[bucket(item["before"])]+=1
                after[bucket(item["after"])]+=1
    mapping=[("Document missing",q["candidate_docs_missing"]),
             ("Page missing in found filing",q["candidate_pages_missing_in_found_doc"]),
             ("In pool outside Top-5",counters["B_in_pool_not_top5"]),
             ("Correct page in Top-5",counters["A_top5"])]
    diagnostic={"calibration":{"denominator":49,"first_loss":dict(mapping),
        "line_proxies":q["line_proxies"],"multi_evidence":q["multi_evidence"],
        "rank_migration":q["rank_migration"],"failure_proxies":q["failure_proxies"],
        "rank_bins_before":before,"rank_bins_after":after},
        "public_aggregate":{"V6":hist["V6"]["loss_attribution"],"V7":v["loss_attribution"]}}
    (HERE/"failure-attribution.json").write_text(json.dumps(diagnostic,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    paired=formal["paired_vs_v6"]
    delta=100*paired["mean_delta_recall_at_5"]
    low,high=(100*x for x in paired["bootstrap_95_ci"])
    choice=s["selected"]
    deploy,dep=min(((name,g) for name,g in s["profiles"].items()
                    if g["page"]["recall@5"]>=q["page"]["recall@5"]-.02),
                   key=lambda p:(p[1]["latency"]["total_ms"]["mean"],p[0]))
    chosen=c["selected_pool"]
    lines("historical-recall.svg","Public FinanceBench Page Recall@5",
          "99-question historical replay partition · a maximum of five returned chunks",
          [(key,hist[key]["recall@5"]*100) for key in ("R3","S3","E3","V6")]+[("V7",v["page"]["recall@5"]*100)])
    candidate=[("V6 Q4-150",base["calibration_v6"]["oracle_at_5"]*100),
               ("V6 structured",base["structured_calibration"]["oracle_at_5"]*100)]
    candidate.extend((key,row["oracle_at_5"]*100) for key,row in c["groups"].items() if key.startswith("P4-hybrid/"))
    bars("candidate-oracle.svg","Candidate Oracle@5 by pool size","49 Calibration questions · page-level upper bound",candidate)
    bars("page-vs-chunk.svg","Page-aware ranking · Page Recall@5",f"49 Calibration questions · {chosen} · BGE 512",
         [(key,row["page"]["recall@5"]*100) for key,row in page.items()])
    bars("reranker-comparison.svg","Reranker comparison · Page Recall@5",
         f"49 Calibration questions · same {chosen} pool and {r['view']} view",
         [(key,row["page"]["recall@5"]*100) for key,row in r["groups"].items() if "-512-" in key])
    family,prompt=("qwen","financial") if "qwen-512-financial" in r["groups"] else ("bge","generic")
    lines("input-length.svg","Input length · Page Recall@5",
          f"49 Calibration questions · {family} / {prompt} · x axis: maximum input tokens",
          [(str(n),r["groups"][f"{family}-{n}-{prompt}"]["page"]["recall@5"]*100) for n in (512,1024,2048,4096)])
    names=["1–5","6–10","11–20","21+","pool absent"]
    bars("rank-migration.svg","Correct page ranks before / after",
         "49 Calibration questions · counts of question–evidence-page pairs",
         [(stage+" "+k,counts[k]) for k in names for stage,counts in [("Before",before),("After",after)]],
         limit=max(max(before.values()),max(after.values())),unit="")
    bars("failure-attribution.svg","Where correct evidence pages go missing",
         "49 Calibration questions · counts of distinct page outcomes",mapping,
         limit=max(n for _,n in mapping),unit="")
    latency([(k,g) for k,g in s["profiles"].items() if k in {
        "R0-v6-policy","R1-max","R2-page","R3-joint","R5-coverage","qwen-512-financial",s["selected"]}])
    body=[
        "# A1‑V7 · Page-aware Retrieval & Strong Reranking","",
        f"**冻结公开复评 Page Recall@5 为 {pct(v['page']['recall@5'])}，目标为 80%。** 历史 V6 为 {pct(hist['V6']['recall@5'])}。"
        f"冻结配置为 {s['selected']}，候选池 {chosen}。公开 99 题用于历史可比复评，独立泛化验证仍待执行。","",
        "## 基线、候选与配置冻结","",
        f"V6 Calibration 从旧候选和分数重放 {base['calibration_v6']['identical_full_rankings']}/49 全排序。"
        f"历史 V6 正确页为 Top‑5 73、池内未入 Top‑5 34、池外 15。结构化索引 Calibration Oracle 为 "
        f"{pct(base['structured_calibration']['oracle_at_5'])}，排序后为 {pct(base['structured_calibration']['page_recall_at_5'])}。","",
        "P1 使用原 Chunk，P2 读取经哈希核验的整页，P3 组合标题、带位置的表格片段与页正文，P4 按页融合通道。"
        "每个通道先取最多 K 个单元、去重后融合，再截为 K 页。K 取 50、100、150、300。最终最多五个原文 Chunk，重复页只计首个命中。"
        "Qwen Embedding 对 P2 测量，P3 使用 BGE-M3。Oracle 只在评分与 Calibration 配置选择时使用。","",
        f"胜出候选的 Calibration Oracle 为 **{pct(c['groups'][chosen]['oracle_at_5'])}**，最终 Recall@5 为 **{pct(q['page']['recall@5'])}**。"
        f"公司留出选择在相同候选池和输入视图下得到 **{pct(s['held_out']['page']['recall@5'])}**。候选和视图在全 Calibration 选择，该数值只衡量排序选择的稳定性。"
        "公开复评先冻结配置、生成全部预测，再独立评分。","",
        f"BGE 的整页输入 R2 得到 {pct(page['R2-page']['page']['recall@5'])} 页召回和 {r2_line['top5_complete']}/{r2_line['identified']} 严格行覆盖。"
        f"联合输入 R3 得到 {pct(page['R3-joint']['page']['recall@5'])} 页召回和 {r3_line['top5_complete']}/{r3_line['identified']} 严格行覆盖。"
        "页被排到前五与所返回的原文片段包含全部财务值是不同环节。","",
        f"对冻结 V6 的逐题配对差为 **{delta:+.2f} 个百分点**，公司聚类 95% 区间 [{low:+.2f}, {high:+.2f}]。"
        f"{paired['improved']} 题改善，{paired['regressed']} 题下降，{paired['tied']} 题持平。"
        f"候选池自身的公司留出 Oracle 为 {pct(c['leave_one_company_out_pool']['oracle_at_5'])}。","",
        "| 分区 | Recall@1 | Recall@3 | Recall@5 | Recall@10 | Oracle@5 | Document Recall@5 | Mean / P95 (ms) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for label,result in (("Calibration",q),("公开复评",v)):
        p=result["page"]
        l=result["latency"]["total_ms"]
        body.append(f"| {label} | {pct(p['recall@1'])} | {pct(p['recall@3'])} | {pct(p['recall@5'])} | {pct(p['recall@10'])} | "
                    f"{pct(result['candidate_oracle_at_5'])} | {pct(result['document_recall_at_5_returned_chunks'])} | {l['mean']:.0f} / {l['p95']:.0f} |")
    m=q["multi_evidence"]
    quality=q["line_proxies"]["v51_style"]
    body += ["","## 归因与训练决策","",
        f"Calibration 中，有 {q['candidate_docs_missing']} 个正确页的文档未入池，"
        f"{q['candidate_pages_missing_in_found_doc']} 个正确页未随入池文档召回，"
        f"{counters['B_in_pool_not_top5']} 个正确页在池内未入前五。{m['n']} 道多页题的召回为 "
        f"{pct(m['recall_at_5']) if m['n'] else '无分母'}。严格源文本行代理覆盖 {quality['top5_complete']}/{quality['identified']}。"
        "财务指标、期间、表头与单位诊断均为可复核的代理，不能当作模型出错的因果标签。","",
        ("**下一阶段建议做金融 Hard Negative 的小规模 Reranker 训练。** 公开复评未达到 80%，"
         "Calibration 的候选上限已超过 95%。应先冻结独立测试，再验证训练能否减少池内排序损失。"
         if v["page"]["recall@5"]<.8 and q["candidate_oracle_at_5"]>=.95 else
         "**下一阶段优先做独立验证，暂不启动 Reranker 微调。** 独立集若仍明显低于 80%，"
         "且候选上限高、池内排序损失明显，再按训练计划做 Hard Negative 对照。"),
        "采用公司和原始财报隔离的 Hard Negative 方案。详见 [训练与独立测试计划](training-plan.md)。","",
        "## 资源与预览","",
        "真实 GLM 请求 **0**、Token **0**。Qwen 0.6B 在本地以 FP16 推理；4B 的 FP16 权重体积超过实测可用显存，资源记录提供单卡建议。"
        "共享前缀的数值复核和真实题的排名差异见 [Qwen 推理复核](qwen-prefill-validation.json)。"
        f"质量优先候选为 {choice}。若按 Calibration 质量差 2 个百分点作工程比较，延迟最短的是 {deploy}，"
        f"其 Recall@5 为 {pct(dep['page']['recall@5'])}，热查询估算均值 {dep['latency']['total_ms']['mean']:.0f} ms。"
        "两者均需独立验证与并发延迟实测。Qwen 512-token 金融指令为更低成本的候选，"
        f"Calibration Recall@5 为 {pct(r['groups']['qwen-512-financial']['page']['recall@5'])}，"
        f"估算平均耗时 {r['groups']['qwen-512-financial']['latency']['total_ms']['mean']:.0f} ms。"
        "2048 通用指令在质量优先比较胜出，金融指令的效果随输入长度变化。共享批次消融的时延由真实批次时间分摊，"
        "因此不能将不同阶段的耗时视为线上对照。[资源记录](resource-profile.json)",""]
    for x in ("historical-recall","candidate-oracle","page-vs-chunk","reranker-comparison","input-length",
              "rank-migration","failure-attribution","quality-latency"):
        body.extend([f"![{x}]({x}.svg)",""])
    body.append("[测试](TESTS.md) · [复现命令](COMMANDS.md) · [冻结清单](freeze.json) · [候选覆盖](candidate-coverage.json) · [排序比较](reranker-comparison.json)")
    (HERE/"REPORT.md").write_text("\n".join(body)+"\n",encoding="utf-8")


if __name__=="__main__":
    main()

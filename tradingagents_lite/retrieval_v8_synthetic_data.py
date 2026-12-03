"""Deterministic, local-only Pilot labels from accepted filings and SEC Company Facts."""
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
import hashlib, json, re
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
RUN=ROOT/"data/a1-v8"
OUT=ROOT/"results/a1-v8-lora-reranker"
PAGE_FILE=RUN/"pilot-pages-v2.jsonl"
SOURCE_MANIFEST=RUN/"pilot-source-accepted-manifest.json"
SPLIT_FILE=OUT/"issuer-split.json"
FACT_DIR=RUN/"sec-facts"
GEN="evidence-first-v4"
NUM=re.compile(r"(?<![A-Za-z])\(?\s*[−-]?\s*\$?\s*\d[\d,]*(?:\.\d+)?\s*\)?")
METRICS={
 "revenue":(["RevenueFromContractWithCustomerExcludingAssessedTax","Revenues","SalesRevenueNet","RevenuesNetOfInterestExpense"],r"\b(revenues?|sales|net sales)\b","income"),
 "net_income":(["NetIncomeLoss","ProfitLoss"],r"\b(net income(?: \(loss\))?|net earnings|net loss attributable)\b","income"),
 "operating_income":(["OperatingIncomeLoss"],r"\b(operating income(?: \(loss\))?|income from operations)\b","income"),
 "assets":(["Assets"],r"\btotal assets\b","balance"),
 "liabilities":(["Liabilities"],r"\btotal liabilities\b","balance"),
 "operating_cash_flow":(["NetCashProvidedByUsedInOperatingActivities"],r"(net cash (?:provided by|from).*operating activities|cash (?:generated|provided) by operating activities)","cash"),
 "capital_expenditures":(["PaymentsToAcquirePropertyPlantAndEquipment"],r"(payments for (?:acquisition of )?property|purchases of property|capital expenditures)","cash"),
 "diluted_eps":(["EarningsPerShareDiluted"],r"(diluted (?:earnings|net income) per share|diluted eps)","income"),
}
METRIC_LABEL={"revenue":"revenue","net_income":"net income","operating_income":"operating income","assets":"total assets","liabilities":"total liabilities","operating_cash_flow":"operating cash flow","capital_expenditures":"capital expenditures","diluted_eps":"diluted EPS"}
STATEMENT={"income":r"(statements? of (?:operations|income|earnings)|income statements?)","balance":r"balance sheets?","cash":r"(statements? of cash flows?|cash flows? from operating activities)"}

def digest(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def readj(path): return json.loads(Path(path).read_text(encoding="utf-8"))
def jsonl(path):
 with open(path,encoding="utf-8") as f:
  for line in f:
   if line.strip(): yield json.loads(line)
def dec_tokens(text):
 out=[]
 for m in NUM.finditer(text):
  s=m.group().replace("$","").replace(",","").replace("−","-").strip()
  neg=s.startswith("(") and s.endswith(")")
  try:
   x=Decimal(s.strip("()").replace(" ",""));out.append(-x if neg else x)
  except Exception: pass
 return out
def scale_for(text):
 if re.search(r"\b(?:in|dollars in|\$ in) millions\b",text,re.I): return Decimal(1000000)
 if re.search(r"\b(?:in|dollars in|\$ in) thousands\b",text,re.I): return Decimal(1000)
 return Decimal(1)
def accession_for(cf):
 c=Counter()
 for concept in cf.get("facts",{}).get("us-gaap",{}).values():
  for entries in concept.get("units",{}).values():
   for x in entries:
    if x.get("fy")==2024 and x.get("fp")=="FY" and x.get("form")=="10-K" and x.get("accn"):c[x["accn"]]+=1
 if not c:raise ValueError("FY2024 10-K accession missing")
 return c.most_common(1)[0][0]
def period_year(x):
 end=x.get("end")
 if not end:return None
 try:y=int(end[:4])
 except ValueError:return None
 if x.get("start"):
  try:
   if not 330<=(date.fromisoformat(end)-date.fromisoformat(x["start"])).days<=400:return None
  except ValueError:return None
 return y if y in (2022,2023,2024) else None
def candidates(cf,acc,metric):
 found=[];tags=cf.get("facts",{}).get("us-gaap",{})
 for tag in METRICS[metric][0]:
  for unit,entries in tags.get(tag,{}).get("units",{}).items():
   if metric=="diluted_eps" and unit not in ("USD/shares","USD / shares"):continue
   if metric!="diluted_eps" and unit!="USD":continue
   for x in entries:
    y=period_year(x)
    if y is not None and x.get("accn")==acc and x.get("form")=="10-K" and x.get("fp")=="FY":
     found.append({"metric":metric,"year":y,"raw_value":Decimal(str(x["val"])),"unit":unit,"tag":tag,"accession":acc,"start":x.get("start"),"end":x["end"],"filed":x.get("filed")})
 return found
def match_pdf(ticker,fact,pages):
 pattern=re.compile(METRICS[fact["metric"]][1],re.I);kind=METRICS[fact["metric"]][2]
 hits=[]
 for p in pages:
  text=p["text"]
  if not re.search(STATEMENT[kind],text,re.I):continue
  scale=scale_for(text); eps=fact["metric"]=="diluted_eps"
  expected=fact["raw_value"] if eps else fact["raw_value"]/scale
  for m in re.finditer(r"[^\r\n]+",text):
   line=m.group()
   if eps:
    valid=bool(pattern.search(line) or (re.search(r"earnings per share",text,re.I) and re.match(r"\s*diluted\b",line,re.I)))
   else:valid=bool(pattern.search(line))
   if not valid:continue
   nums=dec_tokens(line)
   ok=any(abs(abs(n)-abs(expected))<=Decimal("0.011") if fact["metric"]=="capital_expenditures" else abs(n-expected)<=Decimal("0.011") for n in nums)
   if ok:
    hits.append({"ticker":ticker,"page":p["physical_page"],"document_id":p["document_id"],"source_sha256":p["source_sha256"],"source_url":p["source_url"],"source_kind":p["source_kind"],"parser":p["parser"],"span":{"kind":"text_offsets","start":m.start(),"end":m.end()},"span_text":line.strip(),"span_sha256":hashlib.sha256(line.encode()).hexdigest(),"statement_scale":str(scale),"verification":"pdf_row_xbrl_same_accession_period_value"})
 return hits
def load_filing_date(cik,acc):
 p=FACT_DIR/(cik+"-submissions.json")
 data=readj(p).get("filings",{}).get("recent",{})
 for i,x in enumerate(data.get("accessionNumber",[])):
  if x==acc:return data.get("filingDate",[None]*len(data.get("accessionNumber",[])))[i]
 return None

def extract_all(split,sm):
 pages=defaultdict(list)
 for p in jsonl(PAGE_FILE):pages[p["ticker"]].append(p)
 sources={x["ticker"]:x for x in sm["records"]};facts={};audit={}
 for group in ("pilot_train","pilot_dev"):
  for issuer in split["groups"][group]:
   t,cik=issuer["ticker"],issuer["cik"];source=sources[t]
   if digest(source["file"])!=source["sha256"]:raise ValueError("PDF SHA mismatch "+t)
   cf=readj(FACT_DIR/(cik+"-companyfacts.json"));acc=accession_for(cf);fm={};matched={}
   for metric in METRICS:
    byyear={}
    for f in candidates(cf,acc,metric):
     hits=match_pdf(t,f,pages[t])
     if not hits:continue
     scale=Decimal(hits[0]["statement_scale"])
     f["value"]=f["raw_value"] if f["unit"]!="USD" else f["raw_value"]/Decimal(1000000)
     f["display_value"]=str(f["raw_value"] if f["unit"]!="USD" else f["raw_value"]/scale)
     f["statement_unit"]=f["unit"] if f["unit"]!="USD" else ("USD millions" if scale==1000000 else "USD thousands" if scale==1000 else "USD")
     f["support_pages"]=sorted({h["page"] for h in hits});f["support_spans"]=hits
     if f["year"] not in byyear or f["tag"]==METRICS[metric][0][0]:byyear[f["year"]]=f
    fm[metric]=byyear;matched[metric]=len(byyear)
   if t=="GOOGL":add_googl_manual(fm,cf,acc,pages[t],source)
   if t=="MRK":add_mrk_visual_assets(fm,cf,acc,pages[t],source)
   matched={metric:len(value) for metric,value in fm.items()}
   facts[t]={"ticker":t,"cik":cik,"legal_name":issuer["legal_name"],"group":group,"accession":acc,"filing_date":load_filing_date(cik,acc),"source_sha256":source["sha256"],"source_url":source["source_url"],"facts":fm}
   audit[t]={"group":group,"accession":acc,"filing_date":load_filing_date(cik,acc),"pdf_sha256":source["sha256"],"facts_by_metric":matched,"years_by_metric":{k:sorted(v) for k,v in fm.items()},"manual_visual_transcription":t in ("GOOGL","MRK")}
 return facts,audit

def add_googl_manual(fm,cf,acc,pages,source):
 # Physical page table crops (rendered at 1.5x; 892x1162 px); row/header checked visually.
 specs={
 "revenue":(58,[67,218,825,238],{2022:"282836",2023:"307394",2024:"350018"},"RevenueFromContractWithCustomerExcludingAssessedTax","Revenues","USD millions"),
 "operating_income":(58,[67,383,825,405],{2022:"74842",2023:"84293",2024:"112390"},"OperatingIncomeLoss","Income from operations","USD millions"),
 "net_income":(58,[67,477,825,499],{2022:"59972",2023:"73795",2024:"100118"},"NetIncomeLoss","Net income","USD millions"),
 "diluted_eps":(58,[67,526,825,550],{2022:"4.56",2023:"5.80",2024:"8.04"},"EarningsPerShareDiluted","Diluted net income per share","USD/shares"),
 "assets":(57,[67,503,825,527],{2023:"402392",2024:"450256"},"Assets","Total assets","USD millions"),
 "liabilities":(57,[67,781,825,806],{2023:"119013",2024:"125172"},"Liabilities","Total liabilities","USD millions"),
 "operating_cash_flow":(61,[67,543,825,568],{2022:"91495",2023:"101746",2024:"125299"},"NetCashProvidedByUsedInOperatingActivities","Net cash provided by operating activities","USD millions"),
 "capital_expenditures":(61,[67,580,825,607],{2022:"31485",2023:"32251",2024:"52535"},"PaymentsToAcquirePropertyPlantAndEquipment","Purchases of property and equipment (cash outflow magnitude)","USD millions")}
 bypage={x["physical_page"]:x for x in pages}
 tags=cf.get("facts",{}).get("us-gaap",{})
 for metric,(page,bbox,values,tag,label,unit) in specs.items():
  raw_unit="USD/shares" if metric=="diluted_eps" else "USD"
  sourcefacts=tags.get(tag,{}).get("units",{}).get(raw_unit,[])
  entry={}
  for y,shown in values.items():
   xfact=next((x for x in sourcefacts if x.get("accn")==acc and x.get("form")=="10-K" and x.get("fp")=="FY" and period_year(x)==y),None)
   if not xfact:continue
   val=Decimal(shown)
   expected=val if raw_unit!="USD" else val*Decimal(1000000)
   if abs(Decimal(str(xfact["val"]))-expected)>Decimal(1):continue
   p=bypage[page]
   row={"ticker":"GOOGL","page":page,"document_id":p["document_id"],"source_sha256":source["sha256"],"source_url":source["source_url"],"source_kind":source["source_kind"],"parser":"manual_visual_transcription_of_PDFium_garbled_text","span":{"kind":"rendered_pdf_bbox_px","bbox_px":bbox,"rendered_size_px":[892,1162],"scale":1.5},"span_text":label+" | "+", ".join(f"{yr}:{amount}" for yr,amount in values.items()),"span_sha256":None,"verification":"manual_visual_row_header_and_SEC_fact_crosscheck_same_accession_period"}
   entry[y]={"metric":metric,"year":y,"raw_value":Decimal(str(xfact["val"])),"value":val if raw_unit=="USD/shares" else val,"unit":raw_unit,"tag":tag,"accession":acc,"start":xfact.get("start"),"end":xfact["end"],"filed":xfact.get("filed"),"display_value":shown,"statement_unit":unit,"support_pages":[page],"support_spans":[row]}
  fm[metric]=entry

def add_mrk_visual_assets(fm,cf,acc,pages,source):
 # The PDF image shows the unlabeled final sum under the Assets section immediately before Liabilities and Equity.
 # Values are visually transcribed from physical page 78 and cross-checked to the same SEC 10-K accession.
 facts=cf.get("facts",{}).get("us-gaap",{}).get("Assets",{}).get("units",{}).get("USD",[])
 page=next(x for x in pages if x["physical_page"]==78)
 entry={}
 for year,shown in ((2024,"117106"),(2023,"106675")):
  x=next((r for r in facts if r.get("accn")==acc and r.get("form")=="10-K" and r.get("fp")=="FY" and period_year(r)==year),None)
  if not x or abs(Decimal(str(x["val"]))-Decimal(shown)*Decimal(1000000))>1:continue
  span={"ticker":"MRK","page":78,"document_id":page["document_id"],"source_sha256":source["sha256"],"source_url":source["source_url"],"source_kind":source["source_kind"],"parser":"manual_visual_table_row_mapping_pdfium_text_omitted_total_label","span":{"kind":"rendered_pdf_bbox_px","bbox_px":[27,505,863,526],"rendered_size_px":[918,1188],"scale":1.5},"span_text":"Final total under the Assets section, immediately before Liabilities and Equity | 2024:117106; 2023:106675","span_sha256":None,"verification":"manual_visual_table_structure_and_SEC_fact_same_accession_period_value"}
  entry[year]={"metric":"assets","year":year,"raw_value":Decimal(str(x["val"])),"value":Decimal(shown),"unit":"USD","tag":"Assets","accession":acc,"start":None,"end":x["end"],"filed":x.get("filed"),"display_value":shown,"statement_unit":"USD millions","support_pages":[78],"support_spans":[span]}
 fm["assets"]=entry

def _record(issuer,kind,template,question,answer,formula,inputs):
 ev=[]
 for f in inputs:
  for s in f["support_spans"]:
   ev.append({"metric":f["metric"],"year":f["year"],"page":s["page"],"document_id":s["document_id"],"source_sha256":s["source_sha256"],"source_url":s["source_url"],"span":s["span"],"span_text":s["span_text"],"span_sha256":s.get("span_sha256"),"verification":s["verification"],"accession":f["accession"],"filing_date":f.get("filed")})
 sig=question.casefold()
 qid="v8-"+hashlib.sha256((issuer["ticker"]+"|"+kind+"|"+template+"|"+sig).encode()).hexdigest()[:16]
 return {"query_id":qid,"issuer_id":issuer["cik"],"ticker":issuer["ticker"],"issuer_name":issuer["legal_name"],"question":question,"gold_answer":str(answer),"answer_type":"numeric_or_structured","query_type":kind,"template_id":template,"generation_method":"deterministic_evidence_first_template","generator_version":GEN,"inputs":[{"metric":f["metric"],"year":f["year"],"value":str(f["value"]),"display_value":str(f["display_value"]),"unit":f["statement_unit"],"tag":f["tag"],"accession":f["accession"],"start":f.get("start"),"end":f["end"]} for f in inputs],"formula":formula,"evidence":ev,"support_pages":sorted({e["page"] for e in ev}),"verification_status":"auto_verified_SEC_fact_and_PDF_row","manual_review_status":"not_reviewed"}
def _r2(x):return Decimal(x).quantize(Decimal("0.01"),rounding=ROUND_HALF_UP)
def make_candidates(issuer,record):
 t,n=issuer["ticker"],issuer["legal_name"];by=record["facts"];out=defaultdict(list)
 def v(k,y):return by.get(k,{}).get(y)
 def add(k,temp,q,a,formula,fs):
  if all(fs):out[k].append(_record(issuer,k,temp,q,a,formula,fs))
 for metric in METRICS:
  for y in (2024,2023,2022):
   f=v(metric,y)
   if f:add("direct_metric",f"direct-{metric}-{y}-v1",f"What was {t}'s {METRIC_LABEL[metric]} in FY{y}, according to its annual report?",f"{f['display_value']} {f['statement_unit']}",{"op":"identity","value":str(f["value"]),"unit":f["statement_unit"]},[f])
 for metric in METRICS:
  for newer,older in ((2024,2023),(2023,2022)):
   a,b=v(metric,newer),v(metric,older)
   if a and b and a["unit"]==b["unit"]:
    delta=a["value"]-b["value"]
    add("cross_year_comparison",f"change-{metric}-{newer}-{older}-v1",f"By how much did {t}'s {METRIC_LABEL[metric]} change from FY{older} to FY{newer}? Keep the sign.",f"{delta} USD millions" if a["unit"]=="USD" else f"{delta} {a['unit']}",{"op":"subtract","value":str(delta)},[a,b])
 for metric in ("revenue","net_income","operating_income","operating_cash_flow"):
  for newer,older in ((2024,2023),(2023,2022)):
   a,b=v(metric,newer),v(metric,older)
   if a and b and b["value"]!=0:
    pct=_r2((a["value"]-b["value"])/abs(b["value"])*100)
    add("growth",f"growth-{metric}-{newer}-{older}-v1",f"What was {t}'s year-over-year percentage change in {METRIC_LABEL[metric]} from FY{older} to FY{newer}?",f"{pct}%",{"op":"percent_change","value":str(pct),"round":"ROUND_HALF_UP 2 decimals"},[a,b])
 for y in (2024,2023):
  rev,ni,oi,assets,liab,ocf,cap=(v(k,y) for k in ("revenue","net_income","operating_income","assets","liabilities","operating_cash_flow","capital_expenditures"))
  pairs=[("net-margin",ni,rev,"net profit margin"),("operating-margin",oi,rev,"operating margin"),("liabilities-assets",liab,assets,"liabilities-to-assets ratio"),("roa",ni,assets,"return on year-end assets")]
  for suffix,num,den,label in pairs:
   if num and den and den["value"]!=0:
    pct=_r2(num["value"]/den["value"]*100)
    add("ratio",f"{suffix}-{y}-v1",f"Calculate {t}'s FY{y} {label} as a percentage.",f"{pct}%",{"op":"divide_percent","value":str(pct),"round":"ROUND_HALF_UP 2 decimals"},[num,den])
  if rev and ocf and cap and rev["value"]!=0:
   fcf=ocf["value"]-cap["value"];pct=_r2(fcf/rev["value"]*100)
   add("ratio",f"fcf-margin-{y}-v1",f"Calculate {t}'s FY{y} free-cash-flow margin as operating cash flow less capital expenditures, divided by revenue.",f"{pct}%",{"op":"fcf_margin","value":str(pct),"round":"ROUND_HALF_UP 2 decimals"},[ocf,cap,rev])
  if rev and assets:
   add("period_distinction",f"period-revenue-assets-{y}-v1",f"Distinguish {t}'s FY{y} annual revenue from total assets at fiscal year end; report both values and their period types.",json.dumps({"annual_revenue":rev["display_value"]+" "+rev["statement_unit"],"as_of_assets":assets["display_value"]+" "+assets["statement_unit"]},sort_keys=True),{"op":"duration_vs_instant"},[rev,assets])
  if ni and liab:
   add("period_distinction",f"period-income-liabilities-{y}-v1",f"Distinguish {t}'s FY{y} annual net income from total liabilities at fiscal year end; report both values and period types.",json.dumps({"annual_net_income":ni["display_value"]+" "+ni["statement_unit"],"as_of_liabilities":liab["display_value"]+" "+liab["statement_unit"]},sort_keys=True),{"op":"duration_vs_instant"},[ni,liab])
  if ni and assets and len(set(ni["support_pages"])|set(assets["support_pages"]))>1:
   pct=_r2(ni["value"]/assets["value"]*100)
   add("multi_page_evidence",f"roa-multpage-{y}-v1",f"Using the income statement and balance sheet, calculate {t}'s FY{y} net income divided by year-end total assets.",f"{pct}%",{"op":"multi_page_roa","value":str(pct)},[ni,assets])
  if ocf and liab and len(set(ocf["support_pages"])|set(liab["support_pages"]))>1:
   add("multi_page_evidence",f"cash-liab-multpage-{y}-v1",f"Report {t}'s FY{y} operating cash flow and year-end total liabilities, stating which is a duration and which is an instant.",json.dumps({"annual_operating_cash_flow":ocf["display_value"]+" "+ocf["statement_unit"],"as_of_liabilities":liab["display_value"]+" "+liab["statement_unit"]},sort_keys=True),{"op":"duration_vs_instant"},[ocf,liab])
 return out
def select20(cands,n):
 if n==20: quota={"direct_metric":4,"cross_year_comparison":4,"growth":4,"ratio":4,"period_distinction":2,"multi_page_evidence":2}
 elif n==10: quota={"direct_metric":2,"cross_year_comparison":2,"growth":2,"ratio":2,"period_distinction":1,"multi_page_evidence":1}
 else: raise ValueError("frozen Pilot supports only 20 Train or 10 Dev queries per issuer")
 chosen=[];seen=set()
 for k,q in quota.items():
  for r in cands[k]:
   if q<=0:break
   if r["question"] not in seen:chosen.append(r);seen.add(r["question"]);quota[k]-=1;q-=1
 rest=[r for k in quota for r in cands[k] if r["question"] not in seen]
 rest.sort(key=lambda r:(sum(x["query_type"]==r["query_type"] for x in chosen),r["query_type"],r["query_id"]))
 for r in rest:
  if len(chosen)>=n:break
  chosen.append(r);seen.add(r["question"])
 return chosen[:n]
def write_jsonl(path,items):
 p=Path(path)
 if p.exists():raise FileExistsError("refusing to overwrite "+str(p))
 with p.open("x",encoding="utf-8") as f:
  for x in items:f.write(json.dumps(x,ensure_ascii=False,sort_keys=True,default=str)+"\n")
 return digest(p)
def main():
 split=readj(SPLIT_FILE);sm=readj(SOURCE_MANIFEST);facts,audit=extract_all(split,sm)
 train=[];dev=[]
 for issuer in split["groups"]["pilot_train"]:train.extend(select20(make_candidates(issuer,facts[issuer["ticker"]]),20))
 for issuer in split["groups"]["pilot_dev"]:dev.extend(select20(make_candidates(issuer,facts[issuer["ticker"]]),10))
 private=RUN/"pilot-private";private.mkdir(exist_ok=True)
 train_sha=write_jsonl(private/"train-queries-v4.jsonl",train);dev_sha=write_jsonl(private/"dev-queries-v4.jsonl",dev)
 write_jsonl(private/"verified-facts-v4.jsonl",[{"ticker":t,**facts[t]} for t in sorted(facts)])
 counts={"train":len(train),"dev":len(dev),"train_by_type":dict(Counter(r["query_type"] for r in train)),"dev_by_type":dict(Counter(r["query_type"] for r in dev)),"train_by_issuer":dict(Counter(r["ticker"] for r in train)),"dev_by_issuer":dict(Counter(r["ticker"] for r in dev))}
 result={"schema_version":1,"status":"pilot_generation_completed","split_sha256":digest(SPLIT_FILE),"source_manifest_sha256":digest(SOURCE_MANIFEST),"page_cache_sha256":digest(PAGE_FILE),"sec_facts_manifest_sha256":digest(FACT_DIR/"manifest.json"),"issuer_audit":audit,"counts":counts,"train_sha256":train_sha,"dev_sha256":dev_sha,"independent_test_accessed":False,"glm_requests":0,"manual_review_completed":0,"manual_visual_source_checks":{"visual_rows_reviewed_by_agent":9,"human_stratified_review_pending":True,"googl_render_sha256":{str(n):digest(RUN/f"googl-physical-{n}.png") for n in (57,58,61)},"mrk_balance_sheet_render_sha256":digest(RUN/"mrk-physical-78.png")},"manual_visual_rows_pending_review":sum(1 for r in train+dev for e in r["evidence"] if e["verification"].startswith("manual_visual"))}
 target=OUT/"pilot-label-audit-v4.json"
 if target.exists():raise FileExistsError("refusing to replace "+str(target))
 target.write_text(json.dumps(result,ensure_ascii=False,indent=2,sort_keys=True)+"\n")
 print(json.dumps({"counts":counts,"train_sha256":train_sha,"dev_sha256":dev_sha,"companies":len(facts)},ensure_ascii=False,sort_keys=True))
if __name__=="__main__":main()

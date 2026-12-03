import { useState } from 'react'
import { archives, number, pct, type T } from './data'
import { record, sourceUrl } from './execution'
import { Brief, SectionNav, SourceLink } from './product-ui'
import { href } from './routes'
import { studies } from './studies'
import { Badge, Metric, PageHeading, Panel, Table } from './ui'

type SearchRound = (typeof record.qa.arms)[number]['rounds'][number]
const pages: Record<string,{name:string;url?:string}> = {
  PEPSICO_2021_10K: {name:'PepsiCo FY2021 Form 10-K',url:'https://www.sec.gov/Archives/edgar/data/77476/000007747622000010/pep-20211225.htm'},
  PEPSICO_2022_10K: {name:'PepsiCo FY2022 Form 10-K',url:studies.pepsico.filing},
  PEPSICO_2023Q1_EARNINGS: {name:'PepsiCo Q1 2023 Earnings Release',url:'https://www.sec.gov/Archives/edgar/data/77476/000007747623000025/q120238-kxexhibit991.htm'},
}
function documentUrl(doc:string,page:number) {
  const base=pages[doc]?.url
  if (doc==='PEPSICO_2022_10K' && page===63) return base+'#:~:text=Depreciation%20and%20amortization'
  if (doc==='PEPSICO_2022_10K' && page===61) return base+'#:~:text=Consolidated%20Statement%20of%20Income'
  return base
}
const location = (t: T, doc: string, page: number) => (pages[doc]?.name ?? doc) + ' · ' + t('档案页 ', 'Corpus p. ') + page
const wasSent = (prev: SearchRound[], doc: string, page: number) => prev.some((r) =>
  r.delivered.some((d) => d.document===doc && d.page===page))

function Round({ t, round, earlier }: { t:T; round:SearchRound; earlier:SearchRound[] }) {
  const [stage, change] = useState<keyof SearchRound['ranks']>('rrf')
  const rows = round.ranks[stage]
  return <Panel className="qa-round" title={t('第 '+round.number+' 轮 · 实际检索记录','Round '+round.number+' · recorded retrieval')} note={t('检索工具耗时 ', 'Retriever time ') + number(round.latencyMs,2) + ' ms'}>
    <p className="query-text">{round.query ?? t('原查询含原题文本，仅公开校验指纹。','The original query includes benchmark question text. The public record retains its hash.')}</p>
    <div className="evidence-split">
      <div><h3>{t('送达模型的证据位置','Evidence delivered to the model')}</h3>
        <ul className="delivered-list">{round.delivered.map((r,i)=><li key={i}>
          {documentUrl(r.document,r.page) ? <SourceLink url={documentUrl(r.document,r.page)!}>{location(t,r.document,r.page)}</SourceLink> : location(t,r.document,r.page)}
          {earlier.length>0 && !wasSent(earlier,r.document,r.page) && <Badge tone="accent">{t('本轮首次送达','First delivered this round')}</Badge>}
        </li>)}</ul>
        <p>{t('剩余上下文预算','Remaining context budget')} {number(round.before)} → {number(round.after)} bytes</p>
        <p className="muted">{t('档案页是检索语料的位置。正文及模型实际收到的摘录不公开。','Page numbers locate corpus documents. Delivered excerpt text is withheld.')}</p>
      </div>
      <div><h3>{t('候选排序','Candidate rankings')}</h3>
        <div className="method-switch" role="group" aria-label={t('排名阶段','Ranking stage')}>
          {(['rrf','bm25','dense'] as const).map((key,i)=><button key={key} type="button" className="button" aria-pressed={stage===key}
            onClick={()=>change(key)}>{[t('融合排序','Merged ranking'),t('关键词匹配','Keyword matches'),t('语义匹配','Semantic matches')][i]}</button>)}
        </div>
        <Table label={t('当前排名','Selected ranking')} headers={[t('原排序','Original rank'),t('文档位置','Document location'),t('原分数','Recorded score')]}>
          {rows.slice(0,5).map((r)=><tr key={r.id}><td>{r.rank}</td><td>{r.location ? location(t,r.location.document,r.location.page) : t('候选只保留排名标识','Ranked ID only')}</td><td>{number(r.score,5)}</td></tr>)}
        </Table>
        <small className="muted">{t('显示前五条，完整排名在开发者详情。各检索器的分数不能直接比较。','Top five shown; full rankings are in developer details. Scores from different stages are on different scales.')}</small>
      </div>
    </div>
    <details className="detail"><summary>{t('开发者详情 · 真实排名、分数与查询指纹','Developer details · ranks, scores and query hash')}</summary>
      <pre>{JSON.stringify(round,null,2)}</pre></details>
  </Panel>
}

export function QaTrace({ t, section }: { t:T; section:string }) {
  const [arm, chooseArm] = useState(2)
  const [index, chooseRound] = useState(section==='retrieval'?0:1)
  const names=[t('基础模型直接回答','Model only'),t('固定查询检索','Fixed-query retrieval'),t('按需追加检索','Agentic retrieval')]
  const arms=record.qa.arms
  const selected=arms[arm]
  const data=selected.rounds[index]
  const ratio=archives.financebench[2].mean_tokens/archives.financebench[1].mean_tokens
  const analyst=t('百事公司 FY2022 的未调整 EBITDA 利润率是多少？','What was PepsiCo’s unadjusted EBITDA margin for FY2022?')
  return <>
    <PageHeading title={t('RAG 探索','RAG Explorer')} description={t('比较同一道金融问答的真实执行，从首次检索追到最终送达。','Compare three real runs of one financial question, from initial search to delivered evidence.')}>
      <Badge tone="accent">{t('真实历史运行','Historical run')}</Badge>
    </PageHeading>
    <SectionNav page="rag-explorer" active={section} label={t('检索主题','RAG topics')} items={[
      ['retrieval',t('真实同题对照','Recorded comparison')],['context',t('查看送达证据','Delivered evidence')],
      ['agentic',t('查询如何改写','How queries changed')],['optimization',t('证据召回研究','Evidence recall study')],['technical',t('合成技术实验台','Synthetic lab')],
    ]}/>
    <section className="question-banner"><div><small>{t('FinanceBench · 金融问答','FinanceBench · financial QA')}</small><h2>{analyst}</h2></div></section>
    <div className="profile-grid">{arms.map((r,i)=><button key={r.arm} type="button" className="profile-card" aria-pressed={i===arm} onClick={()=>{chooseArm(i);chooseRound(0)}}>
      <strong>{names[i]}</strong><span>{r.answerStatus==='abstained'?t('原运行选择不答','Run abstained'):t('原运行提交答案','Run answered')}</span>
      <Badge tone={r.final_verdict==='correct'?'good':'warn'}>{r.final_verdict==='correct'?t('裁定正确','Scored correct'):t('裁定错误','Scored incorrect')}</Badge>
      <span>{r.evidence_page_hits}/{r.evidence_page_total} {t('支持页 ·','support pages ·')} {r.tool_calls} {t('次检索','searches')}</span>
      <span>{number(r.tokens_charged)} tokens · {number(r.latency_seconds,2)} s</span>
      <small>{t('公开 99 题答对','Correct across 99 public questions')} {archives.financebench[i].answer_correct}/99
        {' ('+pct(archives.financebench[i].answer_correct/99)+')'}</small>
    </button>)}</div>
    <div className="evidence-split">
      <p className="callout">{t('第一轮按需检索送达 FY2022 现金流量表中的折旧摊销。第二轮补上利润表中的营收和经营利润。对比之下，固定检索只覆盖了所需的两个支持页之一。','The first round delivered FY2022 depreciation and amortization from the cash flow statement. The second added net revenue and operating profit from the income statement. Fixed retrieval covered only one of those two supporting pages.')}</p>
      <p className="callout">{t('财报人工复核','Independent filing check')} <strong>≈16.5%</strong> · (11,512 + 2,763) ÷ 86,392.
        {' '}{t('模型回答正文未公开。两条基线实际选择不答，追加检索组提交了裁定正确的回答。','The model answer text is unpublished. Both baselines abstained; agentic retrieval submitted a correct answer.')}</p>
    </div>
    {section==='agentic' && <Panel title={t('问题如何收窄到所缺信息','How the query narrowed to missing facts')}>
      <Brief items={record.qa.arms[2].rounds.map((r)=>[t('第 '+r.number+' 轮原查询','Original query '+r.number),r.query])}/>
    </Panel>}
    {section==='context' && <p className="callout">{t('排名进入候选池只是第一步。只有送达证据中的条目进入模型上下文。切换轮次可核对证据位置和实际消耗的字节预算。','A ranked candidate enters the model context only when it is delivered. Switch rounds to compare evidence locations and the actual byte budget.')}</p>}
    {selected.rounds.length===0 ? <Panel title={names[arm]}><p>{t('此配置没有检索，记录为不答。','This profile performed no search and recorded an abstention.')}</p></Panel> : <>
      <div className="method-switch" role="group" aria-label={t('选择检索轮次','Select retrieval round')}>
        {selected.rounds.map((r,i)=><button key={i} className="button" type="button" aria-pressed={i===index} onClick={()=>chooseRound(i)}>{t('第 '+r.number+' 轮','Round '+r.number)}</button>)}
      </div>
      {data && <Round key={arm+':'+index} t={t} round={data} earlier={selected.rounds.slice(0,index)}/>}
    </>}
    <Panel title={t('回到完整实验','Across the full evaluation')} note={t('这道题用于解释检索过程。总体结论来自完整 99 题。','This case illustrates retrieval mechanics. Aggregate results come from all 99 questions.')}>
      <div className="usage-metrics"><Metric label={t('准确率增量','Accuracy gain')} value="+22.2 pp"/>
        <Metric label={t('平均记账 Token 倍率','Mean charged-token ratio')} value={number(ratio,2)+'×'}/>
        <Metric label={t('按需检索完成数','Agentic completions')} value="92/99"/></div>
      <div className="study-sources"><SourceLink url={sourceUrl('qaScores')}>{t('公开逐题裁定','Public item scores')}</SourceLink><SourceLink url={studies.pepsico.filing}>SEC Form 10-K</SourceLink>
        <a className="text-link" href={href('evaluation','qa')}>{t('全文实验、失败与成本','Full results, failures and costs')}</a></div>
    </Panel>
  </>
}

import { useEffect, useState } from 'react'
import { ArrowRight, ExternalLink, Pause, Play } from 'lucide-react'
import { number, pct, type T } from './data'
import { actions, caseQuestion, filing, labels, profiles, record, sourceUrl, statement, type Run } from './execution'
import { Brief, SectionNav, SourceLink } from './product-ui'
import { href } from './routes'
import { Badge, Metric, Panel, Table } from './ui'

const data = record.decision
const report = (t: T) => t('高增长有财务支持，持续性仍待验证。', 'Cash flow supports growth. Its durability is still uncertain.')
const disclosure = (t: T) => t('财报复核与五日方向判断是两个问题。历史交易动作来自 Pilot，财报结论由本站复核。', 'The filing review and the five-session decision address different questions. The action comes from the Pilot; the filing conclusion is an independent review.')

function Facts({ t }: { t: T }) {
  return <div className="facts-grid">
    <SourceLink url={statement('193,737')}><span>{t('数据中心营收', 'Data center revenue')}</span><strong>{t('1,937.37 亿美元', '$193.74bn')}</strong><small>{t('同比 +68.2% · 收入分项', '+68.2% YoY · revenue by market')}</small></SourceLink>
    <SourceLink url={statement('Gross margins decreased to 71.1%')}><span>{t('公司毛利率', 'Company gross margin')}</span><strong>71.1%</strong><small>{t('下降 3.9 个百分点 · 管理层讨论', 'Down 3.9 pts · management discussion')}</small></SourceLink>
    <SourceLink url={statement('Net cash provided by operating activities')}><span>{t('经营活动现金流', 'Operating cash flow')}</span><strong>{t('1,027.18 亿美元', '$102.72bn')}</strong><small>{t('同比 +60.3% · 现金流量表', '+60.3% YoY · cash flow statement')}</small></SourceLink>
  </div>
}

function Risks({ t }: { t: T }) {
  return <div className="risk-note"><strong>{t('风险与不确定性', 'Risks and uncertainty')}</strong>
    <p>{t('两家直接客户分别占营收 22% 和 14%。产品切换及 H20 库存与采购义务相关费用压缩毛利率。单年报表无法确认增长能否延续，也无法支持短期方向判断。', 'Two direct customers accounted for 22% and 14% of revenue. Product transitions and charges related to H20 inventory and purchase obligations weighed on margins. One year of filings cannot establish growth durability or short-term direction.')}</p>
    <SourceLink url={statement('sales to one direct customer represented 22%')}>{t('核对客户集中度披露', 'Check customer concentration')}</SourceLink>
  </div>
}

function ToolTable({ t, run }: { t: T; run: Run }) {
  const names = labels(t)
  return <Table label={t('归档工具记录', 'Archived tool events')} headers={[t('顺序','Order'),t('工具目的','Purpose'),t('状态','Status')]}>
    {run.tools.map((item, i) => <tr key={i}><td>{i+1}</td><td>{names[item.name] ?? item.name}</td>
      <td>{item.status === 'ok' ? t('返回成功','Succeeded') : t('拒绝参数','Arguments rejected')}</td></tr>)}
  </Table>
}

function Roles({ t, run }: { t: T; run: Run }) {
  const gate = run.debate_trace[0]
  const text = t('公开归档未发布角色正文。','The public archive does not include role response text.')
  return <div className="role-cards">
    <details className="detail"><summary>{t('分析师 · 资料是否取回？','Analyst · what was retrieved?')}</summary>
      <ToolTable t={t} run={run}/><p className="muted">{text}</p>
    </details>
    <details className="detail"><summary>{t('看多与看空 · 是否启动？','Bull and bear · did debate run?')}</summary>
      <p>{gate.triggered ? t('归档记录启动了辩论。','Debate was recorded.') : gate.reason === 'disabled'
        ? t('配置未启用辩论。','This profile disables debate.')
        : t('本次未执行。条件门记录为证据已经充足。','Did not run. The gate recorded sufficient evidence.')}</p>
    </details>
    <details className="detail"><summary>{t('决策角色 · 最终动作是什么？','Trader · what action was recorded?')}</summary>
      <p>{actions(t,run.action)} · {run.evidence_ids.length} {t('条归档引用','archived references')}. {t('风控前提议未公开。','The pre-risk proposal is not public.')}</p>
    </details>
    <details className="detail"><summary>{t('引用核验与风险审查','Citation and risk review')}</summary>
      <p>{run.verification.passed ? t('引用核验通过。归档未评估引用是否支持结论。','Citation checks passed. The archive did not assess whether the evidence entailed the conclusion.') : t('引用核验未通过。','Citation checks failed.')}</p>
      <p>{run.risk_veto == null ? t('无风控否决记录。','No risk veto was recorded.') : String(run.risk_veto)}</p>
    </details>
  </div>
}

function Stages({ t, run }: { t: T; run: Run }) {
  const names = [t('收集市场与财务数据','Gather market and financial data'),t('检索相关证据','Retrieve relevant evidence'),
    t('分析机会与风险','Analyze opportunities and risks'),t('审查结论与证据','Review the conclusion and evidence'),t('形成研究报告','Read the research report')]
  const [stage, change] = useState(0)
  const [playing, setPlaying] = useState(false)
  useEffect(() => {
    if (!playing) return
    const timer = window.setTimeout(() => { change(stage+1); if (stage===3) setPlaying(false) }, 6500)
    return () => window.clearTimeout(timer)
  }, [stage,playing])
  const noVeto = run.risk_veto == null ? t('无风控否决记录。','No risk veto was recorded.') : String(run.risk_veto)
  const hasTool = run.tools.some((item) => item.name === 'rag_search')
  const details = [
    [[t('输入','Inputs'), t('截至 2026-03-24 的 NVDA 历史行情及此前公布的财报。','NVDA market snapshot through March 24, 2026, and previously available filings.')],
      [t('实际操作','Recorded operation'), <ToolTable t={t} run={run}/>],
      [t('结果与用途','Result and purpose'), t('从同一输入包复算：五日涨跌 ', 'Recomputed from the frozen input: five-session return ') + pct(data.market.return_5,2) + t('，近 20 个日收益的波动率 ', ', and volatility across the last 20 daily returns ') + pct(data.market.daily_volatility_20,2) + '。']],
    [[t('输入','Inputs'), hasTool ? data.config.fixed_retrieval_query : t('此配置无检索查询。','This profile has no search query.')],
      [t('实际操作','Recorded operation'), hasTool ? t('混合检索、去重、重排序，按预算选择片段。该路径使用固定查询。','Hybrid retrieval, deduplication, reranking and budgeted passage selection. The query is fixed.') : t('未调用检索工具。','No retrieval tool was called.')],
      [t('结果与用途','Result and purpose'), t('归档选中 ', 'The archive records ') + run.rag_count + t(' 条片段。原始候选、分数和送达正文未发布。',' selected passages. The archive does not publish candidate text, scores or delivered excerpts.')]],
    [[t('输入','Inputs'), t('市场信号与可查的财报证据；有经验的配置还可注入成熟的历史记录。','Market signals and eligible financial evidence; memory-enabled profiles can receive settled episodes.')],
      [t('实际记录','Archive record'), <Roles t={t} run={run}/>],
      [t('业务核对','Filing review'), report(t)]],
    [[t('输入','Inputs'), run.evidence_ids.length + t(' 条归档引用。',' archived references.')],
      [t('实际操作','Recorded operation'), t('核对引用是否属于当前案例、已在上下文中并能在截止时点访问。','Check that references are in scope, were exposed, and were available by the cutoff.')],
      [t('结果与用途','Result and purpose'), run.verification.passed ? t('引用检查通过。事实支持关系未评估。','Citation checks passed. Entailment was not assessed.')+' '+noVeto : t('检查未通过。','Checks failed.')]],
    [[t('输入','Inputs'), t('归档终态及独立财报复核。','The archived terminal result and the separate public filing review.')],
      [t('实际操作','Recorded operation'), t('输出五个交易日的方向动作：','Recorded five-session action: ') + actions(t,run.action)],
      [t('结果与用途','Result and purpose'), disclosure(t)]],
  ] as const
  return <section className="study-walk" aria-label={t('五个研究阶段','Five research stages')}>
    <div className="walk-nav"><div className="walk-heading"><h2>{t('研究过程','Research process')}</h2>
      <button className="button" type="button" aria-pressed={playing} onClick={() => {
        if (playing) setPlaying(false)
        else { if (stage===4) change(0); setPlaying(true) }
      }}>{playing?<Pause size={15}/>:<Play size={15}/>} {playing ? t('暂停讲解','Pause walkthrough') : t('自动讲解','Auto walkthrough')}</button></div>
      <ol>{names.map((name,i)=><li key={name}><button type="button" aria-current={i===stage?'step':undefined}
        onClick={()=>{change(i);setPlaying(false)}}>{name}</button></li>)}</ol>
    </div>
    <div className="walk-detail"><h2>{names[stage]}</h2><Brief items={details[stage]}/></div>
  </section>
}

export function DecisionCase({ t, section }: { t: T; section: string }) {
  const [profile, select] = useState(2)
  const names = profiles(t)
  const run = data.runs[profile]
  return <>
    <section className="case-heading">
      <div><p className="eyebrow">NVIDIA · NVDA <Badge tone="accent">{t('真实历史运行','Historical run')}</Badge></p>
        <h1>{caseQuestion(t)}</h1><p>{t('研究日','Research date')} 2026-03-24 · {t('研究截止','Cutoff')} 16:15 ET · {t('五个交易日预测窗口','Five-session decision horizon')}</p></div>
      <label className="field study-picker"><span>{t('历史运行配置','Archived profile')}</span>
        <select value={profile} onChange={(e)=>select(Number(e.currentTarget.value))}>
          {names.map((name,i)=><option key={name} value={i}>{name}</option>)}
        </select>
      </label>
    </section>
    <SectionNav page="agent-playground" active={section} label={t('研究视图','Research views')} items={[
      ['report',t('研究报告','Research report')],['evidence',t('财报证据','Filing evidence')],['comparison',t('配置对照','Compare profiles')],
      ['trace',t('来源与审计','Sources and audit')],['usage',t('运行成本','Run costs')],
    ]}/>
    {section==='report' && <>
      <section className="filing-verdict" aria-label={t('研究结论','Research conclusion')}><div>
        <p className="eyebrow">{t('人工复核 · 财报结论','Public filing review')}</p>
        <h2>{report(t)}</h2>
        <p>{t('历史 Agent 动作','Archived agent action')} <strong>{actions(t,run.action)}</strong> · {names[profile]}</p>
      </div><a className="button" href="#research-stages" onClick={(e)=>{e.preventDefault();document.getElementById('research-stages')?.focus();document.getElementById('research-stages')?.scrollIntoView()}}>
        {t('查看研究过程','Inspect the research process')}<ArrowRight size={16}/></a></section>
      <Facts t={t}/><Risks t={t}/>
      <div id="research-stages" tabIndex={-1}><Stages key={profile} t={t} run={run}/></div>
      <p className="muted">{disclosure(t)} <SourceLink url={sourceUrl('pilotRuns')}>{t('真实运行归档','Historical run archive')}</SourceLink></p>
    </>}
    {section==='evidence' && <Panel title={t('核对研究日期之前的财报','Review filings available by the cutoff')}
      note={t('人工复核 · 可回到 SEC 原文。未把这些表格推断为模型实际看到的片段。','Manually verified. SEC links lead to the original filing. The historical delivered passages are unavailable.')}>
      <Facts t={t}/><Risks t={t}/>
      <p>{t('以下文件确实在历史输入包，归档视图的可用时间为','These documents were in the original packet. Available in the dataset from')} {data.filings[0].eligibleAt}.</p>
      <div className="study-sources">{data.filings.map((x,i)=><SourceLink key={x.url} url={x.url}>{['SEC Form 10-K','SEC Form 8-K',t('季度业绩新闻稿','Earnings release')][i]}</SourceLink>)}</div>
    </Panel>}
    {section==='comparison' && <Panel title={t('同一任务的五个真实运行','Five recorded runs of one task')}>
      <Table label={t('同题配置对照','Matched profiles')} headers={[t('配置','Profile'),t('动作','Action'),t('检索片段','Selected passages'),t('注入经验','Injected episodes'),t('记账 Tokens','Charged tokens'),t('耗时（秒）','Latency (s)')]}>
        {data.runs.map((r,i)=><tr key={r.arm}><td>{names[i]}</td><td>{actions(t,r.action)}</td><td>{r.rag_count}</td><td>{r.memory_ids.length}</td><td>{number(r.tokens)}</td><td>{number(r.latency_seconds,2)}</td></tr>)}
      </Table>
      <p className="callout">{t('最后一组转为观望，但未触发辩论。单个任务和跨配置动作差不足以归因。','The last profile switched to Hold without triggering debate. A one-task comparison does not establish causality.')}</p>
      <Roles t={t} run={run}/>
    </Panel>}
    {section==='trace' && <Panel title={t('可复核的历史执行','Auditable historical execution')}>
      <ToolTable t={t} run={run}/><Roles t={t} run={run}/>
      <div className="study-sources"><SourceLink url={sourceUrl('pilotTask')}>{t('冻结任务','Frozen task')}</SourceLink><SourceLink url={sourceUrl('pilotRuns')}>{t('公开逐题归档','Public run archive')}</SourceLink><SourceLink url={filing}>SEC Form 10-K</SourceLink></div>
      <details className="detail"><summary>{t('开发者详情 · 原始标识及归档字段','Developer details · archived fields and IDs')}</summary>
        <pre>{JSON.stringify({task:data.task,cutoff:data.cutoff,packetSha256:data.packetSha256,config:data.config,run},null,2)}</pre>
      </details>
      <a className="button" href={href('agent-playground','developer-trace')}><ExternalLink size={15}/>{t('打开合成开发者回放','Open synthetic developer playback')}</a>
    </Panel>}
    {section==='usage' && <Panel title={t('选中运行的历史成本','Historical run cost')} note={t('打开本页不会产生模型调用。','Viewing this page incurs no model requests.')}>
      <div className="usage-metrics"><Metric label={t('记账 Tokens','Charged tokens')} value={number(run.tokens)}/><Metric label={t('供应商请求','Provider requests')} value={run.requests}/><Metric label={t('工具事件','Tool events')} value={run.tools.length}/><Metric label={t('耗时（秒）','Elapsed (s)')} value={number(run.latency_seconds,2)}/></div>
      <SourceLink url={sourceUrl('pilotRuns')}>{t('查看原归档','Open the archive')}</SourceLink>
    </Panel>}
  </>
}

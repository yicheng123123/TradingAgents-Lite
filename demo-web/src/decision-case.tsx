import { useEffect, useState } from 'react'
import { ArrowLeft, ArrowRight, ExternalLink, Pause, Play } from 'lucide-react'
import { number, type T } from './data'
import { actions, caseQuestion, filing, labels, profiles, record, sourceUrl, statement, type Run } from './execution'
import { SectionNav, SourceLink } from './product-ui'
import { href } from './routes'
import { Metric, Panel, Table } from './ui'
import { FilingFacts, SourceMark, stageNames, WalkthroughStage } from './walkthrough'

const data = record.decision
const report = (t: T) => t('高增长有财务支持，持续性仍待验证。', 'Cash flow supports growth. Its durability is still uncertain.')
const disclosure = (t: T) => t('财报复核与五日方向判断是两个问题。历史交易动作来自 Pilot，财报结论由本站复核。', 'The filing review and the five-session decision address different questions. The action comes from the Pilot; the filing conclusion is an independent review.')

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
  const last = stageNames.length - 1
  const [stage, change] = useState(0)
  const [playing, setPlaying] = useState(false)
  useEffect(() => {
    if (!playing || stage >= last) return
    const timer = window.setTimeout(() => {
      const next = stage + 1
      change(next)
      if (next === last) setPlaying(false)
    }, 6500)
    return () => window.clearTimeout(timer)
  }, [stage, playing, last])

  function go(next: number) {
    change(next)
    setPlaying(false)
  }

  return <section className="study-walk" aria-label={t('八个研究阶段', 'Eight research stages')}>
    <div className="walk-nav">
      <div className="walk-heading"><h2>{t('研究过程', 'Research process')}</h2>
        <button className="button" type="button" aria-pressed={playing} onClick={() => {
          if (playing) setPlaying(false)
          else { if (stage === last) change(0); setPlaying(true) }
        }}>{playing ? <Pause size={15}/> : <Play size={15}/>} {playing ? t('暂停讲解', 'Pause walkthrough') : t('自动讲解', 'Auto walkthrough')}</button>
      </div>
      <ol>{stageNames.map(([cn, en, technology], i) => <li key={en}>
        <button type="button" aria-current={i === stage ? 'step' : undefined} onClick={() => go(i)}>
          <span className="walk-index" aria-hidden="true">{i + 1}</span>
          <span>{t(cn, en)}<small>{technology}</small></span>
        </button>
      </li>)}</ol>
    </div>
    <div className="walk-detail">
      <div className="walk-toolbar">
        <span className="muted" role="status">{t('阶段', 'Stage')} {stage + 1} / {stageNames.length}</span>
        <div>
          <button className="button" type="button" disabled={stage === 0} onClick={() => go(stage - 1)}><ArrowLeft size={15}/>{t('上一步', 'Previous step')}</button>
          <button className="button" type="button" disabled={stage === last} onClick={() => go(stage + 1)}>{t('下一步', 'Next step')}<ArrowRight size={15}/></button>
        </div>
      </div>
      <h2 id="walk-stage-title">{t(stageNames[stage][0], stageNames[stage][1])}</h2>
      <WalkthroughStage key={stage} stage={stage} t={t} run={run} toolTable={<ToolTable t={t} run={run}/>}/>
    </div>
  </section>
}

export function DecisionCase({ t, section }: { t: T; section: string }) {
  const [profile, select] = useState(2)
  const names = profiles(t)
  const run = data.runs[profile]
  return <>
    <section className="case-heading">
      <div><p className="eyebrow">NVIDIA · NVDA <SourceMark t={t} kind="history"/></p>
        <h1>{caseQuestion(t)}</h1><p>{t('研究日','Research date')} 2026-03-24 · {t('研究截止','Cutoff')} 16:15 ET · {t('五个交易日预测窗口','Five-session decision horizon')}</p></div>
      <label className="field study-picker"><span>{t('历史运行配置','Archived profile')}</span>
        <select value={profile} onChange={(e)=>select(Number(e.currentTarget.value))}>
          {names.map((name,i)=><option key={name} value={i}>{name}</option>)}
        </select>
      </label>
    </section>
    <SectionNav page="agent-playground" active={section} label={t('研究视图','Research views')} items={[
      ['report',t('研究报告','Research report')],['live','Live Mode'],['evidence',t('财报证据','Filing evidence')],['comparison',t('配置对照','Compare profiles')],
      ['trace',t('来源与审计','Sources and audit')],['usage',t('运行成本','Run costs')],
    ]}/>
    {section==='report' && <>
      <section className="filing-verdict" aria-label={t('研究结论','Research conclusion')}><div>
        <p className="eyebrow"><SourceMark t={t} kind="filing"/></p>
        <h2>{report(t)}</h2>
        <p>{t('历史 Agent 动作','Archived agent action')} <strong>{actions(t,run.action)}</strong> · {names[profile]}</p>
      </div><a className="button" href="#research-stages" onClick={(e)=>{e.preventDefault();document.getElementById('research-stages')?.focus();document.getElementById('research-stages')?.scrollIntoView()}}>
        {t('查看研究过程','Inspect the research process')}<ArrowRight size={16}/></a></section>
      <FilingFacts t={t}/><Risks t={t}/>
      <div id="research-stages" tabIndex={-1}><Stages key={profile} t={t} run={run}/></div>
      <p className="muted">{disclosure(t)} <SourceLink url={sourceUrl('pilotRuns')}>{t('真实运行归档','Historical run archive')}</SourceLink></p>
    </>}
    {section==='evidence' && <Panel title={t('核对研究日期之前的财报','Review filings available by the cutoff')}
      note={t('人工复核 · 可回到 SEC 原文。未把这些表格推断为模型实际看到的片段。','Manually verified. SEC links lead to the original filing. The historical delivered passages are unavailable.')}>
      <FilingFacts t={t}/><Risks t={t}/>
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

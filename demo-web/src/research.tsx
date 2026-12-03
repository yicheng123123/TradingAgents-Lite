import { Check, ChevronDown, Circle, CircleAlert, Code2, FileText, Pause, Play, RotateCcw, SkipForward, Wrench } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { caseLabels, mock, number, type T, type TraceEvent } from './data'
import type { Player } from './replay'
import { Brief, SectionNav } from './product-ui'
import { href } from './routes'
import { axis, Badge, Chart, Metric, PageHeading, Panel, Provenance, Source, tooltip } from './ui'

export const topology = ['task', 'pit', 'analyst', 'tools', 'rag', 'report', 'optional', 'trader', 'verifier', 'risk', 'decision']
const titles: Record<string, string> = {
  task: 'Task', pit: 'PIT Preparation', prepare: 'Prepare Context', analyst: 'Analyst', tools: 'Financial Tools',
  rag: 'Optional RAG', report: 'MarketReport', optional: 'Optional Memory / Debate', route: 'D2 Gate',
  bull: 'Bull', bear: 'Bear', adjudicate: 'Conflict Resolution', trader: 'Trader', verifier: 'Verifier',
  risk: 'Risk Manager', decision: 'Decision', timeout: 'Provider Timeout', resume: 'Authorized Resume',
}
const schemaMap: Record<string, keyof typeof mock.schemas> = {
  task: 'task', analyst: 'market_report', trader: 'proposal', risk: 'decision', decision: 'decision',
}
const nodeGroup = (event: TraceEvent) => {
  if (event.tool === 'rag_search') return 'rag'
  if (['route', 'bull', 'bear', 'adjudicate'].includes(event.node) || event.output.memory_trace) return 'optional'
  return event.node
}
const titleFor = (event: TraceEvent) => event.tool === 'rag_search' ? 'RAG · rag_search'
  : event.tool ? event.tool : titles[event.node] ?? event.node

type ReplayProps = Player & { t: T }

function Controls({ t, replay, step, playing, run, pause, forward, reset }: ReplayProps) {
  const done = step === replay.events.length
  return <div className="playback">
    <div className="playback-buttons">
      <button type="button" className="button primary" disabled={playing} onClick={run}><Play size={15}/>{t('播放事件', 'Play events')}</button>
      <button type="button" className="button" disabled={!playing} onClick={pause}><Pause size={15}/>{t('暂停', 'Pause')}</button>
      <button type="button" className="button" disabled={done} onClick={forward}><SkipForward size={15}/>{t('步进', 'Step Forward')}</button>
      <button type="button" className="button" onClick={reset}><RotateCcw size={15}/>{t('重置', 'Reset')}</button>
    </div>
    <span className="progress-readout" aria-live="polite">{step} / {replay.events.length}</span>
    <progress value={step} max={replay.events.length} aria-label={t('回放进度', 'Replay progress')}/>
  </div>
}

function Timeline({ t, replay, selected, step, setSelected }: ReplayProps) {
  return <ol className="timeline">
    {replay.events.map((event, index) => {
      const visible = index < step
      const Icon = visible ? event.error ? CircleAlert : Check : Circle
      return <li key={index}>
        <button type="button" onClick={() => setSelected(index)} className={selected === index ? 'selected' : ''}
          aria-current={selected === index ? 'step' : undefined}>
          <span className={'timemark ' + (visible ? event.error ? 'bad' : 'good' : '')}><Icon size={13}/></span>
          <span className="timeline-label"><strong>{titleFor(event)}</strong><small>{visible
            ? event.error ?? (event.kind === 'tool' ? t('工具调用', 'Tool call') : t('已记录', 'Recorded'))
            : t('待执行', 'Pending')}</small></span>
          {visible && event.latencyMs != null && <span className="timeline-time">{number(event.latencyMs, 2)} ms</span>}
        </button>
      </li>
    })}
  </ol>
}

function DataView({ label, data }: { label: string; data: Record<string, unknown> | undefined }) {
  return <details className="detail"><summary>{label}<ChevronDown size={14}/></summary>
    <pre>{JSON.stringify(data ?? {}, null, 2)}</pre>
  </details>
}

function textField(record: unknown, key: string) {
  if (!record || typeof record !== 'object') return undefined
  const value = (record as Record<string, unknown>)[key]
  return typeof value === 'string' ? value : undefined
}

function summary(event: TraceEvent, t: T): string {
  if (event.error) return event.error
  if (event.tool) return t('工具返回项数：', 'Tool returned items: ') + (event.output.items ?? '—')
  const report = textField(event.output.report, 'view')
  const proposal = textField(event.output.proposal, 'rationale')
  if (report || proposal) return (report ?? proposal)!
  switch (event.node) {
    case 'task': return t('绑定研究标的和决策日。', 'Bind the subject and decision date.')
    case 'pit': return t('核对可用数据截止时间。', 'Check the availability cutoff.')
    case 'prepare': return t('将可用数据整理为角色输入。', 'Prepare eligible inputs for the analyst.')
    case 'analyst': return t('分析公开输入并决定是否请求工具。', 'Inspect the eligible inputs and request tools when needed.')
    case 'tools': return t('将经过校验的工具结果附加到状态。', 'Append validated tool results to state.')
    case 'route': return t('检查是否需要可选辩论。', 'Check whether optional debate is needed.')
    case 'bull': return t('生成看多论点。', 'Make the bull case.')
    case 'bear': return t('生成看空论点。', 'Make the bear case.')
    case 'adjudicate': return t('整理双方意见供 Trader 使用。', 'Reconcile the arguments for the trader.')
    case 'verifier': return t('检查引用身份、访问范围和可用时间。', 'Check citation identity, scope and availability.')
    case 'risk': return t('按风险规则审查交易提议。', 'Apply the risk rules to the proposal.')
    case 'decision': return String(event.output.action ?? '') + ' · ' + String(event.output.rationale ?? '')
    case 'resume': return t('保留失败终态，核对账本后允许继续未启动实例。', 'Preserve failed terminals and reconcile the ledger before resuming unstarted instances.')
    default: return t('记录工作流状态更新。', 'Record a workflow state update.')
  }
}

function Inspector({ t, replay, step, selected, scenario }: ReplayProps) {
  const event = replay.events[selected]
  const visible = step > selected
  const key = schemaMap[event?.node ?? '']
  const recovered = visible ? event.output.provider_attempts : undefined
  return <Panel title={t('执行详情', 'Execution inspector')} note={event ? titleFor(event) : t('选择事件', 'Select an event')}
    action={<Code2 aria-hidden size={18} className="muted"/>}>
    {!visible && <p className="callout">{t('运行到此事件后显示输入、输出和状态。', 'Play to this event to reveal recorded input, output and state.')}</p>}
    {visible && <div className="inspector">
      <div className="tags">
        <Badge tone={event.error ? 'bad' : 'good'}>{event.error ? t('失败', 'Failed') : t('完成', 'Recorded')}</Badge>
        {event.tool && <Badge><Wrench size={13}/>{event.tool}</Badge>}
        {event.recovery !== 'not_needed' && <Badge tone="warn">{event.recovery}</Badge>}
      </div>
      <div className="inspector-metrics"><Metric label={t('耗时', 'Latency')} value={event.latencyMs == null ? '—' : number(event.latencyMs, 2) + ' ms'}/>
        <Metric label={scenario === 'archived' ? t('供应商 Token', 'Provider tokens') : 'Mock tokens'} value={number(event.tokens)}/></div>
      <p className={'callout ' + (event.error ? 'danger' : '')}>{summary(event, t)}</p>
      {Array.isArray(recovered) && recovered.some((item) => item.structured_repair) && <p className="callout">
        {t('Mock 本次执行触发了结构化修复，并保留原始调用记录。', 'The Mock run triggered a structured repair and retained the original attempt record.')}
      </p>}
      {event.evidenceIds.length > 0 && <div className="evidence-ids"><h3>Evidence IDs</h3>{event.evidenceIds.map((id) => <code key={id}>{id}</code>)}</div>}
      <details className="detail developer-details"><summary>{t('开发者详情', 'Developer Details')}<ChevronDown size={15}/></summary>
        <DataView label={t('输入及工具参数', 'Input and tool parameters')} data={event.input}/>
        <DataView label={t('结构化输出', 'Output')} data={event.output}/>
        <DataView label={t('工作流状态', 'State')} data={event.state}/>
        {key && <DataView label="JSON Schema" data={mock.schemas[key]}/>}
      </details>
    </div>}
    <Source id={scenario === 'archived' ? 'timeouts' : 'mock'} t={t}/>
  </Panel>
}


function Prices({ t, scenario }: { t: T; scenario: Player['scenario'] }) {
  return <Panel title={t('案例行情', 'Case prices')} note={t('DEMO · 合成收盘价 · 截止 2024-02-01', 'DEMO · synthetic close · cutoff 2024-02-01')}>
    <Chart label={t('合成收盘价', 'Synthetic closing prices')}><ResponsiveContainer width="100%" height="100%">
      <LineChart data={scenario === 'pit' ? mock.prices.slice(0, -1) : mock.prices} margin={{ right: 18, top: 9, bottom: 0, left: 0 }}>
        <CartesianGrid vertical={false} stroke="var(--border)" strokeDasharray="3 5"/>
        <XAxis dataKey="date" tick={axis} minTickGap={32} tickFormatter={(d) => d.slice(5)} axisLine={false} tickLine={false}/>
        <YAxis width={38} tick={axis} domain={['dataMin - 1', 'dataMax + 1']} axisLine={false} tickLine={false}/>
        <Tooltip contentStyle={tooltip}/><Line dataKey="close" type="linear" dot={false} isAnimationActive={false} stroke="var(--accent)" strokeWidth={2.4}/>
      </LineChart></ResponsiveContainer></Chart>
  </Panel>
}

function Trace(props: ReplayProps) {
  const { t, replay, scenario, setSelected } = props
  const [module, setModule] = useState<string | null>(null)
  const moduleIndex = (node: string) => replay.events.findIndex((event) => nodeGroup(event) === node
    || (node === 'report' && event.output.report !== undefined) || (node === 'trader' && event.node === 'trader'))
  return <>
    {scenario !== 'archived' && <details className="logical-map">
      <summary>{t('逻辑工作流与可选分支', 'Logical workflow and optional branches')}<ChevronDown size={15}/></summary>
      <p>{t('逻辑结构示意。时间轴以真实导出顺序为准，固定检索在此案例中可以预取。', 'Logical diagram. The timeline follows export order, including any fixed-query prefetch.')}</p>
      <div className="node-flow">{topology.map((node) => <button key={node} type="button" className={'button ' + (module === node ? 'active' : '')}
        onClick={() => { setModule(node); const index = moduleIndex(node); if (index >= 0) setSelected(index) }}>{titles[node]}</button>)}</div>
      {module && <p>{titles[module]} · {moduleIndex(module) >= 0 ? t('见此阶段对应的原始时间轴事件。', 'See the related recorded event in the timeline.') : t('该案例没有执行此阶段。', 'This stage did not execute in the selected case.')}</p>}
      {scenario === 'debate' && <div className="node-flow">{['route', 'bull', 'bear', 'adjudicate', 'trader'].map((node) =>
        <button key={node} type="button" className="button" onClick={() => setSelected(replay.events.findIndex((event) => event.node === node))}>{titles[node]}</button>)}</div>}
    </details>}
    <div className="workspace">
      <Panel title={t('事件时间轴', 'Execution timeline')} note={t('按运行记录顺序列出 · 点击事件检查详情', 'Recorded order · Select an event to inspect it')}><Timeline {...props}/></Panel>
      <Inspector {...props}/>
    </div>
  </>
}

export function Playground({ t, player, section, changeSection }: {
  t: T; player: Player; section: string; changeSection: (section: string) => void
}) {
  const { replay, scenario, step, playing } = player
  const props = { ...player, t }
  const [focused, setFocused] = useState<string | null>(null)
  const evidenceDetail = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (section === 'evidence' && focused) evidenceDetail.current?.focus()
  }, [section, focused])
  const archived = scenario === 'archived'
  const done = step === replay.events.length
  const events = replay.events.slice(0, step)
  const task = replay.events[0].output
  const last = events.at(-1)
  const report = events.find((event) => event.output.report)
  const verifier = events.find((event) => event.output.verification)?.output.verification
  const verification = verifier && typeof verifier === 'object' ? verifier as Record<string, unknown> : undefined
  const cited = Array.isArray(last?.output.evidence_ids) ? last.output.evidence_ids as string[] : []
  const shownEvidence = Object.entries(replay.evidence).filter(([id]) =>
    events.some((event) => event.evidenceIds.includes(id)))
  const tagged = [...new Set([...cited, ...shownEvidence.map(([id]) => id)])]
  const evidence = shownEvidence.find(([id]) => id === focused) ?? shownEvidence[0]
  const pit = events.find((event) => event.node === 'pit')
  const numberReadout = done ? number(replay.tokens) : number(events.reduce((n, event) => n + (event.tokens ?? 0), 0))
  const labels = caseLabels(t)
  const goal = archived ? t('检查供应商超时与批次恢复。', 'Inspect provider timeouts and batch continuation.')
    : scenario === 'pit' ? t('确认未来数据会被拒绝。', 'Check that future data is rejected.')
      : t('基于截止时点内的市场与证据执行一次研究。', 'Review the market and evidence available by the cutoff.')
  const openEvidence = (id: string) => { setFocused(id); changeSection('evidence') }

  return <>
    <PageHeading title={t('开发者回放', 'Developer playback')} description={t('按记录顺序展开事件。播放间隔只控制界面节奏，耗时和用量沿用记录。', 'Inspect events in their recorded order. Playback pacing is illustrative; measured timing and usage come from the record.')}>
      <Provenance synthetic={!archived} t={t} replay/>
    </PageHeading>
    <div><a className="text-link" href={href('agent-playground', 'report')}>{t('返回公开研究案例', 'Return to the public research case')}</a></div>
    <section className="task-sheet" aria-label={t('研究任务', 'Research task')}>
      <div className="task-header"><div><span className="eyebrow">Recorded Demo</span><h2>{t('研究任务', 'Research task')}</h2></div>
        <span className="muted">{t('实时后端未接入', 'Live Agent unavailable')}</span></div>
      <div className="task-grid">
        <label className="field">{t('预设案例', 'Demo case')}<select value={scenario} onChange={(e) => {
          setFocused(null); player.selectCase(e.currentTarget.value as Player['scenario'])
        }}>{Object.entries(labels).map(([id, label]) => <option key={id} value={id}>{label}</option>)}</select></label>
        <Brief items={[[t('股票代码', 'Ticker'), String(task.symbol ?? '—')], [t('研究日期', 'Research date'), String(task.decision_date ?? '—')], [t('Agent 配置', 'Agent profile'), labels[scenario]]]}/>
      </div>
      <p className="task-goal"><strong>{t('研究目标', 'Research goal')}</strong> {goal}</p>
      <Controls {...props}/>
    </section>
    <SectionNav page="agent-playground" prefix="developer-" active={section} label={t('运行结果', 'Run results')} items={[
      ['report', t('研究报告', 'Report')], ['evidence', t('证据', 'Evidence')], ['trace', t('执行轨迹', 'Trace')], ['usage', t('资源用量', 'Usage')],
    ]}/>
    {section === 'report' && <div className="stack">
      {!done ? <section className="report-hero pending"><FileText size={23}/><div>
        <h2>{playing ? t('正在回放研究任务', 'Replaying research') : step ? t('回放已暂停', 'Replay paused') : t('从研究任务开始', 'Start with the research task')}</h2>
        <p>{last ? titleFor(last) + ' · ' + summary(last, t) : t('点击「播放事件」查看已录制的技术示例。', 'Play events to inspect the recorded technical example.')}</p>
      </div></section> : <>
        <section className="report-hero" aria-label={t('研究结论', 'Research conclusion')}>
          <div><p className="eyebrow">{t('研究结论', 'Research conclusion')}</p><h2>{replay.decision}</h2>
            <p>{archived ? t('两次供应商超时均被封存为失败。恢复授权只覆盖未启动的任务。', 'Two provider timeouts remained terminal failures. Authorization covered only unstarted cases.')
              : String(last?.output.rationale ?? last?.error ?? t('此案例未导出决策理由。', 'No rationale was exported for this case.'))}</p>
        <div className="decision-citations"><h3>{t('关键证据', 'Key evidence')}</h3>
          {tagged.length ? <div className="citation-list">{tagged.map((id) => <button key={id} className="button" type="button" onClick={() => openEvidence(id)}><code>{id}</code></button>)}</div>
            : <p className="muted">{t('此回放未公开证据正文。', 'No evidence text is published for this replay.')}</p>}
        </div>
          </div>
          <Badge tone={replay.decision === 'BUY' ? 'good' : 'warn'}>{t('案例终态', 'Case terminal')}</Badge>
        </section>
        {!archived && <div className="overview-grid">
          <Panel title={t('市场与基本面', 'Market & fundamentals')} note={t('使用回放导出的记录', 'From the replay export')}>
            <p>{textField(report?.output.report, 'view') ?? t('未生成市场分析。', 'No market analysis was recorded.')}</p>
            <p className="muted">{t('未导出独立的基本面报告或估值。', 'No separate fundamentals report or valuation was exported.')}</p>
          </Panel>
          <Panel title={t('验证与风险', 'Verification & risk')}>
            <p>{verification ? (verification.passed ? t('引用校验通过。', 'Citation verification passed.') : t('引用校验未通过。', 'Citation verification did not pass.'))
              : t('没有到达验证阶段。', 'The verifier was not reached.')}</p>
            {verification && <p className="muted">{t('引用能否支持具体结论未在此回放中评测。', 'This replay does not evaluate whether citations entail the conclusion.')}</p>}
            {last?.node === 'decision' && <p>{last.output.risk_veto == null ? t('未记录风险否决。', 'No risk veto recorded.') : String(last.output.risk_veto)}</p>}
            {pit?.error && <p className="callout danger">{String(pit.output.availableAt)} {t('晚于', 'is after')} {String(pit.output.cutoff)}</p>}
          </Panel>
        </div>}

      </>}
      {!archived && <details className="logical-map"><summary>{t('查看案例行情', 'View case prices')}<ChevronDown size={15}/></summary><Prices t={t} scenario={scenario}/></details>}
    </div>}
    {section === 'evidence' && <div className="workspace">
      <Panel title={t('已公开证据', 'Published evidence')} note={t('只显示已经在回放中出现的证据', 'Only evidence revealed by playback')}>
        {shownEvidence.length ? <div className="citation-list">{shownEvidence.map(([id]) =>
          <button type="button" key={id} className="button" aria-pressed={id === evidence?.[0]} onClick={() => setFocused(id)}><code>{id}</code></button>)}</div>
          : <p>{t('当前回放进度没有可显示的证据。', 'No evidence is visible at this playback step.')}</p>}
      </Panel>
      <div ref={evidenceDetail} tabIndex={-1} className="evidence-focus"><Panel title={t('证据原文与时点', 'Evidence text and cutoff')} note={evidence?.[0]}>
        {evidence && <p className="quote" lang="en">{evidence[1]}</p>}
        {pit?.output.cutoff != null && <p>{t('任务截止时间：', 'Task cutoff: ')}<code>{String(pit.output.cutoff)}</code></p>}
        {pit?.error && <p className="callout danger">{pit.error} · {String(pit.output.availableAt)}</p>}
        {evidence && <p className="muted">{t('来源为 Mock 导出。未提供独立发表时间时，不补填。', 'Source: Mock export. A separate publication timestamp was not provided.')}</p>}
        <Source id={archived ? 'timeouts' : 'mock'} t={t}/>
      </Panel>
      </div>
    </div>}
    {section === 'trace' && <Trace key={scenario} {...props}/>}
    {section === 'usage' && <Panel title={t('运行资源', 'Run resources')} note={t('用量随着同一回放进度更新。', 'Usage follows the same playback cursor.')}>
      <div className="usage-metrics">
        <Metric label={archived ? t('供应商实际 Token', 'Actual provider tokens') : t('Mock 记账 Token', 'Mock tokens charged')} value={archived ? t('未知', 'Unknown') : numberReadout}/>
        <Metric label={t('工具调用', 'Tool calls')} value={done ? number(replay.tools) : number(events.filter((event) => event.kind === 'tool').length)}/>
        <Metric label={t('已记录运行耗时', 'Recorded run latency')} value={done && replay.latencyMs != null ? number(replay.latencyMs, 2) + ' ms' : '—'}/>
        <Metric label={t('本次浏览器 API 请求', 'Provider requests from browser')} value="0"/>
      </div>
      {!archived && <p className="callout">{t('单次案例预算上限未包含在回放导出中。', 'The replay export does not include the case budget ceiling.')} <a className="text-link" href="#/agent-engineering/reliability">{t('查看预算原子预留示例', 'Inspect the reservation example')}</a></p>}
      {archived && <p className="callout">{t('保守记账（非供应商确认用量）：', 'Conservative accounting (unconfirmed provider usage): ')}
        {number(events.reduce((sum, event) => sum + (Number(event.output.conservativeCharge) || 0), 0))} tokens</p>}
      <p className="muted">{t('预算按记录的使用口径展示，回放不会产生新的费用；未知值保留为未知。', 'Usage follows the source accounting. Playback incurs no new costs and leaves missing values unknown.')}</p>
      <Source id={archived ? 'timeouts' : 'mock'} t={t}/>
    </Panel>}
  </>
}

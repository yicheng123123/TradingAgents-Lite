import { ArrowRight, Check, ChevronDown, Circle, CircleAlert, Code2, FileText, Pause, Play, RotateCcw, SkipForward, Timer, Wrench } from 'lucide-react'
import { useState } from 'react'
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { mock, number, type CaseKey, type Replay, type T, type TraceEvent } from './data'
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

type ReplayProps = {
  t: T; scenario: CaseKey; replay: Replay; step: number; playing: boolean; selected: number;
  setSelected: (step: number) => void; run: () => void; pause: () => void; forward: () => void; reset: () => void;
}

function Controls({ t, replay, step, playing, run, pause, forward, reset }: ReplayProps) {
  const done = step === replay.events.length
  return <div className="playback">
    <div className="playback-buttons">
      <button type="button" className="button primary" disabled={playing} onClick={run}><Play size={15}/>{t('运行演示', 'Run Demo')}</button>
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
      {event.error && <p className="callout danger">{event.error}</p>}
      {Array.isArray(recovered) && recovered.some((item) => item.structured_repair) && <p className="callout">
        {t('Mock 本次执行触发了结构化修复，并保留原始调用记录。', 'The Mock run triggered a structured repair and retained the original attempt record.')}
      </p>}
      {event.evidenceIds.length > 0 && <div className="evidence-ids"><h3>Evidence IDs</h3>{event.evidenceIds.map((id) => <code key={id}>{id}</code>)}</div>}
      <DataView label={t('输入摘要', 'Input')} data={event.input}/>
      <DataView label={t('结构化输出', 'Output')} data={event.output}/>
      <DataView label={t('工作流状态', 'State')} data={event.state}/>
    </div>}
    {key && <DataView label="JSON Schema" data={mock.schemas[key]}/>}
    <Source id={scenario === 'archived' ? 'timeouts' : 'mock'} t={t}/>
  </Panel>
}

export function Research(props: ReplayProps & { trace: boolean }) {
  const { t, scenario, replay, step, selected, setSelected, trace } = props
  const [module, setModule] = useState<string | null>(null)
  const archived = scenario === 'archived'
  const done = step === replay.events.length
  const moduleEvent = module !== null && (replay.events.find((event) => nodeGroup(event) === module
    || (module === 'report' && event.output.report !== undefined)
    || (module === 'trader' && event.node === 'trader')))
  return <>
    <PageHeading title={trace ? t('执行轨迹', 'Agent Trace') : t('研究工作区', 'Research workspace')}
      description={trace ? t('选择节点检查状态、引用和结构化输出。时间轴保留原始顺序。', 'Inspect node state, citations and structured output. The timeline preserves execution order.')
        : t('运行所选案例并查看独立时点、证据、决策和资源记录。', 'Replay the selected case and inspect its cutoff, evidence, decision and resource usage.')}>
      <Provenance synthetic={!archived} t={t} replay />
    </PageHeading>
    <Controls {...props}/>
    {trace && !archived && <Panel title={t('工作流拓扑', 'Workflow topology')} note={t('逻辑阶段图。S3 固定查询在实际轨迹中预取，Analyst 和工具也可能交替执行。', 'Logical stages. S3 prefetches on the recorded path, and Analyst and tools can alternate.')}>
      <div className="node-flow">{topology.map((node) => <button key={node} type="button"
        className={'button ' + (module === node ? 'active' : '')} onClick={() => {
          setModule(node)
          const index = replay.events.findIndex((event) => nodeGroup(event) === node
            || (node === 'report' && event.output.report !== undefined)
            || (node === 'trader' && event.node === 'trader'))
          if (index >= 0) setSelected(index)
        }}>{titles[node]}</button>)}</div>
      {module && <p className="muted">{titles[module]} · {moduleEvent ? t('见此阶段对应的原始时间轴事件。', 'See the related recorded event in the timeline.')
        : t('该案例没有执行此阶段。', 'This stage did not execute in the selected case.')}</p>}
      {scenario === 'debate' && <div className="node-flow debate-branch">{['route', 'bull', 'bear', 'adjudicate', 'trader'].map((node) =>
        <button key={node} type="button" className="button" onClick={() => {
          setModule(null)
          setSelected(replay.events.findIndex((event) => event.node === node))
        }}>{titles[node]}</button>)}</div>}
    </Panel>}
    {!trace && <div className="overview-metrics replay-metrics">
      <div className="metric-card"><Metric label={t('最终决策', 'Final decision')} value={done ? replay.decision : '—'}
        note={archived ? t('真实失败终态', 'Archived terminal failures') : t('现有 Python 工作流 · Mock', 'Existing Python graph · Mock')} color={done && replay.decision === 'BUY' ? 'good' : undefined}/></div>
      <div className="metric-card"><Metric label={archived ? t('供应商 Token', 'Provider tokens') : t('Mock 记账 Token', 'Mock tokens charged')}
        value={done ? number(replay.tokens) : '—'} note={archived ? t('真实用量未知', 'Actual usage unknown') : t('演示实例实际模型用量为零', 'Zero real model usage in the demo')}/></div>
      <div className="metric-card"><Metric label={t('本地生成耗时', 'Local generation time')} value={done && replay.latencyMs != null ? number(replay.latencyMs, 2) + ' ms' : '—'}
        note={done && replay.tools != null ? t('工具调用 ', 'Tool calls ') + replay.tools : t('未记录时显示为 —', 'Unrecorded values display as —')}/></div>
    </div>}
    <div className="workspace">
      <div className="stack">
        {!archived && !trace && <Panel title={t('案例行情', 'Case prices')} note={t('DEMO · 合成收盘价 · 决策截止 2024-02-01', 'DEMO · synthetic close · decision cutoff 2024-02-01')}>
          <Chart label={t('合成收盘价', 'Synthetic closing prices')}><ResponsiveContainer width="100%" height="100%">
            <LineChart data={scenario === 'pit' ? mock.prices.slice(0, -1) : mock.prices} margin={{ right: 18, top: 9, bottom: 0, left: 0 }}>
              <CartesianGrid vertical={false} stroke="var(--border)" strokeDasharray="3 5"/>
              <XAxis dataKey="date" tick={axis} minTickGap={32} tickFormatter={(d) => d.slice(5)} axisLine={false} tickLine={false}/>
              <YAxis width={38} tick={axis} domain={['dataMin - 1', 'dataMax + 1']} axisLine={false} tickLine={false}/>
              <Tooltip contentStyle={tooltip}/><Line dataKey="close" type="linear" dot={false} isAnimationActive={false} stroke="var(--accent)" strokeWidth={2.4}/>
            </LineChart>
          </ResponsiveContainer></Chart>
        </Panel>}
        <Panel title={t('事件时间轴', 'Execution timeline')} note={archived ? t('公开审计摘要 · 两条终态及恢复授权', 'Public audit extract · two terminals and resume authorization') : t('按 Python 执行与审计发出顺序排列', 'Python execution and audit-emission order')}
          action={<Timer size={18} className="muted"/>}>
          <Timeline {...props} selected={selected}/>
        </Panel>
      </div>
      <div className="stack">
        <Inspector {...props}/>
        {!trace && <Panel title={t('证据与决策', 'Evidence and decision')} action={<FileText size={18} className="muted"/>}>
          {!done ? <p className="muted">{t('完成回放后显示决策和已记录的证据。', 'Complete playback to see the decision and recorded evidence.')}</p>
            : <>
              <div className="decision-copy"><Badge tone={replay.decision === 'BUY' ? 'good' : 'warn'}>{replay.decision}</Badge>
                {replay.events.at(-1)?.output.rationale != null && <p>{String(replay.events.at(-1)?.output.rationale)}</p>}
              </div>
              {Object.entries(replay.evidence).map(([id, snippet]) => <div className="evidence-item" key={id}><code>{id}</code><p>{snippet}</p></div>)}
              {Object.keys(replay.evidence).length === 0 && <p className="muted">{t('此回放未公开证据正文。', 'No evidence text is published for this replay.')}</p>}
            </>}
          <a href={archived ? '#/harness' : '#/trace'} className="text-link">{archived ? t('查看恢复协议', 'Open recovery protocol') : t('检查完整轨迹', 'Inspect trace')}<ArrowRight size={15}/></a>
        </Panel>}
      </div>
    </div>
  </>
}

import { useCallback, useEffect, useState } from 'react'
import { Activity, ArrowUpRight, Play, Square } from 'lucide-react'
import { type T } from './data'
import { api, finished, LiveError, readEvents, type Capability, type Evidence, type LiveEvent, type Result, type Retrieval, type Task } from './live-client'
import { href } from './routes'
import { Badge, Metric, PageHeading, Panel } from './ui'
import './live.css'

type Mode = Retrieval | 'basic'
const modes: Mode[] = ['quality_v8', 'fast_s3', 'basic']
const labels: Record<Mode, string> = { quality_v8: 'Quality · V8 LoRA', fast_s3: 'Fast · S3/C1', basic: 'Mock · Basic' }

function errorCode(error: unknown) {
  return error instanceof LiveError ? error.code : 'live_unavailable'
}

function EvidenceList({ evidence, t }: { evidence: Evidence[]; t: T }) {
  return <ol className="live-evidence">{evidence.map((row) => <li key={row.id}>
    {row.source_url?.startsWith('https://')
      ? <a className="text-link" target="_blank" rel="noreferrer" href={row.source_url}>
          {row.document_id ?? row.id} {row.page == null ? '' : '· p. ' + (row.page + 1)} <ArrowUpRight size={12}/>
        </a>
      : <span>{row.page == null ? t('历史行情指标', 'Point in time market indicators') : row.id}</span>}
  </li>)}</ol>
}

function LiveTrace({ events, t }: { events: LiveEvent[]; t: T }) {
  const recent = (type: string) => [...events].reverse().find((event) => event.type === type)?.payload
  const candidates = recent('retrieval_candidates_ready')
  const rerank = recent('reranking_completed')
  const delivery = recent('retrieval_completed')
  const usage = recent('token_usage')
  return <>
    {(candidates || rerank || delivery || usage) && <div className="live-metrics">
      {candidates && <>
        <Metric label="BM25" value={String(candidates.bm25_count ?? '—')}/>
        <Metric label="Dense" value={String(candidates.dense_count ?? '—')}/>
        <Metric label={t('页级池', 'Page pool')} value={String(candidates.page_pool_count ?? '—')}/>
      </>}
      {rerank && <Metric label={t('重排耗时', 'Reranking')} value={(Number(rerank.rerank_ms)/1000).toFixed(2)+'s'}
        note={[rerank.reranker_name,rerank.adapter_version].filter(Boolean).join(' · ')}/>}
      {delivery && <Metric label="C1" value={String(delivery.context_bytes)+' B'} note={t('已交付片段 ', 'Delivered passages ')+String(delivery.delivered_count)}/>}
      {usage && <Metric label={t('真实模型 Tokens', 'Real provider tokens')} value={String(usage.charged_tokens ?? 0)}
        note={'Mock calls: '+String(usage.mock_calls ?? 0)}/>}
    </div>}
    {Array.isArray(rerank?.top_evidence) && <div><h3>{t('排序证据 Top-5','Top-5 ranked evidence')}</h3>
      <EvidenceList evidence={rerank.top_evidence as Evidence[]} t={t}/></div>}
    <ol className="live-events" aria-label={t('执行事件','Execution events')}>
      {events.map((event) => <li key={event.seq}>
        <span>#{event.seq}</span><code>{event.type}</code>
        <span>{String(event.payload.node ?? event.payload.tool ?? event.payload.error_code ?? '')}</span>
      </li>)}
    </ol>
  </>
}

function RunView({ task, token, t, onCancel, onFinished }: { task: Task; token: string; t: T; onCancel: () => Promise<void>; onFinished: () => Promise<void> }) {
  const [events, setEvents] = useState<LiveEvent[]>([])
  const [status, setStatus] = useState(task.status)
  const [stream, setStream] = useState('connecting')
  const [result, setResult] = useState<Result | null>(null)
  const [problem, setProblem] = useState(task.error?.code ?? '')
  const id = task.id
  useEffect(() => {
    const controller = new AbortController()
    let cursor = 0
    let settled = false
    let retries = 0
    let timer: ReturnType<typeof setTimeout> | undefined
    async function connect() {
      if (controller.signal.aborted) return
      try {
        await readEvents(id, token, cursor, controller.signal, () => setStream('connected'), (event) => {
          if (event.seq <= cursor) return
          if (event.seq !== cursor+1) throw new Error('event_gap')
          cursor = event.seq
          retries = 0
          setEvents((current) => [...current,event])
          if (event.type === 'task_started') setStatus('RUNNING')
          if (event.type === 'task_retry_scheduled') setStatus('QUEUED')
          if (event.type === 'cancel_requested') setStatus('CANCEL_REQUESTED')
          if (event.type === 'task_completed') { setStatus('SUCCEEDED'); settled = true }
          if (event.type === 'task_failed') {
            setStatus('FAILED'); setProblem(String(event.payload.error_code ?? 'execution_failed')); settled = true
          }
          if (event.type === 'task_cancelled') { setStatus('CANCELLED'); settled = true }
        })
        if (!settled) {
          const latest = await api<Task>('/tasks/'+id,token,{signal:controller.signal})
          setStatus(latest.status)
          settled = finished(latest.status)
        }
        if (settled) {
          setStream('complete')
          const latest = await api<Task>('/tasks/'+id,token,{signal:controller.signal})
          if (latest.status === 'SUCCEEDED') {
            setResult(await api<Result>('/tasks/'+id+'/result',token,{signal:controller.signal}))
          } else if (latest.error) setProblem(latest.error.code)
          await onFinished().catch(() => {})
          return
        }
      } catch (error) {
        if (controller.signal.aborted) return
        if (error instanceof LiveError && [401,403,404,409,422].includes(error.status)) {
          setProblem(error.code); setStream('unavailable'); return
        }
      }
      if (!controller.signal.aborted) {
        setStream('reconnecting')
        timer = setTimeout(() => void connect(), Math.min(1000 * 2**retries++, 10000))
      }
    }
    void connect()
    return () => { controller.abort(); if (timer) clearTimeout(timer) }
  }, [id,token,onFinished])
  return <Panel title={t('执行时间线','Execution timeline')} note={task.config_id}
    action={<div className="live-status"><Badge tone={status === 'FAILED' ? 'warn' : 'accent'}>{status}</Badge>
      {!finished(status) && <button type="button" className="button" disabled={status==='CANCEL_REQUESTED'} onClick={() => {
        void onCancel().catch((exc:unknown) => setProblem(errorCode(exc)))
      }}><Square size={14}/>{t('取消任务','Cancel task')}</button>}</div>}>
    <p className="muted" role="status">{({
      connecting:t('正在连接事件流','Connecting to the event stream'),
      connected:t('事件流已连接','Event stream connected'),
      reconnecting:t('已断线，正在续传','Disconnected. Reconnecting from the last event.'),
      unavailable:t('事件流不可用','Event stream unavailable'),
      complete:t('事件流已结束','Event stream complete'),
    })[stream]}</p>
    {problem && <p role="alert" className="risk-note">{problem}</p>}
    <LiveTrace t={t} events={events}/>
    {result && <div className="live-result"><h3>{t('Mock 决策结果','Mock decision result')} · {result.decision.action.toUpperCase()}</h3>
      <p>{result.decision.rationale}</p><EvidenceList t={t} evidence={result.citations}/></div>}
  </Panel>
}

export function Live({ t }: { t: T }) {
  const [input, setInput] = useState('')
  const [token, setToken] = useState('')
  const [capability, setCapability] = useState<Capability | null>(null)
  const [mode, setMode] = useState<Mode>('quality_v8')
  const [caseId, setCaseId] = useState('')
  const [task, setTask] = useState<Task | null>(null)
  const [history, setHistory] = useState<Task[]>([])
  const [cursor, setCursor] = useState<string | null>(null)
  const [pending, setPending] = useState(false)
  const [issue, setIssue] = useState('')
  const realCases = (capability?.cases ?? []).filter((item) => item.id !== 'mock-basic')
  const selectedCase = mode === 'basic' ? 'mock-basic' : caseId || realCases[0]?.id || ''
  const selected = capability?.retrieval_profiles.find((item) => item.id === mode)
  const canStart = token && capability?.live_available && selectedCase && (mode === 'basic' || selected?.ready)

  const refresh = useCallback(async (bearer: string, page?: string) => {
    const list = await api<{items:Task[];next_cursor:string|null}>('/tasks?limit=10'+(page?'&cursor='+encodeURIComponent(page):''),bearer)
    setHistory((items) => page ? [...items,...list.items] : list.items)
    setCursor(list.next_cursor)
  }, [])

  const onFinished = useCallback(async () => { await refresh(token) }, [refresh, token])

  async function connect() {
    setPending(true); setIssue(''); setTask(null); setCapability(null); setToken(''); setHistory([]); setCursor(null)
    try {
      const state = await api<Capability>('/capabilities',input.trim())
      await refresh(input.trim())
      setToken(input.trim()); setCapability(state)
      if (!state.live_available) setIssue('live_unavailable')
    } catch (error) { setIssue(errorCode(error)) }
    finally { setPending(false) }
  }

  async function start() {
    setPending(true); setIssue('')
    try {
      const key = crypto.randomUUID()
      const row = await api<Task>('/tasks',token,{method:'POST',
        headers:{'Content-Type':'application/json','Idempotency-Key':key},
        body:JSON.stringify({case_id:selectedCase,profile:mode==='basic'?'basic':'rag',engine:'deterministic',
          retrieval_profile:mode==='basic'?null:mode})})
      setTask(row)
      await refresh(token)
    } catch (error) { setIssue(errorCode(error)) }
    finally { setPending(false) }
  }

  return <>
    <PageHeading title={t('Live 研究工作台','Live research workspace')}
      description={t('真实任务队列、检索与事件流。决策模型使用本地 Mock。','Live queue, retrieval and events. The decision model uses a local Mock.')}>
      <a className="button" href={href('agent-playground','report')}>{t('查看 Replay','Open Replay')}</a>
    </PageHeading>
    <Panel title={t('连接与检索配置','Connection and retrieval')}>
      <div className="live-controls">
        <label>{t('服务访问令牌','Service bearer token')}<input type="password" value={input} autoComplete="off"
          onChange={(event) => setInput(event.target.value)}/></label>
        <button className="button" type="button" onClick={() => void connect()} disabled={!input.trim()||pending}>
          <Activity size={15}/>{t('连接 / 刷新','Connect / refresh')}</button>
      </div>
      <div className="live-modes" aria-label={t('检索模式','Retrieval modes')}>
        {modes.map((value) => {
          const info=capability?.retrieval_profiles.find((item) => item.id===value)
          return <button type="button" key={value} aria-pressed={mode===value} onClick={() => setMode(value)}>
            <strong>{labels[value]}</strong>
            <span>{value==='basic' ? t('不需要索引','No index required') : info?.ready ? t('已就绪','Ready')
              : info?.reason_code ?? t('连接后检查','Check on connect')}</span>
          </button>
        })}
      </div>
      {mode!=='basic' && <label className="live-case">{t('研究案例','Research case')}
        <select value={selectedCase} onChange={(event) => setCaseId(event.target.value)}>
          {!realCases.length && <option value="">{t('尚无可用财报案例','No filing case available')}</option>}
          {realCases.map((item) => <option key={item.id} value={item.id}>{item.symbol} · {item.id}</option>)}
        </select></label>}
      {issue && <p className="risk-note" role="alert">{issue === 'live_unavailable'
        ? t('Live 后端不可用。你可以手动打开 Replay。','Live backend unavailable. Replay is available separately.') : issue}</p>}
      <button className="button primary" type="button" onClick={() => void start()} disabled={!canStart||pending}>
        <Play size={15}/>{t('提交 Live 任务','Submit Live task')}</button>
    </Panel>
    {task && <RunView key={task.id} task={task} token={token} t={t} onFinished={onFinished} onCancel={async () => {
      await api<Task>('/tasks/'+task.id+'/cancel',token,{method:'POST'})
    }}/>}
    {token && <Panel title={t('任务历史','Task history')} action={<button className="button" type="button"
        onClick={() => void refresh(token).catch((e:unknown) => setIssue(errorCode(e)))}>{t('刷新','Refresh')}</button>}>
      <ul className="live-history">{history.map((row) => <li key={row.id}><button type="button" className="button"
        onClick={() => setTask(row)}>{row.case_id} · {labels[row.retrieval_profile ?? 'basic']} · {row.status}</button></li>)}</ul>
      {cursor && <button className="button" type="button" onClick={() => void refresh(token,cursor).catch((e:unknown) => setIssue(errorCode(e)))}>
        {t('更多任务','More tasks')}</button>}
    </Panel>}
  </>
}

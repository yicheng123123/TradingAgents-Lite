import { ArrowRight, Check, Circle, CircleAlert, RotateCcw, ShieldCheck, SkipForward } from 'lucide-react'
import { useState } from 'react'
import { archives, number, type T } from './data'
import { Badge, Flow, Metric, PageHeading, Panel, Provenance, Source, Table } from './ui'

const faults = ['Normal', 'Invalid JSON', 'Tool Timeout', 'Provider Timeout', 'Invalid Citation', 'Future Evidence', 'Budget Exhausted'] as const
type Fault = typeof faults[number]
type Step = { title: [string, string]; message: [string, string]; state: string; reserved: number; charged: number; checkpoint?: string }

const start: Step = { title: ['启动任务', 'Start task'], message: ['检查任务指纹和已有检查点。', 'Check task identity and existing checkpoints.'], state: 'ready', reserved: 0, charged: 0 }
const reserve: Step = { title: ['原子预留', 'Atomic reservation'], message: ['单次示例请求保守预留 2,000 Token。', 'Reserve 2,000 tokens for the illustrative request.'], state: 'reserved', reserved: 2000, charged: 0 }
const response: Step = { title: ['确认用量', 'Confirm usage'], message: ['示例请求合计 600 Token，释放未使用预留。', 'The illustrative request uses 600 tokens. Release the unused reservation.'], state: 'settled', reserved: 0, charged: 600 }
const seal: Step = { title: ['持久化检查点', 'Persist checkpoint'], message: ['再次遇到相同实例 ID 时跳过已经完成的任务。', 'Skip the completed task when its instance ID is seen again.'], state: 'succeeded', reserved: 0, charged: 600, checkpoint: 'terminal_success' }
const repaired: Step = { title: ['修复后封存', 'Seal after recovery'], message: ['修复通过 Schema 与证据检查，保存终态。', 'Recovery passes schema and evidence checks, then persists the terminal result.'], state: 'succeeded', reserved: 0, charged: 1200, checkpoint: 'terminal_success' }
const repairReserve: Step = { title: ['修复请求预留', 'Reserve recovery request'], message: ['修复使用独立的原子预留。', 'The repair attempt uses its own atomic reservation.'], state: 'reserved', reserved: 2000, charged: 600 }
const repairSettled: Step = { title: ['结算修复用量', 'Settle recovery usage'], message: ['确认第二次示例请求的 600 Token。', 'Confirm 600 tokens for the second illustrative request.'], state: 'settled', reserved: 0, charged: 1200 }

function scenario(fault: Fault): Step[] {
  switch (fault) {
    case 'Normal': return [start, reserve, response, seal]
    case 'Invalid JSON':
    case 'Invalid Citation': return [start, reserve, response, { title: fault === 'Invalid JSON'
      ? ['Schema Validation 拒绝输出', 'Schema validation rejects output']
      : ['Verifier 拒绝引用', 'Verifier rejects citation'],
    message: ['示例只开放一次有界修复。', 'The example allows one bounded repair.'], state: 'repair_pending', reserved: 0, charged: 600 },
    repairReserve, repairSettled, repaired]
    case 'Tool Timeout': return [start, { title: ['工具超时', 'Tool timeout'],
      message: ['示例本地工具第一次超时，进入有界恢复。', 'The first illustrative local tool call times out and enters bounded recovery.'],
      state: 'tool_retry', reserved: 0, charged: 0 },
    { title: ['工具重试成功', 'Tool retry succeeds'], message: ['使用返回结果继续，重试上限为一次。', 'Use the returned result. The retry limit is one.'], state: 'tool_ok', reserved: 0, charged: 0 },
    reserve, response, seal]
    case 'Provider Timeout': return [start, reserve, { title: ['记录失败终态', 'Record terminal failure'],
      message: ['用量未知时按示例预留保守记账，并保存失败检查点。', 'Unknown usage is charged at the illustrative reservation. Persist a failed checkpoint.'],
      state: 'failed', reserved: 0, charged: 2000, checkpoint: 'terminal_failure' },
    { title: ['对账和剩余预算检查', 'Reconcile and check remaining budget'],
      message: ['核对请求指纹、预留结算、计划和恢复授权。', 'Verify request hash, reservation settlement, plan and resume authorization.'],
      state: 'reconciled', reserved: 0, charged: 2000, checkpoint: 'terminal_failure' },
    { title: ['从未执行实例继续', 'Resume unstarted instances'],
      message: ['所有终态保持原样，下一条未开始的实例按原顺序执行。', 'Terminal results are preserved. Dispatch the next unstarted instance in order.'],
      state: 'resume_new_task', reserved: 0, charged: 2000, checkpoint: 'terminal_failure' }]
    case 'Future Evidence': return [start, { title: ['PIT 门拒绝证据', 'PIT gate rejects evidence'],
      message: ['可用时点晚于任务截止，停止任务并保存拒绝记录。', 'Availability is later than the task cutoff. Stop and record the rejection.'],
      state: 'pit_rejected', reserved: 0, charged: 0, checkpoint: 'terminal_failure' }]
    case 'Budget Exhausted': return [start, { title: ['预留拒绝', 'Reservation denied'],
      message: ['剩余额度不足，记录拒绝并保持账本不变。', 'Available budget cannot cover the reservation. Record the denial without a charge.'],
      state: 'budget_denied', reserved: 0, charged: 0, checkpoint: 'terminal_failure' }]
  }
}

export function Harness({ t, openArchived }: { t: T; openArchived: () => void }) {
  const [fault, setFault] = useState<Fault>('Normal')
  const [at, setAt] = useState(0)
  const steps = scenario(fault)
  const elapsed = steps[at - 1]
  const counts = (key: 'development' | 'holdout') => {
    const arms = archives.decision[key].groups
    return arms.reduce((n, row) => n + row.completed, 0) + '/' + arms.reduce((n, row) => n + row.planned, 0)
  }
  return <>
    <PageHeading title="Agent Harness" description={t('逐步检查预算、结构化校验、故障隔离与续跑。', 'Step through metering, structured validation, fault isolation and continuation.')}/>
    <div className="overview-metrics">
      <div className="metric-card"><Metric label={t('离线恢复完成', 'Offline fault recovery')} value="5/60 → 45/60"/><Source id="harness" t={t}/></div>
      <div className="metric-card"><Metric label="Development" value={counts('development')} note={t('两次供应商超时保留为失败', 'Two provider timeouts remained failures')}/><Source id="development" t={t}/></div>
      <div className="metric-card"><Metric label="Final Holdout" value={counts('holdout')} note={t('记录到的 PIT 违规为零', 'Zero recorded PIT violations')}/><Source id="holdout" t={t}/></div>
    </div>
    <div className="workspace">
      <Panel title={t('交互式故障演示', 'Fault simulation')} note={t('选择故障并逐步执行，检查模拟状态和账本摘要。', 'Choose a fault and inspect state and metering at each step.')}
        action={<Provenance synthetic t={t}/>}>
        <div className="harness-controls">
          <label className="field">{t('故障类型', 'Fault type')}<select value={fault} onChange={(e) => { setFault(e.currentTarget.value as Fault); setAt(0) }}>
            {faults.map((value) => <option key={value}>{value}</option>)}</select></label>
          <button type="button" className="button primary" disabled={at >= steps.length} onClick={() => setAt((n) => Math.min(n + 1, steps.length))}>
            <SkipForward size={15}/>{t('推进状态', 'Advance state')}</button>
          <button type="button" className="button" onClick={() => setAt(0)}><RotateCcw size={15}/>{t('重置', 'Reset')}</button>
        </div>
        <ol className="fault-steps">{steps.map((item, i) => {
          const revealed = i < at
          const Icon = revealed ? item.checkpoint === 'terminal_failure' || item.state === 'failed' ? CircleAlert : Check : Circle
          return <li key={item.state + i} className={revealed ? 'revealed' : ''}><Icon size={16}/><div><strong>{t(...item.title)}</strong>
            {revealed && <p>{t(...item.message)}</p>}</div></li>
        })}</ol>
      </Panel>
      <Panel title={t('模拟状态', 'Simulation state')} action={<ShieldCheck size={18} className="muted"/>}>
        <div className="tags"><Badge>{elapsed?.state ?? 'idle'}</Badge><Badge>{elapsed?.checkpoint ?? 'no_checkpoint'}</Badge></div>
        <div className="definition-list">
          <Metric label={t('当前预留', 'Reserved')} value={number(elapsed?.reserved ?? 0)}/>
          <Metric label={t('模拟记账', 'Simulated charged')} value={number(elapsed?.charged ?? 0)}/>
          <Metric label={t('真实 HTTP 请求', 'Real provider HTTP')} value="0"/>
        </div>
        <p className="muted fine">Token Budget · Atomic Reservation · Schema Validation · Checkpoint · Idempotency · Bounded Recovery · Fault Isolation · PIT Verification</p>
        <Source id="budgetRules" t={t}/>
      </Panel>
    </div>
    <Panel title={t('真实 Development 超时', 'Development timeout audit')} note={t('两次超时、两个失败终态。账本保守记账合计 14,502 Token。', 'Two timeouts remained terminal failures. Conservative charges totaled 14,502 tokens.')}
      action={<Provenance synthetic={false} t={t} replay/>}>
      <Flow nodes={[t('保留失败终态', 'Keep terminal failure'), t('未知用量保守记账', 'Charge conservative reservation'),
        t('账本对账', 'Reconcile'), t('检查剩余预算', 'Check remaining budget'), t('跳过已有终态', 'Skip terminal instances'),
        t('继续未开始任务', 'Resume unstarted')]} />
      <Table label={t('超时记账记录', 'Timeout charges')} headers={[t('审计事件', 'Audit event'), t('供应商用量', 'Provider usage'), t('保守记账 Token', 'Conservative charge'), t('终态', 'Terminal'), t('重试原请求', 'Retried')]}>
        {archives.timeouts.map((row) => <tr key={row.label}><td>{row.label}</td><td>{row.usage}</td><td>{number(row.charged)}</td><td>{row.terminal}</td><td>{row.retried ? t('是', 'Yes') : t('否', 'No')}</td></tr>)}
      </Table>
      <div className="panel-actions"><button type="button" className="button" onClick={openArchived}>{t('查看归档回放', 'Open archived replay')}<ArrowRight size={15}/></button>
        <Source id="timeouts" t={t}/><Source id="resume" t={t}/></div>
    </Panel>
  </>
}

import archives from './data/archives.json'
import mock from './data/mock.json'

export { archives, mock }
export const repo = 'https://github.com/yicheng123123/TradingAgents-Lite'
export type SourceKey = keyof typeof archives.sources
export type T = (cn: string, en: string) => string
export type CaseKey = keyof typeof mock.replays | 'archived'
export type Replay = {
  events: TraceEvent[]
  decision: string
  latencyMs: number | null
  tokens: number | null
  attempts: number | null
  tools: number | null
  evidence: Record<string, string>
  errors: unknown[]
}
export type TraceEvent = {
  node: string
  kind: string
  tool: string | null
  error: string | null
  recovery: string
  retry: number
  latencyMs: number | null
  tokens: number | null
  input: Record<string, unknown>
  output: Record<string, unknown>
  state: Record<string, unknown>
  evidenceIds: string[]
}
export function caseLabels(t: T): Record<CaseKey, string> {
  return {
    basic: t('基础 Agent', 'Basic Agent'), rag: t('固定查询 RAG', 'Fixed-query RAG'),
    memory: t('历史经验注入', 'Memory injection'), debate: t('条件辩论', 'Conditional Debate'),
    recovery: t('结构化输出恢复', 'Structured output recovery'), pit: t('拒绝未来输入', 'PIT rejection'),
    archived: t('真实超时审计回放', 'Archived timeout audit'),
  }
}
export function replayFor(key: CaseKey): Replay {
  if (key !== 'archived') return mock.replays[key]
  const events: TraceEvent[] = archives.timeouts.map((row) => ({
    node: 'timeout', kind: 'audit', tool: null, error: 'provider_timeout', recovery: 'terminal_failure_preserved',
    retry: Number(row.retried), latencyMs: null, tokens: null, input: { source: row.label },
    output: { status: row.terminal, providerUsage: row.usage, conservativeCharge: row.charged },
    state: { statusTransition: ['reserved', 'failed'], retried: row.retried }, evidenceIds: [],
  }))
  events.push({
    node: 'resume', kind: 'audit', tool: null, error: null, recovery: 'authorized_resume', retry: 0,
    latencyMs: null, tokens: null, input: { authorization: 'Development R2', pendingReservations: 0 },
    output: { terminalFailuresPreserved: 2, existingTerminalInstances: 160, remainingInstances: 80 },
    state: { frozenPlan: 240, retryHistoricalFailures: false }, evidenceIds: [],
  })
  return {
    events, decision: 'FAILED × 2', latencyMs: null, tokens: null, attempts: 2, tools: null,
    evidence: {}, errors: ['provider_timeout', 'provider_timeout'],
  }
}
export const number = (n: number | null | undefined, places = 0) =>
  n == null ? '—' : n.toLocaleString('en-US', { minimumFractionDigits: places, maximumFractionDigits: places })
export const pct = (rate: number | null | undefined, places = 1) =>
  rate == null ? '—' : number(rate * 100, places) + '%'
export const bp = (rate: number | null | undefined, signed = false) =>
  rate == null ? '—' : (signed && rate > 0 ? '+' : '') + number(rate * 10000, 1)
export const bytes = (value: unknown) => new TextEncoder().encode(JSON.stringify(value)).length

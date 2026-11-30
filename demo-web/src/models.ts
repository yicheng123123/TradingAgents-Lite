import { bytes, mock } from './data'

export type Candidate = {
  id: string; title: string; titleZh: string; excerpt: string;
  bm25: number | null; dense: number | null; rerank: number
}
export const candidates: Candidate[] = [
  { id: 'D01', title: 'Consolidated cash flows', titleZh: '合并现金流量表', excerpt: 'Net operating cash flow was USD 1,280m in 2024 and USD 960m in 2023.', bm25: 14.18, dense: .845, rerank: 4.78 },
  { id: 'D02', title: 'Operating performance', titleZh: '经营情况', excerpt: 'Revenue rose 9.6% in 2024. Capital expenditure was USD 410m.', bm25: 12.36, dense: .690, rerank: 2.90 },
  { id: 'D03', title: 'Cash flow footnote', titleZh: '现金流附注', excerpt: 'Cash interest paid increased during 2024. Refer to the consolidated statement for totals.', bm25: 12.04, dense: .868, rerank: 3.34 },
  { id: 'D04', title: 'Investor highlights', titleZh: '投资者摘要', excerpt: '2024 cash generation improved as working capital normalized.', bm25: 5.22, dense: .882, rerank: 3.01 },
  { id: 'D05', title: 'Cash policy', titleZh: '现金管理政策', excerpt: 'The company reviews liquidity and capital allocation annually.', bm25: null, dense: .716, rerank: .76 },
  { id: 'D06', title: 'Legacy cash note', titleZh: '早期现金流附注', excerpt: 'The prior cash note is shown for comparison with the current fiscal year.', bm25: 8.63, dense: null, rerank: -.36 },
  { id: 'D07', title: 'Segment review', titleZh: '业务分部回顾', excerpt: 'Regional operations reported mixed trends in the fiscal year.', bm25: 6.09, dense: .708, rerank: 1.26 },
  { id: 'D08', title: 'Liquidity outlook', titleZh: '流动性展望', excerpt: 'The outlook covers liquidity, debt maturity and reinvestment priorities.', bm25: null, dense: .701, rerank: 1.03 },
]

const byId = (a: Candidate, b: Candidate) => a.id.localeCompare(b.id)
export function rankedCandidates(k: number, pool = candidates) {
  const unique = [...new Map(pool.map((item) => [item.id, item])).values()]
  const rank = (field: 'bm25' | 'dense') =>
    new Map(unique.filter((c) => c[field] !== null)
      .sort((a, b) => b[field]! - a[field]! || byId(a, b)).map((c, i) => [c.id, i + 1]))
  const bm25 = rank('bm25')
  const dense = rank('dense')
  const rows = unique.map((c) => {
      const b = bm25.get(c.id)
      const d = dense.get(c.id)
      return { ...c, b, d, rrf: (b ? 1 / (k + b) : 0) + (d ? 1 / (k + d) : 0) }
    }).filter((row) => row.b || row.d)
  rows.sort((a, b) => b.rrf - a.rrf || byId(a, b))
  const rrfOrder = new Map(rows.map((row, i) => [row.id, i + 1]))
  const rerankOrder = new Map([...rows].sort((a, b) => b.rerank - a.rerank || byId(a, b)).map((row, i) => [row.id, i + 1]))
  return rows.map((row) => ({ ...row, rrfRank: rrfOrder.get(row.id)!, rerankRank: rerankOrder.get(row.id)! }))
}

const episodes = [
  { id: 'MEM-01', date: '2024-01-29', example: 'BUY → +18 bp', reflection: 'Check whether higher volume persisted at settlement.', semantic: .85, quality: .91 },
  { id: 'MEM-02', date: '2024-01-16', example: 'HOLD → 0 bp', reflection: 'Wait for verified revenue guidance when signals disagree.', semantic: .92, quality: .75 },
  { id: 'MEM-03', date: '2023-12-17', example: 'SELL → +24 bp', reflection: 'Retest the thesis if bid-side liquidity improves.', semantic: .96, quality: .95 },
  { id: 'MEM-04', date: '2024-01-30', example: 'BUY → −12 bp', reflection: 'Separate the annual release from shorter-horizon price noise.', semantic: .68, quality: .85 },
  { id: 'MEM-05', date: '2024-02-12', example: 'HOLD → 0 bp', reflection: 'Future episode excluded by the eligibility gate.', semantic: .99, quality: 1 },
]
export const memoryCutoff = '2024-02-01'
export function rankMemory(weights: readonly number[]) {
  const eligible = episodes.filter((episode) => episode.date <= memoryCutoff)
  const sum = weights.reduce((total, n) => total + n, 0)
  const ranking = eligible.map((episode) => {
    const days = (Date.parse(memoryCutoff) - Date.parse(episode.date)) / 86_400_000
    const recency = Math.exp(-days / 30)
    const score = sum ? (weights[0] * episode.semantic + weights[1] * recency + weights[2] * episode.quality) / sum : 0
    return { ...episode, days, recency, score }
  }).sort((a, b) => b.score - a.score || a.id.localeCompare(b.id))
  const context: { id: string; reflection: string }[] = []
  for (const row of ranking.slice(0, 3)) {
    const item = { id: row.id, reflection: row.reflection }
    if (bytes([...context, item]) <= 1800) context.push(item)
  }
  return { ranking, context, used: bytes(context), excluded: episodes.length - eligible.length }
}

export function d2Gate(momentum: number, volatility: number, evidence: number, balance: number) {
  const reasons = [
    ...(evidence < 2 ? ['thin_evidence'] : []),
    ...(Math.abs(momentum) / 100 <= mock.d2.momentum ? ['near_momentum_threshold'] : []),
    ...(volatility / 100 > mock.d2.volatility ? ['risk_gate_expected'] : []),
  ]
  const reserved = mock.d2.reservation * mock.d2.calls
  return { active: reasons.length > 0 && balance >= reserved, reasons, reserved, budgetOk: balance >= reserved }
}

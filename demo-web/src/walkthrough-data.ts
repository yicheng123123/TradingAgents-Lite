import { statement } from './execution'

// NVIDIA FY2026 Form 10-K, USD millions unless specified.
export const financials = {
  dataCenter: { current: 193737, previous: 115186 },
  operatingCash: { current: 102718, previous: 64089 },
  grossMargin: { current: 71.1, previous: 75.0 },
  h20Charge: 4500,
  directCustomers: [22, 14],
}

export const growth = ({ current, previous }: { current: number; previous: number }) => current / previous - 1
export const secEvidence = [
  { id: 'E1', title: ['数据中心营收', 'Data center revenue'], section: ['附注 16 · 按市场营收', 'Note 16 · revenue by market'], anchor: '193,737' },
  { id: 'E2', title: ['经营活动现金流', 'Operating cash flow'], section: ['合并现金流量表', 'Consolidated cash flow statement'], anchor: 'Net cash provided by operating activities' },
  { id: 'E3', title: ['公司毛利率', 'Company gross margin'], section: ['Item 7 · 毛利率', 'Item 7 · gross margin'], anchor: 'Gross margins decreased to 71.1%' },
  { id: 'E4', title: ['H20 库存与采购义务', 'H20 inventory and purchase obligations'], section: ['Item 7 · 经营结果', 'Item 7 · results of operations'], anchor: 'H20 excess inventory and purchase obligations' },
  { id: 'E5', title: ['直接客户集中度', 'Direct customer concentration'], section: ['附注 16 · 营收集中度', 'Note 16 · concentration of revenue'], anchor: 'sales to one direct customer represented 22%' },
].map(item => ({ ...item, url: statement(item.anchor) }))

// Fixed walkthrough candidates. IDs and ranks belong to the demonstration.
export const demoRounds = [
  { query: 'NVIDIA FY2026 data center revenue FY2025 comparison operating cash flow', candidates: ['E1', 'E2'] },
  { query: 'NVIDIA FY2026 gross margin Hopper Blackwell transition H20 inventory purchase obligations direct customer concentration', candidates: ['E3', 'E4', 'E1', 'E5'] },
]
export const contextBudget = 3200
export const followupReserve = Math.ceil(contextBudget * 0.35)

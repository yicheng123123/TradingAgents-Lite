import record from './data/execution-v4.json'
import faults from './data/faults-v4.json'
import { repo, type T } from './data'

export { faults, record }
export type Run = (typeof record.decision.runs)[number]
export const filing = record.decision.filings[0].url
export const caseQuestion = (t: T) => t('英伟达的数据中心业务增长能否持续？', 'Can NVIDIA sustain its data center growth?')
export const profiles = (t: T) => [
  t('动量规则基线', 'Momentum baseline'), t('基础 Agent', 'Basic agent'),
  t('固定检索 Agent', 'Fixed-query research agent'), t('加入历史经验', 'With historical memory'),
  t('历史经验与条件辩论', 'With memory and conditional debate'),
]
export const sourceUrl = (key: keyof typeof record.sources) => {
  const source = record.sources[key]
  return repo + '/blob/' + source.commit + '/' + source.path
}
export const statement = (term: string) => filing + '#:~:text=' + encodeURIComponent(term)
export const labels = (t: T): Record<string, string> => ({
  market_indicators: t('计算市场动量与波动', 'Market momentum and volatility'),
  market_bars: t('获取历史日线', 'Historical daily bars'),
  financial_evidence: t('查询合规财报证据', 'Eligible filing evidence'),
  xbrl_fundamentals: t('获取申报财务指标', 'Reported fundamentals'),
  rag_search: t('检索并筛选相关段落', 'Search and select passages'),
})
export const actions = (t: T, value: string) => ({
  sell: t('卖出', 'Sell'), buy: t('买入', 'Buy'), hold: t('观望', 'Hold'),
}[value] ?? value)

import type { Destination } from './routes'
export const interview: (Destination & { duration: number; zh: string; en: string })[] = [
  { page: 'overview', duration: 30, zh: '用耐克现金流问题介绍系统，点击「查看研究案例」。', en: 'Introduce the Nike cash-flow question and open the research case.' },
  { page: 'agent-playground', section: 'report', duration: 90, zh: '先读财报结论，点击研究阶段，再查看财报证据和同题评分。', en: 'Read the finding first, inspect a research stage, and then open filing evidence and case scores.' },
  { page: 'rag-explorer', section: 'retrieval', duration: 60, zh: '收窄查询，看哪些财报行被补齐。另一项公开检索复评的页级召回是 68.01%，候选覆盖的理论上限为 93.43%。该研究没有替代默认运行时检索器。', en: 'Refine the query and compare new evidence. In a separate public retrieval study, page recall was 68.01%, with a 93.43% label-based ceiling. The runtime retriever remains unchanged.' },
  { page: 'agent-engineering', section: 'reliability', duration: 60, zh: '选择 Provider Timeout 并推进状态。观察为何原请求保持失败，而后续未启动任务可以续跑。', en: 'Select Provider Timeout and advance the simulation. Watch the failed request stay sealed while unstarted tasks can resume.' },
  { page: 'evaluation', section: 'decision', duration: 60, zh: '比较基础配置与带检索配置的区间和成本；切换到问答与检索，区分三种实验的结论。', en: 'Compare confidence intervals and costs for the base and retrieval profiles. Switch to QA and retrieval to separate the three experimental conclusions.' },
]

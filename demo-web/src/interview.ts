import type { Destination } from './routes'
export const interview: (Destination & { duration: number; zh: string; en: string })[] = [
  { page: 'overview', duration: 30, zh: '从输入、分析到可复核的决策。点击「体验 Agent」进入任务，再对比报告里的证据与验证结论。', en: 'Start with the input, analysis and audited decision. Open Try Agent Demo to see how the report connects the evidence to a decision.' },
  { page: 'agent-playground', section: 'report', duration: 90, zh: '运行一次回放。报告出现后点击证据 ID，再打开轨迹选中 Analyst 或工具事件。', en: 'Run the replay. Open an evidence ID from the report, then select the Analyst or a tool in Trace.' },
  { page: 'rag-explorer', section: 'retrieval', duration: 60, zh: '调节 RRF 或 Top-K，查看入选证据如何变化。切到上下文，缩小预算观察哪些财务行仍能送达。公开复评 68.01%，候选 Oracle 93.43%；V7 没有替代默认运行时检索器。', en: 'Adjust RRF or Top-K and inspect which evidence moves. Open Context and shrink the budget to see which financial lines survive. Public recall was 68.01%, with a 93.43% oracle ceiling. V7 has not replaced the runtime retriever.' },
  { page: 'agent-engineering', section: 'reliability', duration: 60, zh: '选择 Provider Timeout 并推进状态。观察为何原请求保持失败，而后续未启动任务可以续跑。', en: 'Select Provider Timeout and advance the simulation. Watch the failed request stay sealed while unstarted tasks can resume.' },
  { page: 'evaluation', section: 'decision', duration: 60, zh: '比较 H1 与 H2 的区间和成本；切换到问答与检索，区分三种实验的结论。', en: 'Compare the H1/H2 interval and cost. Switch to QA and retrieval to separate the three experimental conclusions.' },
]

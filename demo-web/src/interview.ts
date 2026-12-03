import type { Destination } from './routes'
export const interview: (Destination & { duration: number; zh: string; en: string })[] = [
  { page: 'overview', duration: 30, zh: '从英伟达的数据中心增长进入真实历史运行。', en: 'Open the recorded NVIDIA research task and read the data center question.' },
  { page: 'agent-playground', section: 'report', duration: 90, zh: '先读财报结论，点击研究阶段，再查看财报证据和同题评分。', en: 'Read the finding first, inspect a research stage, and then open filing evidence and case scores.' },
  { page: 'rag-explorer', section: 'retrieval', duration: 60, zh: '比较百事两轮真实查询和送达页。独立的公开页级复评达到 68.01%，候选理论上限 93.43%。该研究没有替代默认运行时检索器。', en: 'Compare the two recorded PepsiCo queries and delivered pages. In a separate public retrieval study, page recall was 68.01%, with a 93.43% label-based ceiling. The runtime retriever remains unchanged.' },
  { page: 'agent-engineering', section: 'reliability', duration: 60, zh: '选择模型超时，检查 Python 的实际异常和记账，再对照两次真实批次失败。', en: 'Inspect the injected Python timeout and its charge, then compare the two archived batch failures.' },
  { page: 'evaluation', section: 'decision', duration: 60, zh: '比较基础配置与带检索配置的区间和成本；切换到问答与检索，区分三种实验的结论。', en: 'Compare confidence intervals and costs for the base and retrieval profiles. Switch to QA and retrieval to separate the three experimental conclusions.' },
]

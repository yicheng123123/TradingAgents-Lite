import { archives, pct } from './data'
import type { Destination } from './routes'
const recall = pct(archives.retrieval_v8.public.lora['recall@5'], 2)
const oracle = pct(archives.retrieval_v8.public.candidateOracleAt5, 2)
export const interview: (Destination & { duration: number; zh: string; en: string })[] = [
  { page: 'overview', duration: 30, zh: '从英伟达的数据中心增长进入真实历史运行。', en: 'Open the recorded NVIDIA research task and read the data center question.' },
  { page: 'agent-playground', section: 'report', duration: 90, zh: '先读财报结论，点击研究阶段，再查看财报证据和同题评分。', en: 'Read the finding first, inspect a research stage, and then open filing evidence and case scores.' },
  { page: 'rag-explorer', section: 'optimization', duration: 60, zh: '讲解多粒度召回与金融困难负样本。LoRA 让公开页级 Recall@5 达到 ' + recall + '，候选理论上限为 ' + oracle + '。这是排序研究配置。', en: 'Walk through multi-granularity retrieval and financial hard negatives. LoRA reached ' + recall + ' public page Recall@5, with a ' + oracle + ' candidate ceiling. This was a reranking research configuration.' },
  { page: 'agent-engineering', section: 'reliability', duration: 60, zh: '选择模型超时，检查 Python 的实际异常和记账，再对照两次真实批次失败。', en: 'Inspect the injected Python timeout and its charge, then compare the two archived batch failures.' },
  { page: 'evaluation', section: 'decision', duration: 60, zh: '比较基础配置与带检索配置的区间和成本；切换到问答与检索，区分三种实验的结论。', en: 'Compare confidence intervals and costs for the base and retrieval profiles. Switch to QA and retrieval to separate the three experimental conclusions.' },
]

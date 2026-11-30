export const interview = [
  { route: 'overview', duration: 40, zh: '介绍 PIT 研究流程，指出公开基准的分母与离线消融。说明 H1 是默认候选。', en: 'Introduce the PIT workflow, public benchmark denominators and offline ablations. Point out H1 as the default candidate.' },
  { route: 'research', duration: 45, zh: '运行基础 Agent，暂停并步进一次。切到轨迹查看 Analyst、工具、Trader、Verifier 和风险门。', en: 'Run Basic, pause and step once. Open Trace to show Analyst, the tool loop, Trader, Verifier and the risk gate.' },
  { route: 'retrieval', duration: 45, zh: '调整 RRF 的 k，观察排序变化，再切到 Cross-Encoder。说明 H2 使用 S3，V6 的最高分来自另一轮公开复评。', en: 'Adjust RRF k, inspect the rankings and switch to cross-encoder. H2 uses S3. V6 is a separate public re-evaluation.' },
  { route: 'context', duration: 40, zh: '选择财务查询，对照原文与摘要。指出年份、单位、数值和省略区段，预算以 UTF-8 字节计。', en: 'Select a financial query and compare the source and excerpt. Point out years, units, values and omission markers. The budget uses UTF-8 bytes.' },
  { route: 'memory', duration: 45, zh: '调整 Memory 排名权重，打开条件辩论并改变证据数量或预算。说明两个模块的离线收益与真实 Pilot 限制。', en: 'Change Memory weights, then open Debate and vary the evidence or budget. Explain the offline findings and Pilot limitations.' },
  { route: 'harness', duration: 45, zh: '选择 Provider Timeout 并逐步查看。真实的两笔用量未知，保守记账后跳过失败终态，恢复未执行任务。', en: 'Step through Provider Timeout. Actual usage is unknown for both historical requests. Resume skips terminal failures after reconciliation.' },
  { route: 'benchmark', duration: 40, zh: '比较 H1 与 H2 的 Alpha、区间和成本。最终区间跨零，H1 保留为默认候选。', en: 'Compare H1 and H2 Alpha, interval and cost. The final interval crosses zero, and H1 remains the default candidate.' },
] as const

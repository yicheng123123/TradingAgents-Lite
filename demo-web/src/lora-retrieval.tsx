import { archives, number, pct, type T } from './data'
import { Flow, Metric, Panel, Source, Table } from './ui'

const { public: replay, pilotDev, training } = archives.retrieval_v8
const metricKeys = ['recall@1', 'recall@3', 'recall@5', 'recall@10', 'mrr@10'] as const
const formatMetric = (key: typeof metricKeys[number], value: number) =>
  key === 'mrr@10' ? number(value, 4) : pct(value, 2)

export function LoraComparison({ t }: { t: T }) {
  const { improved, declined, unchanged } = replay.pairedCounts
  return <Panel title={t('通用模型与金融 LoRA 对照', 'Base and financial LoRA compared')}
    note={t('同一候选池 · FinanceBench 99 道公开复评题', 'Same candidate pool · 99 public FinanceBench questions')}>
    <Table label={t('LoRA 公开复评对照', 'LoRA public replay comparison')} headers={[t('指标', 'Metric'), 'Base', 'LoRA']}>
      {metricKeys.map((key) => <tr key={key}><th scope="row">{key === 'mrr@10' ? 'MRR@10' : key.replace('recall', 'Recall')}</th>
        <td>{formatMetric(key, replay.base[key])}</td><td><strong>{formatMetric(key, replay.lora[key])}</strong></td></tr>)}
    </Table>
    <p>{t("候选中匹配的支持页，中位排名", "Median rank of matched support pages")} {replay.baseMedianSupportRank} → {replay.loraMedianSupportRank} · n={replay.matchedSupportPages}</p>
    <div className="metric-strip">
      <Metric label={t('页级召回改善', 'Improved page recall')} value={String(improved)}/>
      <Metric label={t('下降', 'Declined')} value={String(declined)}/>
      <Metric label={t('持平', 'Unchanged')} value={String(unchanged)}/>
    </div>
    <details className="logical-map">
      <summary>{t('评测口径、区间与来源', 'Evaluation method, interval and sources')}</summary>
      <p>{t('两组复用相同候选页、输入文本与 Top-5 规则。公开题曾用于历史复评，独立泛化仍待验证。',
        'Both runs use the same candidate pages, inputs and Top-5 rule. The public set has prior use; independent generalization is unverified.')}</p>
      <p>Candidate Oracle@5 {pct(replay.candidateOracleAt5, 2)} · {t('公司聚类配对 95% 区间', 'Company-clustered paired 95% CI')} {replay.pairedCi.map((x) => '+' + number(x * 100, 2)).join(' to ')} pp.</p>
      <p>{t('LoRA 模型前向均值 / P95', 'LoRA model forward mean / P95')} {number(replay.forwardLatencyMs.mean / 1000, 2)} / {number(replay.forwardLatencyMs.p95 / 1000, 2)} s.</p>
      <Source id="retrieval_v8_public" t={t}/>
    </details>
  </Panel>
}

export function LoraDevelopment({ t }: { t: T }) {
  return <Panel title={t('Pilot 开发集', 'Pilot Development')}
    note={t('独立于 FinanceBench 公开复评 · 用于模型选择', 'Separate from the FinanceBench replay · used for model selection')}>
    <Metric label={'Support-page Recall@5 · n=' + pilotDev.n}
      value={pct(pilotDev.baseRecallAt5, 2) + ' → ' + pct(pilotDev.loraRecallAt5, 2)} color="accent"/>
    <Source id="retrieval_v8_pilot_dev" t={t}/>
  </Panel>
}

export function LoraTraining({ t }: { t: T }) {
  return <Panel title={t('金融证据重排序微调', 'Fine-tuning the financial evidence reranker')}>
    <p>{t('通用相关性模型容易把同公司、不同财年的数字，或报表中名称相似的指标排在前面。金融困难负样本让模型学习这些细微差别。',
      'A general reranker can prioritize figures from the wrong fiscal year or neighboring metrics with similar names. Financial hard negatives teach it to distinguish these close matches.')}</p>
    <Flow nodes={[
      t('真实年报与可核验证据页', 'Annual reports and verified support pages'),
      t('先定位证据，再构造问题', 'Find evidence before writing questions'),
      t('从高排名候选筛选困难负页', 'Screen high-ranked pages for hard negatives'),
      t('用正负页分差训练 LoRA', 'Train LoRA on support vs. negative scores'),
    ]}/>
    <p>{t('正样本是支持问题的原始财报页。负样本来自同一报告的高排名候选，例如期间错误、报表类型错误或只提到指标。部分支持、替代证据和编码不可靠的页面被排除。',
      'Positives are original filing pages that support the query. Negatives are high-ranked pages from the same report, such as wrong periods, wrong statement types or mention-only pages. Partial support, alternative evidence and unreliable text are excluded.')}</p>
    <p>{t('冻结 Qwen3-Reranker-0.6B 基座，只训练 q/k/v/o 投影上的低秩适配器。配对损失把正确证据的分数推到困难负页之前。',
      'Freeze Qwen3-Reranker-0.6B and train low-rank adapters on its q/k/v/o projections. The pairwise loss pushes supporting pages above hard negatives.')}</p>
    <code className="formula">Pairwise Ranking Loss = softplus(score_negative − score_positive)</code>
    <div className="metric-strip">
      <Metric label={t('训练问题 / 排序对', 'Train queries / ranking pairs')} value={number(training.queries) + ' / ' + number(training.pairs)}/>
      <Metric label="Epochs / Optimizer Steps" value={training.epochs + ' / ' + training.steps}/>
      <Metric label={t('LoRA 参数', 'LoRA parameters')} value={number(training.parameters) + ' · ' + pct(training.parameters / training.totalParameters, 4)}/>
      <Metric label={t('训练峰值显存', 'Peak allocated memory')} value={number(training.peakAllocatedBytes / 1e9, 2) + ' GB'} note="RTX 4060 Laptop GPU"/>
    </div>
    <details className="logical-map">
      <summary>{t('训练设置与数据来源', 'Training settings and sources')}</summary>
      <p>r=16 · alpha=32 · dropout=0.05 · FP16 · {t('优化步累计', 'Logged optimizer steps')} {number(training.optimizerStepSeconds, 2)} s.</p>
      <p>{t('标签核验含有限人工抽查，仍可能有假负例。', 'Label verification used limited manual sampling; some false negatives may remain.')}</p>
      <Source id="retrieval_v8_negatives" t={t}/><Source id="retrieval_v8_resources" t={t}/>
    </details>
  </Panel>
}

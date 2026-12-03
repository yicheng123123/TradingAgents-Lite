import { useState } from 'react'
import { Bar, BarChart, CartesianGrid, Cell, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { archives, bp, number, pct, type T } from './data'
import { profiles } from './execution'
import { axis, Badge, Chart, Metric, Panel, Source, Table, tooltip } from './ui'

const cohorts = ['pilot', 'development', 'additional', 'holdout'] as const
type Cohort = typeof cohorts[number]
const metrics = ['meanAlpha', 'direction', 'nonhold', 'completion', 'meanTokens', 'p95'] as const
type MetricKey = typeof metrics[number]

export function Benchmark({ t, view }: { t: T; view: 'finance' | 'retrieval' | 'decisions' }) {
  const [cohort, setCohort] = useState<Cohort>('holdout')
  const [metric, setMetric] = useState<MetricKey>('meanAlpha')
  const { decision } = archives
  const retrievalV7 = archives.retrieval_v7
  const retrievalOracleLoss = (retrievalV7.public.candidateOracleAt5 - retrievalV7.public.recallAt5) * 100
  const retrievalCoverageLoss = (1 - retrievalV7.public.candidateOracleAt5) * 100
  const v6RecallAt5 = archives.retrieval.recall_at_5_percent.V6
  const chosen = cohort === 'additional'
    ? { groups: decision.development.additional, pairs: decision.development.additionalPairs }
    : decision[cohort]
  const h1 = decision.holdout.groups.find((x) => x.arm === 'H1')!
  const h2 = decision.holdout.groups.find((x) => x.arm === 'H2')!
  const increment = decision.holdout.pairs.find((x) => x.pair === 'H2-H1')!
  const cohortNames = { pilot: 'Pilot 20', development: 'Development 80', additional: t('Development 新增 60', 'Development new 60'), holdout: 'Final Holdout 100' }
  const labels: Record<MetricKey, string> = {
    meanAlpha: 'Mean Alpha (bp)', direction: t('方向命中率', 'Direction accuracy'),
    nonhold: 'Non-Hold', completion: t('完成率', 'Completion'), meanTokens: t('平均 Token', 'Mean tokens'), p95: 'P95 (s)',
  }
  const qaLabels=[t('仅模型','Model only'),t('固定检索','Fixed search'),t('按需检索','On-demand'),t('已知证据','Oracle')]
  const retrievalLabels=[t('基线','Baseline'),t('加权融合','Fusion'),t('统一重排','Rerank'),t('向量模型','Embeddings'),
    t('财务重排','Finance'),t('多粒度检索','Multi-scale')]
  const decisionLabel=(arm:string) => profiles(t)[Number(arm.slice(1))] ?? arm
  const decisionTick=[t('规则','Rule'),t('基础','Basic'),t('固定检索','Fixed search'),t('历史经验','Memory'),t('条件辩论','Debate')]
  const tick=(arm:string) => view==='finance'?qaLabels[Number(arm.slice(-1))]:
    view==='retrieval'?retrievalLabels[['V1/R3','V2','V3','V4','V6','V7'].indexOf(arm)]:decisionTick[Number(arm.slice(1))]
  const chartData = view === 'finance' ? archives.financebench.map((row) => ({ arm: row.arm, value: row.answer_correct / row.answer_total * 100 }))
    : view === 'retrieval' ? [
      ...Object.entries(archives.retrieval.recall_at_5_percent).map(([arm, value]) => ({ arm, value })),
      { arm: 'V7', value: archives.retrieval_v7.public.recallAt5 * 100 },
    ] : chosen.groups.map((row) => ({ arm: row.arm, value: row[metric] == null ? null : row[metric] *
      (metric === 'meanAlpha' ? 10000 : ['direction', 'nonhold', 'completion'].includes(metric) ? 100 : 1) }))
  const chartLabel = view === 'finance' ? t('答案准确率 (%)', 'Answer accuracy (%)')
    : view === 'retrieval' ? t('公开 Page Recall@5 (%)', 'Public Page Recall@5 (%)') : labels[metric]
  return <>
    {view === 'decisions' && <div className="harness-controls cohort-controls">
      <label className="field">{t('任务集', 'Cohort')}<select value={cohort} onChange={(e) => setCohort(e.currentTarget.value as Cohort)}>
        {cohorts.map((key) => <option key={key} value={key}>{cohortNames[key]}</option>)}</select></label>
      <label className="field">{t('图表指标', 'Chart metric')}<select value={metric} onChange={(e) => setMetric(e.currentTarget.value as MetricKey)}>
        {metrics.map((key) => <option key={key} value={key}>{labels[key]}</option>)}</select></label>
    </div>}
    <div className="overview-grid bench-grid">
      <Panel title={view === 'finance' ? 'FinanceBench · ' + chartLabel
        : view === 'retrieval' ? t('检索版本公开复评', 'Public retrieval re-evaluation')
          : cohortNames[cohort] + ' · ' + chartLabel}
        note={view === 'finance' ? t('每组 99 题 · 答案裁决后', '99 questions per arm · adjudicated answers')
          : view === 'retrieval' ? t('FinanceBench 公开分区 · 99 道题 · 页级召回', 'FinanceBench public split · 99 items · page-level recall')
            : t('每组固定计划分母 · Alpha 按有效结算', 'Fixed per-arm plan · Alpha on valid settlements')}>
        <Chart label={chartLabel}>
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData} margin={{ top: 10, right: 16, left: 0, bottom: 4 }}>
              <CartesianGrid vertical={false} stroke="var(--border)" strokeDasharray="3 5"/>
              <XAxis dataKey="arm" tickFormatter={tick} tick={axis} axisLine={false} tickLine={false}/><YAxis width={60} tick={axis} axisLine={false} tickLine={false}/>
              <ReferenceLine y={0} stroke="var(--muted)"/>
              <Tooltip labelFormatter={(arm)=>tick(String(arm))} contentStyle={tooltip} cursor={{ fill: 'var(--hover)' }} formatter={(v) => [number(Number(v), 2), chartLabel]}/>
              <Bar dataKey="value" maxBarSize={68} radius={4} isAnimationActive={false}>
                {chartData.map((row, i) => <Cell key={row.arm} fill={view === 'retrieval'
                  ? (i === chartData.length - 1 ? 'var(--accent)' : 'var(--chart-muted)')
                  : (i === 2 ? 'var(--accent)' : 'var(--chart-muted)')}/>)}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </Chart>
      </Panel>
      {view === 'retrieval' ? <Panel title={t('多粒度检索公开结果', 'Multi-scale public results')} note={t('Calibration 不进入此图或公开分母', 'Calibration is kept out of this chart and public denominator')}>
        <div className="definition-list">
          <Metric label="Page Recall@5" value={pct(retrievalV7.public.recallAt5, 2)} color="accent"/>
          <Metric label="Candidate Oracle@5" value={pct(retrievalV7.public.candidateOracleAt5, 2)} note={t('标签依赖的理论上限', 'Label-dependent theoretical ceiling')}/>
          <Metric label={t('文档召回@5', 'Document Recall@5')} value={pct(retrievalV7.public.documentRecallAt5, 2)}/>
          <Metric label={t('Mean / P95 延迟', 'Mean / P95 latency')} value={number(retrievalV7.public.meanLatencyMs / 1000, 2) + ' / ' + number(retrievalV7.public.p95LatencyMs / 1000, 2) + ' s'}/>
        </div>
        <Source id="retrieval_v7_public" t={t}/>
      </Panel> : view === 'finance' ? <Panel title={t('问答结论', 'Question answering findings')} note={t('固定与按需检索 · 各 99 题','Fixed vs. on-demand retrieval · 99 questions each')}>
        <div className="definition-list">
          <Metric label="Fixed RAG" value={pct(archives.financebench[1].answer_correct / archives.financebench[1].answer_total)} note="46 / 99"/>
          <Metric label="Agentic RAG" value={pct(archives.financebench[2].answer_correct / archives.financebench[2].answer_total)} note="68 / 99" color="accent"/>
        </div>
        <p className="callout">{t('在此问答实验中，模型可以用观察结果决定是否追加检索。', 'In this QA experiment, the model could use observations to decide whether to retrieve more evidence.')}</p>
        <Source id="financebench" t={t}/>
      </Panel> : <Panel title={t('Holdout 配置结论', 'Holdout profile decision')} note={t('带检索对照基础配置 · 有效共同任务 ', 'Retrieval vs. basic · valid common tasks ') + increment.n}
        action={<Badge tone="good">{t('默认候选为基础配置', 'Basic is the default candidate')}</Badge>}>
        <div className="definition-list">
          <Metric label={t('配对 Alpha', 'Paired Alpha')} value={bp(increment.delta, true) + ' bp'}/>
          <Metric label="95% CI" value={'[' + bp(increment.ci[0], true) + ', ' + bp(increment.ci[1], true) + '] bp'}/>
          <Metric label={t('额外记账 Token', 'Extra charged tokens')} value={pct(h2.tokens / h1.tokens - 1)}/>
        </div>
        <p className="callout">{t('区间跨零，带检索配置继续用于研究。Alpha 是历史决策评测指标。', 'The interval crosses zero. The retrieval profile remains a research configuration. Alpha is a historical decision metric.')}</p>
        <Source id="holdout" t={t}/>
      </Panel>}
    </div>
    {view === 'finance' ? <Panel title={t('FinanceBench 四组指标', 'FinanceBench arm statistics')}>
      <Table label="FinanceBench" headers={[t('组别', 'Arm'), t('准确率', 'Accuracy'), t('证据页召回', 'Evidence page recall'), t('完成率', 'Completion'), t('记账 Token', 'Charged tokens'), t('平均 Token', 'Mean tokens'), t('平均耗时 (s)', 'Mean latency (s)'), 'P95 (s)']}>
        {archives.financebench.map((row, i) => <tr key={row.arm}><td><strong>{qaLabels[i]}</strong></td>
          <td>{pct(row.answer_correct / row.answer_total)}<small className="cell-note">{row.answer_correct}/{row.answer_total}</small></td>
          <td>{pct(row.page_proxy_evidence_recall)}</td><td>{pct(row.completion)}</td><td>{number(row.total_tokens)}</td>
          <td>{number(row.mean_tokens, 2)}</td><td>{number(row.latency_mean_seconds, 2)}</td><td>{number(row.latency_p95_seconds, 2)}</td></tr>)}
      </Table>
      <p className="muted fine">{t('页级召回是证据代理指标。问答内容公开，可能受预训练暴露影响；未解决评分由原实验中的独立 Codex 审核完成。', 'Page recall is an evidence proxy. The public questions may have been seen during pretraining. The original evaluation used independent Codex adjudication for unresolved scores.')}</p>
      <Source id="financebench" t={t}/>
    </Panel> : view === 'retrieval' ? <>
      <div className="overview-grid">
        <Panel title={t('Calibration · 配置选择集', 'Calibration · configuration-selection split')}
          note={t('49 道题 · 与公开复评分开统计', '49 questions · reported separately from public re-evaluation')}>
          <div className="definition-list">
            <Metric label="Page Recall@5" value={pct(retrievalV7.calibration.recallAt5, 2)}/>
            <Metric label="Candidate Oracle@5" value={pct(retrievalV7.calibration.candidateOracleAt5, 2)}/>
            <Metric label={t('公司留出排序选择', 'Company-held-out ranking selection')} value={pct(retrievalV7.calibration.companyHeldOutRecallAt5, 2)}/>
          </div>
          <p className="callout">{t('80.61% 是 Calibration 结果，不能当作公开测试成绩。79.59% 条件于全 Calibration 选出的候选池与输入视图。', '80.61% is a Calibration result, not the public score. 79.59% is conditional on the candidate pool and view selected using all Calibration data.')}</p>
          <Source id="retrieval_v7_calibration" t={t}/>
        </Panel>
        <Panel title={t('多粒度检索相对上一版的变化', 'Multi-scale retrieval versus its predecessor')}>
          <div className="definition-list">
            <Metric label={t('页级召回变化', 'Change in page recall')} value={pct(v6RecallAt5 / 100, 2) + ' → ' + pct(retrievalV7.public.recallAt5, 2)}/>
            <Metric label={t('候选理论上限变化', 'Change in candidate ceiling')}
              value={pct(retrievalV7.v6Public.candidateOracleAt5, 2) + ' → ' + pct(retrievalV7.public.candidateOracleAt5, 2)}/>
            <Metric label={t('公司聚类配对差值 · 95% CI', 'Company-cluster paired delta · 95% CI')}
              value={'+' + number(retrievalV7.public.deltaVsV6 * 100, 2) + ' pp · [' +
                number(retrievalV7.public.pairedVsV6Ci[0] * 100, 2) + ', ' +
                number(retrievalV7.public.pairedVsV6Ci[1] * 100, 2) + ']'}
              note={t('18 改善 · 10 下降 · 71 持平', '18 improved · 10 regressed · 71 tied')}/>
            <Metric label={t('池内排序损失', 'In-pool ranking loss')} value={number(retrievalOracleLoss, 2) + ' pp'}/>
            <Metric label={t('候选覆盖损失', 'Candidate coverage loss')} value={number(retrievalCoverageLoss, 2) + ' pp'}/>
          </div>
          <p className="callout">{t('Candidate Oracle@5 依赖 Gold 标签，仅是离线理论上限，不是可部署算法。公开复评未达到 80% 研究目标。', 'Candidate Oracle@5 depends on Gold labels and is an offline ceiling, not a deployable method. Public re-evaluation fell short of the 80% research target.')}</p>
          <Source id="retrieval_v7_public" t={t}/>
        </Panel>
      </div>
      <Panel title={t('研究配置与适用范围', 'Research configuration and scope')}>
        <div className="definition-list">
          <Metric label={t('候选池', 'Candidate pool')} value={retrievalV7.configuration.pool}/>
          <Metric label="Reranker" value={retrievalV7.configuration.model + ' · ' + retrievalV7.configuration.precision}/>
          <Metric label={t('输入视图 / 上限', 'Input view / cap')} value={retrievalV7.configuration.view + ' · ' + number(retrievalV7.configuration.maxInputTokens) + ' tokens'}/>
          <Metric label={t('最终返回', 'Final return cap')} value={'Top-' + retrievalV7.configuration.returnTopK + ' original chunks'}/>
        </div>
        <p className="callout">{t('多粒度检索是未微调的质量优先研究配置，默认运行配置保持原样。FinanceBench 公开题已在历史实验中重复使用；独立泛化验证尚未完成。', 'Multi-scale retrieval is an untuned research configuration; runtime defaults are unchanged. FinanceBench public questions have prior reuse; independent generalization validation is incomplete.')}</p>
        <Source id="retrieval_v7_freeze" t={t}/>
      </Panel>
    </> : <>
      <Panel title={cohortNames[cohort] + t(' · 分组结果', ' · Arm statistics')}>
        <Table label={t('金融决策分组结果', 'Financial decision arm statistics')} headers={[t('组别', 'Arm'), t('完成', 'Completed'), 'Mean α (bp)', 'Median α (bp)', t('方向命中率', 'Direction accuracy'), 'Non-Hold', t('记账 Token', 'Charged tokens'), 'P95 (s)']}>
          {chosen.groups.map((row) => <tr key={row.arm}><td><strong>{decisionLabel(row.arm)}</strong></td><td>{row.completed}/{row.planned}<small className="cell-note">{pct(row.completion)}</small></td>
            <td>{bp(row.meanAlpha)}</td><td>{bp(row.medianAlpha)}</td><td>{pct(row.direction)}<small className="cell-note">n={row.directionN}</small></td>
            <td>{pct(row.nonhold)}</td><td>{number(row.tokens)}</td><td>{number(row.p95, 2)}</td></tr>)}
        </Table>
        <Source id={cohort === 'additional' ? 'development' : cohort} t={t}/>
      </Panel>
      <Panel title={t('配对 Alpha 差与 95% 置信区间', 'Paired Alpha differences and 95% intervals')} note={t('以共同成功且有效结算任务配对，使用时间区块 Bootstrap。', 'Common successful, settled tasks; time-block bootstrap.')}>
        <Table label={t('配对比较数据', 'Paired differences')} headers={[t('对照', 'Comparison'), t('配对数', 'Pairs'), 'Δ Alpha (bp)', '95% CI (bp)']}>
          {chosen.pairs.map((row) => <tr key={row.pair}><td><strong>{row.pair.split('-').map(decisionLabel).join(' − ')}</strong></td><td>{row.n}</td><td>{bp(row.delta, true)}</td>
            <td>[{bp(row.ci[0], true)}, {bp(row.ci[1], true)}]</td></tr>)}
        </Table>
      </Panel>
    </>}
    <Panel title={t('结果边界', 'Evaluation limits')}>
      {view === 'retrieval' ? <ul className="limitations">
        <li>{t('公开 Page Recall@5 为 68.01%，未达到80%研究目标；Calibration 80.61% 单独报告。', 'Public Page Recall@5 was 68.01%, below the 80% research target; Calibration at 80.61% is reported separately.')}</li>
        <li>{t('该结果来自曾重复用于历史复评的公开数据，不能作为独立泛化结果。', 'The study uses public data previously reused in historical re-evaluations, so it is not independent generalization evidence.')}</li>
        <li>{t('多粒度检索延迟较高，归档未做微调。', 'The multi-scale method is slower. The archived run used no fine-tuning.')}</li>
        <li>{t('FinanceBench 46.5%→68.7% 是此前的问答准确率结果，与页级证据召回使用不同评测口径。', 'FinanceBench 46.5%→68.7% is an earlier QA accuracy result, measured separately from page-level recall.')}</li>
      </ul> : <ul className="limitations">
        <li>{t('历史财务重排达到 59.09%，多粒度方案达到 68.01%。金融决策采用固定查询，问答实验独立评估按需追加检索。', 'Financial reranking reached 59.09%; multi-scale retrieval reached 68.01%. Financial decisions use fixed queries, while on-demand searches were evaluated separately for QA.')}</li>
        <li>{t('离线 Memory 压缩尚未证明稳定决策收益，条件 Debate 未通过真实 Pilot P95 门槛。', 'Offline Memory compaction did not establish reliable decision gains. Conditional Debate missed the real Pilot P95 gate.')}</li>
        <li>{t('Development 有两次未重试的真实 API 超时。完整 80 题包含 20 道用于配置选择的 Pilot 题。', 'Development includes two terminal API timeouts. Its 80 tasks include the 20 used for Pilot selection.')}</li>
        <li>{t('留出集的检索配置增量区间跨零。实际投资表现未做验证，引用合法性只反映审计约束。', 'The Holdout interval crosses zero. Live investment performance was not measured. Citation validity checks audit constraints.')}</li>
      </ul>}
    </Panel>
  </>
}

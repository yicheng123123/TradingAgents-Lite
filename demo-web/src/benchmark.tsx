import { useState } from 'react'
import { Bar, BarChart, CartesianGrid, Cell, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { archives, bp, number, pct, type T } from './data'
import { axis, Badge, Chart, Metric, PageHeading, Panel, Provenance, Source, Table, tooltip } from './ui'

const names = ['LLM Only', 'Fixed RAG', 'Agentic RAG', 'Oracle Evidence']
const cohorts = ['pilot', 'development', 'additional', 'holdout'] as const
type Cohort = typeof cohorts[number]
const metrics = ['meanAlpha', 'direction', 'nonhold', 'completion', 'meanTokens', 'p95'] as const
type MetricKey = typeof metrics[number]

export function Benchmark({ t }: { t: T }) {
  const [view, setView] = useState<'finance' | 'decisions'>('finance')
  const [cohort, setCohort] = useState<Cohort>('holdout')
  const [metric, setMetric] = useState<MetricKey>('meanAlpha')
  const { decision } = archives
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
  const chartData = view === 'finance' ? archives.financebench.map((row) => ({ arm: row.arm, value: row.answer_correct / row.answer_total * 100 }))
    : chosen.groups.map((row) => ({ arm: row.arm, value: row[metric] == null ? null : row[metric] *
      (metric === 'meanAlpha' ? 10000 : ['direction', 'nonhold', 'completion'].includes(metric) ? 100 : 1) }))
  const chartLabel = view === 'finance' ? t('答案准确率 (%)', 'Answer accuracy (%)') : labels[metric]
  return <>
    <PageHeading title={t('基准评测', 'Benchmark')} description={t('真实发布归档 · 问答、金融决策与质量成本的原始统计口径。', 'Published evaluation records for question answering, financial decisions and resource costs.')}>
      <Provenance synthetic={false} t={t}/>
    </PageHeading>
    <div className="segmented" role="group" aria-label={t('评测类型', 'Evaluation type')}>
      <button type="button" aria-pressed={view === 'finance'} onClick={() => setView('finance')}>FinanceBench</button>
      <button type="button" aria-pressed={view === 'decisions'} onClick={() => setView('decisions')}>{t('金融决策', 'Financial decisions')}</button>
    </div>
    {view === 'decisions' && <div className="harness-controls cohort-controls">
      <label className="field">{t('任务集', 'Cohort')}<select value={cohort} onChange={(e) => setCohort(e.currentTarget.value as Cohort)}>
        {cohorts.map((key) => <option key={key} value={key}>{cohortNames[key]}</option>)}</select></label>
      <label className="field">{t('图表指标', 'Chart metric')}<select value={metric} onChange={(e) => setMetric(e.currentTarget.value as MetricKey)}>
        {metrics.map((key) => <option key={key} value={key}>{labels[key]}</option>)}</select></label>
    </div>}
    <div className="overview-grid bench-grid">
      <Panel title={view === 'finance' ? 'FinanceBench · ' + chartLabel : cohortNames[cohort] + ' · ' + chartLabel}
        note={view === 'finance' ? t('每组 99 题 · 答案裁决后', '99 questions per arm · adjudicated answers')
          : t('每组固定计划分母 · Alpha 按有效结算', 'Fixed per-arm plan · Alpha on valid settlements')}>
        <Chart label={chartLabel}>
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData} margin={{ top: 10, right: 16, left: 0, bottom: 4 }}>
              <CartesianGrid vertical={false} stroke="var(--border)" strokeDasharray="3 5"/>
              <XAxis dataKey="arm" tick={axis} axisLine={false} tickLine={false}/><YAxis width={60} tick={axis} axisLine={false} tickLine={false}/>
              <ReferenceLine y={0} stroke="var(--muted)"/>
              <Tooltip contentStyle={tooltip} cursor={{ fill: 'var(--hover)' }} formatter={(v) => [number(Number(v), 2), chartLabel]}/>
              <Bar dataKey="value" maxBarSize={68} radius={4} isAnimationActive={false}>
                {chartData.map((row, i) => <Cell key={row.arm} fill={i === 2 ? 'var(--accent)' : 'var(--chart-muted)'}/>)}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </Chart>
      </Panel>
      <Panel title={t('Holdout 配置结论', 'Holdout profile decision')} note={t('H2 − H1 · 有效共同任务 ', 'H2 − H1 · valid common tasks ') + increment.n}
        action={<Badge tone="good">{t('默认候选', 'Default')} H1</Badge>}>
        <div className="definition-list">
          <Metric label={t('配对 Alpha', 'Paired Alpha')} value={bp(increment.delta, true) + ' bp'}/>
          <Metric label="95% CI" value={'[' + bp(increment.ci[0], true) + ', ' + bp(increment.ci[1], true) + '] bp'}/>
          <Metric label={t('额外记账 Token', 'Extra charged tokens')} value={pct(h2.tokens / h1.tokens - 1)}/>
        </div>
        <p className="callout">{t('区间跨零，H2 保留为 RAG 研究配置。Alpha 是历史决策评测指标。', 'The interval crosses zero. H2 remains the RAG research profile. Alpha is a historical decision metric.')}</p>
        <Source id="holdout" t={t}/>
      </Panel>
    </div>
    {view === 'finance' ? <Panel title={t('FinanceBench 四组指标', 'FinanceBench arm statistics')}>
      <Table label="FinanceBench" headers={[t('组别', 'Arm'), t('准确率', 'Accuracy'), t('证据页召回', 'Evidence page recall'), t('完成率', 'Completion'), t('记账 Token', 'Charged tokens'), t('平均 Token', 'Mean tokens'), t('平均耗时 (s)', 'Mean latency (s)'), 'P95 (s)']}>
        {archives.financebench.map((row, i) => <tr key={row.arm}><td><strong>{row.arm}</strong> {names[i]}</td>
          <td>{pct(row.answer_correct / row.answer_total)}<small className="cell-note">{row.answer_correct}/{row.answer_total}</small></td>
          <td>{pct(row.page_proxy_evidence_recall)}</td><td>{pct(row.completion)}</td><td>{number(row.total_tokens)}</td>
          <td>{number(row.mean_tokens, 2)}</td><td>{number(row.latency_mean_seconds, 2)}</td><td>{number(row.latency_p95_seconds, 2)}</td></tr>)}
      </Table>
      <p className="muted fine">{t('页级召回是证据代理指标。问答内容公开，可能受预训练暴露影响；未解决评分由原实验中的独立 Codex 审核完成。', 'Page recall is an evidence proxy. The public questions may have been seen during pretraining. The original evaluation used independent Codex adjudication for unresolved scores.')}</p>
      <Source id="financebench" t={t}/>
    </Panel> : <>
      <Panel title={cohortNames[cohort] + t(' · 分组结果', ' · Arm statistics')}>
        <Table label={t('金融决策分组结果', 'Financial decision arm statistics')} headers={[t('组别', 'Arm'), t('完成', 'Completed'), 'Mean α (bp)', 'Median α (bp)', t('方向命中率', 'Direction accuracy'), 'Non-Hold', t('记账 Token', 'Charged tokens'), 'P95 (s)']}>
          {chosen.groups.map((row) => <tr key={row.arm}><td><strong>{row.arm}</strong></td><td>{row.completed}/{row.planned}<small className="cell-note">{pct(row.completion)}</small></td>
            <td>{bp(row.meanAlpha)}</td><td>{bp(row.medianAlpha)}</td><td>{pct(row.direction)}<small className="cell-note">n={row.directionN}</small></td>
            <td>{pct(row.nonhold)}</td><td>{number(row.tokens)}</td><td>{number(row.p95, 2)}</td></tr>)}
        </Table>
        <Source id={cohort === 'additional' ? 'development' : cohort} t={t}/>
      </Panel>
      <Panel title={t('配对 Alpha 差与 95% 置信区间', 'Paired Alpha differences and 95% intervals')} note={t('以共同成功且有效结算任务配对，使用时间区块 Bootstrap。', 'Common successful, settled tasks; time-block bootstrap.')}>
        <Table label={t('配对比较数据', 'Paired differences')} headers={[t('对照', 'Comparison'), t('配对数', 'Pairs'), 'Δ Alpha (bp)', '95% CI (bp)']}>
          {chosen.pairs.map((row) => <tr key={row.pair}><td><strong>{row.pair}</strong></td><td>{row.n}</td><td>{bp(row.delta, true)}</td>
            <td>[{bp(row.ci[0], true)}, {bp(row.ci[1], true)}]</td></tr>)}
        </Table>
      </Panel>
    </>}
    <Panel title={t('结果边界', 'Evaluation limits')}>
      <ul className="limitations">
        <li>{t('V6 Recall@5 为 59.09%，低于 70% 目标。H2 使用 V3/S3 固定查询，FinanceBench FB2 使用 Agentic RAG。', 'V6 Recall@5 was 59.09%, below the 70% target. H2 uses V3/S3 fixed queries. FinanceBench FB2 uses Agentic RAG.')}</li>
        <li>{t('离线 Memory 压缩尚未证明稳定决策收益，条件 Debate 未通过真实 Pilot P95 门槛。', 'Offline Memory compaction did not establish reliable decision gains. Conditional Debate missed the real Pilot P95 gate.')}</li>
        <li>{t('Development 有两次未重试的真实 API 超时。完整 80 题包含 20 道用于配置选择的 Pilot 题。', 'Development includes two terminal API timeouts. Its 80 tasks include the 20 used for Pilot selection.')}</li>
        <li>{t('Holdout 的 H2 增量区间跨零。实际投资表现未做验证，引用合法性只反映审计约束。', 'The Holdout interval crosses zero. Live investment performance was not measured. Citation validity checks audit constraints.')}</li>
      </ul>
    </Panel>
  </>
}

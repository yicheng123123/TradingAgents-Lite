import { ArrowRight, ArrowUpRight, Braces, ChartNoAxesCombined, Database, GitBranch, GraduationCap, ShieldCheck } from 'lucide-react'
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { archives, number, pct, repo, type T } from './data'
import { axis, Badge, Chart, Flow, Metric, Panel, Source, tooltip } from './ui'

export const recall = [
  ...Object.entries(archives.retrieval.recall_at_5_percent).map(([version, value]) => ({
    version: version.split('/')[0], value,
  })),
  { version: 'V7', value: archives.retrieval_v7.public.recallAt5 * 100 },
]

export function RecallChart({ t }: { t: T }) {
  return <Chart label={t('六个版本的页级 Recall@5', 'Page Recall@5 across six revisions')}>
    <ResponsiveContainer width="100%" height="100%" minWidth={0}>
      <LineChart data={recall} margin={{ top: 12, right: 18, bottom: 4, left: 0 }}>
        <CartesianGrid vertical={false} stroke="var(--border)" strokeDasharray="3 5" />
        <XAxis dataKey="version" tick={axis} axisLine={false} tickLine={false} tickMargin={8} />
        <YAxis width={47} domain={[30, 75]} ticks={[30, 40, 50, 60, 70]} tickFormatter={(x) => x + '%'}
          tick={axis} axisLine={false} tickLine={false} />
        <Tooltip contentStyle={tooltip} formatter={(value) => [number(Number(value), 2) + '%', 'Recall@5']} />
        <Line type="linear" dataKey="value" stroke="var(--accent)" strokeWidth={2.6}
          dot={{ r: 4, strokeWidth: 2, fill: 'var(--panel)' }} activeDot={{ r: 6 }} isAnimationActive={false} />
      </LineChart>
    </ResponsiveContainer>
  </Chart>
}

export function Overview({ t, begin }: { t: T; begin: () => void }) {
  const { financebench, memory, harness, decision, retrieval_v7: retrievalV7 } = archives
  const holdoutCompleted = decision.holdout.groups.reduce((n, item) => n + item.completed, 0)
  const holdoutPlanned = decision.holdout.groups.reduce((n, item) => n + item.planned, 0)
  return <>
    <section className="overview-intro">
      <div className="intro-copy">
        <div className="release-line"><span className="status-dot" /> v1.0.0 <span className="intro-divider" />{t('金融研究 Agent', 'Financial research agent')}</div>
        <h1>TradingAgents-Lite</h1>
        <p>{t('从时点约束、证据检索到可审计决策。用交互式回放走查系统，也可以直接核对真实实验的原始归档。',
          'Explore the system from point-in-time inputs and evidence retrieval to auditable decisions. Replay the workflow and verify the original evaluation records.')}</p>
        <div className="intro-actions">
          <button className="button primary" type="button" onClick={begin}><GraduationCap size={17}/>{t('开始面试导览', 'Start interview tour')}<ArrowRight size={15}/></button>
          <a className="button" href="#/research">{t('打开研究工作区', 'Open research workspace')}</a>
        </div>
      </div>
      <div className="release-card">
        <div className="release-card-head"><ShieldCheck size={18}/><span>{t('发布配置', 'Release profiles')}</span></div>
        <div className="release-row"><div><strong>H1 / Basic</strong><small>{t('成本优先的默认候选', 'Cost-first default candidate')}</small></div><Badge tone="good">{t('默认', 'Default')}</Badge></div>
        <div className="release-row"><div><strong>H2 / S3 + C1</strong><small>{t('固定查询 RAG', 'Fixed-query RAG')}</small></div><Badge>{t('研究', 'Research')}</Badge></div>
        <a href={repo + '/releases/tag/v1.0.0'} target="_blank" rel="noreferrer">{t('查看发布记录', 'Release notes')}<ArrowUpRight size={13}/></a>
      </div>
    </section>
    <div className="overview-metrics">
      <div className="metric-card"><Metric label="FinanceBench" value={pct(financebench[1].answer_correct / financebench[1].answer_total) + ' → ' + pct(financebench[2].answer_correct / financebench[2].answer_total)}
        note={t('固定检索 → Agentic RAG · 99 公开题', 'Fixed retrieval → Agentic RAG · 99 public questions')} color="accent"/><Source id="financebench" t={t}/></div>
      <div className="metric-card"><Metric label={t('页级 Recall@5', 'Page Recall@5')}
        value={number(archives.retrieval.recall_at_5_percent['V1/R3'], 2) + '% → ' + pct(retrievalV7.public.recallAt5, 2)}
        note={t('V1/R3 → V7 · +' + number(retrievalV7.public.deltaVsR3 * 100, 2) + ' 个百分点 · Oracle@5 ' + pct(retrievalV7.public.candidateOracleAt5, 2) + '（标签依赖理论上限）', 'V1/R3 → V7 · +' + number(retrievalV7.public.deltaVsR3 * 100, 2) + ' pp · Oracle@5 ' + pct(retrievalV7.public.candidateOracleAt5, 2) + ' (label-dependent upper bound)')} color="accent"/>
        <Source id="retrieval_v7_public" t={t}/></div>
      <div className="metric-card"><Metric label="Final Holdout" value={holdoutCompleted + '/' + holdoutPlanned}
        note={t('完成实例 · 记录到的 PIT 违规 ' + decision.holdout.pit, 'Completed instances · ' + decision.holdout.pit + ' recorded PIT violations')} color="good"/><Source id="holdout" t={t}/></div>
    </div>
    <div className="overview-grid">
      <Panel title={t('公开检索复评', 'Public retrieval evaluation')} note={t('FinanceBench · 页级证据 · Recall@5', 'FinanceBench · page evidence · Recall@5')}
        action={<a href="#/retrieval" className="text-link">{t('检索实验室', 'Retrieval Lab')}<ArrowUpRight size={15}/></a>}>
        <RecallChart t={t}/>
        <p className="callout">{t('V7：99 道公开题 ' + pct(retrievalV7.public.recallAt5, 2) + '；' + pct(retrievalV7.calibration.recallAt5, 2) + ' 属于独立的 Calibration 分区。公开集已重复用于历史复评，尚未完成独立泛化验证。', 'V7: ' + pct(retrievalV7.public.recallAt5, 2) + ' on 99 public questions. ' + pct(retrievalV7.calibration.recallAt5, 2) + ' is from the separate Calibration split. The public set has prior reuse; independent generalization is not yet validated.')}</p>
        <Source id="retrieval_v7_public" t={t}/>
      </Panel>
      <Panel title={t('离线消融', 'Offline ablations')} note={t('复用发布版实验归档', 'From the published experiment archives')}>
        <div className="ablation-row"><Database size={17}/><div><strong>{t('Memory 文本体积', 'Memory context size')}</strong><small>{number(memory.context_bytes_before)} → {number(memory.context_bytes_after)} bytes</small></div><b>−{pct(1 - memory.context_bytes_after / memory.context_bytes_before)}</b></div>
        <div className="ablation-row"><GitBranch size={17}/><div><strong>{t('Debate 角色调用', 'Debate role calls')}</strong><small>{harness.role_calls_D1} → {harness.role_calls_D2} {t('次', 'calls')}</small></div><b>−{pct(1 - harness.role_calls_D2 / harness.role_calls_D1, 0)}</b></div>
        <div className="ablation-row"><ShieldCheck size={17}/><div><strong>{t('故障恢复完成率', 'Fault recovery completion')}</strong><small>5/60 → 45/60</small></div><b>{pct(harness.fault_success_F0[0] / harness.fault_success_F0[1])} → {pct(harness.fault_success_F1[0] / harness.fault_success_F1[1], 0)}</b></div>
        <div className="inline-sources"><Source id="memory" t={t}/><Source id="harness" t={t}/></div>
      </Panel>
    </div>
    <Panel title={t('系统架构', 'System architecture')} note={t('LangGraph 核心流程 · 历史结果封存后独立结算', 'LangGraph graph · independent settlement after sealing')}
      action={<a href={repo + '/blob/v1.0.0/docs/architecture.md'} target="_blank" rel="noreferrer" className="text-link">{t('架构文档', 'Architecture notes')}<ArrowUpRight size={15}/></a>}>
      <Flow nodes={['Task', 'PIT Preparation', 'Analyst', 'MarketReport', 'Trader', 'Verifier', 'Risk Manager', 'Decision']}/>
      <div className="architecture-options">
        <div><Braces size={18}/><strong>Analyst</strong><p>{t('金融工具 · 可选 S3 + C1', 'Financial tools · optional S3 + C1')}</p></div>
        <div><GitBranch size={18}/><strong>Trader</strong><p>{t('可选 Memory 与顺序 Bull / Bear', 'Optional Memory and sequential Bull / Bear')}</p></div>
        <div><ShieldCheck size={18}/><strong>Harness</strong><p>{t('原子预留、Schema、检查点、隔离', 'Atomic reservation, schema, checkpoint, isolation')}</p></div>
        <div><ChartNoAxesCombined size={18}/><strong>{t('独立结算', 'Settlement')}</strong><p>{t('预测封存后读取下一阶段行情', 'Reads future outcomes after prediction seal')}</p></div>
      </div>
      <div className="tech-strip"><span>{t('运行时', 'Runtime')}</span> Python · LangGraph · MCP · SQLite · Qdrant <span>{t('演示', 'Demo')}</span> React · TypeScript · Vite</div>
    </Panel>
  </>
}

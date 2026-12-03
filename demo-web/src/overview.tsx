import { Activity, ArrowDown, FileCheck2, GitFork, Play, ScanSearch, ShieldCheck, Terminal } from 'lucide-react'
import { archives, number, pct, repo, type SourceKey, type T } from './data'
import { href } from './routes'
import { Source } from './ui'

export function Overview({ t, begin }: { t: T; begin: () => void }) {
  const { financebench, harness, decision, retrieval_v7: v7 } = archives
  const total = decision.holdout.groups.reduce((n, row) => n + row.planned, 0)
  const completed = decision.holdout.groups.reduce((n, row) => n + row.completed, 0)
  const results: { label: string; value: string; note: string; source: SourceKey; path: string }[] = [
    { label: t('金融问答', 'Financial answers'), value: pct(financebench[1].answer_correct / financebench[1].answer_total) + ' → ' + pct(financebench[2].answer_correct / financebench[2].answer_total),
      note: t('允许 Agent 按需追加检索后，回答正确的比例提高。', 'More answers were correct when the agent could retrieve evidence as needed.'), source: 'financebench', path: 'qa' },
    { label: t('证据进入前五', 'Evidence in the top five'), value: number(archives.retrieval.recall_at_5_percent['V1/R3'], 2) + '% → ' + pct(v7.public.recallAt5, 2),
      note: t('在公开复评中，前五条检索结果覆盖了更多正确的证据页。', 'The top five results recovered more relevant pages in the public re-evaluation.'), source: 'retrieval_v7_public', path: 'retrieval' },
    { label: t('故障下完成任务', 'Completion under faults'), value: pct(harness.fault_success_F0[0] / harness.fault_success_F0[1]) + ' → ' + pct(harness.fault_success_F1[0] / harness.fault_success_F1[1]),
      note: t('在离线故障注入中，有界恢复帮助更多任务完成。', 'Bounded recovery completed more cases in offline fault injection.'), source: 'harness', path: 'reliability' },
    { label: t('最终留出集', 'Final holdout'), value: completed + '/' + total,
      note: t('所有评测实例完成，记录到的未来信息违规为 ' + decision.holdout.pit + '。', 'All planned runs completed, with ' + decision.holdout.pit + ' recorded cutoff violations.'), source: 'holdout', path: 'decision' },
  ]
  const stages = [
    { icon: Terminal, label: 'Input', title: t('股票与研究截止时点', 'Ticker & research cutoff'), note: t('明确研究对象，以及哪些信息可以使用。', 'Set the subject and the last moment information may be used.') },
    { icon: ScanSearch, label: 'Process', title: t('工具、证据与 Agent 分析', 'Tools, evidence & analysis'), note: t('分析角色读取时点内资料，再由验证器和风险门检查。', 'Agents read eligible inputs. A verifier and risk gate check the proposal.') },
    { icon: FileCheck2, label: 'Output', title: t('报告、依据与决策', 'Report, rationale & decision'), note: t('从结论回到引用、执行轨迹与用量。', 'Trace a decision back to citations, execution and resource usage.') },
  ]
  return <>
    <section className="product-hero">
      <div className="hero-copy">
        <div className="eyebrow"><Activity size={17}/>{t('可审计的多 Agent 金融研究系统', 'An Auditable Multi-Agent Financial Research System')}</div>
        <h1>TradingAgents-Lite</h1>
        <p>{t('提供股票和研究截止时点，Agent 调用金融工具、分析证据并生成研究报告。验证和风险审查完成后，每项决策都可以回查。',
          'Give the system a stock and a research cutoff. Agents use financial tools and evidence to produce a report, then verification and risk checks make the decision auditable.')}</p>
        <div className="intro-actions">
          <a className="button primary" href={href('agent-playground', 'report')}><Play size={16}/>{t('体验 Agent', 'Try Agent Demo')}</a>
          <a className="button" href={href('agent-engineering', 'workflow')}><GitFork size={16}/>{t('探索架构', 'Explore Architecture')}</a>
          <a className="hero-github" href={repo} target="_blank" rel="noreferrer">{t('GitHub 源码', 'GitHub source')}</a>
        </div>
        <p className="hero-caption">{t('浏览器内回放，无需账户或 API Key。', 'Recorded playback in the browser. No account or API key required.')}</p>
      </div>
      <div className="hero-flow" aria-label={t('从输入到输出', 'From input to output')}>
        <div className="hero-flow-title"><ShieldCheck size={17}/>{t('一条可追溯的研究流程', 'A traceable research path')}</div>
        {stages.map(({ icon: Icon, label, title, note }, index) => <div className="hero-stage" key={label}>
          <span className="hero-stage-icon"><Icon size={19}/></span><div><small>{label}</small><strong>{title}</strong><p>{note}</p></div>
          {index < stages.length - 1 && <ArrowDown className="hero-connector" size={13} aria-hidden="true"/>}
        </div>)}
      </div>
    </section>
    <section className="outcomes">
      <div className="section-head"><div><h2>{t('真实实验回答了什么', 'What the evaluations found')}</h2>
        <p>{t('四项结果来自不同实验，各自使用独立的评测口径。', 'Four results from separate experiments with distinct measurements.')}</p></div>
        <a className="text-link" href={href('evaluation')}>{t('查看实验评测', 'Explore evaluation')}</a>
      </div>
      <div className="outcome-grid">{results.map((row) => <article key={row.source}>
        <p className="outcome-label">{row.label}</p><strong>{row.value}</strong><p>{row.note}</p>
        <a href={href('evaluation', row.path)} className="text-link">{t('查看分析', 'Read findings')}</a><Source id={row.source} t={t}/>
      </article>)}</div>
    </section>
    <section className="guide-cta"><div><h2>{t('五分钟走一遍系统', 'Walk through the system in five minutes')}</h2><p>{t('从一次完整回放出发，检查证据、故障与真实实验结果。', 'Start with a replay, then inspect evidence, failure handling and measured results.')}</p></div>
      <button type="button" className="button" onClick={begin}>{t('开始面试导览', 'Start interview tour')}</button>
    </section>
  </>
}

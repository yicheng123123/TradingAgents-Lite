import { Activity, ArrowDown, FileCheck2, GitFork, Play, ScanSearch, ShieldCheck, Terminal } from 'lucide-react'
import { archives, number, pct, repo, type SourceKey, type T } from './data'
import { href } from './routes'
import { Source } from './ui'

export function Overview({ t, begin, selectFeatured }: { t: T; begin: () => void; selectFeatured: () => void }) {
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
    { icon: Terminal, label: t('输入', 'Input'), title: t('耐克 · FY2023 现金流', 'Nike · FY2023 cash flows'), note: t('确定同一公司、财年和金额单位。', 'Align the company, fiscal period and units.') },
    { icon: ScanSearch, label: t('取证', 'Process'), title: t('核对年报的三类现金流', 'Check three cash-flow categories'), note: t('确认年报申报时点和现金流正负方向。', 'Check filing availability and the direction of each flow.') },
    { icon: FileCheck2, label: t('结论', 'Output'), title: t('回答与可核对的证据', 'An answer with verifiable evidence'), note: t('查看支持答案的报表行和三种方法的历史评分。', 'Inspect the source lines and three methods’ historical scores.') },
  ]
  return <>
    <section className="product-hero">
      <div className="hero-copy">
        <div className="eyebrow"><Activity size={17}/>{t('可审计的多 Agent 金融研究系统', 'An Auditable Multi-Agent Financial Research System')}</div>
        <h1>TradingAgents-Lite</h1>
        <p>{t('耐克 FY2023 哪类活动带来了最多现金？从真实年报开始，比较三个现金流来源，再查看不同检索方法在同一道题上的历史结果。',
          'Which activity generated the most cash for Nike in FY2023? Compare three cash-flow sources in the real filing, then see how different retrieval methods scored on that question.')}</p>
        <div className="intro-actions">
          <a className="button primary" href={href('agent-playground', 'report')} onClick={selectFeatured}><Play size={16}/>{t('查看研究案例', 'View research case')}</a>
          <a className="button" href={href('agent-engineering', 'workflow')}><GitFork size={16}/>{t('探索架构', 'Explore Architecture')}</a>
          <a className="hero-github" href={repo} target="_blank" rel="noreferrer">{t('GitHub 源码', 'GitHub source')}</a>
        </div>
        <p className="hero-caption">{t('真实财报、公开历史评分。可直接查看报告，无需登录或运行模型。', 'Public filings and historical scores. Read the report without signing in or running a model.')}</p>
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
    <section className="guide-cta"><div><h2>{t('五分钟走一遍系统', 'Walk through the system in five minutes')}</h2><p>{t('从一份真实财报出发，检查对照结果、故障恢复和历史评测。', 'Start with a public filing, then inspect comparisons, fault recovery and measured results.')}</p></div>
      <button type="button" className="button" onClick={begin}>{t('开始面试导览', 'Start interview tour')}</button>
    </section>
  </>
}

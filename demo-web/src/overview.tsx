import { Activity, ArrowDown, FileCheck2, GitFork, Play, ScanSearch, ShieldCheck, Terminal } from 'lucide-react'
import { archives, number, pct, repo, type SourceKey, type T } from './data'
import { caseQuestion } from './execution'
import { href } from './routes'
import { Source } from './ui'

export function Overview({ t, begin }: { t: T; begin: () => void }) {
  const { financebench, harness, decision, retrieval_v8: v8 } = archives
  const total = decision.holdout.groups.reduce((n, row) => n + row.planned, 0)
  const completed = decision.holdout.groups.reduce((n, row) => n + row.completed, 0)
  const results: { label: string; value: string; note: string; source: SourceKey; path: string }[] = [
    { label: t('金融问答', 'Financial answers'), value: pct(financebench[1].answer_correct / financebench[1].answer_total) + ' → ' + pct(financebench[2].answer_correct / financebench[2].answer_total),
      note: t('允许 Agent 按需追加检索后，回答正确的比例提高。', 'More answers were correct when the agent could retrieve evidence as needed.'), source: 'financebench', path: 'qa' },
    { label: t('证据页 Recall@5', 'Evidence Page Recall@5'), value: number(archives.retrieval.recall_at_5_percent['V1/R3'], 2) + '% → ' + pct(v8.public.lora['recall@5'], 2),
      note: t('多粒度检索与金融 LoRA 重排序累计提高 36.03 个百分点。', 'Multi-granularity search and financial LoRA reranking improved recall by 36.03 points.'), source: 'retrieval_v8_public', path: 'retrieval' },
    { label: t('故障下完成任务', 'Completion under faults'), value: pct(harness.fault_success_F0[0] / harness.fault_success_F0[1]) + ' → ' + pct(harness.fault_success_F1[0] / harness.fault_success_F1[1]),
      note: t('在离线故障注入中，有界恢复帮助更多任务完成。', 'Bounded recovery completed more cases in offline fault injection.'), source: 'harness', path: 'reliability' },
    { label: t('最终留出集', 'Final holdout'), value: completed + '/' + total,
      note: t('所有评测实例完成，记录到的未来信息违规为 ' + decision.holdout.pit + '。', 'All planned runs completed, with ' + decision.holdout.pit + ' recorded cutoff violations.'), source: 'holdout', path: 'decision' },
  ]
  const stages = [
    { icon: Terminal, label: t('输入', 'Input'), title: t('英伟达 · 2026-03-24', 'NVIDIA · 2026-03-24'), note: caseQuestion(t) },
    { icon: ScanSearch, label: t('取证', 'Process'), title: t('取回财报与历史行情', 'Retrieve filings and market history'), note: t('逐条查看归档工具事件和引用校验。','Inspect archived tools and citation checks.') },
    { icon: FileCheck2, label: t('结论', 'Output'), title: t('回答与可核对的证据', 'An answer with verifiable evidence'), note: t('核对业务增长、毛利率风险和归档动作。','Compare business growth, margin risk and the archived decision.') },
  ]
  return <>
    <section className="product-hero">
      <div className="hero-copy">
        <div className="eyebrow"><Activity size={17}/>{t('可审计的多 Agent 金融研究系统', 'An Auditable Multi-Agent Financial Research System')}</div>
        <h1>TradingAgents-Lite</h1>
        <p>{t('用真实 Agent 执行记录演示可审计的金融研究。先看英伟达的数据中心增长与风险，再追到工具调用、财报证据和最后的研究动作。','Explore financial research through recorded Agent runs. Start with NVIDIA’s data center growth and risks, then follow the tool calls, filing evidence and final action.')}</p>
        <div className="intro-actions">
          <a className="button primary" href={href('agent-playground', 'report')}><Play size={16}/>{t('查看研究案例', 'View research case')}</a>
          <a className="button" href={href('agent-engineering', 'workflow')}><GitFork size={16}/>{t('探索架构', 'Explore Architecture')}</a>
          <a className="hero-github" href={repo} target="_blank" rel="noreferrer">{t('GitHub 源码', 'GitHub source')}</a>
        </div>
        <p className="hero-caption">{t('真实执行归档和可核对财报。浏览器无需登录或模型凭据。', 'Historical executions and verifiable filings. The browser needs no account or model credentials.')}</p>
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
    <section className="outcomes">
      <div className="section-head"><div><h2>{t('默认检索：Quality V8', 'Default retrieval: Quality V8')}</h2>
        <p>{t('金融证据链路已接入本地研究应用。', 'The financial evidence pipeline is integrated into the local research app.')}</p></div>
        <a className="text-link" href={href('rag-explorer', 'optimization')}>{t('查看检索原理', 'Explore retrieval')}</a>
      </div>
      <div className="outcome-grid">
        <article><p className="outcome-label">QUALITY V8</p>
          <strong>Chunk / Page / Table → P4 Hybrid → Qwen3 LoRA → Top-5 → C1</strong>
          <p>{t('默认本地应用配置。按任务时点过滤来源，缺少已校验模型与索引资产时明确报错，不会回退冒充 V8。', 'Default local-app profile. Sources are filtered by task cutoff; missing verified model or index assets raise an error, with no fallback presented as V8.')}</p>
        </article>
        <article><p className="outcome-label">FAST S3</p>
          <strong>{t('轻量可选路径', 'Optional lightweight path')}</strong>
          <p>{t('为现有较早任务快照保留 BM25 + Dense S3 检索。', 'BM25 + Dense S3 remains available for the existing older task snapshots.')}</p>
        </article>
        <article><p className="outcome-label">REPLAY MODE</p>
          <strong>{t('真实归档轨迹', 'Recorded execution traces')}</strong>
          <p>{t('GitHub Pages 展示已归档执行和实验数据，不连接本地 GPU、GLM 或未实现的 Live 后端。', 'GitHub Pages displays archived runs and results; it does not connect to the local GPU, GLM, or an unimplemented Live backend.')}</p>
        </article>
      </div>
    </section>
    <section className="guide-cta"><div><h2>{t('五分钟走一遍系统', 'Walk through the system in five minutes')}</h2><p>{t('从一份真实财报出发，检查对照结果、故障恢复和历史评测。', 'Start with a public filing, then inspect comparisons, fault recovery and measured results.')}</p></div>
      <button type="button" className="button" onClick={begin}>{t('开始面试导览', 'Start interview tour')}</button>
    </section>
  </>
}

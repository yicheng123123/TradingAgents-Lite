import { BookOpen, ExternalLink, FileCheck2, FileSearch, ListChecks, Pause, Play, Scale, Search } from 'lucide-react'
import { useEffect, useState } from 'react'
import { archives, number, pct, type T } from './data'
import { Brief, SectionNav, SourceLink } from './product-ui'
import { href } from './routes'
import { armNames, filedRows, localized, reportUrl, researchSource, scoresUrl, studies, type Study, type StudyId } from './studies'
import { Badge, Metric, Panel, Source, Table } from './ui'

export const stageNames = (t: T) => [
  t('收集市场与财务信息', 'Collect market and financial information'),
  t('检索财报与新闻证据', 'Find filing and news evidence'),
  t('分析机会与潜在风险', 'Analyze opportunities and risks'),
  t('检查证据、时点与风险', 'Check evidence, timing and risk'),
  t('形成研究报告', 'Form the research report'),
]
const stageIcons = [ListChecks, Search, Scale, FileCheck2, BookOpen] as const

function steps(study: Study, t: T) {
  const n = (a: string[]) => localized(t, a)
  const found = study.results[2]
  return [
    [t('财年、主体和金额单位必须一致，比较才有意义。', 'The entity, reporting period and units must match before figures can be compared.'),
      n(study.questionDetail), t('本页从 SEC 的年度 10-K 取财务数据并核对报告日。原始运行没有公开市场快照。', 'This walkthrough uses SEC annual filing figures and checks the fiscal date. A market snapshot was not published for the original run.'),
      study.company + ' · ' + study.periodEnd + ' · ' + t('百万美元', 'USD millions'), t('证据检索聚焦同一主体和财年。', 'The evidence search can focus on one entity and fiscal year.')],
    [t('如果只查到相似公司或上一年的报表，结论就可能出错。', 'A similar company or the previous fiscal year can lead to the wrong answer.'),
      t('问题、财年、年度 10-K', 'Question, fiscal period and annual 10-K'),
      t('归档只记录各方法的检索次数与支持页命中。本页另外核对公开报表；新闻不用于回答这道题。', 'The archive records search counts and support-page hits. This walkthrough separately checks public filings. News is outside this filing question.'),
      t('按需检索：', 'On-demand retrieval: ') + found.tool_calls + t(' 次工具调用，支持页命中 ', ' calls; support pages ') + found.evidence_page_hits + '/' + found.evidence_page_total,
      t('将支持结论的财务行交给分析阶段；未公开的实际候选和查询不补造。', 'Bring the relevant filing lines into analysis without reconstructing unpublished candidates or queries.')],
    [t('把报表数字变成能回答问题的比较，并识别容易误读的地方。', 'Turn statement figures into a comparison and identify where they could be misread.'),
      filedRows(study, true).map((row) => n(row.label)).join(' · '),
      study.ticker === 'NKE' ? t('按符号比较三类净现金流。', 'Compare the three net flows with their signs intact.') : t('匹配利润表与现金流量表后，按题目口径计算比例。', 'Match the income and cash-flow statements and apply the question’s definition.'),
      n(study.interpretation), t('校验阶段检查符号、期间和来源；该结论不包含交易评级。', 'Verification checks signs, dates and sources. The analysis provides no trading rating.')],
    [t('证据必须能回到原文，并在允许的研究时点内可用。', 'Evidence must be traceable and available by the research cutoff.'),
      t('SEC 归档链接、报表标题与提交日 ', 'SEC filing, statement heading and filing date ') + study.filingDate,
      t('本页以提交日作为示例的日期级边界，排除之后的文件。归档另记录实际引用的合规计数；问答未经过交易风控。', 'This walkthrough uses the filing date as its illustrative day-level boundary and excludes later filings. The archive separately counts valid citations. Financial QA did not execute a trading risk gate.'),
      t('截止日期与财年结束日是两个概念。', 'Filing availability and the fiscal year-end are different dates.'),
      t('将可复核的财报计算与局限同时写入报告。', 'Carry the reproducible calculation and its limitations into the report.')],
    [t('读者需要先看到答案，再回查计算和证据。', 'Start with the answer and let readers inspect the calculation and evidence.'),
      t('已核验的财务数值和逐项算式', 'Verified statement figures and calculation'),
      t('编辑整理财报参考答案，并与真实历史逐题评分分栏呈现。', 'Summarize the filing-based reference separately from the historical case scores.'),
      n(study.reportTitle), n(study.limitation)],
  ]
}

export function StudyPicker({ t, caseId, select }: { t: T; caseId: StudyId; select: (id: StudyId) => void }) {
  return <label className="field study-picker"><span>{t('研究案例', 'Research case')}</span>
    <select value={caseId} onChange={(event) => select(event.currentTarget.value as StudyId)}>
      <option value="nike">{t('耐克 · FY2023 现金流', 'Nike · FY2023 cash flows')}</option>
      <option value="pepsico">{t('百事 · FY2022 EBITDA 利润率', 'PepsiCo · FY2022 EBITDA margin')}</option>
    </select>
  </label>
}

export function CaseSources({ t, study }: { t: T; study: Study }) {
  return <div className="study-sources">
    <SourceLink url={study.filing}>{t('SEC 年度 10-K', 'SEC annual filing')}</SourceLink>
    <SourceLink url={study.filingIndex}>{t('申报日期与档案号', 'Filing date and accession')}</SourceLink>
    <SourceLink url={scoresUrl}>{t('公开逐题评分', 'Public item scores')}</SourceLink>
    <SourceLink url={reportUrl}>{t('真实实验报告', 'Historical experiment report')}</SourceLink>
  </div>
}

export function EvidenceRows({ t, study, focused = true }: { t: T; study: Study; focused?: boolean }) {
  return <Table label={t('财报证据', 'Filing evidence')} headers={[t('财务项目', 'Line item'), t('百万美元', 'USD millions'), t('来源位置', 'Source location')]}>
    {filedRows(study, focused).map((row) => <tr key={row.id}>
      <td><strong>{localized(t, row.label)}</strong><small className="cell-note">{localized(t, row.table)}</small></td>
      <td>{number(row.value)}</td>
      <td><SourceLink url={study.filing}>{row.locator}</SourceLink></td>
    </tr>)}
  </Table>
}

export function Comparison({ t, study }: { t: T; study: Study }) {
  const [method, setMethod] = useState(2)
  const result = study.results[method]
  const aggregate = archives.financebench[method]
  const labels = armNames(t)
  return <Panel title={t('同题对照', 'The same question, three methods')}
    note={t('真实历史裁定 · 本题与同一实验的 99 题总体分开展示', 'Historical adjudication · This case and the same 99-question benchmark are reported separately')}>
    <div className="method-switch" role="group" aria-label={t('问答方式', 'Answer method')}>
      {labels.map((name, i) => <button className="button" key={name} type="button" aria-pressed={method === i} onClick={() => setMethod(i)}>{name}</button>)}
    </div>
    <div className="comparison-body">
      <div className="comparison-selected">
        <h3>{labels[method]}</h3>
        <p>{method === 0 ? t('用问题直接提问，不调用财报检索工具。', 'Ask the question without using filing search.')
          : method === 1 ? t('先从题目生成固定查询并取证，答题阶段不追加工具。', 'Retrieve with fixed queries before answering. The answer step cannot call more tools.')
            : t('可以根据已看到的证据再请求一次检索，受回合和字节预算限制。', 'Use the observations to decide whether to search again within round and byte limits.')}</p>
        <Badge tone={result.final_verdict === 'correct' ? 'good' : 'warn'}>{result.final_verdict === 'correct' ? t('本题裁定正确', 'Correct on this question') : t('本题裁定错误', 'Incorrect on this question')}</Badge>
        <p>{t('支持页命中', 'Support-page hits')} {result.evidence_page_hits}/{result.evidence_page_total} · {result.tool_calls} {t('次检索', 'searches')} · {number(result.tokens_charged)} {t('记账 Tokens', 'charged tokens')}</p>
      </div>
      <div className="comparison-cohort">
        <Metric label={t('99 道题总体准确率', 'Accuracy across 99 questions')} value={pct(aggregate.answer_correct / aggregate.answer_total)}
          note={aggregate.answer_correct + '/' + aggregate.answer_total}/>
        <Metric label={t('平均记账 Tokens / 题', 'Mean charged tokens per question')} value={number(aggregate.mean_tokens, 1)}/>
      </div>
    </div>
    <p className="callout">{t('公开档案未提供本题的模型回答原文、实际查询或各轮候选。支持页命中是最终覆盖计数，不能据此判断是哪一轮找到哪一段。', 'Model answers, actual queries and per-round candidates are unpublished. Support-page hits are a final coverage count and cannot identify which round produced a passage.')}</p>
    <CaseSources t={t} study={study}/>
    <details className="detail"><summary>{t('审计字段与方法代号', 'Audit fields and method IDs')}</summary><pre>{JSON.stringify({ case: study.taskId, selected: result }, null, 2)}</pre></details>
  </Panel>
}

export function StudyWalk({ t, study }: { t: T; study: Study }) {
  const [stage, setStage] = useState(0)
  const [playing, setPlaying] = useState(false)
  const labels = stageNames(t)
  const row = steps(study, t)[stage]
  const PlayingIcon = playing ? Pause : Play
  useEffect(() => {
    if (!playing || stage >= 4) return
    const timer = window.setTimeout(() => { setStage(stage + 1); if (stage === 3) setPlaying(false) }, 4500)
    return () => window.clearTimeout(timer)
  }, [playing, stage])
  return <section className="study-walk" aria-label={t('五个研究阶段', 'Five research stages')}>
    <div className="walk-nav">
      <div className="walk-heading"><h2>{t('五个阶段，逐步核对', 'Five stages to inspect')}</h2>
        <button type="button" className="button" aria-pressed={playing} onClick={() => {
          if (playing) { setPlaying(false); return }
          if (stage === 4) setStage(0)
          setPlaying(true)
        }}><PlayingIcon size={15}/>{playing ? t('暂停讲解', 'Pause walkthrough') : t('自动讲解', 'Auto walkthrough')}</button></div>
      <ol>{labels.map((name, i) => {
        const Icon = stageIcons[i]
        return <li key={name}><button type="button" aria-current={stage === i ? 'step' : undefined} onClick={() => { setStage(i); setPlaying(false) }}><Icon size={17}/>{name}</button></li>
      })}</ol>
    </div>
    <div className="walk-detail" aria-live="polite">
      <h2>{labels[stage]}</h2>
      <Brief items={row.map((value, i) => [[t('为什么', 'Why it matters'), t('输入', 'Inputs'), t('实际操作', 'What was done'), t('发现', 'Finding'), t('下一步', 'What comes next')][i], value] as const)}/>
    </div>
  </section>
}

export function StudyView({ t, caseId, select, section }: { t: T; caseId: StudyId; select: (id: StudyId) => void; section: string }) {
  const study = studies[caseId]
  return <>
    <section className="case-heading">
      <div><p className="eyebrow">{study.ticker} · {study.period} <Badge tone="accent">{t('真实财报与历史评分', 'Public filing & archived scores')}</Badge></p>
        <h1>{localized(t, study.question)}</h1><p>{localized(t, study.purpose)}</p></div>
      <StudyPicker t={t} caseId={caseId} select={select}/>
    </section>
    <SectionNav page="agent-playground" active={section} label={t('研究视图', 'Research views')} items={[
      ['report', t('研究报告', 'Research report')], ['evidence', t('财报证据', 'Filing evidence')],
      ['comparison', t('方法对照', 'Compare methods')], ['trace', t('来源与审计', 'Sources and audit')], ['usage', t('运行成本', 'Run costs')],
    ]}/>
    {section === 'report' && <>
      <section className="filing-verdict" aria-label={t('财报复核结论', 'Filing-based answer')}>
        <div><p className="eyebrow"><FileSearch size={16}/>{t('财报参考结论', 'Filing-based reference')}</p><h2>{localized(t, study.reportTitle)}</h2><p>{localized(t, study.report)}</p></div>
        <a className="button primary" href={href('agent-playground', 'evidence')}><BookOpen size={16}/>{t('核对财报证据', 'Inspect the evidence')}</a>
      </section>
      <StudyWalk key={caseId} t={t} study={study}/>
      <p className="callout">{localized(t, study.limitation)} {t('研究阶段为人工解释，历史实验评分来自公开归档。', 'The walkthrough is editorial; historical scores come from the published archive.')}</p>
    </>}
    {section === 'evidence' && <Panel title={t('支持答案的财报行', 'Filing lines supporting the answer')}
      note={t('真实数字 · 按财报口径手工核对 · 与历史检索送达记录分开', 'Real figures, checked against the filing and separate from historical retrieval delivery')}>
      <EvidenceRows t={t} study={study}/>
      <p>{t('财年结束：', 'Fiscal year-end: ')}{study.periodEnd} · {t('SEC 申报：', 'SEC filing: ')}{study.filingDate}</p>
      <CaseSources t={t} study={study}/>
    </Panel>}
    {section === 'comparison' && <Comparison key={caseId} t={t} study={study}/>}
    {section === 'trace' && <Panel title={t('可核对的公开记录', 'What the published record contains')}>
      <Brief items={[
        [t('真实历史记录', 'Historical records'), t('只发布逐题裁定、页级命中、引用计数、工具调用与记账。', 'The public archive includes adjudication, page hits, citation counts, tool calls and metering.')],
        [t('案例演绎', 'Walkthrough'), t('五个阶段用真实报表解释研究思路，不代表实际执行轨迹。', 'The five stages explain the filing-based analysis without reconstructing execution.')],
        [t('合成与归档回放', 'Synthetic and audit playback'), t('开发者视图保留 13–16 条 Mock 事件及公开的超时审计。', 'Developer playback retains the 13–16 Mock events and published timeout audit.')],
        [t('实时运行', 'Live execution'), t('此静态站没有连接研究后端。', 'This static site has no connected research backend.')],
      ]}/>
      <CaseSources t={t} study={study}/>
      <SourceLink url={researchSource.dataset}>FinanceBench · {t('官方公开数据说明', 'Official public dataset')}</SourceLink>
      <details className="detail"><summary>{t('原始记录标识、版本与计数', 'Original IDs, version and counts')}</summary>
        <pre>{JSON.stringify({ id: study.taskId, source: researchSource, summary: study.results }, null, 2)}</pre></details>
      <div><a href={href('agent-playground', 'developer-trace')} className="button"><ExternalLink size={15}/>{t('打开开发者回放', 'Open developer playback')}</a></div>
    </Panel>}
    {section === 'usage' && <Panel title={t('本题的历史运行成本', 'Historical run costs for this question')}
      note={t('以下均为归档值；打开页面不会产生模型费用。', 'Archived measurements. Viewing this page incurs no model costs.')}>
      <Table label={t('历史运行成本', 'Historical run costs')} headers={[t('方法', 'Method'), t('记账 Tokens', 'Charged tokens'), t('耗时（s）', 'Latency (s)'), t('检索次数', 'Searches')]}>
        {study.results.map((row, i) => <tr key={row.arm}><td>{armNames(t)[i]}</td><td>{number(row.tokens_charged)}</td><td>{number(row.latency_seconds, 2)}</td><td>{row.tool_calls}</td></tr>)}
      </Table>
      <Source id="financebench" t={t}/>
    </Panel>}
    {section === 'report' && <p className="study-next"><a href={href('agent-playground', 'comparison')} className="text-link">{t('查看同题三种方法的评分与成本', 'Compare scores and costs for this question')}</a></p>}
  </>
}

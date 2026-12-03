import { useState } from 'react'
import { archives, number, pct, type T } from './data'
import { SourceLink } from './product-ui'
import { armNames, filedRows, localized, reportUrl, scoresUrl, type Study, type StudyId } from './studies'
import { Badge, Metric, Panel, Table } from './ui'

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

import { useState } from 'react'
import { archives, pct, repo, type T } from './data'
import { Context, Retrieval } from './labs'
import { CaseSources, Comparison, EvidenceRows, StudyPicker } from './study'
import { filedRows, localized, studies, type Study, type StudyId } from './studies'
import { number } from './data'
import { LoraComparison, LoraDevelopment, LoraTraining } from './lora-retrieval'
import { RecallChart, recall } from './retrieval-chart'
import { Brief, SectionNav, SourceLink } from './product-ui'
import { Badge, Flow, PageHeading, Panel, Provenance, Source, Table } from './ui'

function Pipeline({ t }: { t: T }) {
  const [stage, setStage] = useState(2)
  const stages = [
    [t('金融问题', 'Financial question'), t('先明确指标与期间。', 'Identify the metric and reporting period.'), t('自然语言问题', 'Natural-language question'), t('经营现金流 · 2024', 'Operating cash flow · 2024'), t('可能查到相似但错误的指标。', 'A similar but incorrect metric can match.')],
    [t('查询准备', 'Query processing'), t('把问题转成可检索文本。', 'Prepare the text retrieval will use.'), t('问题或既定案例查询', 'Question or predefined case query'), t('供两路搜索使用的查询', 'Query for both retrieval channels'), t('含糊或缺年份的查询会带回错误期间。', 'Ambiguous queries can return the wrong period.')],
    ['BM25 + Dense', t('组合关键词与语义匹配。', 'Combine keyword and semantic matching.'), t('查询和索引', 'Query and indexes'), t('两路候选', 'Two candidate lists'), t('单一路径可能漏掉同义措辞或精确数值。', 'One channel can miss synonyms or exact terms.')],
    [t('候选融合', 'Candidate fusion'), t('合并两路证据并消除重复。', 'Merge both channels and remove duplicates.'), t('两路排名', 'Two rankings'), t('候选并集；实验台可计算 RRF', 'Candidate union; the demo also computes RRF'), t('重复候选挤占后续处理预算。', 'Duplicates crowd the downstream budget.')],
    [t('重排序', 'Reranker'), t('按问题与证据一起打分，把可能支持答案的内容推前。', 'Score the query and passage together to surface likely support.'), t('查询与候选证据', 'Query and candidate passages'), t('已重排的候选', 'Reranked candidates'), t('标题或语义相似的片段可能排在正确数值之前。', 'Similar headings or themes can outrank the actual value.')],
    [t('上下文选取', 'Context selection'), t('用有限预算保留相关财务行、期间和单位。', 'Preserve relevant figures, periods and units under a budget.'), t('高排名的原文与字节上限', 'Top passages and byte allowance'), t('带引用 ID 的摘录', 'Excerpts with citation IDs'), t('无关文本耗尽预算或关键财务行被截断。', 'Irrelevant text takes space or a relevant row is cut.')],
    [t('证据支撑的答案', 'Grounded answer'), t('回答应能回查其依据。', 'An answer should be traceable to its support.'), t('摘录和问题', 'Excerpts and the question'), t('带证据 ID 的答案（示例）', 'Answer with evidence IDs (example)'), t('难以区分有出处的答案和猜测。', 'A reader cannot distinguish evidence from guesswork.')],
  ]
  const row = stages[stage]
  return <details className="logical-map">
    <summary>{t('七步读懂检索：为什么要做、输入和输出是什么', 'Why each of the seven retrieval stages exists')}</summary>
    <div className="node-flow">{stages.map(([name], index) =>
      <button className="button" aria-pressed={stage === index} type="button" key={name} onClick={() => setStage(index)}>{name}</button>)}</div>
    <Brief items={[[t('用途', 'Purpose'), row[1]], [t('输入', 'Input'), row[2]], [t('输出', 'Output'), row[3]], [t('跳过的影响', 'If skipped'), row[4]]]}/>
    <p>{t('流程为通用示意，下面的候选实验台使用合成输入。H2 的固定 S3 直接重排去重并集，FinanceBench FB2 允许模型发起追加检索。', 'This is a conceptual flow. Candidate scores below are synthetic. H2 reranks its fixed S3 union directly, while FinanceBench FB2 lets the model request follow-up searches.')}</p>
  </details>
}

function Agentic({ t }: { t: T }) {
  const [mode, setMode] = useState<'fixed' | 'dynamic'>('dynamic')
  const dynamic = mode === 'dynamic'
  return <Panel title={t('一次检索和按需追加检索', 'Fixed retrieval and follow-up searches')} action={<Badge tone="accent">FinanceBench</Badge>}>
    <div className="segmented" role="group" aria-label={t('检索方式', 'Retrieval mode')}>
      <button type="button" aria-pressed={!dynamic} onClick={() => setMode('fixed')}>FB1 · Fixed RAG</button>
      <button type="button" aria-pressed={dynamic} onClick={() => setMode('dynamic')}>FB2 · Agentic RAG</button>
    </div>
    <Flow nodes={dynamic ? [t('读问题与已有证据', 'Read question and observations'), 'rag_search(query, limit)',
      t('返回预算内证据', 'Return budgeted evidence'), t('有界追加检索或结束', 'Bounded follow-up or stop'), t('结构化答案与引用核对', 'Structured answer and citation check')]
      : [t('用规则生成查询', 'Generate fixed queries'), t('先执行检索', 'Retrieve before inference'), t('附上证据后直接答题', 'Attach excerpts and answer')]}/>
    <p>{dynamic ? t('FB2 会根据已有观察决定是否发出下一次工具调用。例如证据只有上年数据时，可以请求带目标年份的查询。每轮最多一个检索调用，达到上限后提交最终答案；引用只允许已暴露的证据。此例解释协议，不是逐题真实轨迹。',
      'FB2 can request another query after reading the observations. For example, if a result only contains last year’s value, it can ask for the target year. One tool call is allowed per round within a fixed limit, and final citations must refer to exposed evidence. This illustrates the protocol rather than a recorded case.')
      : t('FB1 按既定规则生成查询并先取证。最终答题时不提供工具。金融决策 H2 另用 S3 固定查询，和此问答配置是不同工作流。',
        'FB1 prepares a fixed query plan and retrieves before answering. No tool is available in the final answer step. The financial decision H2 profile uses a separate S3 fixed-query path.')}</p>
    <Source id="financebench" t={t}/>
    <SourceLink url={repo + '/blob/f90cdaca4ebc66be0815f958deb0c46308ee9759/tradingagents_lite/financebench.py'}>financebench.py · answer_case</SourceLink>
  </Panel>
}

function FilingSearch({ t, study }: { t: T; study: Study }) {
  const [stage, setStage] = useState(0)
  const broad = study.ticker === 'NKE' ? [study.rows[3], study.rows[0]] : study.rows.filter((row) => row.topic !== 'cash')
  const qualified = filedRows(study, true)
  const selected = stage === 0 ? broad : stage === 1 ? [...qualified, ...study.rows.filter((row) => row.topic === 'related')] : qualified
  return <Panel title={t('从宽泛查询到可核对的报表行', 'From a broad search to verifiable filing lines')}
    note={t('教学演示 · 对真实财报行应用固定展示规则', 'Illustrative walkthrough · Fixed display rules on real filing facts')}>
    <div className="method-switch" role="group" aria-label={t('检索阶段', 'Retrieval stages')}>
      {[t('先搜索', 'Initial search'), t('收窄查询并重排', 'Refine and reorder'), t('筛选上下文并回答', 'Select context and answer')].map((label, i) =>
        <button className="button" type="button" key={label} aria-pressed={stage === i} onClick={() => setStage(i)}>{label}</button>)}
    </div>
    <p className="query-text">{stage === 0
      ? (study.ticker === 'NKE' ? t('耐克 FY2023 现金', 'Nike FY2023 cash') : t('百事公司 FY2022 利润', 'PepsiCo FY2022 profit'))
      : localized(t, study.refinedQuery)}</p>
    <p>{stage === 0
      ? t('宽泛结果既包含有用信息，也可能把相近指标排到前面，或漏掉另一张报表。', 'A broad search can surface related figures first and miss a separate statement.')
      : stage === 1 ? t('补足公司、财年与报表行，把能回答问题的内容排在前面。下表标出了相对前一步补齐的项目。', 'Add the entity, year and statement lines, then prioritize direct support. New rows are marked below.')
        : t('保留计算所需的数值、正负号、单位和出处。此处的参考答案基于这些公开财报行。', 'Keep the required amounts, signs, units and citations. The reference answer is based on these filing rows.')}</p>
    <Table label={t('查询对照财报行', 'Query walkthrough filing lines')} headers={[t('财务项目', 'Line item'), t('百万美元', 'USD millions'), t('在当前阶段的用途', 'Role in this stage')]}>
      {selected.map((row) => <tr key={row.id}><td>{localized(t, row.label)}<small className="cell-note">{localized(t, row.table)}</small></td><td>{number(row.value)}</td>
        <td>{row.topic === 'related' ? t('相关但不参与计算', 'Related, outside calculation') : stage === 1 && !broad.includes(row) ? t('本步骤补齐', 'Added in this step') : t('支持答案', 'Supports answer')}</td></tr>)}
    </Table>
    {stage === 2 && <p className="callout"><strong>{localized(t, study.reportTitle)}</strong> · {localized(t, study.report)}</p>}
    <p className="muted">{t('查询写法、示例候选及排序用于讲解，历史实验的真实查询、候选明细和回答原文未公开。', 'The queries and row order illustrate the method. Historical queries, candidate passages and answer text are unpublished.')}</p>
    <CaseSources t={t} study={study}/>
  </Panel>
}

export function RagExplorer({ t, section, caseId, select }: { t: T; section: string; caseId: StudyId; select: (id: StudyId) => void }) {
  const v8 = archives.retrieval_v8
  const study = studies[caseId]
  return <>
    <PageHeading title={t('RAG 探索', 'RAG Explorer')} description={t('检索增强问答（RAG）先找外部证据，再用证据回答。这里以同一个真实财务问题走完流程。', 'Retrieval-augmented answers first look for evidence. Walk through the process with the same financial question.')}/>
    <SectionNav page="rag-explorer" active={section} label={t('检索主题', 'RAG topics')} items={[
      ['retrieval', t('真实同题对照', 'Recorded comparison')], ['context', t('保留关键上下文', 'Preserve context')],
      ['agentic', t('何时还要检索', 'When to search again')], ['optimization', t('证据召回研究', 'Evidence recall study')],
      ['technical', t('合成技术实验台', 'Synthetic lab')],
    ]}/>
    {['retrieval', 'context', 'agentic'].includes(section) && <section className="question-banner">
      <div><small>{t('基于真实财报', 'Public filing case')}</small><h2>{localized(t, study.question)}</h2></div>
      <StudyPicker t={t} caseId={caseId} select={select}/>
    </section>}
    {section === 'retrieval' && <><FilingSearch key={caseId} t={t} study={study}/><Comparison key={caseId + '-comparison'} t={t} study={study}/></>}
    {section === 'context' && <><Panel title={t('模型应看到哪些信息', 'What the model needs to see')}>
      <p className="callout">{t('此处是人工核对的最小财报上下文。应一起保留指标、财年、数值、单位与出处。历史实际上下文未公开。', 'This is a reviewed minimum filing context. Keep the measure, year, sign, units and source together. The historical model context was not released.')}</p>
      <EvidenceRows t={t} study={study}/><CaseSources t={t} study={study}/>
    </Panel><details className="logical-map"><summary>{t('打开合成字节预算实验', 'Open the synthetic byte-budget lab')}</summary><Context t={t}/></details></>}
    {section === 'agentic' && <><Agentic t={t}/><Comparison key={caseId} t={t} study={study}/></>}
    {section === 'technical' && <><Provenance synthetic t={t}/><Pipeline t={t}/><Retrieval t={t}/></>}
    {section === 'optimization' && <>
      <Panel title={t('从段落检索到页级排序', 'From passage search to page-level ranking')}>
        <Brief items={[
          [t('证据被截断', 'Why passages can fail'), t('财务指标、年份和单位可能被拆进不同片段，命中关键词仍会算错。', 'A metric, year and unit can land in different chunks, so a match can still yield a wrong calculation.')],
          [t('更完整的候选', 'Preserve candidate context'), t('把段落、页面和表格候选在页级合并，再按问题与页面的匹配度排序。', 'Combine chunk, page and table candidates at page level, then rank their correspondence to the question.')],
          [t('观察到的效果', 'Observed outcome'), t('在固定候选池里加入金融 LoRA 重排序，进一步提高正确证据页的排名。', 'Financial LoRA reranking moves more supporting pages to the top of the same candidate pool.')],
        ]}/>
        <p className="callout">{t('公开复评 ', 'Public re-evaluation: ')}{pct(v8.public.base["recall@5"], 2)} → {pct(v8.public.lora["recall@5"], 2)} · FinanceBench {v8.public.n} {t("题", "questions")}</p>
        <RecallChart t={t}/>
        <Flow nodes={[
          t('初始基线', 'Initial baseline') + ' · ' + number(recall[0].value, 2) + '%',
          t('财务混合检索', 'Financial hybrid retrieval') + ' · ' + number(recall.find(({ version }) => version === 'V6')!.value, 2) + '%',
          t('多粒度页级重排', 'Multi-granularity page reranking') + ' · ' + pct(v8.public.base['recall@5'], 2),
          t('金融 LoRA 重排', 'Financial LoRA reranking') + ' · ' + pct(v8.public.lora['recall@5'], 2),
        ]}/>
        <p>{recall.map(({ version, value }) => version + ' ' + number(value, 2) + '%').join(' · ')}</p>
        <details className="logical-map"><summary>{t('早期检索协议与候选池分析', 'Earlier retrieval protocol and candidate analysis')}</summary><Retrieval t={t} view="history"/></details>
      </Panel>
      <Panel title={t('Quality V8 在本地应用中的检索链路', 'Quality V8 retrieval in the local app')}
        note={t('默认检索配置 · 本地模型资产 · Replay 网站不执行实时推理', 'Default retrieval profile · local model assets · Replay site does not run live inference')}>
        <Flow nodes={['Chunk / Page / Table', 'BM25 + Dense · P4-hybrid/100', 'Qwen3-Reranker-0.6B + frozen Pilot LoRA', 'Page ranking · Top-5 original evidence', 'C1 citation checks + excerpt selection']}/>
        <p>{t('模型与索引通过 TALITE_V8_ASSET_MANIFEST 指向本机冻结资产；运行时校验基座、Adapter、Embedding 与索引 Hash。没有资产或时点不适用时会停止，不切换成 S3 并标成 V8。', 'TALITE_V8_ASSET_MANIFEST points to local frozen assets; runtime verifies base, adapter, embedding and index hashes. Missing assets or an ineligible cutoff stop the run instead of relabeling S3 as V8.')}</p>
        <details className="logical-map"><summary>{t('数据时点与覆盖范围', 'Evidence cutoff and coverage')}</summary>
          <p>{t('当前本地 V8 语料来自 financebench_public，历史代理可用时间为 2026-01-01，仅支持资产清单里的公司别名。现有 Legacy 与 Development V2 任务更早，界面会阻止 V8 运行；这些任务仍可选 Fast S3。', 'The local V8 corpus is financebench_public with historical-proxy eligibility beginning 2026-01-01, and supports only aliases in the asset manifest. Current Legacy and Development V2 tasks are earlier and are blocked from V8; Fast S3 remains selectable for those tasks.')}</p>
          <p>{t('99 题 75.93% 是固定 V7 候选上的公开检索复评，不是 Agent 决策准确率，也不是独立测试集结果。', 'The 75.93% result is public retrieval re-evaluation on frozen V7 candidates, not Agent decision accuracy or a new independent test.')}</p>
        </details>
      </Panel>
      <LoraTraining t={t}/><LoraComparison t={t}/><LoraDevelopment t={t}/>
    </>}
  </>
}

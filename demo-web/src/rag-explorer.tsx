import { useState } from 'react'
import { archives, pct, repo, type T } from './data'
import { Context, Retrieval } from './labs'
import { Brief, SectionNav, SourceLink } from './product-ui'
import { Badge, Flow, PageHeading, Panel, Provenance, Source } from './ui'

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

export function RagExplorer({ t, section }: { t: T; section: string }) {
  const v7 = archives.retrieval_v7
  return <>
    <PageHeading title={t('RAG 探索', 'RAG Explorer')} description={t('跟随一个财务问题，看看证据怎样被找到、排序和传给模型。', 'Follow one financial question from search to ranked evidence and model context.')}/>
    <SectionNav page="rag-explorer" active={section} label={t('检索主题', 'RAG topics')} items={[
      ['retrieval', t('检索流程', 'Retrieval Pipeline')], ['context', t('上下文工程', 'Context Engineering')],
      ['agentic', 'Agentic RAG'], ['optimization', t('优化历程', 'Retrieval Optimization')],
    ]}/>
    {(section === 'retrieval' || section === 'context') && <section className="question-banner">
      <div><small>{t('贯穿示例', 'Worked example')}</small><h2>{t('这家公司的 2024 年经营现金流是多少？', 'What was the company’s operating cash flow in 2024?')}</h2></div><Provenance synthetic t={t}/>
    </section>}
    {section === 'retrieval' && <><Pipeline t={t}/><Retrieval t={t}/>
      <Panel title={t('从候选证据核对答案', 'Verify an answer against the passage')}>
        <p>{t('合成候选 D01 中的 2024 年经营现金流是 1,280 百万美元。对照原文的指标、年份和单位，再到「上下文工程」查看这些信息在缩减预算时能否保留。', 'Synthetic passage D01 states operating cash flow of USD 1,280m for 2024. Check the metric, year and unit, then see what survives a reduction in context budget.')}</p>
      </Panel></>}
    {section === 'context' && <><p className="callout">{t('色彩标出保留的指标、年份、数值与单位；Evidence ID 连接到来源。UTF-8 字节是封装大小，与模型 Token 分开计量。', 'Highlights show retained figures, periods and units. The evidence ID ties the excerpt to its source. UTF-8 bytes measure the payload, separately from model tokens.')}</p><Context t={t}/></>}
    {section === 'agentic' && <Agentic t={t}/>}
    {section === 'optimization' && <>
      <Panel title={t('从段落检索到页级排序', 'From chunk matching to page ranking')}>
        <Brief items={[
          [t('V1–V3 · 找到正确证据', 'V1–V3 · Find the evidence'), t('关键词、向量和重排序逐步改善召回；单一段落可能把年份、单位和数值拆开。', 'Keyword, dense and reranked retrieval improved recall. A chunk can still split a year, unit and value.')],
          [t('V4–V6 · 检查编码和财务表格', 'V4–V6 · Check embeddings and tables'), t('尝试更强的编码、数值与报表结构。V5 研究的是上下文选取，未作为新的公开召回点。', 'Test stronger embeddings and financial structure. V5 examined context selection and did not add a public recall point.')],
          [t('V7 · 保留完整页面并重排', 'V7 · Preserve and rerank pages'), t('合并 Chunk、Page、Table 候选，按页去重与融合后，用 Qwen3-Reranker 对包含上下文的页面视图评分。', 'Combine chunk, page and table candidates. Fuse and deduplicate by page, then score contextualized page views with Qwen3-Reranker.')],
          [t('当前瓶颈', 'Remaining bottleneck'), t('公开复评的池内排序损失大于候选覆盖损失。Oracle 依赖 Gold 标签，仅表示离线理论上限。', 'Within-pool ranking loss exceeds candidate coverage loss. Oracle uses gold labels and measures an offline theoretical ceiling.')],
        ]}/>
        <p className="callout">{t('V7 公开集 ', 'V7 public: ')}{pct(v7.public.recallAt5, 2)} · {t('校准集 ', 'Calibration: ')}{pct(v7.calibration.recallAt5, 2)}. {t('公开结果低于 80% 目标，独立泛化未验证，v1.0 运行时继续使用 H1/H2。', 'Public recall missed the 80% target. Independent generalization remains unverified. The v1.0 runtime keeps H1/H2.')}</p>
      </Panel>
      <Retrieval t={t} view="history"/>
    </>}
  </>
}

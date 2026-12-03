import type { ReactNode } from 'react'
import { bytes, number, pct, repo, type T } from './data'
import { actions, record, sourceUrl, type Run } from './execution'
import { Brief, SourceLink } from './product-ui'
import { href } from './routes'
import { Badge, Table } from './ui'
import { contextBudget, demoRounds, financials, followupReserve, growth, secEvidence } from './walkthrough-data'

const { decision, memory } = record
const { dataCenter, operatingCash, grossMargin, h20Charge, directCustomers } = financials
const dcGrowth = pct(growth(dataCenter), 1)
const cashGrowth = pct(growth(operatingCash), 1)
const concentration = directCustomers.reduce((total, share) => total + share, 0)
const codeBase = repo + '/blob/cdd54c77cc70163dbcb43862299ba845cb57ecae/tradingagents_lite/'
const qaLink = href('rag-explorer', 'retrieval')

export const stageNames = [
  ['收集市场与财务数据', 'Gather market and financial data', 'Financial Tools / MCP / PIT'],
  ['检索初始财报证据', 'Retrieve initial filing evidence', 'Hybrid RAG / Reranking'],
  ['动态补充证据', 'Retrieve follow-up evidence', 'Agentic RAG / Query Rewrite'],
  ['检索历史经验', 'Recall historical experience', 'Long-term Memory'],
  ['多空观点辩论', 'Debate the bull and bear cases', 'Bull / Bear / Debate'],
  ['综合分析与交易提议', 'Synthesize analysis and propose a trade', 'Analyst / Trader'],
  ['审查结论与风险', 'Review conclusions and risk', 'Verifier / Risk Manager / Harness'],
  ['形成完整研究报告', 'Read the full research report', 'Structured Output / Trace'],
] as const

export function SourceMark({ t, kind }: { t: T; kind: 'history' | 'filing' | 'demo' }) {
  const [tone, label] = ({
    history: ['accent', t('真实历史运行', 'Historical run')],
    filing: ['good', t('真实财报复核', 'Verified filing')],
    demo: ['warn', t('Agent 机制演示', 'Agent mechanism demo')],
  } as const)[kind]
  return <Badge tone={tone}>{label}</Badge>
}

function evidenceValues(t: T) {
  const usd = (millions: number) => 'US$' + number(millions) + 'm'
  const compare = ({ current, previous }: typeof dataCenter, change: string) =>
    usd(current) + t(' 对 ', ' vs ') + usd(previous) + ' · +' + change
  return [
    compare(dataCenter, dcGrowth),
    compare(operatingCash, cashGrowth),
    t('75.0% 降至 71.1%（−3.9 个百分点）', '75.0% to 71.1% (−3.9 percentage points)'),
    t('FY2026 Q1 确认', 'Recognized in FY2026 Q1') + ' · ' + usd(h20Charge),
    directCustomers.join('% + ') + '% = ' + concentration + '%',
  ]
}

export function FilingFacts({ t }: { t: T }) {
  const display = (millions: number) => t(number(millions / 100, 2) + ' 亿美元', '$' + number(millions / 1000, 2) + 'bn')
  const tiles = [
    [0, display(dataCenter.current), '+' + dcGrowth],
    [2, number(grossMargin.current, 1) + '%', t('下降 3.9 个百分点', 'Down 3.9 percentage points')],
    [1, display(operatingCash.current), '+' + cashGrowth],
  ] as const
  return <div className="facts-grid">{tiles.map(([i, value, note]) => {
    const { id, url, title, section } = secEvidence[i]
    return <SourceLink key={id} url={url}><span>{t(title[0],title[1])}</span><strong>{value}</strong>
      <small>{note} · {t(section[0],section[1])}</small></SourceLink>
  })}</div>
}

function Evidence({ t, ids }: { t: T; ids: readonly string[] }) {
  const values = evidenceValues(t)
  return <ul className="walk-evidence">{secEvidence.map(({ id, title, section, url }, i) => ids.includes(id) &&
    <li key={id}>
      <div><SourceLink url={url}>{id} · {t(title[0], title[1])}</SourceLink><strong>{values[i]}</strong></div>
      <small>{t(section[0], section[1])}</small>
    </li>)}</ul>
}

function Block({ title, children }: { title: string; children: ReactNode }) {
  return <section className="walk-block"><h3>{title}</h3>{children}</section>
}

function Flow({ steps }: { steps: string[] }) {
  return <ul className="walk-flow">{steps.map(step => <li key={step}>{step}</li>)}</ul>
}

function Market({ t }: { t: T }) {
  const { market } = decision
  const rows = [
    [t('收盘价','Close'), '$' + number(market.close, 2), t('研究日日线','Cutoff session close')],
    [t('五日历史收益','Trailing five-session return'), pct(market.return_5, 2), 'Cₜ / Cₜ₋₅ − 1'],
    [t('20 日均线','20-session SMA'), '$' + number(market.sma_20, 2), t('最近 20 个收盘价均值','Mean of the last 20 closes')],
    [t('20 日波动率','20-session volatility'), pct(market.daily_volatility_20, 2), t('20 个日收益的样本标准差','Sample standard deviation of 20 daily returns')],
  ]
  return <Table label={t('冻结市场快照', 'Frozen market snapshot')} headers={[t('指标','Indicator'), t('数值','Value'), t('计算口径','Definition')]}>
    {rows.map(([label, value, formula]) => <tr key={label}><th scope="row">{label}</th><td>{value}</td><td>{formula}</td></tr>)}
  </Table>
}

function RetrievalDemo({ t, run }: { t: T; run: Run }) {
  const firstIds = demoRounds[0].candidates
  const secondIds = demoRounds[1].candidates.filter(id => !firstIds.includes(id))
  const finalIds = [...firstIds, ...secondIds]
  const values = evidenceValues(t)
  // Measure the compact JSON tool envelopes displayed by the walkthrough.
  const wireBytes = (ids: string[], round: number) => bytes({
    role: 'tool', tool_call_id: 'demo-' + round, content: JSON.stringify({
      status: 'available', reason: null, items: secEvidence.flatMap(({ id }, i) => ids.includes(id)
        ? [{ evidence_id: id, document_id: 'NVDA-FY2026-10K', excerpt: values[i] }] : []),
    }),
  })
  const first = wireBytes(firstIds, 1)
  const second = wireBytes(secondIds, 2)
  return <div className="walk-stack">
    <Block title={t('第一轮 · 确认增长和现金支撑', 'Round 1 · find growth and cash support')}>
      <p className="query-text">{demoRounds[0].query}</p>
      <Evidence t={t} ids={firstIds}/>
      <p>{t('两项同比增长回答了规模和现金流问题。现有上下文仍缺少盈利质量、费用原因和客户依赖，因此需要再查。', 'The two comparisons establish growth and operating cash flow. The current context lacks profitability, the cause of charges and exposure to major customers, motivating a follow-up.')}</p>
    </Block>
    <Block title={t('第二轮 · 按缺口改写查询', 'Round 2 · rewrite the query around the gaps')}>
      <p className="query-text">{demoRounds[1].query}</p>
      <Table label={t('第二轮候选筛选', 'Round 2 candidate selection')} headers={[t('候选顺序','Rank'), t('证据','Evidence'), t('送达判断','Delivery')]}>
        {demoRounds[1].candidates.map((id, i) => {
          const item = secEvidence.find(row => row.id === id)!
          return <tr key={id}><td>{i + 1}</td><td>{id} · {t(item.title[0],item.title[1])}</td>
            <td>{firstIds.includes(id) ? t('跳过 · 证据 ID 已送达', 'Skip · evidence ID already delivered') : t('保留 · 补上缺口', 'Keep · addresses a gap')}</td></tr>
        })}
      </Table>
      <Evidence t={t} ids={secondIds}/>
    </Block>
    <Block title={t('输出结果 · 上下文预算与最终证据', 'Results · context budget and final evidence')}>
      <p>{t('演示消息大小按 UTF-8 JSON 计算。', 'Demo message sizes are measured from UTF-8 JSON.')} {first} B + {second} B / {number(contextBudget)} B · {t('首轮可用', 'Round 1 capacity')} {number(contextBudget - followupReserve)} B · {t('首轮为补查预留', 'Reserved for follow-up')} {number(followupReserve)} B</p>
      <p><strong>{finalIds.join(' · ')}</strong> — {t('合并两轮送达证据。以上财务事实均可点回 SEC 原文。', 'Combined evidence from both rounds. Every financial fact links back to SEC.')}</p>
    </Block>
    <div className="walk-note"><SourceMark t={t} kind="history"/>
      <p>{t('所选 NVDA 配置归档片段数', 'Archived passages for selected NVIDIA profile')} {run.rag_count}。{t('使用 RAG 的历史配置执行冻结查询。上面的查询、候选顺序与字节数是固定演示。', 'The historical RAG profiles used a frozen query. The queries, candidate ranks and byte counts above are a scripted example.')}</p>
      <a className="button" href={qaLink}>{t('查看真实 Agentic RAG 实验', 'View the real Agentic RAG experiment')} · PepsiCo</a>
    </div>
  </div>
}

function MemoryDemo({ t, run }: { t: T; run: Run }) {
  const arms = decision.runs.slice(2)
  const tokenDelta = number(arms[1].tokens - arms[0].tokens)
  return <div className="walk-stack">
    <Block title={t('经验从何而来', 'How an episode reaches a new task')}>
      <Flow steps={[
        t('历史任务', 'Prior task'), t('结果成熟', 'Outcome settles'), t('经验提取', 'Extract lesson'),
        t('经验存储', 'Store episode'), t('构造检索查询', 'Build recall query'), t('PIT 可见性过滤', 'PIT eligibility'),
        t('相关性排序', 'Rank eligible episodes'), t('上下文压缩', 'Compact context'), t('注入 Trader', 'Inject into Trader'),
      ]}/>
      <p>{t('只有结算可用时才生成反思。经验版本写入 SQLite，向量索引用于召回。当前查询取股票代码与分析师观点的前 600 字符。先按股票、分区、实验臂与时点限定可见集合，再在集合内排序。', 'Reflection is created when the outcome is available. Episode versions live in SQLite with a vector index for recall. The query combines the ticker and the first 600 characters of the analyst view. Visibility is scoped by ticker, partition, arm and cutoff before ranking.')}</p>
      <p><code>M3 = 0.65 × semantic + 0.25 × exp(−ageDays/30) + 0.10 × evidenceQuality</code></p>
      <p>{t('M3 保留可用时间和历史引用 ID，截取 lesson 与 potential_error，按序尝试装入 UTF-8 JSON 字节预算；超限项不会注入。经验仅为决策参考。', 'M3 keeps availability and historical reference IDs, truncates lesson and potential_error, and packs ranked items into a UTF-8 JSON byte budget. Items exceeding the budget are omitted. Episodes provide advisory context.')}</p>
    </Block>
    <Block title={t('真实 NVDA 注入与运行成本', 'Recorded NVIDIA injections and run cost')}>
      <SourceMark t={t} kind="history"/>
      <Table label={t('NVDA 经验注入', 'NVIDIA memory injections')} headers={[t('配置','Profile'), t('注入','Injected'), t('整次运行 Tokens','Run tokens'), t('动作','Action')]}>
        {arms.map(item => <tr key={item.arm}><th scope="row">{item.arm}</th><td>{item.memory_ids.length}</td><td>{number(item.tokens)}</td><td>{actions(t,item.action)}</td></tr>)}
      </Table>
      <p>{t('当前配置', 'Selected profile')} {run.arm} · {t('已注入', 'Injected')} {run.memory_ids.length}。{t('T2 到 T3 增加 ', 'T2 to T3 used ')}{tokenDelta}{t(' 个记账 Tokens，动作均为卖出。归档没有独立的经验 Token 账单。', ' more charged tokens, and both recorded Sell. The archive has no separate memory token bill.')}</p>
      <SourceLink url={sourceUrl('pilotRuns')}>{t('打开 Pilot 归档', 'Open Pilot archive')}</SourceLink>
    </Block>
    <Block title={t('独立离线实验 · 同候选、同预算', 'Separate offline experiment · same candidates and budget')}>
      <SourceMark t={t} kind="history"/>
      <Table label={t('压缩后的实际送达', 'Measured delivery with compaction')} headers={[t('模式','Mode'), t('选中 → 注入','Selected → injected'), t('上下文','Context'), t('相关经验送达','Relevant delivered'), t('PIT 违规','PIT violations')]}>
        {memory.views.map(item => <tr key={item.mode}><th scope="row">{item.mode}</th><td>{item.selected_ids.length} → {item.injected_ids.length}</td>
          <td>{number(item.context_bytes)} / {number(item.budget)} B</td><td>{item.injected_relevant} / {item.recalled_relevant}</td><td>{item.pit_violations}</td></tr>)}
      </Table>
      <SourceLink url={sourceUrl('memory')}>{t('打开压缩实验归档', 'Open compaction archive')}</SourceLink>
    </Block>
    <details className="detail">
      <summary>{t('查看经验字段示例', 'Inspect example episode fields')}</summary>
      <SourceMark t={t} kind="demo"/>
      <p>{t('公开归档只有注入标识和指标。此处展示结构与占位值。', 'The public archive exposes injection IDs and metrics. These fields contain placeholders.')}</p>
      <pre>{JSON.stringify({
        memory_id: '<episode ID>', historical_evidence_ids: ['<prior evidence ID>'],
        action: '<prior action>', eligible_at: '<availability timestamp>',
        lesson: t('经验摘要占位', '<lesson summary>'), potential_error: t('风险提示占位', '<possible error>'),
      }, null, 2)}</pre>
    </details>
  </div>
}

function DebateDemo({ t }: { t: T }) {
  return <div className="walk-stack">
    <div className="walk-roles">
      <Block title="Bull Agent">
        <p>{t('数据中心营收同比增长 ', 'Data center revenue rose ')}<strong>{dcGrowth}</strong>{t('，经营现金流同比增长 ', ' YoY and operating cash flow rose ')}<strong>{cashGrowth}</strong>{t('。现金流为业务扩张提供财务支持。', ' YoY. Cash generation supports the case for continued business investment.')}</p>
        <Evidence t={t} ids={['E1', 'E2']}/>
      </Block>
      <Block title="Bear Agent">
        <p>{t('公司毛利率降至 71.1%，两家直接客户合计占 36% 营收。产品切换以及 H20 库存与采购义务对利润率构成压力。', 'Company gross margin fell to 71.1%. Two direct customers accounted for 36% of revenue. The product transition and H20 inventory and purchase obligations pressured margins.')}</p>
        <Evidence t={t} ids={['E3', 'E4', 'E5']}/>
      </Block>
    </div>
    <Block title={t('Trader · 综合分析示例', 'Trader · example synthesis')}>
      <p>{t('营收与经营现金流支持增长判断。持续性取决于后续需求、产品组合和客户依赖。下一份财报应核对毛利率是否修复、库存相关费用是否再现。对五个交易日的方向仍缺少有区分力的证据。', 'Revenue and operating cash flow support the growth thesis. Durability depends on future demand, product mix and customer dependence. Check whether margins recover and inventory charges recur in the next filing. These data leave five-session direction unresolved.')}</p>
    </Block>
    <div className="walk-note"><SourceMark t={t} kind="history"/>
      <p>{t('英伟达 T4 未触发辩论：证据充足。T0–T3 的辩论配置关闭。上述角色台词为固定演示。', 'NVIDIA T4 skipped debate: the gate recorded sufficient evidence. T0–T3 had debate disabled. The dialogue above is scripted.')}</p>
      <a href={href('agent-engineering','debate')}>{t('查看另一道实际触发辩论的任务', 'See a separate archived task that triggered debate')}</a>
    </div>
  </div>
}

function ReviewResult({ t, run }: { t: T; run: Run }) {
  const rows = [
    [t('归档引用','Archived references'), String(run.evidence_ids.length)],
    [t('引用有效性','Citation validity'), run.verification.passed ? t('通过','Passed') : t('未通过','Failed')],
    [t('结论是否获证据支持','Citation entailment'), t('未评估','Not assessed')],
    [t('风控否决','Risk veto'), run.risk_veto ?? t('无记录','None recorded')],
  ]
  return <Table label={t('引用校验与风险审查','Citation and risk review')} headers={[t('检查项','Check'), t('归档结果','Archived result')]}>
    {rows.map(([label, value]) => <tr key={label}><th scope="row">{label}</th><td>{value}</td></tr>)}
  </Table>
}

function StudyReport({ t, run }: { t: T; run: Run }) {
  return <div className="walk-stack">
    <Block title={t('核心财务结论 · FY2026 增长有现金流支持', 'Financial conclusion · cash flow supports FY2026 growth')}>
      <SourceMark t={t} kind="filing"/>
      <p>{t('数据中心营收与公司经营现金流均大幅增长。公司整体现金流能说明财务支持，无法单独衡量数据中心的现金贡献。', 'Data center revenue and company-wide operating cash flow both grew substantially. Company-wide cash generation supports the financial case, while segment-level cash contribution remains unknown.')}</p>
      <Evidence t={t} ids={['E1','E2']}/>
    </Block>
    <Block title={t('反对观点与潜在风险', 'Counterarguments and risks')}>
      <Evidence t={t} ids={['E3','E4','E5']}/>
      <p>{t('管理层将毛利率下降归因于 Hopper HGX 向 Blackwell 全规模数据中心方案切换，以及 H20 相关费用。客户集中可能放大大客户采购变化。', 'Management attributed the margin decline to the transition from Hopper HGX to Blackwell full-scale data center solutions and the H20 charge. Concentration increases exposure to shifts in major customers’ purchases.')}</p>
    </Block>
    <Block title={t('市场数据与真实五日方向动作', 'Market snapshot and historical five-session action')}>
      <SourceMark t={t} kind="history"/>
      <Market t={t}/>
      <p><strong>{run.arm} · {actions(t,run.action)}</strong> — {t('历史终态，预测窗口为五个交易日。财报支持的是年度业务研究，归档不足以建立两者的因果关系。','Archived terminal action for a five-session horizon. The filings support annual business research, and the archive does not establish a causal link to the action.')}</p>
    </Block>
    <Block title={t('RAG、Memory 与 Debate', 'RAG, Memory and Debate')}>
      <SourceMark t={t} kind="demo"/>
      <ul>
        <li>{t('固定演示先核对增长与现金流，再补查毛利率、H20 和客户集中度。', 'The scripted rounds check growth and cash flow first, then retrieve margin, H20 and concentration evidence.')} <a href={qaLink}>{t('真实两轮实验', 'Real two-round experiment')}</a></li>
        <li>{t('Memory 演示成熟后入库、时点过滤和压缩。Debate 演示如何把增长证据与反方风险交给 Trader。', 'Memory illustrates settlement, cutoff eligibility and compaction. Debate illustrates passing the growth argument and risks to the Trader.')}</li>
        <li><SourceMark t={t} kind="history"/> {run.rag_count} {t('条固定检索片段，', 'fixed-query passages, ')}{run.memory_ids.length} {t('条注入经验。NVDA 未触发辩论。', 'injected episodes. NVIDIA did not trigger debate.')}</li>
      </ul>
    </Block>
    <Block title={t('引用审查与历史运行成本', 'Citation review and historical run cost')}>
      <ReviewResult t={t} run={run}/>
      <p>{number(run.tokens)} {t('记账 Tokens', 'charged tokens')} · {run.requests} {t('次供应商请求', 'provider requests')} · {number(run.latency_seconds,2)} s</p>
      <SourceLink url={sourceUrl('pilotRuns')}>{t('打开历史运行归档', 'Open the historical run archive')}</SourceLink>
    </Block>
    <Block title={t('研究局限与后续验证', 'Research limits and follow-up')}>
      <p>{t('比较覆盖两个财年。需用后续报告检验需求、毛利率和客户结构。披露未提供数据中心独立现金流，公开运行归档也未提供角色正文或评估引用的语义支持。当前报告无法估计五日预测命中率。', 'The comparison covers two fiscal years. Later filings are needed to test demand, margins and the customer mix. Segment cash flow, archived role responses and citation entailment are unavailable here. This report cannot estimate five-session prediction accuracy.')}</p>
    </Block>
  </div>
}

type CodeEntry = readonly [file: string, symbols: string]
type Lesson = {
  source: 'history' | 'filing' | 'demo'
  goal: string
  inputs: string
  technology: string
  process: string
  downstream: string
  code: CodeEntry[]
  result: ReactNode
}

function lessons(t: T, run: Run, toolTable: ReactNode): Lesson[] {
  return [
    {
      source: 'history',
      goal: t('冻结当时能拿到的输入，让历史决策可审计。', 'Freeze what was available at the time so the historical decision can be audited.'),
      inputs: t('NVDA、184 个交易日的历史线、SEC 10-K / 8-K / 业绩稿和 XBRL，截止 2026-03-24 16:15 ET。', 'NVDA, 184 historical sessions, SEC 10-K / 8-K / earnings release and XBRL, with a March 24, 2026 16:15 ET cutoff.'),
      technology: t('任务绑定工具与参数校验，PIT（时点可见性），本地或 MCP 传输。', 'Task-bound tools and argument validation, point-in-time visibility, and local or MCP transport.'),
      process: t('从冻结输入包构造 MarketView、财报与基本面视图；拒绝未来行情、越界文档及不合格 XBRL。历史 NVDA 用本地传输。MCP 是同一金融工具注册表的另一传输入口。', 'Build MarketView, filing and fundamentals views from the frozen packet. Reject future bars, out-of-scope filings and invalid XBRL. NVIDIA used local dispatch. MCP exposes the same financial tool registry through another transport.'),
      result: <><Market t={t}/><details className="detail"><summary>{t('查看真实工具事件', 'Inspect archived tool events')}</summary>{toolTable}</details></>,
      downstream: t('时点、标的与分区限定下一步检索范围；市场指标随证据进入分析与风控。', 'Ticker, cutoff and partition scope retrieval. The market indicators feed analysis and risk checks.'),
      code: [['decision_profiles.py', 'unpack_inputs'], ['data.py', 'MarketView.indicators'], ['tool_registry.py', 'ToolRegistry.execute'], ['mcp_finance.py', 'bound_registry · MCPTransport.call']],
    },
    {
      source: 'history',
      goal: t('从候选财报片段选出与任务相关、可追溯的上下文。', 'Select relevant, traceable context from candidate passages.'),
      inputs: t('合规财报分块、冻结的查询文本和可用时点。', 'Eligible filing chunks, the frozen query and the availability cutoff.'),
      technology: t('历史 S3 将 BM25 与稠密检索各取 50，按 ID 合并去重，再用本地交叉编码器重排。', 'Historical S3 takes 50 BM25 and 50 dense candidates, merges by ID and reranks the union with a local cross-encoder.'),
      process: t('先做 PIT 候选过滤，按重排分数取最多 5 条，C1 检查引用版本并选取相关片段。序列化结果须装入 3,200 B，否则尝试更短的段落或跳过。', 'Filter by PIT, take up to five reranked candidates and use C1 to check citation versions and select relevant segments. The serialized result must fit 3,200 B; the selector tries shorter extracts or skips an item.'),
      result: <><p>{run.arm} · {run.rag_count} {t('条归档片段', 'archived passages')}</p>
        {run.rag_count > 0 && <p className="query-text">{decision.config.fixed_retrieval_query}</p>}
        <p>{t('候选排名和正文没有公开。可用公开 10-K 独立复核起点。', 'The archive omits candidate ranks and text. Review the starting facts independently in the public 10-K.')}</p>
        <SourceMark t={t} kind="filing"/><Evidence t={t} ids={['E1','E2']}/>
        <p><code>{t('同比 =（本期 ÷ 上期 − 1）× 100%', 'YoY = (current ÷ prior − 1) × 100%')}</code></p></>,
      downstream: t('增长证据用于构建分析基线；接下来用机制演示检查遗漏的盈利与集中度风险。', 'Growth evidence establishes the baseline. The next stage demonstrates how to fill profitability and concentration gaps.'),
      code: [['decision_retrieval.py','ProductionS3.search · DecisionRag.search · select_evidence'], ['context_selection.py','_selection_segments · _render_segments']],
    },
    {
      source: 'demo',
      goal: t('让第二次检索由第一轮结果决定，集中补齐能改变结论的信息。', 'Use the first observation to drive a second query that targets evidence gaps.'),
      inputs: t('FY2026 10-K、固定的 NVDA 研究问题和第一轮证据。卡片中的财务数据已复核。', 'FY2026 10-K, the fixed NVIDIA question and the first observations. Financial facts on the cards are verified.'),
      technology: t('FinanceBench FB2 默认 R3：BM25 和稠密检索各取至多 24，用 RRF 融合，默认向选择器提交最多 4 条，跨轮按证据 ID 与规范化文本哈希去重。', 'FinanceBench FB2 uses R3 by default: up to 24 BM25 and dense candidates per list, fused by RRF, then up to four candidates by default. Delivery deduplicates by evidence ID and normalized text hash across rounds.'),
      process: t('模型从前一轮工具回复构造下一条 rag_search(query, limit)，每轮最多 1 次、最多 2 轮。首轮为补查预留 35%，选择器同时检查 8,000 B 请求上限。模型未发工具调用时提前结束；到上限时撤下工具，请求结构化答案或弃答。截断或检索异常记录为失败。', 'The model can use the previous tool observation to formulate the next rag_search(query, limit). The loop allows one call per round and two rounds at most. Round 1 reserves 35% for follow-up, and selection checks the 8,000 B request cap. A reply without a call ends retrieval early. At the cap, the final tool-free request asks for a structured answer or abstention. Truncation or retrieval failure ends the run with an error.'),
      result: <RetrievalDemo t={t} run={run}/>,
      downstream: t('独立复核证据使多空双方能引用同一财年下的增长与风险信息。', 'The verified evidence lets both stances discuss growth and risks from the same fiscal year.'),
      code: [['financebench.py','answer_case · CaseSearch.search · CaseSearch._deliver'], ['workflow.py','analyst_tool_turn · tool_message'], ['rag.py','Retriever.retrieve · rrf'], ['tool_registry.py','RagArgs']],
    },
    {
      source: 'demo',
      goal: t('将此前已结算的经验送入当前提议，同时控制时点和上下文成本。', 'Give the current proposal settled prior experience while constraining timing and context cost.'),
      inputs: t('历史动作、成熟结果、引用 ID、经验摘要、可用时间，以及当前股票与报告摘要。', 'Prior action, settled outcome, citation IDs, lesson, eligibility timestamp, and the current ticker and report excerpt.'),
      technology: t('SQLite 版本库与向量索引；M3 融合语义、时间和证据质量。', 'Versioned SQLite storage and vector index. M3 ranks by semantic match, recency and evidence quality.'),
      process: t('结果到期后生成反思；召回要求历史决策早于截止时点，结果与经验均已可用。排序后按预算交付压缩上下文。', 'Reflect after settlement. Recall requires the prior decision to precede the cutoff and both the outcome and episode to be available. Rank and pack the compact context within a budget.'),
      result: <MemoryDemo t={t} run={run}/>,
      downstream: t('封装为 Trader 的 historical_experience；历史 ID 不具备本任务引用权限。', 'Pass historical_experience to the Trader. Historical IDs cannot serve as current citations.'),
      code: [['memory.py','MemoryReplay.enqueue · advance · before'], ['memory.py','MemoryStore.put · visible · recall · _context'], ['decision_profiles.py','DecisionRuntime.recover_node · DecisionBackend._call']],
    },
    {
      source: 'demo',
      goal: t('当证据薄弱或市场信号接近门槛时检验相反解释。', 'Test opposing interpretations when evidence is thin or market signals sit near a threshold.'),
      inputs: t('已通过引用校验的 MarketReport 和当前引用证据、五日动量、日波动率与剩余预算。', 'A citation-checked MarketReport and its cited evidence, five-session momentum, daily volatility and remaining budget.'),
      technology: t('D2 条件门控，角色用 ResearchView 分类事实、推断和不确定性，并标注具体证据 ID。', 'D2 gates debate. ResearchView labels role claims as facts, inferences or uncertainties and associates exact evidence IDs.'),
      process: t('报告有效且引用通过时，引用证据少于 2 条、绝对动量不大于门槛或波动超限，任一项可触发。证据充足、功能关闭或预算不足则跳过。启动前预检 3 次调用预算；Pilot 的补轮关闭。通用实现只在方向冲突、引用集合不同、启用补轮且预算足够时允许第 2 轮。', 'With a valid, citation-checked report, fewer than two cited items, absolute momentum at or below threshold, or excessive volatility can trigger debate. Sufficient evidence, a disabled gate or insufficient budget skips it. The gate checks capacity for three calls first. Pilot disabled supplemental rounds. The generic runtime allows a second round only if actions conflict, evidence sets differ, supplementation is enabled and budget permits.'),
      result: <DebateDemo t={t}/>,
      downstream: t('Trader 读取双方观点并输出提议；Pilot 提示在重大分歧未解决时倾向观望。', 'The Trader reads both views and produces a proposal. The Pilot prompt favors Hold on unresolved material conflict.'),
      code: [['agents.py','A3Runtime.route_debate · research · adjudicate · enough_budget'], ['decision_profiles.py','predict_profile · DecisionBackend.a3_research · _call'], ['token_budget.py','TokenBudget.reservation_size · can_reserve']],
    },
    {
      source: 'demo',
      goal: t('把事实、推断和交易窗口放到同一个可验证的提议中。', 'Turn facts, inferences and the decision horizon into an auditable proposal.'),
      inputs: t('分析报告及其引用证据；启用时再供给历史经验与辩论双方输出。', 'The analyst report and its actual cited evidence, plus prior episodes and both debate views when enabled.'),
      technology: t('结构化 MarketReport 与 Proposal，按报告引用 ID 组装 Trader 上下文。', 'Structured MarketReport and Proposal contracts. The Trader receives the context keyed by report citation IDs.'),
      process: t('Analyst 先汇总观察和证据 ID。Trader 将财务证据与短期动量放在各自口径下考虑，输出 action、rationale 与 evidence_ids。历史提议正文未公开。', 'The Analyst summarizes observations and evidence IDs. The Trader considers the financial facts and trailing market signals in their own frames and returns action, rationale and evidence_ids. The historical proposal text is unpublished.'),
      result: <><Flow steps={['MarketReport', t('当前引用与可选经验／辩论','Current citations + optional memory and debate'), 'Proposal', 'Verifier']}/>
        <Block title={t('提议结构示例', 'Example proposal structure')}><pre>{JSON.stringify({
          action: 'hold', rationale: t('长期增长得到支持；五日方向仍不确定。','Growth has financial support; five-session direction remains unresolved.'), evidence_ids: ['<current report evidence ID>'],
        }, null, 2)}</pre></Block></>,
      downstream: t('提议交给 Verifier 与确定性风控，最终动作由下游审查决定。', 'The proposal goes to the verifier and deterministic risk rules before a final action is recorded.'),
      code: [['workflow.py','build_workflow · analyst_v3 · trader'], ['schema.py','MarketReport · Proposal'], ['decision_profiles.py','DecisionRuntime.recover_node · DecisionBackend._call']],
    },
    {
      source: 'history',
      goal: t('即使模型给出方向，也必须检查有效证据、时点与风险。', 'Check valid evidence, timing and risk before accepting a proposed direction.'),
      inputs: t('提议、分析报告引用 ID、当前及历史证据、上游错误与波动率。', 'The proposal, report citations, current and historical evidence, upstream errors and volatility.'),
      technology: t('Pydantic 合同、引用及版本校验、确定性波动率门控、有限修复与预算控制。', 'Pydantic contracts, citation and version checks, a deterministic volatility gate, bounded repair and budget checks.'),
      process: t('Verifier 检查方向提议有引用、引用已在上下文、标的和分区一致、文档版本有效且截止前可见。允许修复的错误可触发一次 Trader 重试；无有效提议、上游错误或波动超限时，风险节点可返回观望。', 'Verifier checks citations on directional proposals, context exposure, ticker and partition, document version and cutoff. A repairable error can trigger one Trader retry. The risk node can return Hold for an invalid proposal, upstream errors or excessive volatility.'),
      result: <><ReviewResult t={t} run={run}/><p>{t('有效性校验覆盖 ID、暴露和时点。归档未评估证据是否蕴含研究结论。', 'Validity checks cover IDs, exposure and timing. The archive did not assess whether citations entail the conclusions.')}</p></>,
      downstream: t('写出 Decision 及验证、风控和用量记录，供报告与审计回看。', 'Emit the Decision, verification, risk and usage fields for reporting and audit.'),
      code: [['verifier.py','verify_proposal · verify_citations'], ['agents.py','A3Runtime.verify · recover_node'], ['workflow.py','build_workflow.risk'], ['token_budget.py','TokenBudget.reserve · settle_usage · settle_unknown']],
    },
    {
      source: 'filing',
      goal: t('给出一份可追溯的业务研究报告，并保留独立的历史方向记录。', 'Produce a traceable business research report alongside the historical directional record.'),
      inputs: t('SEC 10-K 复核、冻结行情、选中配置的真实归档和机制演示。', 'The verified SEC filing, frozen market data, the selected historical profile and mechanism demonstrations.'),
      technology: t('Pydantic 结构化输出和可追溯字段；静态报告按财报、归档及演示拼装。', 'Pydantic structured output and traceable fields. The static report combines filing review, archive data and demonstrations.'),
      process: t('用收入与现金流对比检验增长，同时列出利润率和集中度约束。用原归档读取五日动作、引用结论、风控和成本。', 'Compare revenue and cash flow, then present margin and concentration constraints. Read the five-session action, citation result, risk and cost from the original archive.'),
      result: <StudyReport t={t} run={run}/>,
      downstream: t('用原始财报与归档链接复核；在后续财报重查盈利质量与客户结构。', 'Audit the source filing and run archive, then revisit margins and customer mix in later filings.'),
      code: [['structured_output.py','StructuredOutput.generate · validate_reply'], ['schema.py','Decision'], ['decision_profiles.py','predict_profile']],
    },
  ]
}

export function WalkthroughStage({ t, run, stage, toolTable }: { t: T; run: Run; stage: number; toolTable: ReactNode }) {
  const lesson = lessons(t, run, toolTable)[stage]
  return <div className="walk-stack">
    <div><SourceMark t={t} kind={lesson.source}/>{stage === 2 || stage === 4 ? <> <SourceMark t={t} kind="filing"/></> : null}</div>
    <Brief items={[
      [t('阶段目标', 'Goal'), lesson.goal], [t('输入数据', 'Inputs'), lesson.inputs],
      [t('核心技术', 'Core techniques'), lesson.technology], [t('执行过程', 'Execution'), lesson.process],
    ]}/>
    <Block title={t('输出结果', 'Results')}>{lesson.result}</Block>
    <p className="walk-impact"><strong>{t('下游影响', 'Downstream impact')}</strong> {lesson.downstream}</p>
    <details className="detail">
      <summary>{t('源码入口', 'Source code')}</summary>
      <ul className="walk-code">{lesson.code.map(([file, symbols]) => <li key={symbols}>
        <SourceLink url={codeBase + file}>{file}</SourceLink> <code>{symbols}</code>
      </li>)}</ul>
    </details>
  </div>
}

import { useState } from 'react'
import { archives, mock, number, repo, type T } from './data'
import { Harness } from './harness'
import { DebateRecord, FaultRecords, MemoryRecord } from './control-records'
import { Debate, Memory } from './labs'
import { Brief, SectionNav, SourceLink } from './product-ui'
import { href } from './routes'
import { Badge, Flow, PageHeading, Panel, Provenance, Source } from './ui'

const source = repo + '/blob/f90cdaca4ebc66be0815f958deb0c46308ee9759/tradingagents_lite/'
const tools = [
  ['market_indicators', '提取截止前的动量、均线与波动', 'Return past-only momentum, averages and volatility'],
  ['market_bars', '最多返回 20 条已知日线', 'Return up to 20 known daily bars'],
  ['financial_evidence', '按已绑定的证据视图查询', 'Query the bound financial evidence view'],
  ['rag_search', '按案例范围查询可选检索器', 'Query the optional task-scoped retriever'],
  ['xbrl_fundamentals', '读取已绑定的 XBRL 基本面视图', 'Read the bound XBRL fundamentals view'],
] as const

function Tools({ t }: { t: T }) {
  const [name, select] = useState<(typeof tools)[number][0]>(tools[0][0])
  const tool = tools.find((item) => item[0] === name)!
  const event = mock.replays.rag.events.find((item) => item.tool === name)
  return <Panel title={t('工具目录', 'Tool catalog')} note={t('查看注册的工具和固定 RAG 案例的工具返回。', 'Inspect registered tools and returns available in the fixed-query replay.')}>
    <div className="node-flow">{tools.map(([key]) => <button key={key} type="button" className="button" aria-pressed={name === key} onClick={() => select(key)}>{key}</button>)}</div>
    <Brief items={[[t('职责', 'Responsibility'), t(tool[1], tool[2])], [t('轨迹摘要', 'Trace summary'), event ?
      t('已录制的调用 · 返回 ', 'Recorded tool call · returned ') + number(Number(event.output.items)) + t(' 项', ' items') : t('暂无该工具的回放事件。', 'No event for this tool in the selected fixture.')]]}/>
    <Flow nodes={['Function Calling', t('Registry 参数校验', 'Registry validation'), t('本地或 MCP 传输', 'Local or MCP transport'), t('裁剪后写入状态', 'Compact result enters state')]}/>
    <Provenance synthetic t={t}/>
  </Panel>
}

function Workflow({ t }: { t: T }) {
  const [selected, select] = useState(0)
  const stages = [
    ['Prepare', t('限定研究时点', 'Set the cutoff'), t('将股票与截止时间绑定到市场视图，准备角色输入。', 'Bind the ticker and cutoff to a market view and prepare role inputs.')],
    ['Analyst / Tools', t('分析与资料查询', 'Analyze and look up facts'), t('读取可用数据。待处理工具请求存在时进入工具节点，结果回到 Analyst。', 'Read eligible data. Pending calls route to the tool node, then tool results return to the analyst.')],
    ['MarketReport', t('交接研究报告', 'Pass the research report'), t('将通过结构校验的研究报告转交给 Trader。固定 RAG 可预取证据。', 'Pass a validated report to the trader. Fixed RAG may prefetch evidence.')],
    ['Memory / Debate', t('引入补充观点', 'Add optional perspectives'), t('可选经验注入；条件辩论通过门后按 Bull、Bear 顺序执行。', 'Optionally inject settled memory. A triggered debate runs Bull and Bear sequentially.')],
    ['Trader', t('形成交易提议', 'Propose an action'), t('将研究报告转化为带理由与引用的提议。', 'Turn the report into a proposal with rationale and references.')],
    ['Verifier / Risk', t('核对引用与风险', 'Check citations and risk'), t('验证引用身份、范围和时点，再应用风险规则。风险门输出交易动作或拒绝结果并结束。', 'Check citation identity, scope and time. The risk gate emits an action or rejection and terminates.')],
  ] as const
  return <Panel title={t('一份决策如何在角色间交接', 'How a decision moves between roles')}>
    <div className="node-flow">{stages.map(([name, label], i) => <button key={name} type="button" className="button" aria-pressed={selected === i} onClick={() => select(i)}>{label}</button>)}</div>
    <p className="callout">{stages[selected][2]}</p>
    <a className="text-link" href={href('agent-playground', 'developer-trace')}>{t('打开开发者回放，核对事件顺序', 'Open developer playback to inspect the event order')}</a>
  </Panel>
}

function Pit({ t, open }: { t: T; open: () => void }) {
  const [future, setFuture] = useState(false)
  const event = mock.replays.pit.events[1]
  const safe = mock.replays.basic.events[1]
  return <Panel title={t('以信息可用时间为准', 'Check when information was available')} action={<Provenance synthetic t={t}/>}>
    <div className="segmented" role="group" aria-label={t('时点示例', 'Cutoff example')}>
      <button type="button" aria-pressed={!future} onClick={() => setFuture(false)}>{t('时点内行情', 'Eligible bars')}</button>
      <button type="button" aria-pressed={future} onClick={() => setFuture(true)}>{t('未来行情', 'Future bar')}</button>
    </div>
    <Brief items={[
      [t('任务截止', 'Task cutoff'), <code>{event.output.cutoff}</code>],
      [future ? t('未来数据的可用时间', 'Future data available at') : t('通过的行情条数', 'Eligible bars'), <code>{future ? event.output.availableAt : safe.output.eligibleBars}</code>],
      [t('校验结果', 'Validation'), <Badge tone={future ? 'bad' : 'good'}>{future ? 'REJECTED' : 'ELIGIBLE'}</Badge>],
    ]}/>
    <button className="button" type="button" onClick={open}>{t('打开未来输入拒绝案例', 'Open PIT rejection replay')}</button>
  </Panel>
}

function ContractDemo({ t }: { t: T }) {
  const [valid, change] = useState(true)
  return <Panel title={t('让研究结果可以安全交接', 'Make the report safe to hand off')}
    note={t('合成示例 · 比较完整报告与缺字段报告', 'Synthetic example · Compare a complete report with a missing field')}>
    <div className="method-switch" role="group" aria-label={t('报告格式', 'Report format')}>
      <button className="button" type="button" aria-pressed={valid} onClick={() => change(true)}>{t('字段齐全', 'Required fields present')}</button>
      <button className="button" type="button" aria-pressed={!valid} onClick={() => change(false)}>{t('缺少引用字段', 'Citations field missing')}</button>
    </div>
    <p className="callout">{valid ? t('通过格式检查，可以继续核对引用；还不能据此判断结论正确。', 'The format passes and citation checks can begin. Correctness remains a separate check.')
      : t('拒绝传给下一个角色。只有运行配置和预算允许时才进入一次有界修复。', 'Do not pass the result downstream. A bounded repair is available only when the run’s policy and budget allow it.')}</p>
    <a className="text-link" href={href('agent-engineering', 'reliability')}>{t('在故障工作台试试格式错误', 'Try invalid output in the fault lab')}</a>
  </Panel>
}

function BudgetDemo({ t }: { t: T }) {
  const [balance, change] = useState(2500)
  const reserve = 2000
  return <Panel title={t('请求发出前先留额度', 'Reserve quota before sending the request')} note={t('合成示例 · 一次请求最多先占用 2,000 Tokens', 'Synthetic example · Reserve up to 2,000 tokens for the request')}>
    <label className="slider"><span>{t('剩余额度', 'Remaining budget')}<output>{number(balance)} tokens</output></span>
      <input type="range" aria-label={t('剩余额度', 'Remaining budget')} min="0" max="3000" step="100" value={balance} onChange={(e) => change(e.currentTarget.valueAsNumber)}/></label>
    <p className="callout">{balance >= reserve ? t('允许请求。若实际用量是 600，记账后释放剩余 1,400。', 'The request can proceed. If it uses 600, charge that amount and release the remaining 1,400.')
      : t('额度不足，请求不会发出，记账仍为 0。', 'Insufficient quota. No request is sent and the charge remains zero.')}</p>
    <Source id="budgetRules" t={t}/>
  </Panel>
}

export function Engineering({ t, section, openCase, guided }: {
  t: T; section: string; openCase: (id: 'pit' | 'archived') => void; guided: boolean
}) {
  const items = {
    workflow: [t('研究结论需要能回查各角色和工具的责任边界。', 'A decision needs a clear trail through roles and tools.'),
      t('使用 LangGraph 承载任务状态，有待执行调用时进入工具分支，预算或回合限制约束循环。', 'LangGraph carries task state, routes pending calls to tools and bounds the loop by rounds and budget.'),
      t('最终留出集 300/300 个计划实例完成。', 'The final holdout completed 300/300 planned instances.'),
      t('合成轨迹展示工作流和审计顺序；可选模块由配置控制。', 'Synthetic replay demonstrates workflow and audit order. Optional modules depend on the profile.'), 'workflow.py', 'holdout'],
    tools: [t('模型请求工具时，参数、作用范围和结果需要独立控制。', 'Model-issued tool requests need independent scope, argument and result controls.'),
      t('Function Calling 表达调用意图；Registry 用 Pydantic 校验。模型上下文协议（MCP）为外部工具提供统一入口，当前通过进程标准输入输出访问同一受限目录。', 'Function Calling expresses intent. The registry validates it with Pydantic. The Model Context Protocol (MCP) provides a standard connection to the same restricted tools through process input and output.'),
      t('此处演示可核对工具调用与返回项；没有单独的 MCP 收益归因。', 'The replay exposes calls and returned counts. It does not isolate gains from MCP.'),
      t('默认 H1 使用本地传输；可选工具需要绑定对应数据视图。', 'Default H1 uses local transport. Optional tools require corresponding bound data views.'), 'mcp_finance.py', 'mock'],
    pit: [t('回测中若读到决策日之后的信息，评估会被污染。', 'Retrospective decisions can be contaminated by future information.'),
      t('把视图、工具和证据绑定到任务截止，验证引用的身份、范围、可用性，再独立结算。', 'Bind views, tools and evidence to the cutoff, verify scope and availability, then settle separately.'),
      t('最终留出集记录到的时点（PIT）违规为 0。', 'The final holdout recorded zero cutoff violations.'),
      t('供应商模型的预训练时间边界和历史数据修订无法由此确认。', 'These checks do not establish the vendor model’s knowledge cutoff or rule out historical revisions.'), 'verifier.py', 'holdout'],
    memory: [t('重复塞入完整历史会占掉上下文预算。', 'Repeating complete histories consumes context budget.'),
      t('先筛选已成熟且时点合法的经验，再按相似度、时间与质量排序并压缩。', 'Filter to mature, eligible episodes, then rank by similarity, recency and quality before compaction.'),
      number(archives.memory.context_bytes_before) + ' → ' + number(archives.memory.context_bytes_after) + t(' 字节（−37.4%，离线）', ' bytes (−37.4%, offline)'),
      t('尚无稳定的金融决策增量收益证据。', 'A reliable downstream decision gain has not been established.'), 'memory.py', 'memory'],
    debate: [t('每次都运行 Bull 与 Bear 会增加成本和尾延迟。', 'Always running Bull and Bear increases cost and tail latency.'),
      t('证据薄弱、接近动量门槛或波动偏高时才考虑，预算不足直接跳过。', 'Consider debate when evidence is thin, momentum is near the threshold or volatility is high. Skip when the budget is insufficient.'),
      archives.harness.role_calls_D1 + ' → ' + archives.harness.role_calls_D2 + t(' 次角色调用（离线）', ' role calls (offline)'),
      t('真实 Pilot 未通过 P95 延迟门槛。', 'It missed the real Pilot P95 latency gate.'), 'agents.py', 'harness'],
    contracts: [t('自由文本遗漏关键字段时，下游角色无法可靠接收。', 'Free text can omit fields the next role needs.'),
      t('用结构定义约束报告字段；格式校验与引用合法性分别处理。', 'Validate required structure separately from citation eligibility.'),
      t('离线故障注入包含格式异常，单项影响不能由合计完成率分离。', 'Offline fault injection includes invalid output. Aggregate completion does not isolate its effect.'),
      t('通过结构检查不等于事实正确。', 'Passing a schema does not establish factual accuracy.'), 'structured_output.py', 'harness'],
    budget: [t('提前调用所有工具与角色会用掉剩余的额度。', 'Calling every tool and role can consume the remaining quota.'),
      t('先原子预留，再按确认用量结算；未知用量保守记账。', 'Reserve atomically before calling. Settle confirmed usage and charge unknown usage conservatively.'),
      t('真实两次超时的保守记账合计 14,502 Tokens。', 'Two historical timeouts had 14,502 tokens of conservative charges in total.'),
      t('保守记账与供应商实际用量是两个指标。', 'Conservative accounting and actual provider usage are distinct.'), 'token_budget.py', 'timeouts'],
    reliability: [t('格式错误、超时和预算不足会使运行中断。', 'Invalid output, timeouts and insufficient quota can interrupt a run.'),
      t('将预算预留、结构校验、有界修复和检查点组合；不安全或未授权时保留失败终态。', 'Combine reservations, schema checks, bounded repair and checkpoints. Preserve terminal failures for unsafe or unauthorized operations.'),
      t('离线故障注入完成数从 5/60 增至 45/60。', 'Offline fault injection improved completion from 5/60 to 45/60.'),
      t('真实超时原请求不重试；批次级恢复只继续尚未启动的实例。', 'Original provider timeouts were not retried. Batch resume continues only unstarted instances.'), 'token_budget.py', 'harness'],
  } as const
  const item = section==='simulation' ? items.reliability : items[section as keyof typeof items] ?? items.workflow
  const contents = {
    workflow: <Workflow t={t}/>, tools: <Tools t={t}/>, pit: <Pit t={t} open={() => openCase('pit')}/>,
    contracts: <ContractDemo t={t}/>, budget: <BudgetDemo t={t}/>,
    memory: <><MemoryRecord t={t}/><details key="memory-lab" className="logical-map"><summary>{t('合成排序实验','Synthetic ranking lab')}</summary><Memory t={t}/></details></>,
    debate: <><DebateRecord t={t}/><details key="debate-lab" className="logical-map"><summary>{t('合成触发实验','Synthetic trigger lab')}</summary><Debate t={t}/></details></>,
    reliability: <><FaultRecords key={String(guided)} t={t} guided={guided}/>
      <a className="text-link" href={href('agent-engineering','simulation')}>{t('打开原版合成状态教学','Open the legacy synthetic state lesson')}</a></>,
    simulation: <Harness key={String(guided)} t={t} guided={guided} openArchived={() => openCase('archived')}/>,
  }
  return <>
    <PageHeading title={t('Agent 工程', 'Agent Engineering')} description={t('研究结论如何被核对？逐项查看系统如何接入工具、防止未来信息、控制费用和保留失败记录。', 'See how the system connects data sources, blocks future information, caps spend and preserves failures.')}/>
    <SectionNav page="agent-engineering" active={section} label={t('工程主题', 'Engineering topics')} items={[
      ['workflow', t('角色协作', 'Workflow')], ['tools', t('工具接入', 'Tools & MCP')], ['pit', t('阻止未来信息', 'Cutoff protection')],
      ['memory', t('历史经验', 'Past research')], ['debate', t('多空对照', 'Bull & bear')], ['contracts', t('结构化交接', 'Structured handoff')],
      ['budget', t('预算管理', 'Budget')], ['reliability', t('故障与恢复', 'Reliability & Harness')],
    ]}/>
    <section className="section-brief"><Brief items={[[t('问题', 'Problem'), item[0]], [t('设计', 'Design'), item[1]]]}/></section>
    <section className="stack"><h2 className="section-caption">{t('交互案例', 'Interactive Example')}</h2>{contents[section as keyof typeof contents]}</section>
    <section className="section-brief">
      <Brief items={[[t('实测结果', 'Measured Result'), item[2]], [t('局限', 'Limitations'), item[3]],
        [t('源码', 'Source Code'), <SourceLink url={source + item[4]}>{item[4]}</SourceLink>]]}/>
      <Source id={item[5]} t={t}/>
    </section>
  </>
}

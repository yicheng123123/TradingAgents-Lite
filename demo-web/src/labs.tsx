import { ArrowRight, BookOpen, ListFilter, RotateCcw } from 'lucide-react'
import { useState } from 'react'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { archives, mock, number, pct, type T } from './data'
import { candidates, d2Gate, memoryCutoff, rankedCandidates, rankMemory } from './models'
import { RecallChart, recall } from './retrieval-chart'
import { axis, Badge, Chart, Flow, Metric, Panel, Provenance, Slider, Source, Table, tooltip } from './ui'

const stages = ['BM25', 'Dense', 'Dedup', 'RRF', 'Cross-Encoder', 'Top-K'] as const
type Stage = typeof stages[number]

export function Retrieval({ t, view = 'pipeline' }: { t: T; view?: 'pipeline' | 'history' }) {
  const v7 = archives.retrieval_v7
  const v7PoolLoss = (v7.public.candidateOracleAt5 - v7.public.recallAt5) * 100
  const v7CoverageLoss = (1 - v7.public.candidateOracleAt5) * 100
  const [k, setK] = useState(60)
  const [top, setTop] = useState(5)
  const [stage, setStage] = useState<Stage>('RRF')
  const [selected, select] = useState('D01')
  const rows = rankedCandidates(k)
  const displayed = stage === 'BM25' ? rows.filter((row) => row.b).sort((a, b) => a.b! - b.b!)
    : stage === 'Dense' ? rows.filter((row) => row.d).sort((a, b) => a.d! - b.d!)
    : stage === 'Top-K' ? rows.filter((row) => row.rerankRank <= top).sort((a, b) => a.rerankRank - b.rerankRank)
    : stage === 'Cross-Encoder' ? [...rows].sort((a, b) => a.rerankRank - b.rerankRank)
    : stage === 'Dedup' ? [...rows].sort((a, b) => a.id.localeCompare(b.id)) : rows
  const example = candidates.find((row) => row.id === selected)!
  const reference = rankedCandidates(60)
  const changes = rows.filter((row) => row.rrfRank !== reference.find((item) => item.id === row.id)?.rrfRank)
  const inclusionChanges = rows.filter((row) => (row.rerankRank <= top) !== (row.rerankRank <= 5))
  const summary = stage === 'Top-K' ? inclusionChanges.map((row) => row.id + ' · ' + (row.rerankRank <= top ? t('进入', 'entered') : t('离开', 'left')))
    : changes.map((row) => row.id + ' #' + reference.find((item) => item.id === row.id)?.rrfRank + ' → #' + row.rrfRank)
  return <>
    {view === 'pipeline' && <div className="workspace">
      <div className="stack">
        <Panel title={t('混合检索过程', 'Hybrid retrieval pipeline')} note={t('查询 · 2024 年经营现金流是多少？', 'Query · What was 2024 operating cash flow?')}
          action={<Provenance synthetic t={t}/>}>
          <div className="node-flow">{stages.map((item) => <button type="button" key={item}
            aria-pressed={item === stage} className={'button ' + (item === stage ? 'active' : '')} onClick={() => setStage(item)}>{item}</button>)}</div>
          <p className="ranking-delta" aria-live="polite">{stage === 'Top-K' ? t('相对默认 Top-5：', 'Compared with default Top-5: ') : t('相对 RRF k=60：', 'Compared with RRF k=60: ')}
            {summary.length ? summary.join(' · ') : t('名次或入选范围未变。', 'No rank or membership change.')}</p>
          <Table label={t('候选排序', 'Candidate ranks')} headers={[t('候选文档', 'Candidate'), 'BM25 / #', 'Dense / #', 'RRF / #', 'Cross-Encoder / #']}>
            {displayed.map((row) => <tr key={row.id} className={selected === row.id ? 'highlight-row' : ''}><td>
              <button className="table-button" type="button" onClick={() => select(row.id)}>{row.id} <span>{t(row.titleZh, row.title)}</span></button>
            </td><td>{number(row.bm25, 2)} / {row.b ?? '—'}</td><td>{number(row.dense, 3)} / {row.d ?? '—'}</td>
              <td>{number(row.rrf, 5)} / {row.rrfRank}</td><td>{number(row.rerank, 2)} / {row.rerankRank}</td></tr>)}
          </Table>
          <p className="muted fine">{t('BM25、Dense 与交叉编码器分数为合成输入。RRF 由浏览器按两路名次实时计算。H2 的 S3 直接对去重并集重排序。', 'BM25, Dense and cross-encoder scores are synthetic inputs. The browser computes RRF from the two rankings. H2 S3 reranks the deduplicated union directly.')}</p>
        </Panel>
      </div>
      <div className="stack">
        <Panel title={t('候选证据', 'Candidate evidence')} note={example.id} action={<BookOpen size={17} className="muted"/>}>
          <h3>{t(example.titleZh, example.title)}</h3><p className="quote" lang="en">{example.excerpt}</p>
          <Provenance synthetic t={t}/>
        </Panel>
        <Panel title={t('排名参数', 'Ranking controls')} action={<ListFilter size={17} className="muted"/>}>
          <Slider label="RRF k" value={k} min={1} max={120} onChange={(value) => { setK(value); setStage('RRF') }}/>
          <code className="formula">Σ 1 / (k + rank)</code>
          <p className="muted">{t('k 越小，靠前名次权重越高；Top-K 控制末端返回多少证据。合成重排分数不随 k 改变。', 'Smaller k gives top ranks more weight. Top-K controls how many passages are returned. Simulated reranker scores stay fixed.')}</p>
          <Slider label="Top-K" value={top} min={1} max={8} onChange={(value) => { setTop(value); setStage('Top-K') }}/>
          <button type="button" className="button" onClick={() => { setK(60); setTop(5); setStage('RRF') }}><RotateCcw size={14}/>{t('重置参数', 'Reset parameters')}</button>
          <Source id="rrf" t={t}/><Source id="s3" t={t}/>
        </Panel>
      </div>
    </div>}
    {view === 'history' && <>
        <Panel title={t('真实公开复评 · Recall@5', 'Archived public Recall@5')} note={t('FinanceBench 99 题 · 页级命中代理', '99 FinanceBench items · page-level proxy')}
          action={<Provenance synthetic={false} t={t}/>}>
          <RecallChart t={t}/><div className="metric-strip">{recall.map((row) => <Metric key={row.version} label={row.version} value={number(row.value, 2) + '%'}/>)}</div>
          <p className="callout">{t('V7 在 99 道公开题达到 68.01%，未达到 80% 研究目标。Calibration 的 80.61% 单独统计。V7 不替换默认配置：H1 仍为默认候选，H2 仍使用 V3/S3。', 'V7 reached 68.01% on 99 public questions, below its 80% research target. The 80.61% Calibration score is reported separately. V7 does not replace runtime profiles: H1 remains the default candidate and H2 still uses V3/S3.')}</p>
          <Source id="retrieval_v7_public" t={t}/>
          <Source id="retrieval" t={t}/>
        </Panel>
    <Panel title={t('V7 多粒度候选与页级排序', 'V7 multi-granularity candidates and page ranking')}
      note={t('未微调的质量优先研究配置 · 不改变 v1.0 运行时默认值', 'Unfine-tuned quality-first research configuration · v1.0 runtime defaults unchanged')}>
      <Flow nodes={[
        t('Chunk / Page / Table 索引', 'Chunk / Page / Table indexes'),
        v7.configuration.pool,
        v7.configuration.view + ' · ' + v7.configuration.model + ' · ' + v7.configuration.precision + ' · ' + number(v7.configuration.maxInputTokens) + ' tokens',
        t('最多', 'At most') + ' ' + v7.configuration.returnTopK + ' ' + t('个可追溯原文 Chunk', 'traceable original chunks'),
      ]}/>
      <div className="definition-list">
        <Metric label={t('公开 Page Recall@5 · 99题', 'Public Page Recall@5 · n=99')} value={pct(v7.public.recallAt5, 2)} color="accent"/>
        <Metric label={t('V6 → V7 Candidate Oracle@5', 'V6 → V7 Candidate Oracle@5')} value={pct(v7.v6Public.candidateOracleAt5, 2) + ' → ' + pct(v7.public.candidateOracleAt5, 2)}/>
        <Metric label={t('Candidate Oracle@5 · 标签依赖理论上限', 'Candidate Oracle@5 · label-dependent ceiling')} value={pct(v7.public.candidateOracleAt5, 2)}/>
        <Metric label={t('池内排序损失', 'In-pool ranking loss')} value={number(v7PoolLoss, 2) + ' pp'}/>
        <Metric label={t('候选覆盖损失', 'Candidate coverage loss')} value={number(v7CoverageLoss, 2) + ' pp'}/>
      </div>
      <p className="callout">{t('Oracle 用 Gold 标签离线计算，是理论上限，不是可部署算法。Calibration 49 题的 Recall@5 为 ', 'Oracle is computed offline from Gold labels. It is a theoretical ceiling, not a deployable algorithm. Calibration on 49 questions reached ')}{pct(v7.calibration.recallAt5, 2)}{t('，不可与公开复评混报。', ' and must remain separate from the public result.')}</p>
      <div className="inline-sources"><Source id="retrieval_v6_public" t={t}/><Source id="retrieval_v7_public" t={t}/><Source id="retrieval_v7_calibration" t={t}/></div>
    </Panel></>}
  </>
}

export function Context({ t }: { t: T }) {
  const ctx = mock.context
  const [query, setQuery] = useState(0)
  const [budget, setBudget] = useState(ctx.maxBudget)
  const [mode, setMode] = useState<'all' | 'selected'>('all')
  const sample = ctx.cases[query]
  const selection = sample.options.find((option) => option.bytes <= budget)
  const used = selection?.bytes ?? 0
  const parts = []
  let cursor = 0
  for (const [start, end] of selection?.offsets ?? []) {
    if (start > cursor && mode === 'all') parts.push(<span className="omitted" key={'off-' + cursor}>{ctx.text.slice(cursor, start)}</span>)
    if (start > cursor && cursor > 0 && mode === 'selected') parts.push(<span className="omitted" key={'off-' + cursor}> […] </span>)
    parts.push(<mark key={'on-' + start}>{ctx.text.slice(start, end)}</mark>)
    cursor = end
  }
  if (mode === 'all' && cursor < ctx.text.length) parts.push(<span className="omitted" key="tail">{ctx.text.slice(cursor)}</span>)
  return <>

    <div className="workspace">
      <div className="stack">
        <Panel title={t('原始 Chunk', 'Original chunk')} note="chunk:demo-context · USD millions">
          <div className="segmented" role="group" aria-label={t('显示原文', 'Source display')}>
            <button type="button" aria-pressed={mode === 'all'} onClick={() => setMode('all')}>{t('全文与省略区段', 'Full source and omissions')}</button>
            <button type="button" aria-pressed={mode === 'selected'} onClick={() => setMode('selected')}>{t('仅选中片段', 'Selection only')}</button>
          </div>
          <p className="source-text" lang="en">{parts.length ? parts : t('当前预算下没有送达片段。', 'No excerpt fits the current budget.')}</p>
          <div className="tags"><Badge tone="good">{t('保留片段', 'Retained text')}</Badge><Badge>{t('其余原文', 'Omitted source')}</Badge>
            <Badge>2024 / 2023</Badge><Badge>USD millions</Badge></div>
        </Panel>
      </div>
      <div className="stack">
        <Panel title={t('查询与预算', 'Query and budget')}>
          <label className="field">{t('查询示例', 'Sample query')}<select value={query} onChange={(e) => setQuery(Number(e.currentTarget.value))}>
            {ctx.cases.map((item, index) => <option value={index} key={item.question}>{item.question}</option>)}
          </select></label>
          <p className="muted" lang="en">{sample.question}</p>
          <div className="tags">{sample.terms.map((word) => <Badge key={word}>{word}</Badge>)}</div>
          <Slider label={t('证据预算', 'Evidence budget')} value={budget} min={100} max={ctx.maxBudget} step={25} unit=" B" onChange={setBudget}/>
          <div className="definition-list"><Metric label={t('原始文本', 'Original text')} value={number(ctx.bytes) + ' B'}/><Metric label={t('序列化上下文', 'Serialized context')} value={number(used) + ' B'}/><Metric label={t('剩余预算', 'Remaining budget')} value={number(budget - used) + ' B'}/></div>
          <p className="muted fine">{t('计量使用 UTF-8。演示封装包含 Evidence ID、摘录与片段索引。', 'Measurements use UTF-8. The demo envelope includes evidence ID, excerpt and spans.')}</p>
        </Panel>
        <Panel title={t('送达的证据', 'Delivered evidence')} note={selection?.reason ?? t('没有可容纳的证据行', 'No evidence row fits')}>
          <p className="delivered" lang="en">{selection?.excerpt ?? t('提高预算以显示证据。', 'Increase the budget to deliver evidence.')}</p>
          {selection && <p className="mono muted">Spans: {selection.spans.map(([a, b]) => '[' + a + ', ' + b + ')').join(' · ')}</p>}
          <Source id="context" t={t}/>
        </Panel>
      </div>
    </div>
  </>
}

const defaults = [.65, .25, .10]
export function Memory({ t }: { t: T }) {
  const [weights, setWeights] = useState(defaults)
  const { ranking, context, used, excluded } = rankMemory(weights)
  const data = archives.memory
  return <>
    <div className="tags">
      <a className="button" href="#/agent-engineering/debate">{t('打开条件辩论', 'Open Debate')}<ArrowRight size={15}/></a>
    </div>
    <Panel title={t('Episodic Memory 生命周期', 'Episodic memory lifecycle')}>
      <Flow nodes={[t('历史决策', 'Past decision'), t('独立结算', 'Settlement'), 'Reflection', 'SQLite', 'Qdrant', t('时点召回', 'PIT recall'), t('注入 Trader', 'Trader injection')]}/>
    </Panel>
    <div className="workspace">
      <Panel title={t('历史经验排名', 'Historical episode ranking')} note={t('合成样本 · 早于决策截止 ', 'Synthetic examples · cutoff ') + memoryCutoff}
        action={<Provenance synthetic t={t}/>}>
        <Table label={t('记忆排名', 'Memory ranking')} headers={['Episode', t('可用日期', 'Eligible date'), t('语义', 'Semantic'), t('时效', 'Recency'), t('质量', 'Quality'), t('排名分', 'Score')]}>
          {ranking.map((row) => <tr key={row.id}><td><strong>{row.id}</strong><small className="cell-note">{row.example}</small></td><td>{row.date}</td>
            <td>{number(row.semantic, 3)}</td><td>{number(row.recency, 3)}</td><td>{number(row.quality, 3)}</td><td>{number(row.score, 3)}</td></tr>)}
        </Table>
        <p className="muted fine">{t('排除未来经验 ', 'Future episodes excluded ')}{excluded}. {t('时效 = exp(−天数/30)。只考虑 Top-3。', 'Recency = exp(−days/30). Only the top 3 are considered.')}</p>
        <div className="episode-list">{context.map((item) => <div className="evidence-item" key={item.id}><code>{item.id}</code><p>{item.reflection}</p></div>)}</div>
      </Panel>
      <div className="stack">
        <Panel title={t('M3 权重', 'M3 weights')}>
          {['Semantic', 'Recency', 'Evidence Quality'].map((label, index) =>
            <Slider key={label} label={label} value={weights[index]} min={0} max={1} step={0.01}
              onChange={(value) => setWeights((w) => w.map((weight, i) => i === index ? value : weight))}/>)}
          <p className="muted fine">{t('默认 0.65 / 0.25 / 0.10。非零权重按合计归一化，权重全零时按 ID 排序。', 'Defaults 0.65 / 0.25 / 0.10. Nonzero weights normalize to their sum. All-zero weights rank by ID.')}</p>
          <progress value={used} max={1800} aria-label={t('记忆字节预算', 'Memory byte budget')}/>
          <p className="mono">{number(used)} / 1,800 bytes</p>
          <button type="button" className="button" onClick={() => setWeights(defaults)}><RotateCcw size={14}/>{t('重置权重', 'Reset weights')}</button>
          <Source id="memoryRules" t={t}/>
        </Panel>
        <Panel title={t('离线上下文压缩', 'Offline context compaction')}>
          <Metric label={t('原始 → 压缩', 'Original → compact')} value={number(data.context_bytes_before) + ' → ' + number(data.context_bytes_after) + ' B'}/>
          <p className="callout">{t('体积减少 37.4%，保留 48/48 个引用。没有证据表明带来了稳定的下游金融收益。', 'Context fell 37.4% with 48/48 references retained. Offline replay did not establish reliable decision gains.')}</p>
          <Source id="memory" t={t}/>
        </Panel>
      </div>
    </div>
  </>
}

export function Debate({ t }: { t: T }) {
  const [momentum, setMomentum] = useState(0.4)
  const [volatility, setVolatility] = useState(2)
  const [count, setCount] = useState(2)
  const [balance, setBalance] = useState(57000)
  const gate = d2Gate(momentum, volatility, count, balance)
  const reasonLabels: Record<string, string> = {
    thin_evidence: t('证据数量 < 2', 'Evidence count < 2'),
    near_momentum_threshold: t('动量绝对值 ≤ 0.6%', '|Momentum| ≤ 0.6%'),
    risk_gate_expected: t('日波动率 > 4%', 'Daily volatility > 4%'),
  }
  return <>
    <div className="tags">
      <Provenance synthetic t={t}/>
    </div>
    <div className="workspace">
      <div className="stack">
        <Panel title={t('顺序角色流程', 'Sequential role flow')}
          action={<Badge tone={gate.active ? 'good' : 'warn'}>{gate.active ? t('D2 触发', 'D2 triggered') : t('跳过辩论', 'Debate skipped')}</Badge>}>
          <Flow nodes={gate.active ? ['D2 Gate', 'Bull', 'Bear', t('冲突处理', 'Conflict handling'), 'Trader'] : ['D2 Gate', 'Trader']}/>
          <div className="tags">{gate.reasons.map((reason) => <Badge key={reason}>{reasonLabels[reason]}</Badge>)}
            {!gate.budgetOk && gate.reasons.length > 0 && <Badge tone="bad">{t('预算不足', 'Insufficient budget')}</Badge>}
            {!gate.reasons.length && <Badge>{t('证据充分且未触发阈值', 'Sufficient evidence and no threshold hit')}</Badge>}</div>
          {gate.active && <div className="argument-grid"><div><strong>Bull · BUY</strong><p>{t('动量可能延续，需要观察财务催化因素。', 'Momentum may persist if supported by a financial catalyst.')}</p></div>
            <div><strong>Bear · SELL</strong><p>{t('薄弱证据或波动率会削弱当前判断。', 'Thin evidence or elevated volatility weakens the case.')}</p></div></div>}
          <p className="callout">{gate.active ? t('示例冲突尚未解决。Trader 示例决策为 HOLD。发布版演示只执行一轮。', 'Example conflict remains unresolved, giving an illustrative HOLD. The release demo uses one round.')
            : t('Trader 在 MarketReport 后直接接收证据并形成提案。', 'Trader receives the evidence after MarketReport and forms a proposal.')}</p>
          <Source id="debate" t={t}/>
        </Panel>
        <Panel title={t('离线角色调用', 'Offline role calls')} action={<Provenance synthetic={false} t={t}/>}>
          <Chart label={t('固定辩论 40 次，条件辩论 18 次', '40 fixed and 18 conditional debate calls')}>
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={[{ arm: 'D1', calls: archives.harness.role_calls_D1 }, { arm: 'D2', calls: archives.harness.role_calls_D2 }]} margin={{ right: 16 }}>
                <CartesianGrid vertical={false} stroke="var(--border)" strokeDasharray="3 5"/><XAxis dataKey="arm" tick={axis}/><YAxis width={38} tick={axis}/>
                <Tooltip contentStyle={tooltip}/><Bar dataKey="calls" fill="var(--accent)" radius={[4, 4, 0, 0]} maxBarSize={80} isAnimationActive={false}/>
              </BarChart>
            </ResponsiveContainer>
          </Chart><p className="callout">{t('固定 40 次，条件 18 次。真实 Pilot 中，Debate 未通过 P95 延迟门槛。', '40 fixed calls versus 18 conditional calls. Debate missed the P95 latency gate in the real Pilot.')}</p>
          <div className="inline-sources"><Source id="harness" t={t}/><Source id="pilot" t={t}/></div>
        </Panel>
      </div>
      <Panel title={t('门控输入', 'Gate inputs')}>
        <Slider label={t('五日动量', 'Five-session momentum')} value={momentum} min={-10} max={10} step={.1} unit="%" onChange={setMomentum}/>
        <Slider label={t('日波动率', 'Daily volatility')} value={volatility} min={0} max={10} step={.1} unit="%" onChange={setVolatility}/>
        <Slider label={t('证据数量', 'Evidence count')} value={count} min={0} max={6} onChange={setCount}/>
        <Slider label={t('可用预算', 'Available budget')} value={balance} min={0} max={70000} step={100} onChange={setBalance}/>
        <Metric label={t('最低保守预留', 'Minimum conservative reservation')} value={number(gate.reserved)} note={t('三次请求预留 · 演示余额', 'Three request reservations · demo balance')}/>
      </Panel>
    </div>
  </>
}

import { useState } from 'react'
import { number, repo, type T } from './data'
import { actions, faults, record, sourceUrl } from './execution'
import { SourceLink } from './product-ui'
import { Badge, Metric, Panel, Table } from './ui'

export function MemoryRecord({ t }: { t:T }) {
  const {memory,decision}=record
  const [view,choose]=useState(1)
  const item=memory.views[view]
  const before=decision.runs[2], after=decision.runs[3]
  return <>
    <Panel title={t('英伟达：有无历史经验的真实运行','NVIDIA with and without historical memory')}
      note={t('真实历史运行 · 用相同的日期与研究标的，检查注入和最终动作。','Historical runs · same ticker and cutoff, comparing injections and terminal actions.')}>
      <div className="usage-metrics"><Metric label={t('送达历史经验','Injected episodes')} value={before.memory_ids.length+' → '+after.memory_ids.length}/>
        <Metric label={t('记账 Tokens','Charged tokens')} value={number(before.tokens)+' → '+number(after.tokens)}/>
        <Metric label={t('最终动作','Final action')} value={actions(t,before.action)+' → '+actions(t,after.action)}/></div>
      <p>{t('规则预热经验来自此前决策及独立结算，达到可用时间后才能进入经验库。当前任务查询筛选同股票且已成熟的经验，再按相似度、时间和证据质量排序。英伟达只记录了一条实际注入，正文与原始结算未公开。','Warm-up episodes come from prior decisions and separate settlements. They enter the store only once available. The query filters to settled episodes for the same issuer and ranks by similarity, recency and evidence quality. The NVIDIA run records one injection; its contents and original outcome are unpublished.')}</p>
      <details className="detail"><summary>{t('注入记录标识','Archived injection ID')}</summary><pre>{JSON.stringify(after.memory_ids,null,2)}</pre></details>
      <SourceLink url={sourceUrl('pilotRuns')}>{t('历史运行归档','Historical runtime archive')}</SourceLink>
    </Panel>
    <Panel title={t('另一道历史经验实验：同样的候选能送几条？','Separate memory evaluation: how many episodes fit?')}
      note={t('真实离线归档 · 同候选、同 1,800 bytes 上限','Recorded offline experiment · same retrieved episodes and 1,800-byte cap')}>
      <div className="method-switch" role="group" aria-label={t('上下文压缩模式','Memory context mode')}>
        {[t('完整经验','Full context'),t('压缩经验','Compact context')].map((name,i)=><button className="button" type="button" aria-pressed={i===view} key={name} onClick={()=>choose(i)}>{name}</button>)}
      </div>
      <div className="usage-metrics"><Metric label={t('选中 → 送达','Selected → delivered')} value={item.selected_ids.length+' → '+item.injected_ids.length}/>
        <Metric label={t('实际上下文','Context used')} value={number(item.context_bytes)+' B'}/>
        <Metric label={t('记录的时点违规','Recorded cutoff violations')} value={item.pit_violations}/>
      </div>
      <Table label={t('经验送达','Episode delivery')} headers={[t('召回顺序','Rank'),t('注入状态','Delivery')]}>
        {item.selected_ids.map((id,i)=><tr key={id}><td>{t('历史经验','Prior episode')} {i+1}</td><td>{item.injected_ids.includes(id)?t('已送达','Delivered'):t('未送达','Omitted')}</td></tr>)}
      </Table>
      <p className="muted">{t('这是独立离线样本，压缩能保留更多经验，但未证明下游决策收益。','This separate offline example demonstrates retention under the budget. Downstream decision gains remain unestablished.')}</p>
      <SourceLink url={sourceUrl('memory')}>{t('公开压缩归档','Archived compaction data')}</SourceLink>
    </Panel>
  </>
}

export function DebateRecord({ t }: { t:T }) {
  const run=record.decision.runs[4]
  const other=record.debate
  return <>
    <Panel title={t('条件辩论为何跳过英伟达？','Why did debate skip NVIDIA?')}>
      <p>{t('历史门控记录显示证据充足，没有调用看多或看空角色。最终归档动作：','The gate recorded sufficient evidence. Neither role was called. Archived final action: ')} <strong>{actions(t,run.action)}</strong></p>
      <p>{t('另一条真实 Pilot 记录接近动量门槛，触发一轮辩论并记录双方冲突，最终','In another recorded Pilot task, proximity to a momentum threshold triggered a round with conflicting stances. Final action: ')} <strong>{actions(t,other.action)}</strong>。
        {t('公开归档没有角色意见正文，无法核验具体分歧。','The published record does not include the roles’ arguments or the exact point of disagreement.')}</p>
      <details className="detail"><summary>{t('开发者详情 · 触发、冲突与终态','Developer details · trigger, conflict and terminal action')}</summary>
        <pre>{JSON.stringify({nvidia:run.debate_trace,other},null,2)}</pre>
      </details>
      <SourceLink url={sourceUrl('pilotRuns')}>{t('真实历史运行归档','Historical run archive')}</SourceLink>
    </Panel>
  </>
}

export function FaultRecords({ t, guided }: { t:T; guided:boolean }) {
  const [fault,change]=useState(guided?'timeout':'normal')
  const [event,inspect]=useState(0)
  const names:Record<string,string>={
    normal:t('正常完成','Normal'),json:t('JSON 格式错误','Invalid JSON'),budget:t('预算耗尽','Budget exhausted'),
    citation:t('非法引用','Invalid citation'),future:t('未来数据','Future evidence'),timeout:t('模型超时','Provider timeout'),tools:t('工具调用超限','Tool-call limit'),
  }
  const nodeNames:Record<string,string>={
    analyst:t('分析与取证','Analysis'),trader:t('形成提议','Proposal'),route:t('时点检查','Cutoff check'),
    prepare:t('准备输入','Prepare inputs'),tools:t('调用工具','Tool calls'),risk:t('风险审查','Risk review'),
    verifier:t('核对引用','Citation review'),finalize:t('形成终态','Finalize'),
  }
  const row=faults.tests.find((x)=>x.id===fault)!
  const selected=row.events[event]
  const input=row.detail
  const status=(s:string)=>({
    not_needed:t('无修复','No repair'),retrying:t('启动修复','Repair requested'),pending:t('等待修复','Repair pending'),
    recovered:t('修复成功','Recovered'),blocked:t('已阻止','Blocked'),
  }[s]??s)
  return <>
    <Panel title={t('检查 Python 实际执行的故障路径','Inspect recorded Python control paths')}
      note={t('合成测试输入 · 结果由本地 Python 运行生成。切换选项查看已有记录。','Synthetic test inputs · data captured from local Python execution. Select a recorded case.')}
      action={<Badge tone="warn">{t('实际运行 · 测试输入','Executed locally · test input')}</Badge>}>
      <label className="field">{t('故障类型','Recorded fault')}<select value={fault} onChange={(e)=>{change(e.target.value);inspect(0)}}>
        {faults.tests.map((r)=><option key={r.id} value={r.id}>{names[r.id]}</option>)}
      </select></label>
      <p className="callout"><strong>{row.completed?t('完成','Completed'):t('拒绝或失败','Rejected or failed')}</strong> · {row.recovered?t('有界修复成功','Bounded repair succeeded'):
        fault==='tools'?t('请求两次工具调用，当前回合仅准许一次，调用未进入执行。','The turn requested two calls, exceeding its one-call limit; neither tool was dispatched.'):
        fault==='timeout'?t('第一次调用超时，用量未知，按预留额记账。未重试。','The first attempt timed out. Usage was unknown, so the reservation was charged. No retry.'):
        fault==='budget'?t('额度检查拒绝预留，供应商替身没有被调用。','The reservation was denied before the transport stub could be called.'):
        fault==='future'?t('记录的行情晚于任务时点，进入拒绝路径。','The bar was later than the cutoff and hit the rejection path.'):t('运行按记录完成。','The recorded run completed.')}</p>
      {fault==='timeout' && <div className="usage-metrics"><Metric label={t('替身尝试','Stub attempts')} value={input.attempt}/>
        <Metric label={t('保守记账','Conservative charge')} value={number(input.charged_tokens)}/><Metric label={t('真实模型请求','Real requests')} value={faults.realRequests}/></div>}
      {row.events.length>0 && <>
        <div className="method-switch fault-events" role="group" aria-label={t('已有执行事件','Recorded control events')}>
          {row.events.map((x,i)=><button key={i} type="button" className="button" aria-pressed={i===event} onClick={()=>inspect(i)}>
            {i+1}. {nodeNames[x.node]??t('工作流事件','Workflow event')}</button>)}
        </div>
        <p>{selected && status(selected.recovery_status)} {selected?.error_code && <Badge tone="warn">{t('记录到异常','Exception recorded')}</Badge>}</p></>}
      <details className="detail"><summary>{t('开发者详情 · 实际事件字段','Developer details · recorded event fields')}</summary>
        <pre>{JSON.stringify({selected,detail:row.detail,errors:row.errors},null,2)}</pre></details>
      <SourceLink url={repo+'/blob/b904bae9aa09def0c9da35acc8d004bf4ce1fafa/tradingagents_lite/a3_benchmark.py'}>{t('故障注入的 Python 入口','Python fault injection entry point')}</SourceLink>
    </Panel>
    <Panel title={t('实际 Development 超时','Historical Development timeouts')}
      note={t('真实历史运行 · 两次均保留失败终态。确认账本和预算后，批次只继续未开始的任务。','Historical runs · both failures stayed terminal. After budget and ledger checks, the batch resumed only unstarted tasks.')}>
      <Table label={t('真实超时审计','Historical timeout audit')} headers={[t('记录','Record'),t('供应商用量','Provider usage'),t('保守记账 Tokens','Conservative charged tokens'),t('重试','Retry')]}>
        {record.timeouts.map((r,i)=><tr key={i}><td>{i+1}</td><td>{r.usage_known?t('已确认','Known'):t('未知','Unknown')}</td><td>{number(r.charged_tokens)}</td><td>{r.is_retry?t('是','Yes'):t('否','No')}</td></tr>)}
      </Table>
      <SourceLink url={sourceUrl('timeout')}>{t('恢复授权及对账记录','Resume authorization and ledger audit')}</SourceLink>
    </Panel>
  </>
}

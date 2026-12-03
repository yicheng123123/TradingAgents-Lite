import { archives, number, pct, repo, type SourceKey, type T } from './data'
import { Benchmark } from './benchmark'
import { Brief, SectionNav, SourceLink } from './product-ui'
import { href } from './routes'
import { Metric, PageHeading, Panel, Provenance, Source } from './ui'

function Study({ t, title, hypothesis, setup, baseline, method, result, reading, limits, source, reproduction }: {
  t: T; title: string; hypothesis: string; setup: string; baseline: string; method: string;
  result: string; reading: string; limits: string; source: SourceKey; reproduction: string
}) {
  return <section className="study">
    <p className="eyebrow">{t('研究问题', 'Research Question')}</p><h2>{title}</h2>
    <p className="study-result">{result}</p>
    <p>{reading}</p>
    <details className="logical-map"><summary>{t('实验设计、解释与局限', 'Setup, interpretation and limitations')}</summary>
      <Brief items={[[t('假设', 'Hypothesis'), hypothesis], [t('设置', 'Experiment Setup'), setup], [t('基线', 'Baseline'), baseline],
        [t('方法', 'Method'), method], [t('结果', 'Results'), result], [t('解释', 'Interpretation'), reading], [t('局限', 'Limitations'), limits]]}/>
    </details>
    <div className="study-sources"><Source id={source} t={t}/><SourceLink url={repo + '/blob/' + (source === 'retrieval_v8_public' ? archives.retrieval_v8.sourceCommit : 'f90cdaca4ebc66be0815f958deb0c46308ee9759') + '/' + reproduction}>{t('复现入口', 'Reproduction')}</SourceLink></div>
  </section>
}

export function Evaluation({ t, section }: { t: T; section: string }) {
  const memory = archives.memory
  const harness = archives.harness
  const v8 = archives.retrieval_v8.public
  return <>
    <PageHeading title={t('实验评测', 'Evaluation')} description={t('以研究问题组织真实数字，结论与实验局限一起展示。', 'Published results organized by research question, with interpretation and limitations.')}>
      <Provenance synthetic={false} t={t}/>
    </PageHeading>
    <SectionNav page="evaluation" active={section} label={t('评测主题', 'Evaluation topics')} items={[
      ['qa', t('金融问答', 'Financial QA')], ['retrieval', t('检索复评', 'Retrieval Evaluation')], ['decision', t('金融决策', 'Financial Decision')],
      ['ablations', t('消融研究', 'Ablation Studies')], ['reliability', t('可靠性', 'Reliability')],
    ]}/>
    {section === 'qa' && <>
      <Study t={t} title={t('按需追加检索能提高金融问答准确率吗？', 'Can retrieval on demand improve financial QA?')}
        hypothesis={t('允许模型用观察结果调整查询，能更常找到回答所需证据。', 'Follow-up queries can surface evidence that the first search missed.')}
        setup={t('FinanceBench 公开 99 题，四组计划各 99 次。', '99 public FinanceBench questions, with 99 planned runs in each of four arms.')}
        baseline="FB1 · Fixed RAG (also reported: FB0 LLM Only, FB3 Oracle Evidence)"
        method={t('FB2 启用有界工具调用并核对证据引用。', 'FB2 enables bounded tool use and checks cited evidence.')}
        result={t('固定检索 46/99（46.5%） · 按需追加检索 68/99（68.7%）', 'Fixed retrieval 46/99 (46.5%) · retrieval on demand 68/99 (68.7%)')}
        reading={t('准确率提高 22.2 个百分点，公司聚类 95% 区间为 14.3–32.0 个百分点。每题平均记账 Tokens 从 1,069.5 增至 2,642.0（2.47 倍）。', 'Accuracy rose by 22.2 percentage points (company-clustered 95% interval: 14.3–32.0 points). Mean charged tokens rose from 1,069.5 to 2,642.0 per question (2.47×).')}
        limits={t('按需检索有 7/99 题未完成，仍计入分母。公开题可能有预训练暴露，命中证据页也需要独立核对回答。', 'Seven of 99 on-demand runs did not complete and remain in the denominator. Public questions may have been exposed during pretraining, and answers require separate validation from page hits.')}
        source="financebench" reproduction="experiments/financebench/README.md"/>
      <p><a className="text-link" href={href('rag-explorer', 'retrieval')}>{t('查看同一道题的历史对照', 'Compare methods on one question')}</a></p>
      <Benchmark t={t} view="finance"/>
    </>}
    {section === 'retrieval' && <>
      <Study t={t} title={t('金融微调能把更多支持页排进前五吗？', 'Does financial fine-tuning bring more supporting pages into the top five?')}
        hypothesis={t('用相近但错误的报表页训练排序模型，可以提高支持页的排名。', 'Training against similar but incorrect filing pages can improve support-page ranking.')}
        setup={t('99 道公开复评题，共用冻结候选池和评分。', '99 public questions replayed with the same frozen candidates and scoring.')}
        baseline={"Qwen3-Reranker-0.6B · " + pct(v8.base["recall@5"], 2)}
        method="Qwen3-Reranker-0.6B + Financial LoRA"
        result={pct(v8.lora["recall@5"], 2) + " Page Recall@5 · " + pct(v8.candidateOracleAt5, 2) + " Candidate Oracle@5"}
        reading={t('较初始检索基线累计提升 36.03 个百分点。两组共用原候选池，变化来自排序。', 'A 36.03-point gain over the initial retrieval baseline. The Base and LoRA runs share candidates, isolating the ranking change.')}
        limits={t('公开题已用于历史复评，开发集参与模型选择。独立泛化尚待验证。', 'The public questions have prior use, and Pilot Development informed checkpoint selection. Independent generalization remains unverified.')}
        source="retrieval_v8_public" reproduction="results/a1-v8-lora-reranker/COMMANDS.md"/>
      <Benchmark t={t} view="retrieval"/>
    </>}
    {section === 'decision' && <>
      <Study t={t} title={t('RAG 提高了历史金融决策的增量收益吗？', 'Did RAG deliver incremental historical decision value?')}
        hypothesis={t('在同一批任务上，加入证据检索可能提高相对结果。', 'Retrieved evidence may improve outcomes on matched tasks.')}
        setup={t('Pilot 20、Development 80、最终 Holdout 100。开发集包含 Pilot，新增 60 单独报告。', 'Pilot 20, Development 80 and Final Holdout 100. The Development set includes the Pilot; the 60 additional tasks are shown separately.')}
        baseline="H1 · Basic"
        method={t('H2 加入固定查询 S3 与 C1。对共同有效任务做配对、时间区块 Bootstrap。', 'H2 adds fixed-query S3 and C1. Common valid tasks are paired for a time-block bootstrap.')}
        result={t('带检索配置相对基础配置：+7.4 bp · 95% CI [−20.3, +32.0] bp · 额外记账 Token 33.4%', 'Retrieval profile vs. basic: +7.4 bp · 95% CI [−20.3, +32.0] bp · 33.4% more charged tokens')}
        reading={t('区间跨零，增量金融收益尚未确立。基础配置仍为默认候选。', 'The interval crosses zero and incremental value is unestablished. The basic profile remains the default candidate.')}
        limits={t('Alpha 是历史价格代理指标，未模拟成交、费用或实际投资组合。', 'Alpha is a historical price proxy. Execution, fees and actual portfolio results were outside the experiment.')}
        source="holdout" reproduction="benchmarks/financial_decision/holdout/REPORT.md"/>
      <Benchmark t={t} view="decisions"/>
    </>}
    {section === 'ablations' && <>
      <Study t={t} title={t('Memory 能缩小上下文吗？', 'Can memory use less context?')}
        hypothesis={t('压缩已结算经验能省下上下文空间。', 'Compacting settled episodes can save context space.')}
        setup={t('相同离线经验回放。', 'Matched offline episode replay.')}
        baseline={t('压缩前注入的序列化字节。', 'Injected serialized bytes before compaction.')}
        method={t('先按成熟度与时点过滤，再排序和压缩。', 'Filter by maturity and cutoff, then rank and compact.')}
        result={number(memory.context_bytes_before) + ' → ' + number(memory.context_bytes_after) + ' B · −' + pct(1 - memory.context_bytes_after / memory.context_bytes_before)}
        reading={t('体积下降，归档记录保留了 48/48 条引用。', 'The payload shrank and the archive retained 48/48 references.')}
        limits={t('离线压缩结果尚未建立决策 Alpha 的增量。', 'Offline compaction did not establish incremental decision Alpha.')}
        source="memory" reproduction="benchmarks/memory/REPORT.md"/>
      <Study t={t} title={t('按条件触发 Debate 能减少角色调用吗？', 'Does conditional debate reduce role calls?')}
        hypothesis={t('只在有歧义且有预算时让双方发言可以避免无效调用。', 'Debating only ambiguous and affordable cases can avoid unnecessary calls.')}
        setup={t('同组离线任务，并参考真实 Pilot 延迟门槛。', 'Matched offline cases, with the real Pilot latency gate considered separately.')}
        baseline="D1 · unconditional debate" method="D2 · conditional debate"
        result={harness.role_calls_D1 + ' → ' + harness.role_calls_D2 + t(' 次角色调用', ' role calls')}
        reading={t('离线下降 55%。', 'Role calls fell by 55% offline.')}
        limits={t('真实 Pilot 未通过 P95 延迟门槛。', 'It missed the real Pilot P95 latency gate.')}
        source="harness" reproduction="benchmarks/harness/REPORT.md"/>
    </>}
    {section === 'reliability' && <>
      <Study t={t} title={t('Harness 能在故障下提高完成率吗？', 'Does the harness improve completion under faults?')}
        hypothesis={t('有界恢复能处理部分故障，并把其余故障封存为失败。', 'Bounded recovery can repair some errors and preserve failures for the rest.')}
        setup={t('两组各 60 次配对离线故障注入。', '60 paired offline fault injections per arm.')}
        baseline="F0" method={t('F1 · 结构校验、有限修复、预算与检查点。', 'F1 · validation, bounded repair, quotas and checkpoints.')}
        result="5/60 (8.3%) → 45/60 (75.0%)"
        reading={t('有界恢复处理了一部分注入故障。Development 的两次真实超时依旧记录为失败。', 'Bounded recovery handled a portion of injected failures. Two real Development timeouts still remained terminal.')}
        limits={t('离线故障注入不代表真实运行的故障分布。', 'Injected faults do not estimate the real-world fault distribution.')}
        source="harness" reproduction="benchmarks/harness/REPORT.md"/>
      <Panel title={t('真实运行完成数', 'Real run completion')}>
        <div className="usage-metrics">{(['pilot', 'development', 'holdout'] as const).map((key) => {
          const group = archives.decision[key].groups
          return <Metric key={key} label={key} value={group.reduce((n, row) => n + row.completed, 0) + '/' + group.reduce((n, row) => n + row.planned, 0)}/>
        })}</div>
        <p>{t('Development 的 240 次包含 60 次复用的 Pilot 实例。Holdout 记录到的 PIT 违规为 0。', 'Development includes 60 reused Pilot runs. Holdout recorded zero PIT violations.')}</p>
        <div className="inline-sources"><Source id="pilot" t={t}/><Source id="development" t={t}/><Source id="holdout" t={t}/></div>
      </Panel>
    </>}
  </>
}

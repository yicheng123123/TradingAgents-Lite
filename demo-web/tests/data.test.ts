import { describe, expect, test } from 'vitest'
import { archives, bp, mock, replayFor } from '../src/data'
import { resolveRoute } from '../src/routes'
import { replayReducer } from '../src/replay'
import { filedRows, researchSource, scoresUrl, studies } from '../src/studies'
import { faults, record } from '../src/execution'
import { interview } from '../src/interview'
import { candidates, d2Gate, rankedCandidates, rankMemory } from '../src/models'
import { demoRounds, financials, followupReserve, growth, secEvidence } from '../src/walkthrough-data'

describe('published metrics', () => {
  test('FinanceBench uses 99 tasks per arm', () => {
    expect(archives.financebench.map((arm) => arm.answer_total)).toEqual([99, 99, 99, 99])
    expect(archives.financebench.slice(1, 3).map((arm) => arm.answer_correct)).toEqual([46, 68])
  })
  test('Holdout preserves the inconclusive comparison and completed count', () => {
    const holdout = archives.decision.holdout
    expect(holdout.groups.reduce((n, row) => n + row.completed, 0)).toBe(300)
    expect(holdout.pit).toBe(0)
    const row = holdout.pairs.find((item) => item.pair === 'H2-H1')!
    expect(bp(row.delta, true)).toBe('+7.4')
    expect(row.ci.map((x) => bp(x, true))).toEqual(['-20.3', '+32.0'])
    expect(holdout.default).toBe('H1')
  })
  test('source rows pin commit, byte hash and definitions', () => {
    for (const source of Object.values(archives.sources)) {
      expect(source.commit).toMatch(/^[a-f0-9]{40}$/)
      expect(source.sha256).toMatch(/^[a-f0-9]{64}$/)
      expect(source.url).toContain(source.commit + '/' + source.path)
      expect(source.definition).not.toBe('')
      expect(source.dataset_split).not.toBe('')
      expect(source.data_type).not.toBe('')
    }
  })
  test('V7 public re-evaluation is sourced, distinct from Calibration and not a runtime default', () => {
    const v7 = archives.retrieval_v7
    expect(v7.sourceCommit).toBe('3c9b9f26db28a92e35a6e2ac7bcaf92e99caf64c')
    expect(v7.public.n).toBe(99)
    expect(v7.v6Public.candidateOracleAt5).toBeCloseTo(.8704, 4)
    expect(v7.public.recallAt5).toBeCloseTo(.6801, 4)
    expect(v7.public.candidateOracleAt5).toBeCloseTo(.9343, 4)
    expect(v7.public.pairedVsV6Ci[0]).toBeLessThan(0)
    expect(v7.public.pairedVsV6Ci[1]).toBeGreaterThan(0)
    expect(v7.calibration.n).toBe(49)
    expect(v7.calibration.recallAt5).toBeCloseTo(.8061, 4)
    expect(v7.configuration.runtimeDefault).toBe(false)
    expect(v7.configuration.fineTuned).toBe(false)
    expect(archives.sources.retrieval_v7_public.dataset_split).toBe('public_test')
    expect(archives.sources.retrieval_v7_public.data_type).toBe('real_aggregate_json')
    expect(archives.sources.retrieval_v7_public.commit).toBe(v7.sourceCommit)
    expect(archives.sources.retrieval_v6_public.commit).toBe('1b2eab0486e8faa114779f4e06febf04e832e8f0')
  })
  test('V8 uses the frozen public candidate pool and reports Pilot Development separately', () => {
    const v8 = archives.retrieval_v8
    expect(v8.public.n).toBe(99)
    expect(v8.public.base['recall@5']).toBe(archives.retrieval_v7.public.recallAt5)
    expect(v8.public.lora['recall@5']).toBeCloseTo(.7593, 4)
    expect(v8.public.candidateOracleAt5).toBe(archives.retrieval_v7.public.candidateOracleAt5)
    expect(v8.public.pairedCounts).toEqual({ improved: 15, declined: 7, unchanged: 77 })
    expect(v8.pilotDev.n).toBe(50)
    expect(v8.pilotDev.baseRecallAt5).toBeCloseTo(.49, 4)
    expect(v8.pilotDev.loraRecallAt5).toBeCloseTo(.7991, 4)
    expect(v8.training.parameters).toBe(4587520)
    expect(v8.training.pairs).toBe(600)
    expect(archives.sources.retrieval_v8_public.commit).toBe(v8.sourceCommit)
    expect(archives.sources.retrieval_v8_pilot_dev.dataset_split).toBe('pilot_development')
    const step = interview.find((step) => step.page === 'rag-explorer')!
    expect(step.section).toBe('optimization')
    for (const lang of [step.zh, step.en]) {
      expect(lang).toContain('75.93%')
      expect(lang).toContain('93.43%')
    }
  })
})
describe('replays', () => {
  test('has no real HTTP and preserves serial execution', () => {
    expect(mock.realHttpRequests).toBe(0)
    const nodes = replayFor('debate').events.map((event) => event.node)
    expect(nodes.indexOf('bull')).toBeLessThan(nodes.indexOf('bear'))
    expect(nodes.indexOf('bear')).toBeLessThan(nodes.indexOf('trader'))
    const rag = replayFor('rag').events
    expect(rag.findIndex((event) => event.tool === 'rag_search')).toBeLessThan(rag.findIndex((event) => event.node === 'analyst'))
  })
  test('future evidence is rejected before calls', () => {
    const replay = replayFor('pit')
    expect(replay.attempts).toBe(0)
    expect(replay.decision).toBe('REJECTED')
  })
  test('real timeout has no invented duration or provider token usage', () => {
    const audit = replayFor('archived')
    expect(audit.tokens).toBeNull()
    expect(audit.latencyMs).toBeNull()
    expect(audit.events.slice(0, 2).map((event) => event.output.conservativeCharge)).toEqual([9435, 5067])
  })
})
test('RRF ranks both views and deduplicates on evidence ID', () => {
  const rows = rankedCandidates(60, [...candidates, candidates[0]])
  expect(rows).toEqual(rankedCandidates(60))
  expect(rows.find((x) => x.id === 'D01')?.rrf).toBeCloseTo(1 / 61 + 1 / 63)
  expect(rankedCandidates(1).map((row) => row.id)).not.toEqual(rankedCandidates(120).map((row) => row.id))
})
test('M3 eligibility, recency and 1,800-byte bound', () => {
  const { ranking, excluded, used, context } = rankMemory([.65, .25, .10])
  expect(excluded).toBe(1)
  expect(ranking.every((row) => row.days >= 0 && row.recency === Math.exp(-row.days / 30))).toBe(true)
  expect(context).toHaveLength(3)
  expect(used).toBeLessThanOrEqual(1800)
  expect(rankMemory([0, 1, 0]).ranking[0].id).toBe('MEM-04')
})
test('D2 threshold and three-request reserve boundary', () => {
  const gate = d2Gate(.6, 4, 2, 50_000)
  expect(gate.reasons).toEqual(['near_momentum_threshold'])
  expect(gate.reserved).toBe(40_992)
  expect(d2Gate(.6, 4, 2, 40_991).active).toBe(false)
  expect(d2Gate(.7, 4, 2, 50_000).active).toBe(false)
  expect(d2Gate(.7, 4.01, 2, 50_000).active).toBe(true)
})
test('context excerpts preserve ordered source spans and document units', () => {
  const fixture = mock.context
  for (const sample of fixture.cases) {
    const option = sample.options[0]
    expect(option.bytes).toBeLessThanOrEqual(fixture.maxBudget)
    expect(option.excerpt).toContain('USD millions')
    expect(option.excerpt).toContain('2024')
    for (const [begin, end] of option.offsets) expect(option.excerpt).toContain(fixture.text.slice(begin, end))
  }
})

test('legacy deep links keep their intended destination', () => {
  expect(resolveRoute('#/trace')).toEqual({ page: 'agent-playground', section: 'trace' })
  expect(resolveRoute('#/context')).toEqual({ page: 'rag-explorer', section: 'context' })
  expect(resolveRoute('#/benchmark')).toEqual({ page: 'evaluation', section: 'retrieval' })
  expect(resolveRoute('#/evaluation/unknown')).toEqual({ page: 'evaluation', section: 'qa' })
  expect(interview.map((step) => step.duration)).toEqual([30, 90, 60, 60, 60])
})
test('replay ignores parked ticks and changes cases without mixing state', () => {
  const initial = { scenario: 'basic' as const, step: 0, playing: false, selected: 0, inspecting: false }
  expect(replayReducer(initial, { type: 'tick', length: 2 })).toBe(initial)
  const playing = replayReducer(initial, { type: 'run', length: 2 })
  const advanced = replayReducer(playing, { type: 'tick', length: 2 })
  expect(advanced.step).toBe(1)
  const inspected = replayReducer(advanced, { type: 'inspect', index: 0 })
  const terminal = replayReducer(inspected, { type: 'tick', length: 2 })
  expect(terminal).toMatchObject({ step: 2, selected: 0, playing: false })
  expect(replayReducer(terminal, { type: 'case', scenario: 'pit' })).toEqual({ ...initial, scenario: 'pit' })
})

test('selected public cases preserve score provenance and SEC calculation inputs', () => {
  expect(researchSource.scoreSha256).toMatch(/^[a-f0-9]{64}$/)
  expect(scoresUrl).toContain('c52b494a0954e22b20f4d28ad2ef71160ecaf761')
  expect(filedRows(studies.nike, true).map((row) => row.value)).toEqual([5841, 564, -7447])
  const [revenue, profit, depreciation] = filedRows(studies.pepsico, true)
  expect(100 * (profit.value + depreciation.value) / revenue.value).toBeCloseTo(16.5, 1)
  expect(studies.nike.results.map((score) => score.final_verdict)).toEqual(['correct', 'incorrect', 'correct'])
  expect(studies.pepsico.results.map((score) => score.evidence_page_hits)).toEqual([0, 1, 2])
})

test('NVIDIA case only uses packet sources available by the archived cutoff', () => {
  expect(record.decision.task.symbol).toBe('NVDA')
  expect(record.decision.runs.map((r)=>r.action)).toEqual(['sell','sell','sell','sell','hold'])
  expect(record.decision.runs.map((r)=>r.memory_ids.length)).toEqual([0,0,0,1,1])
  expect(record.decision.runs[4].debate_trace[0].triggered).toBe(false)
  expect(record.decision.filings.every((f)=>Date.parse(f.eligibleAt)<=Date.parse(record.decision.cutoff))).toBe(true)
})
test('PepsiCo archive preserves both abstentions and actual round-by-round delivery', () => {
  const [basic,fixed,agentic]=record.qa.arms
  expect([basic.answerStatus,fixed.answerStatus,agentic.answerStatus]).toEqual(['abstained','abstained','answered'])
  expect([basic.evidence_page_hits,fixed.evidence_page_hits,agentic.evidence_page_hits]).toEqual([0,1,2])
  expect(agentic.rounds.map((r)=>r.delivered.find((row)=>row.document==='PEPSICO_2022_10K')?.page)).toEqual([63,61])
  expect(fixed.rounds.every((r)=>r.query===null)).toBe(true)
  expect(agentic.rounds.every((r)=>r.after<r.before)).toBe(true)
})
test('Python fixture retains charged reservations for unknown timeout usage', () => {
  const detail=faults.tests.find((f)=>f.id==='timeout')!.detail
  expect([faults.realRequests,faults.realTokens]).toEqual([0,0])
  expect(detail.retries).toBe(0)
  expect(detail.usage_unknown).toBe(true)
  expect(detail.charged_tokens).toBe(detail.reserved_tokens)
  expect(record.timeouts.map((item)=>item.charged_tokens)).toEqual([9435,5067])
})

describe('NVIDIA walkthrough evidence', () => {
  test('calculates SEC growth, margin and concentration using consistent fiscal periods', () => {
    expect((100 * growth(financials.dataCenter)).toFixed(1)).toBe('68.2')
    expect((100 * growth(financials.operatingCash)).toFixed(1)).toBe('60.3')
    expect((financials.grossMargin.previous - financials.grossMargin.current).toFixed(1)).toBe('3.9')
    expect(financials.directCustomers.reduce((sum, share) => sum + share, 0)).toBe(36)
    expect(financials.h20Charge).toBe(4500)
    for (const item of secEvidence) {
      expect(item.url).toContain('sec.gov/Archives/edgar/data/1045810/000104581026000021/')
    }
  })

  test('uses an intentional repeated candidate and reserves a second round budget', () => {
    expect(demoRounds).toHaveLength(2)
    const [initial, followup] = demoRounds
    expect(followup.candidates.filter(id => initial.candidates.includes(id))).toEqual(['E1'])
    expect([...new Set([...initial.candidates, ...followup.candidates])]).toEqual(secEvidence.map(item => item.id))
    expect(followupReserve).toBe(1120)
    expect(record.decision.runs[4].debate_trace).toEqual([{ triggered: false, reason: ['sufficient_evidence'] }])
  })
})

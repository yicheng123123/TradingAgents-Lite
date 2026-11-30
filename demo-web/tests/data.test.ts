import { describe, expect, test } from 'vitest'
import { archives, bp, mock, replayFor } from '../src/data'
import { candidates, d2Gate, rankedCandidates, rankMemory } from '../src/models'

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

export const sections = {
  overview: [],
  'agent-playground': ['report', 'live', 'evidence', 'comparison', 'trace', 'usage', 'developer-report', 'developer-evidence', 'developer-trace', 'developer-usage'],
  'rag-explorer': ['retrieval', 'context', 'agentic', 'optimization', 'technical', 'context-lab', 'filing-walkthrough', 'protocol'],
  'agent-engineering': ['workflow', 'tools', 'pit', 'memory', 'debate', 'contracts', 'budget', 'reliability', 'simulation'],
  evaluation: ['qa', 'retrieval', 'decision', 'ablations', 'reliability'],
} as const
export type PageId = keyof typeof sections
export type Destination = { page: PageId; section?: string }
export const legacy: Record<string, Destination> = {
  research: { page: 'agent-playground', section: 'report' },
  trace: { page: 'agent-playground', section: 'trace' },
  retrieval: { page: 'rag-explorer', section: 'retrieval' },
  context: { page: 'rag-explorer', section: 'context' },
  memory: { page: 'agent-engineering', section: 'memory' },
  debate: { page: 'agent-engineering', section: 'debate' },
  harness: { page: 'agent-engineering', section: 'reliability' },
  benchmark: { page: 'evaluation', section: 'retrieval' },
}
export function resolveRoute(hash: string): Destination {
  const [page, section] = hash.replace(/^#\/?/, '').split('?')[0].split('/')
  if (Object.hasOwn(legacy, page)) return legacy[page]
  if (!Object.hasOwn(sections, page)) return { page: 'overview' }
  const id = page as PageId
  const children: readonly string[] = sections[id]
  return { page: id, section: children.includes(section) ? section : children[0] }
}
export const href = (page: PageId, section?: string) => '#/' + page + (section ? '/' + section : '')
